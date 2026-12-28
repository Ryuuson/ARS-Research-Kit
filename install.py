"""Portable installer for ARS Research Kit (Python 3.10+)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
if os.name == "nt" and str(HOME)[1:3] == ":\\":
    HOME = Path("\\\\?\\" + str(HOME))
SKILLS = HOME / "skills"
TOOLS = HOME / "tools" / "ars-kit"
KIT = "ars-research-kit"
REPO = "Ryuuson/ARS-Research-Kit"
CORE = ["SKILL.md", "ars.py", "records.py", "执行说明.md", "skills.lock.json"]
LOCK = json.loads((ROOT / "skills.lock.json").read_text("utf-8"))
STATE = TOOLS / "installed.json"


def load_state():
    return json.loads(STATE.read_text("utf-8")) if STATE.exists() else {}


def save(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), "utf-8")
    tmp.replace(STATE)


def digest(folder):
    h = hashlib.sha256()
    for f in sorted(folder.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            h.update(f.relative_to(folder).as_posix().encode())
            h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def status(name, rev, state):
    target = SKILLS / name
    old = state.get(name)
    if not os.path.lexists(target):
        return "缺少"
    if not old or not target.is_dir() or target.resolve() != target or target.is_symlink():
        return "已有独立安装"
    if digest(target) != old["digest"]:
        return "有本地修改"
    return "已同步" if old["rev"] == rev else "可更新"


def publish(folder, rev, state):
    name = folder.name
    target = SKILLS / name
    result = status(name, rev, state)
    if result not in ("缺少", "可更新"):
        print(name, result, "保留")
        return
    backup = folder.parent / (name + ".old")
    record = dict(rev=rev, digest=digest(folder))
    if target.exists():
        target.rename(backup)
    try:
        folder.rename(target)
        state[name] = record
        save(state)
    except BaseException:
        if target.exists():
            target.rename(folder)
        if backup.exists():
            backup.rename(target)
        raise
    print(name, "已安装", rev[:10], flush=True)


def unpack(source, paths, dest):
    sha = source["commit"]
    url = "https://codeload.github.com/" + source["repo"] + "/zip/" + sha
    print("下载", source["repo"], flush=True)
    if "files" in source:
        prefix, = paths
        base = dest / Path(prefix).name
        for name in source["files"]:
            out = base / name
            out.resolve().relative_to(base.resolve())
            out.parent.mkdir(parents=True, exist_ok=True)
            raw = f"https://raw.githubusercontent.com/{source['repo']}/{sha}/{prefix}/{name}"
            with urllib.request.urlopen(raw, timeout=45) as response, out.open("wb") as dst:
                shutil.copyfileobj(response, dst)
        return
    with tempfile.TemporaryFile() as f:
        with urllib.request.urlopen(url, timeout=90) as response:
            shutil.copyfileobj(response, f)
        with zipfile.ZipFile(f) as archive:
            if archive.comment != sha.encode():
                raise ValueError("GitHub ZIP 提交号与清单不符")
            for entry in archive.infolist():
                path = entry.filename.partition("/")[2]
                if entry.is_dir():
                    continue
                for prefix in paths:
                    if path.startswith(prefix + "/"):
                        base = dest / Path(prefix).name
                        out = base / path[len(prefix) + 1:]
                        out.resolve().relative_to(base.resolve())
                        out.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(entry) as src, out.open("wb") as dst:
                            shutil.copyfileobj(src, dst)
                        break
    for prefix in paths:
        folder = dest / Path(prefix).name
        if not (folder / ("references" if folder.name == "_shared" else "SKILL.md")).exists():
            raise ValueError("缺少技能目录 " + prefix)


def environment(group, state):
    packages = LOCK["python"][group]
    env = Path(str(TOOLS).removeprefix("\\\\?\\")) / group
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if env.exists() and (group not in state or env.is_symlink() or env.resolve() != env):
        raise ValueError(f"Preserving unmanaged environment: {env}")
    if exe.exists() and state.get(group) == packages:
        return
    print("准备独立 Python 环境", group, flush=True)
    if not exe.exists():
        state[group] = []
        save(state)
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    subprocess.run([str(exe), "-m", "pip", "install", "--disable-pip-version-check",
                    "--quiet", *packages], check=True)
    state[group] = packages
    save(state)


def profile(state):
    return state.get("_profile") or ("stats" if "statistics" in state else
                                     "install" if "common" in state else "core")


def install(mode):
    if mode == "stats" and sys.version_info < (3, 12):
        raise ValueError("Statistics requires Python 3.12+. Set ARS_PYTHON.")
    SKILLS.mkdir(parents=True, exist_ok=True)
    TOOLS.mkdir(parents=True, exist_ok=True)
    state = load_state()
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
        core = Path(temp) / KIT
        core.mkdir()
        for name in CORE:
            shutil.copyfile(ROOT / name, core / name)
        rev = digest(core)
        publish(core, rev, state)
        if status(KIT, rev, state) != "已同步":
            print("Existing entry is not managed or was modified. No further changes.")
            return 1
    state["_profile"] = mode
    state["_version"] = LOCK["version"]
    save(state)
    if mode == "core":
        return 0
    jobs = []
    for source in LOCK["sources"]:
        paths = []
        for path in source["paths"]:
            name = Path(path).name
            result = status(name, source["commit"], state)
            if result in ("缺少", "可更新"):
                paths.append(path)
            elif result != "已同步":
                print(name, result, "保留")
        if paths:
            jobs.append((source, paths))
    failed = []
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp, ThreadPoolExecutor(3) as pool:
        pending = []
        for i, (source, paths) in enumerate(jobs):
            dest = Path(temp) / str(i)
            pending.append((pool.submit(unpack, source, paths, dest), source, paths, dest))
        for job, source, paths, dest in pending:
            try:
                job.result()
                for path in paths:
                    publish(dest / Path(path).name, source["commit"], state)
            except (OSError, ValueError, http.client.HTTPException, zipfile.BadZipFile) as exc:
                print(source["repo"], exc)
                failed.append(source["repo"])
    for group in ["common"] + (["statistics"] if mode == "stats" else []):
        try:
            environment(group, state)
        except (OSError, subprocess.CalledProcessError) as exc:
            print(group, exc)
            failed.append(group)
    if failed:
        print("未完成，可重试同一命令：", ", ".join(failed))
        return 1
    print("完成。请在 Codex 新会话中使用 $ars-research-kit")
    return 0


def inspect_install():
    state = load_state()
    active = profile(state)
    print("CODEX_HOME", HOME, "Python", sys.version.split()[0])
    print("Installed", state.get("_version", "unknown"), "profile", active, "candidate", LOCK["version"])
    with tempfile.TemporaryDirectory() as tmp:
        for name in CORE:
            shutil.copyfile(ROOT / name, Path(tmp) / name)
        result = status(KIT, digest(Path(tmp)), state)
    print(KIT, result)
    issues = result != "已同步"
    if active != "core":
        for src in LOCK["sources"]:
            for p in src["paths"]:
                name = Path(p).name
                result = status(name, src["commit"], state)
                if result != "已同步":
                    print(name, result)
                    issues = True
        for group in (["common","statistics"] if active == "stats" else ["common"]):
            exe = TOOLS / group / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if not exe.is_file() or state.get(group) != LOCK["python"][group]:
                print(group, "missing or outdated")
                issues = True
    return int(issues)


def uninstall(confirm):
    state = load_state()
    names = [KIT] + [Path(p).name for src in LOCK["sources"] for p in src["paths"]]
    archive = TOOLS / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for name in names:
        if name not in state:
            continue
        if status(name, state[name]["rev"], state) != "已同步":
            print("Preserved", name)
            continue
        print("Archiving" if confirm else "Would archive", name)
        if confirm:
            archive.mkdir(parents=True, exist_ok=True)
            (SKILLS / name).rename(archive / name)
            del state[name]
            save(state)
    print("Environments and project data retained.", archive if confirm else "Use --yes to apply.")
    return 0


def latest(action):
    with tempfile.TemporaryDirectory() as tmp:
        print("读取主仓库 main，私有仓库需要已获授权的 GitHub 账号。", flush=True)
        git = ["git"]
        if shutil.which("gh") and subprocess.call(["gh", "auth", "status", "-h", "github.com"], stdout=subprocess.DEVNULL,
                                                 stderr=subprocess.DEVNULL) == 0:
            git += ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
        subprocess.run(git + ["clone", "--quiet", "--depth=1", "--branch=main",
                              "https://github.com/" + REPO + ".git", tmp], check=True)
        return subprocess.call([sys.executable, "-B", "-X", "utf8",
                                str(Path(tmp) / "install.py"), action, "--local"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["install","check","update","core","stats","doctor","uninstall"])
    options = p.add_mutually_exclusive_group()
    for flag in ("minimal", "full", "stats", "local", "yes"):
        options.add_argument("--" + flag, action="store_true")
    args = p.parse_args()
    action = args.action
    if ((args.local and action not in ("update","check")) or
            (args.yes and action != "uninstall") or
            ((args.stats or args.minimal or args.full) and action != "install")):
        p.error("Invalid flag for " + action)
    if action == "uninstall":
        return uninstall(args.yes)
    if action == "doctor":
        return inspect_install()
    if action in ("check", "update"):
        if not args.local:
            if not shutil.which("git"):
                raise ValueError("Git is required. Use --local for the bundled version.")
            return latest(action)
        if action == "check":
            return inspect_install()
        state = load_state()
        if KIT not in state:
            raise ValueError("No managed installation. Run install first.")
        return install(profile(state))
    return install("core" if args.minimal else "stats" if args.stats else action)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("未完成：", exc)
        sys.exit(1)
