"""Local ARS project records. Python 3.10+, standard library only."""
import argparse
import re
from records import calculate, execute, excerpt, fingerprint, load, plan, publish, required, stamp
import json
import sqlite3
import sys
from graphlib import TopologicalSorter
from pathlib import Path
import subprocess
import uuid

LIGHT = dict(topic="clarify-research-idea", search="nature-academic-search",
             note="deeppapernote", verify="nature-ref-verifier", plan="ieee-experiment",
             figure="ieee-figure-table", panel="nature-figure", summary="ieee-summarize",
             write="ieee-writing", review="ieee-reviewer")
FULL = dict(LIGHT, read="ieee-paper-reader", stats="statistical-analysis",
            ml="research-paper-writing", science="nature-writing", cite="ieee-citation",
            referee="nature-reviewer", reply="ieee-response", polish="ieee-polishing",
            edit="anti-defensive-writing", latex="ieee-latex")
KINDS = [*FULL, "source", "experiment", "claim", "other"]


EVIDENCE = {"source", "metric"}
PROTECTED = EVIDENCE | {"experiment", "claim"}
READ = {"status", "next", "check", "trace", "history", "runs", "decisions"}


def cli():
    p = argparse.ArgumentParser(description="ARS 本地科研项目")
    p.add_argument("--root", type=Path, default=Path.cwd())
    sub = p.add_subparsers(dest="action", required=True)
    for cmd in ("init", "mode"):
        sub.add_parser(cmd).add_argument("mode", choices=["lite", "full"])
    t = sub.add_parser("task", help="新增或调整任务，修改时需给出全部定义")
    t.add_argument("id")
    t.add_argument("kind", choices=KINDS)
    t.add_argument("title")
    t.add_argument("--needs", nargs="+", default=[])
    t.add_argument("--input", nargs="+", default=[])
    t.add_argument("--out", nargs="+", default=[])
    t.add_argument("--replace", action="store_true")
    for cmd in ("status", "next", "check"):
        sub.add_parser(cmd)
    for cmd in ("trace", "history", "start", "fail", "done", "reopen"):
        t = sub.add_parser(cmd)
        t.add_argument("id")
        if cmd in ("fail", "done", "reopen"):
            t.add_argument("note")
    t = sub.choices["task"]
    t.add_argument("--lite", action="store_true", help="允许在轻量模式处理")
    sub.choices["done"].add_argument("--reuse", action="store_true", help="沿用已复核的旧图，在交付说明中写明原因")
    for cmd in ("run", "import"):
        t = sub.add_parser(cmd)
        t.add_argument("id")
        t.add_argument("spec")
    t = sub.add_parser("accept")
    t.add_argument("id")
    t.add_argument("review")
    t = sub.add_parser("source")
    t.add_argument("id")
    t.add_argument("type", choices=["fulltext", "abstract", "derivation"])
    t.add_argument("--ref", required=True)
    t.add_argument("--locator", required=True)
    t.add_argument("--quote", required=True)
    t.add_argument("--page", type=int)
    t = sub.add_parser("metric")
    t.add_argument("key")
    t.add_argument("spec", nargs="?", help="指标定义 JSON，省略则沿用上次定义重算")
    t = sub.add_parser("assess")
    t.add_argument("id")
    t.add_argument("verdict", choices=["verified", "partial", "contradicted", "unverified"])
    t.add_argument("--strength", choices=["observation","inference","theory"], default="observation")
    t.add_argument("--at", nargs="+", required=True)
    t.add_argument("--against", nargs="+", default=[])
    t.add_argument("--resolve", nargs="+", default=[], help="已处理的反证编号，处理依据写入 --reason")
    t.add_argument("--reason", required=True)
    sub.add_parser("runs").add_argument("--seed", type=int)
    sub.add_parser("decisions")
    t = sub.add_parser("decision")
    t.add_argument("question")
    t.add_argument("answer")
    t.add_argument("--why", required=True)
    t.add_argument("--basis", nargs="+", default=[])
    t.add_argument("--revisit", required=True)
    sub.choices["next"].add_argument("--include", nargs="+", default=[])
    return p.parse_args()


def project(db, root, a):
    cmd = a.action
    if cmd == "init":
        db.execute("CREATE TABLE project(mode TEXT)")
        db.execute("INSERT INTO project VALUES (?)", (a.mode,))
        db.execute("""CREATE TABLE events(
            rev INTEGER PRIMARY KEY, time TEXT DEFAULT CURRENT_TIMESTAMP,
            task TEXT, action TEXT, data TEXT)""")
        db.execute("CREATE INDEX by_task ON events(task,rev)")
    if cmd == "mode":
        db.execute("UPDATE project SET mode=?", (a.mode,))
    mode = db.execute("SELECT mode FROM project").fetchone()[0]
    if cmd not in READ:
        db.execute("""CREATE TABLE IF NOT EXISTS decisions(
            num INTEGER PRIMARY KEY, time TEXT DEFAULT CURRENT_TIMESTAMP, data TEXT)""")
        db.execute("""CREATE VIEW IF NOT EXISTS runs AS SELECT task, rev, time,
            json_extract(data,'$.run') AS record FROM events WHERE action IN ('run','import','accept')
            AND json_type(data,'$.run')='object'""")
    def load_tasks():
        rows = db.execute("""SELECT task,rev,data FROM events
            WHERE rev IN (SELECT max(rev) FROM events GROUP BY task) ORDER BY rev""")
        return {key: dict(json.loads(raw), rev=rev) for key, rev, raw in rows}

    def previous(key, action):
        row = db.execute("""SELECT data FROM events WHERE task=? AND action=?
                            ORDER BY rev DESC LIMIT 1""", (key, action)).fetchone()
        return json.loads(row[0]) if row else {}

    def unresolved(task):
        return task.get("unresolved", task.get("assessment", {}).get("against", []))

    tasks = load_tasks()

    def save(key, task):
        cur = db.execute("INSERT INTO events(task,action,data) VALUES(?,?,?)",
                         (key, cmd, json.dumps(task, ensure_ascii=False)))
        task["rev"] = cur.lastrowid

    def relative(path):
        rel = (root / path).resolve().relative_to(root)
        if not rel.parts or rel.parts[0].lower() == ".research":
            raise ValueError("请选择课题目录中的实际资料")
        return rel.as_posix()

    if cmd == "runs":
        for k, rev, raw in db.execute("SELECT task,rev,data FROM events WHERE action IN ('run','import','accept') ORDER BY rev"):
            r = json.loads(raw)["run"]
            if a.seed is None or r["spec"]["seed"] == a.seed:
                print(k, rev, json.dumps(r, ensure_ascii=False))
        return 0

    def show_decisions(limit):
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='decisions'").fetchone():
            for n, when, raw in db.execute("SELECT * FROM decisions ORDER BY num DESC LIMIT ?", (limit,)):
                print("D" + str(n), when, raw)

    if cmd in ("decision", "decisions"):
        if cmd == "decision":
            if set(a.basis) - tasks.keys():
                raise ValueError("决策依据未登记")
            rec = dict(question=a.question, answer=a.answer, why=a.why, revisit=a.revisit,
                       basis={k: tasks[k]["rev"] for k in a.basis})
            db.execute("INSERT INTO decisions(data) VALUES(?)", (json.dumps(rec, ensure_ascii=False),))
        show_decisions(-1)
        return 0
    if cmd == "task":
        if not a.title.strip() or not a.id.strip():
            raise ValueError("任务编号与标题不能为空")
        if a.id in tasks and not a.replace:
            raise ValueError("编号已存在，修改定义请用 --replace")
        if set(a.needs) - tasks.keys():
            raise ValueError("先登记前置任务")
        if a.kind == "claim" and not any(tasks[n]["kind"] in EVIDENCE for n in a.needs):
            raise ValueError("结论须关联证据任务")
        if a.kind != "claim" and not a.out:
            raise ValueError("请用 --out 指定交付文件")
        pending = unresolved(tasks.get(a.id, {}))
        tasks[a.id] = dict(kind=a.kind, title=a.title, needs=a.needs,
                           inputs=list(map(relative, a.input)), outputs=list(map(relative, a.out)),
                           state="ready", note="", lite=a.lite)
        if pending:
            tasks[a.id]["unresolved"] = pending
        if a.kind == "experiment":
            outs = [Path(p) for p in tasks[a.id]["outputs"]]
            if len(set(outs)) != len(outs) or set(outs).intersection(map(Path, tasks[a.id]["inputs"])):
                raise ValueError("输入输出不能重叠")
        save(a.id, tasks[a.id])
    elif hasattr(a, "id") and a.id not in tasks:
        raise ValueError("未登记任务 " + a.id)

    graph = {k: v["needs"] for k, v in tasks.items()}
    order = list(TopologicalSorter(graph).static_order())
    cache = {}
    quick = cmd in ("next", "status")
    saved_stats = {}
    if quick:
        for item in tasks.values():
            snap = item.get("snapshot", {})
            for p, sig in snap.get("stats", {}).items():
                saved_stats[p] = (sig, snap["files"][p])

    def signature(p):
        st = p.stat()
        return [st.st_size, st.st_mtime_ns, st.st_ctime_ns]

    def files(paths):
        for path in paths:
            if path not in cache:
                file = root / relative(path)
                sig, old = saved_stats.get(path, (None, None))
                cache[path] = old if sig and file.is_file() and signature(file) == sig else fingerprint(file)
        return {path: cache[path] for path in paths}

    def snapshot(t, finished):
        paths = t["inputs"] + (t["outputs"] if finished else [])
        hashes = files(paths)
        return dict(files=hashes, stats={p:signature(root / p) for p in paths if hashes[p]}, deps={k: tasks[k]["rev"] for k in t["needs"]})

    def evaluate():
        states, reasons = {}, {}
        for key in order:
            t = tasks[key]
            blocked = [k for k in graph[key] if states[k] != "done"]
            state = t["state"]
            reason = ["等待 " + k for k in blocked]
            if state in ("done", "running", "pending", "partial", "contradicted", "unverified"):
                now = snapshot(t, state != "running")
                prev = t["snapshot"]
                reason += ["文件变化 " + p for p, h in now["files"].items() if prev["files"][p] != h]
                reason += ["版本变化 " + k for k, n in now["deps"].items() if prev["deps"][k] != n]
                if t["kind"] in PROTECTED and state == "done" and not t.get("recorded"):
                    reason.append("旧版记录需重新登记证据或运行")
                if reason:
                    state = "stale"
            elif blocked:
                state = "blocked"
            states[key], reasons[key] = state, reason
        return states, reasons

    states, reasons = evaluate()
    def ready(t, finished=True):
        if any(states[k] != "done" for k in t["needs"]):
            raise ValueError("前置任务未完成或材料已变化")
        snap = snapshot(t, finished)
        missing = [p for p, h in snap["files"].items() if not h]
        if missing:
            raise ValueError("文件缺失或为空 " + ", ".join(missing))
        return snap

    if cmd in ("start", "fail", "done", "reopen"):
        t = tasks[a.id]
        if cmd in ("start","done") and t["kind"] in PROTECTED:
            raise ValueError("专用任务须用 run/import、source、metric 或 assess 登记，不能通用签收")
        if cmd == "reopen":
            t.update(state="ready", note=a.note)
        elif cmd == "fail":
            t.update(state="failed", note=a.note)
        else:
            if any(states[k] != "done" for k in t["needs"]):
                raise ValueError("前置任务未完成或材料已变化")
            if cmd == "done" and states[a.id] != "running":
                raise ValueError("请先 start，若输入变化则重新开始并复核")
            if cmd == "start" and states[a.id] == "done":
                raise ValueError("已完成，返工先 reopen")
            snap = ready(t, cmd == "done")
            if cmd == "done" and t["kind"] in ("figure", "panel"):
                # A fresh start replaces the working snapshot. Compare with the last delivery.
                delivery = previous(a.id, "done")
                last = delivery.get("snapshot")
                t.pop("reused", None)
                if last and (last["deps"] != snap["deps"] or set(delivery["inputs"]) != set(t["inputs"]) or
                             any(last["files"].get(p) != snap["files"][p] for p in t["inputs"])):
                    unchanged = [p for p in t["outputs"] if last["files"].get(p) == snap["files"][p]]
                    if unchanged and not (a.reuse and a.note.strip()):
                        raise ValueError("依据已变化，图表仍与上次相同：" + ", ".join(unchanged)
                                         + "。请重新出图，确认仍适用时用 --reuse 并在交付说明中写明原因")
                    t["reused"] = unchanged
            t.update(snapshot=snap, state="done" if cmd == "done" else "running",
                     note=getattr(a, "note", ""))
        save(a.id, t)
        states, reasons = evaluate()

    if cmd in ("run", "import", "accept", "source", "assess", "metric"):
        key = a.key if cmd == "metric" else a.id
        t = tasks.get(key, {})
        kind = dict(source="source", assess="claim", metric="metric").get(cmd, "experiment")
        if t.get("kind", kind) != kind:
            raise ValueError("任务类型不匹配")
        if cmd in ("run", "import"):
            external = cmd == "import"
            config = relative(a.spec)
            spec = plan(root / config, t, external)
            if Path(config) in map(Path, t["outputs"]):
                raise ValueError("配置不能是实验输出")
            t.setdefault("declared", t["inputs"])
            t["inputs"] = list(dict.fromkeys([*t["declared"], config]))
            snap = ready(t, external)
            run = dict(id=uuid.uuid4().hex, method=cmd, spec=spec, started=stamp(),
                       inputs=snap["files"], config=config)
            t.update(run=run, recorded=True, snapshot=snap, note="", state="pending" if external else "running")
            if external:
                run.update(outputs=files(t["outputs"]), status="pending")
                t["note"] = "外部导入，需核对来源与配置后 accept"
            else:
                before = files(t["outputs"])
                # Only replace outputs previously published by this engine for this task.
                owned = {}
                for (raw,) in db.execute("SELECT data FROM events WHERE task=? AND action='run' ORDER BY rev DESC", (key,)):
                    old = json.loads(raw)["run"]
                    if old.get("status") == "success":
                        owned = old["outputs"]
                        break
                for name, digest in before.items():
                    if (root / name).exists() and (not digest or owned.get(name) != digest):
                        raise ValueError("保护已有文件，请指定新的输出路径或先归档 " + name)
                folder = root / ".research" / "runs" / run["id"]
                work = folder / "work"
                work.mkdir(parents=True)
                run.update(status="running", log=(folder/"stdout.log").relative_to(root).as_posix())
                save(key, t)
                # Commit before launching so interruptions leave an observable record.
                db.commit()
                problem = None
                try:
                    execute(root, t, run, work)
                except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
                    problem = str(exc) or "中断"
                db.execute("BEGIN IMMEDIATE")
                # Re-evaluate the live dependency chain after the unlocked execution.
                tasks = load_tasks()
                if tasks[key]["rev"] != t["rev"]:
                    raise ValueError("运行期间任务已改变，不发布结果。日志 " + run["log"])
                tasks[key] = t
                graph = {k: v["needs"] for k, v in tasks.items()}
                order = list(TopologicalSorter(graph).static_order())
                cache.clear()
                try:
                    if problem:
                        raise ValueError(problem)
                    states, reasons = evaluate()
                    if states[key] != "running" or files(t["outputs"]) != before:
                        raise ValueError("运行期间依赖、输入或输出改变 " + " ".join(reasons[key]))
                    publish(root, work, run)
                    cache.clear()
                    final = ready(t)
                    if files(t["outputs"]) != run["outputs"] or files(t["inputs"]) != snap["files"]:
                        raise ValueError("结果与本次运行不匹配")
                    t.update(state="done", snapshot=final, note="本机执行 " + run["id"])
                    run["status"] = "success"
                except (ValueError, OSError) as exc:
                    t.update(state="failed", note=str(exc))
                    run["status"] = "failed"
                run["finished"] = stamp()
                if t["state"] == "failed":
                    save(key, t)
                    print(key, "failed", t["note"], run["log"])
                    return 1
        elif cmd == "accept":
            if (states[key] != "pending" or t["run"]["method"] != "import" or not a.review.strip()
                    or re.search(r"unverified|未核[查实验]|未验证|待核|未确认", a.review, re.I)):
                raise ValueError("仅允许复核未变化的待核验导入记录")
            t["run"].update(status="reviewed", review=a.review, reviewed=stamp())
            t.update(state="done", note="外部导入，人工/模型复核 " + a.review)
        elif cmd == "source":
            snap = ready(t)
            if len(t["outputs"]) != 1 or not a.ref.strip() or not a.locator.strip():
                raise ValueError("每条证据需一份原文、出处及定位")
            excerpt(root / t["outputs"][0], a.quote, a.page)
            t.update(snapshot=snap, state="done", recorded=True, note=a.ref + " " + a.locator,
                     evidence=dict(type=a.type, reference=a.ref, locator=a.locator,
                                   page=a.page, quote=a.quote, verification="excerpt_match"))
        elif cmd == "metric":
            if not a.spec and not t:
                raise ValueError("首次计算需要指标 JSON")
            path = relative(a.spec) if a.spec else t["inputs"][0]
            d = load(root / path)
            required(d, "name", "baseline", "field", "where", "formula", "unit", "used_in")
            if not isinstance(d["used_in"], list):
                raise ValueError("used_in 必须是位置列表")
            needs = [d["baseline"]]
            if d["formula"] != "value":
                required(d, "proposed")
                needs.append(d["proposed"])
            if len(set(needs)) != len(needs) or any(tasks.get(n, {}).get("kind") != "experiment" for n in needs):
                raise ValueError("需关联不同的实验编号")
            t = dict(kind="metric", title=d["name"], definition=d, needs=needs, inputs=[path], outputs=[])
            snap = ready(t)
            result = calculate(root, tasks, t)
            t.update(state="done", recorded=True, snapshot=snap, metric=result, note=result["display"])
            tasks[key] = t
            graph[key] = needs
            order = list(TopologicalSorter(graph).static_order())
        elif cmd == "assess":
            snap = ready(t)
            evidence = {k:tasks[k] for k in graph[key] if tasks[k]["kind"] in EVIDENCE}
            if not evidence or not set(a.against) <= evidence.keys() or not a.reason.strip():
                raise ValueError("需直接关联证据并说明核验依据")
            prior = set(unresolved(t))
            resolved = set(a.resolve)
            if resolved - prior or resolved.intersection(a.against):
                raise ValueError("--resolve 只能指定此前未处理且本次不再列为反证的编号")
            against = sorted((prior - resolved) | set(a.against))
            if a.verdict == "contradicted" and not against:
                raise ValueError("请用 --against 标明反证编号")
            if a.verdict == "verified":
                if against:
                    raise ValueError("尚有反证 " + ", ".join(against) + "。处理后用 --resolve 指明编号并在 --reason 说明依据")
                if a.strength == "inference":
                    raise ValueError("仅属推测，不能标为已核实")
                types = {v.get("evidence", {}).get("type", "metric") for v in evidence.values()}
                if a.strength == "theory" and "derivation" not in types:
                    raise ValueError("理论结论需推导证据")
                if re.search(r"unverified|未核[查实验]|未验证|待核|未确认", a.reason, re.I):
                    raise ValueError("核验说明与已核实状态冲突")
            title = t["title"]
            if a.verdict == "verified" and re.search(r"\d\s*(%|％|个百分点)", title):
                raise ValueError("定量百分比请引用 {指标编号}，不要手填")
            for k, item in evidence.items():
                if item["kind"] == "metric":
                    token = "{" + k + "}"
                    if a.verdict == "verified" and token not in title:
                        raise ValueError("请在结论标题中使用 " + token)
                    title = title.replace(token, item["metric"]["display"])
            if re.search(r"\{[^{}]+\}", title):
                raise ValueError("未关联的指标占位符")
            t.pop("unresolved", None)
            t.update(state="done" if a.verdict == "verified" else a.verdict,
                     recorded=True, note=title, snapshot=snap,
                     assessment=dict(verdict=a.verdict, strength=a.strength, used_in=a.at,
                                     against=against, resolved=sorted(resolved), reason=a.reason, evidence=list(evidence)))
        save(key, t)
        states, reasons = evaluate()

    if cmd == "history":
        for row in db.execute("SELECT rev,time,action,data FROM events WHERE task=? ORDER BY rev", (a.id,)):
            print(*row)
        return 0
    view = order
    if cmd == "trace":
        upstream, downstream = {a.id}, {a.id}
        for k in reversed(order):
            if k in upstream:
                upstream.update(graph[k])
        for k in order:
            if downstream.intersection(graph[k]):
                downstream.add(k)
        view = [k for k in order if k in upstream | downstream]
    if cmd == "next":
        view = [k for k in order if states[k] != "done"
                and all(states[n] == "done" for n in graph[k])]
        view.sort(key=lambda k: states[k] != "running")
        if mode == "lite":
            view = [k for k in view if tasks[k]["kind"] in LIGHT or tasks[k].get("lite")
                    or k in a.include][:2]
    if cmd == "status":
        show_decisions(3)
    print(root.name, mode, "快速检查" if quick else "完整检查", f"完成 {list(states.values()).count('done')}/{len(tasks)}")
    for k in view:
        t = tasks[k]
        skill = (LIGHT if mode == "lite" else FULL).get(t["kind"], "直接处理")
        print(k, states[k], t["title"], skill, "依赖", ",".join(graph[k]) or "-",
              *reasons[k], "旧记录，勿引用" if states[k] == "stale" else t["note"])
        if t["kind"] == "metric" or "assessment" in t:
            print("  使用位置", t.get("definition", t.get("assessment", {})).get("used_in", []))
        pending = unresolved(t)
        if pending:
            print("  未处理反证", ", ".join(pending))
        if cmd == "trace":
            for field in ("run","definition","metric","assessment","evidence"):
                if field in t:
                    print(" ", field, json.dumps({n:v for n,v in t[field].items() if n != "packages"}, ensure_ascii=False))
        if cmd in ("trace", "next"):
            print("  输入", t["inputs"], "交付", t["outputs"])
    if cmd == "check" and (not tasks or any(v != "done" for v in states.values())):
        return 1
    return 0


def main():
    a = cli()
    root = a.root.resolve(strict=True)
    path = root / ".research" / "research.db"
    if a.action == "init":
        path.parent.mkdir(exist_ok=True)
        if path.exists():
            raise ValueError("项目已存在，使用 status 或 mode")
    elif not path.is_file():
        raise ValueError("该目录尚未初始化")
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("BEGIN" if a.action in READ else "BEGIN IMMEDIATE")
            return project(db, root, a)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error) as err:
        sys.exit(str(err))


