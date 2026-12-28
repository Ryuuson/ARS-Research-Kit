"""ARS execution and evidence primitives. No command shell or network client."""
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


def stamp():
    return datetime.now(timezone.utc).isoformat()


def fingerprint(path):
    if not path.is_file() or not path.stat().st_size:
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def required(obj, *keys):
    if not isinstance(obj, dict):
        raise ValueError("记录必须是 JSON 对象")
    for k in keys:
        v = obj.get(k)
        if v is None or not str(v).strip() or v == []:
            raise ValueError("缺少字段 " + k)


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("需要 JSON 对象")
    return data


def plan(path, task, external):
    d = load(path)
    required(d, "purpose", "seed", "dataset", "params", "primary")
    if not isinstance(d["params"], dict) or not isinstance(d["seed"], int):
        raise ValueError("params 必须是对象，seed 必须是整数")
    if d["purpose"] not in ("baseline", "tuning", "evaluation", "ablation", "replication"):
        raise ValueError("purpose 取 baseline/tuning/evaluation/ablation/replication")
    if d.get("tuning_dataset") == d["dataset"] and d["purpose"] != "tuning":
        raise ValueError("调参与评估数据集标识相同")
    if re.search(r'(?i)(api.?key|password|secret|token|authorization|credential|sk-[\w-]{16})', json.dumps(d)):
        raise ValueError("实验配置禁止保存凭据，请移除敏感字段")
    if external:
        required(d, "origin", "environment")
    else:
        required(d, "entry")
        if d["entry"] not in task["inputs"] or Path(d["entry"]).suffix.lower() not in (".py", ".m"):
            raise ValueError("entry 必须是登记的 Python 或 MATLAB 输入脚本")
    return d


def execute(root, task, run, work):
    """Stage only declared inputs. Retain the log and result even if publication fails."""
    spec = run["spec"]
    entry = spec["entry"]
    for name in task["inputs"]:
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
        if fingerprint(target) != task["snapshot"]["files"][name]:
            raise ValueError("复制时输入发生变化 " + name)
    for name in task["outputs"]:
        (work / name).parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ARS_PARAMS=json.dumps(spec["params"]), ARS_SEED=str(spec["seed"]))
    if entry.lower().endswith(".py"):
        exe = shutil.which(spec.get("python", sys.executable))
        if not exe or not re.fullmatch(r"python[0-9.]*?(?:\.exe)?", Path(exe).name, re.I):
            raise ValueError("未找到 Python 解释器")
        cmd = [exe, entry]
        probe = "import sys,json,importlib.metadata as m;print(json.dumps([sys.version,sorted((d.name,d.version) for d in m.distributions() if d.name)]))"
        version = subprocess.check_output([exe, "-I", "-c", probe], text=True, cwd=work)
        run["runtime"], run["packages"] = json.loads(version)
    else:
        exe = shutil.which("matlab")
        if not exe or not re.fullmatch(r"[A-Za-z]\w*\.m", entry):
            raise ValueError("需要 MATLAB 和课题根目录下的有效 .m 脚本名")
        cmd = [exe, "-sd", str(work), "-batch",
               "disp(version); ver; rng(str2double(getenv('ARS_SEED'))); run('" + entry + "')"]
        if os.name == "nt":
            cmd.insert(1, "-wait")
        run["runtime"] = "MATLAB version, ver -> stdout.log"
    run.update(command=cmd, platform=platform.platform())
    if shutil.which("git"):
        git = subprocess.run(["git","rev-parse","HEAD"], cwd=root, capture_output=True, text=True)
        if not git.returncode:
            run["git"] = git.stdout.strip()
    with (work.parent / "stdout.log").open("wb") as log:
        result = subprocess.run(cmd, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
    run["exit"] = result.returncode
    if result.returncode:
        raise ValueError("实验退出码 " + str(result.returncode))
    run["outputs"] = {}
    for name in task["outputs"]:
        path = work / name
        if path.resolve() != path or not fingerprint(path):
            raise ValueError("本次运行缺少独立非空输出 " + name)
        run["outputs"][name] = fingerprint(path)
    for name in task["inputs"]:
        if fingerprint(work / name) != task["snapshot"]["files"][name]:
            raise ValueError("运行中修改了输入 " + name)


def publish(root, work, run):
    for name, digest in run["outputs"].items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as d:
            tmp = Path(d) / "result"
            shutil.copyfile(work / name, tmp)
            if fingerprint(tmp) != digest:
                raise ValueError("输出在发布时发生变化")
            tmp.replace(target)


def pick(root, t, field, where, filename):
    files = [p for p in t["outputs"] if p.lower().endswith(".csv") and (not filename or filename == p)]
    if len(files) != 1:
        raise ValueError("请为每组指定唯一的 CSV 结果文件")
    with (root / files[0]).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
            raise ValueError("CSV 列名重复")
        matches = [(reader.line_num, row.get(field)) for row in reader
                   if all(row.get(k) == str(v) for k, v in where.items())]
    if len(matches) != 1 or matches[0][1] is None:
        raise ValueError("筛选须唯一匹配一行和有效数值列 " + files[0])
    line, value = matches[0]
    try:
        x = Decimal(value)
    except InvalidOperation:
        raise ValueError("指标不是有效数字") from None
    if not x.is_finite():
        raise ValueError("指标非有限值")
    return x, dict(file=files[0], line=line, column=field, raw=value, rev=t["rev"])


def calculate(root, tasks, t):
    d = t["definition"]
    field, where, op = d["field"], d["where"], d["formula"]
    if not isinstance(where, dict) or field in where:
        raise ValueError("where 应使用条件列，不能按目标值选行")
    names = t["needs"]
    specs = [tasks[n]["run"]["spec"] for n in names]
    if any(s["purpose"] == "tuning" for s in specs):
        raise ValueError("不得以调参结果充当正式评估")
    changes = {}
    if len(specs) == 2:
        a, b = specs
        for k in ("dataset", "seed", "primary"):
            if a[k] != b[k]:
                raise ValueError("对照条件不同 " + k)
        changes = {k: [a["params"].get(k), b["params"].get(k)]
                   for k in a["params"].keys() | b["params"].keys()
                   if a["params"].get(k) != b["params"].get(k) or (k in a["params"]) != (k in b["params"])}
        mismatch = changes.keys() - set(d.get("vary", []))
        if mismatch:
            raise ValueError("未声明可变化的参数 " + ", ".join(sorted(mismatch)))
    values, cells = [], {}
    for name in names:
        x, cells[name] = pick(root, tasks[name], field, where, d.get("files", {}).get(name))
        values.append(x)
    x, y = values[0], values[-1]
    unit = d["unit"]
    if op in ("relative_drop", "relative_gain"):
        if x <= 0:
            raise ValueError("相对变化要求基线大于零")
        val = ((x-y) if op == "relative_drop" else (y-x)) * 100 / x
        unit = "%"
    elif op == "point_drop":
        if unit != "fraction" or not 0 <= min(values) <= max(values) <= 1:
            raise ValueError("百分点下降要求输入为 0 到 1 的 fraction")
        val, unit = (x-y)*100, "个百分点"
    elif op == "difference":
        val = y-x
    elif op == "value":
        val = x
    else:
        raise ValueError("未知公式")
    digits = d.get("digits", 4)
    if not isinstance(digits, int) or not 0 <= digits <= 15:
        raise ValueError("digits 取 0–15")
    return dict(value=str(val), display=f"{val:.{digits}f}{unit}", unit=unit,
                cells=cells, changes=changes, primary=field == specs[0]["primary"])


def excerpt(path, quote, page):
    if path.suffix.lower() == ".pdf":
        if not page or page < 1:
            raise ValueError("PDF 需要 --page 页码，从 1 开始")
        import pymupdf
        with pymupdf.open(path) as doc:
            if page > len(doc):
                raise ValueError("超出 PDF 页数")
            text = doc[page-1].get_text()
    else:
        text = path.read_text(encoding="utf-8-sig")
    if not quote.strip() or " ".join(quote.split()) not in " ".join(text.split()):
        raise ValueError("原文未找到所给引文")

