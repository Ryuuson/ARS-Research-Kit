"""Single disposable regression scenario. No network or user project writes."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

script = Path(__file__).resolve().parents[1] / "ars.py"
with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
    root = Path(tmp)
    def run(*args, ok=True):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", script, "--root", root, *args],
                           capture_output=True, encoding="utf8")
        assert p.returncode == (0 if ok else 1) and "Traceback" not in p.stderr, (args, p.stdout, p.stderr)
        return p.stdout + p.stderr

    def write(name, data):
        (root/name).write_text(data if isinstance(data,str) else json.dumps(data), encoding="utf8")

    run("init","full")
    run("task","E1","experiment","基线","--input","sim.py","--out","data.csv")
    run("task","W","write","普通草稿","--out","draft.txt")
    run("task","C","claim","提升90%","--needs","W",ok=False)
    run("task","F","figure","图1","--needs","E1","--out","figure.svg")
    assert "前置" in run("start","F",ok=False)
    assert "cycle" in run("task","E1","other","循环","--needs","F","--out","data.csv","--replace",ok=False)
    write("draft.txt","ordinary text")
    run("start","W")
    run("done","W","draft")
    write("sim.py", """import os,json,pathlib
p=json.loads(os.environ['ARS_PARAMS'])
if p['n']==0: raise SystemExit(3)
if p['n']>1: pathlib.Path('data.csv').write_text('snr,ber\\n15,0.100\\n')
""")
    spec=dict(purpose="baseline",entry="sim.py",seed=7,dataset="test",primary="ber",params={"n":2})
    write("a.json",spec)
    run("run","E1","a.json")
    for n in [0,1,3]:
        spec["params"]["n"]=n
        write("a.json",spec)
        assert "E1 stale" in run("status") or n!=0
        run("start","E1",ok=False)
        run("done","E1","old",ok=False)
        result=run("run","E1","a.json",ok=n==3)
        assert "E1 done" in result if n==3 else "failed" in result
        assert "0.100" in (root/"data.csv").read_text()
    assert '"exit": 3' in run("runs","--seed","7")
    print("fresh run / failed or absent output / deterministic rerun OK")
    run("task","E2","experiment","改进","--out","result.csv")
    write("result.csv","snr,ber\n15,0.0764\n")
    other=dict(spec,origin="external lab",environment="sample",purpose="evaluation",seed=123)
    write("b.json",other)
    run("import","E2","b.json")
    metric=dict(name="BER",baseline="E1",proposed="E2",where={"snr":15},field="ber",
                formula="relative_drop",unit="fraction",digits=1,used_in=["表3","摘要"])
    write("m.json",metric)
    run("metric","M","m.json",ok=False)
    run("accept","E2","样例条件检查")
    assert "seed" in run("metric","M","m.json",ok=False)
    other["seed"]=7
    write("b.json",other)
    run("import","E2","b.json")
    run("accept","E2","样例条件检查")
    assert "23.6%" in run("metric","M","m.json")
    run("task","C","claim","15 dB 下降 {M}","--needs","M")
    run("done","C","unverified",ok=False)
    run("assess","C","partial","--at","摘要","--reason","部分支持")
    assert "C partial" in run("check",ok=False)
    run("assess","C","verified","--at","摘要","--reason","核对基线和改进")
    run("task","L","source","原文","--out","paper.txt")
    write("paper.txt","A real sentence.")
    source=["source","L","abstract","--ref","paper","--locator","摘要","--quote"]
    run(*source,"invented",ok=False)
    run(*source,"real sentence")
    run("start","F")
    write("figure.svg","fig")
    run("done","F","图1")
    assert "7/7" in run("check")
    assert "C done" in run("trace","E1")
    run("task","P","panel","对比图","--needs","M","--out","comparison.svg")
    run("start","P")
    write("comparison.svg","<svg><text>23.6%</text></svg>")
    run("done","P","初稿")
    write("result.csv","snr,ber\n15,0.071\n")
    state=run("check",ok=False)
    assert "C stale" in state and "M stale" in state and "L done" in state and "F done" in state
    run("import","E2","b.json")
    run("accept","E2","新数据")
    assert "29.0%" in run("metric","M")
    run("start","P")
    assert "--reuse" in run("done","P","旧图",ok=False)
    write("comparison.svg","<svg><text>29.0%</text></svg>")
    run("done","P","已重绘")
    run("metric","M")
    run("start","P")
    run("done","P","重算后仍为 29.0%，已核对图中数值","--reuse")
    run("task","S","stats","统计","--out","stats.txt")
    run("mode","lite")
    assert "S ready" not in run("next")
    assert "S ready" in run("next","--include","S")
    run("mode","full")
    run("decision","用哪个基线","A","--why","公平","--basis","E1","--revisit","新数据")
    assert "公平" in run("status")
    print("evidence / comparison / metric recalculation / impact / lite / decisions OK")

    claim = ["task","C","claim","15 dB 下降 {M}","--needs","M","L","--replace"]
    run(*claim)
    run("assess","C","contradicted","--against","L","--at","摘要","--reason","文献结果相反")
    verify = ["assess","C","verified","--at","摘要","--reason","L 的信噪比不同，结论限于 15 dB"]
    assert "--resolve" in run(*verify,ok=False)
    run("assess","C","partial","--at","摘要","--reason","待比较条件")
    run(*claim)
    assert "未处理反证 L" in run("status")
    assert "--resolve" in run(*verify,ok=False)
    run(*verify,"--resolve","L")

    # A second CLI invocation changes a task while the outer run is unlocked.
    write("during.py", f"""import json, os, pathlib, subprocess, sys
key = json.loads(os.environ["ARS_PARAMS"])["change"]
subprocess.run([sys.executable, "-B", "-X", "utf8", {str(script)!r}, "--root", {str(root)!r},
                "reopen", key, "test"], check=True)
pathlib.Path("output.txt").write_text(key)
""")
    run("task","E3","experiment","并行测试","--needs","C","--input","during.py","--out","output.txt")
    for key in ("W","L"):
        write("during.json",dict(spec,entry="during.py",params={"change":key}))
        result = run("run","E3","during.json",ok=key=="W")
        assert ("W ready" in result and "E3 done" in result) if key=="W" else "等待 C" in result
        assert (root/"output.txt").read_text()=="W"
    print("figure refresh / counterevidence / unrelated and upstream changes OK")
