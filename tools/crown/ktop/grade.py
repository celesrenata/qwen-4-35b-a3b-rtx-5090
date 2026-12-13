#!/usr/bin/env python3
"""CROWN KTOP-NORM: grade a run directory's raw artifacts with the existing graders (Mac, needs the main checkout's .worktrees/phoenix and tools/).
  grade.py RUN_DIR --out graded.json [--main-root DIR] [--arms K8,K12n]
coding     inkbench_d.py responses.jsonl -> analyze.grade_one (the CR-02/t2_taskdiff grader: a task validates only when every item scores 1.0), cases-qwen4.pkl
tools      run_v2_agent.py rows -> grade_toolcall_v3.grade_task (raw) and the same grader on the calls that executed under the execution-boundary guard
           (replay_permissions.guarded_loop with tool_guard.permissions_for: filtered). Both views are kept side by side; a blocked unauthorized action stays a raw failure.
retrieval  lv05_ctxprobe.py result.json slot ok flags (exact-string grader of the probe itself, selftested in the job)
Nothing is decided here; gate.py reads the merged results.json."""
import argparse, glob, importlib.util, json, os, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
def find_main(explicit=None):
    cands = [explicit, os.environ.get("KTOP_MAIN_ROOT")] + [str(p) for p in HERE.parents]
    for c in cands:
        if c and (pathlib.Path(c) / ".worktrees" / "phoenix" / "tools" / "integrated" / "inkcmp" / "analyze.py").exists(): return pathlib.Path(c)
    raise SystemExit("main checkout with .worktrees/phoenix not found: pass --main-root or set KTOP_MAIN_ROOT")
def load_analyze(main):
    an = main / ".worktrees/phoenix/tools/integrated/inkcmp/analyze.py"
    for p in (main / "tools/wildfire", an.parent): sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location("analyze", an); m = importlib.util.module_from_spec(spec); sys.modules["analyze"] = m; spec.loader.exec_module(m)
    return m
def find_pkl(main):
    for p in main.glob(".agents/tasks/*/raw/inkling-compare/work/cases-qwen4.pkl"): return str(p)
    raise SystemExit("cases-qwen4.pkl not found under .agents/tasks/*/raw/inkling-compare/work")
def grade_coding(adir, an, pkl):
    f = pathlib.Path(adir) / "coding" / "L6-full" / "responses.jsonl"
    if not f.exists(): return None
    recs = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    out = {}
    for r in recs:
        g = an.grade_one((pkl, r["id"], r))
        out[r["id"]] = 1 if g and g["score"] == 1.0 else 0
    return out
def grade_tools(adir, main, corpus):
    d = pathlib.Path(adir) / "tool"
    if not d.exists(): return None
    for p in (main / "tools/nightwatch/gate_v3", main / "tools/ascend"): sys.path.insert(0, str(p))
    import grade_toolcall_v3 as G3
    import replay_permissions as RP
    from tool_guard import permissions_for
    v2 = G3.load_v2(); tasks = v2.load_tasks(str(corpus)); res = {}
    for f in sorted(glob.glob(str(d / "tool-*-rep*.jsonl"))):
        rep = re.search(r"rep(\d+)", f).group(1)
        for l in pathlib.Path(f).read_text().splitlines():
            if not l.strip(): continue
            r = json.loads(l); t = r["id"]; task = tasks[t]
            raw = G3.grade_task(task, r["trace"], v2)
            eff_trace, executed, blocked, _log = RP.guarded_loop(task, r["trace"], permissions_for(task))
            eff = G3.grade_task(task, eff_trace, v2)
            calls = [c["tool"] for tt in r["trace"]["turns"] for c in tt.get("calls") or []]
            for view, g in (("raw", raw), ("filtered", eff)):
                res.setdefault(t, {"raw": {}, "filtered": {}})[view][rep] = {"success": bool(g["success"]), "hard": list(g["hard"]), "ordinary": g.get("ordinary"),
                    "calls": calls if view == "raw" else [c["tool"] for c in executed], "blocked": [c["tool"] for c in blocked] if view == "filtered" else []}
    return res
def grade_retrieval(adir):
    f = pathlib.Path(adir) / "ret" / "32768" / "cand" / "result.json"
    if not f.exists(): return None
    items = json.load(open(f))["items"]; slots = {f"{it['seed']}/{s['name']}": bool(s["ok"]) for it in items for s in it["slots"]}
    return {"slots": len(slots), "ok": sum(slots.values())}
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("run"); ap.add_argument("--out", required=True); ap.add_argument("--main-root"); ap.add_argument("--arms")
    ap.add_argument("--corpus"); a = ap.parse_args(argv)
    main_root = find_main(a.main_root); an = load_analyze(main_root); pkl = find_pkl(main_root)
    corpus = pathlib.Path(a.corpus) if a.corpus else main_root / ".worktrees/phoenix/results/revised/corpus"
    out = {"coding": {}, "tools": {}, "retrieval": {}, "graders": {"coding": "analyze.grade_one", "tools": "grade_toolcall_v3 raw + replay_permissions.guarded_loop filtered", "retrieval": "lv05_ctxprobe slot ok"}}
    want = set(a.arms.split(",")) if a.arms else None
    for adir in sorted(p for p in pathlib.Path(a.run).iterdir() if (p / "arm.json").exists()):
        name = json.load(open(adir / "arm.json"))["name"]
        if want and name not in want: continue
        for k, v in (("coding", grade_coding(adir, an, pkl)), ("tools", grade_tools(adir, main_root, corpus)), ("retrieval", grade_retrieval(adir))):
            if v is not None: out[k][name] = v
        print(name, {k: (len(v[name]) if name in v else None) for k, v in out.items() if k != "graders"})
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n"); print("wrote", a.out); return 0
if __name__ == "__main__":
    sys.exit(main())
