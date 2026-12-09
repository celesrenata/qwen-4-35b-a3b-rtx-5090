#!/usr/bin/env python3
"""Verify every coding task: the fixture + hidden tests must FAIL, and fixture + reference solution + hidden tests must PASS,
both measured twice (deterministic). Pure stdlib.
usage: verify_tasks.py --all [--workers N] [--shard I/K] [--out FILE]   verify locally (optionally one shard of K)
       verify_tasks.py --all --gremlins [--shards K]                     fan out over gremlin nodes picked by tools/infra/sched.py
Exit 0 only if every task verifies."""
import argparse, concurrent.futures as cf, json, os, pathlib, shutil, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
REVISED = HERE.parent
CORPUS = REVISED / "corpus" / "coding"
REPO = HERE.parents[2]
def materialise(root, mapping):
    for p, c in mapping.items():
        f = pathlib.Path(root) / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(c)
def run_once(task, with_solution, py):
    with tempfile.TemporaryDirectory(prefix="v2task-") as d:
        materialise(d, task["files"]); materialise(d, task["hidden_tests"])
        if with_solution: materialise(d, task["solution"])
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
        cmd = [py, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-p", "test_*.py"]
        try:
            r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=60, env=env)
            return r.returncode, (r.stderr or "")[-300:]
        except subprocess.TimeoutExpired:
            return 124, "timeout"
def verify(path, py):
    task = json.loads(pathlib.Path(path).read_text())
    before = [run_once(task, False, py) for _ in range(2)]
    after = [run_once(task, True, py) for _ in range(2)]
    ok = all(rc != 0 for rc, _ in before) and all(rc == 0 for rc, _ in after)
    return {"id": task["id"], "ok": ok, "before_rc": [rc for rc, _ in before], "after_rc": [rc for rc, _ in after],
            "note": "" if ok else (before[0][1] if any(rc == 0 for rc, _ in before) else after[0][1])}
def run_local(args):
    files = sorted(CORPUS.glob("*.json"))
    if args.shard:
        i, k = map(int, args.shard.split("/")); files = files[i::k]
    with cf.ThreadPoolExecutor(args.workers) as ex:
        res = list(ex.map(lambda f: verify(f, args.py), files))
    return res
def run_gremlins(args):
    k = args.shards
    sched = [sys.executable, str(REPO / "tools/infra/sched.py")]
    out = subprocess.run(sched + ["pick", "--jobs", ",".join(["test:2"] * k)], capture_output=True, text=True, check=True).stdout
    picks = [tuple(l.split()[:2]) for l in out.splitlines() if l.strip()]
    stage = f"v2verify-{os.getpid()}"
    procs = []
    try:
        for i, (host, lid) in enumerate(picks):
            subprocess.run(["ssh", "-n", host, f"mkdir -p {stage}-{i}/revised"], check=True, capture_output=True)
            subprocess.run(["rsync", "-a", "-e", "ssh -o BatchMode=yes", f"{REVISED}/", f"{host}:{stage}-{i}/revised/"], check=True, capture_output=True)
            cmd = f"cd {stage}-{i}/revised && ~/ff-pyenv/bin/python3 scripts/verify_tasks.py --all --workers 8 --shard {i}/{k} --py ~/ff-pyenv/bin/python3 --out /dev/stdout"
            procs.append((host, subprocess.Popen(["ssh", "-n", host, cmd], stdout=subprocess.PIPE, text=True)))
        res, hosts = [], {}
        for host, p in procs:
            out, _ = p.communicate()
            part = json.loads(out)
            hosts[host] = hosts.get(host, 0) + len(part)
            res += part
        return res, hosts
    finally:
        for i, (host, lid) in enumerate(picks):
            subprocess.run(sched + ["release", lid], capture_output=True)
            subprocess.run(["ssh", "-n", host, f"rm -rf {stage}-{i}"], capture_output=True)
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true"); ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--shard"); ap.add_argument("--gremlins", action="store_true"); ap.add_argument("--shards", type=int, default=3)
    ap.add_argument("--py", default=sys.executable); ap.add_argument("--out")
    a = ap.parse_args()
    if not a.all: ap.error("--all required")
    hosts = None
    res = run_local(a) if not a.gremlins else run_gremlins(a)
    if a.gremlins: res, hosts = res
    res.sort(key=lambda r: r["id"])
    bad = [r for r in res if not r["ok"]]
    rep = {"tasks": len(res), "verified": len(res) - len(bad), "failed": [r["id"] for r in bad], "repeats": 2, "nodes": hosts, "results": res}
    if a.out == "/dev/stdout": print(json.dumps(res)); return 0
    out = pathlib.Path(a.out) if a.out else REVISED / "corpus-verify.json"
    out.write_text(json.dumps(rep, indent=1) + "\n")
    print(f"{rep['verified']}/{rep['tasks']} verified; failed: {rep['failed'][:10]}; nodes {hosts}")
    for r in bad[:10]: print(r["id"], r["before_rc"], r["after_rc"], r["note"][-200:].replace("\n", " "))
    return 1 if bad else 0
if __name__ == "__main__":
    sys.exit(main())
