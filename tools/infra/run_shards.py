#!/usr/bin/env python3
"""Run duration-balanced test shards as N concurrent pytest processes on this host, each in private pid/net namespaces (ns_run.sh).
usage: run_shards.py NAME N --durations A.xml [--durations B.xml] [--skip-res] [--no-ns] [--weights ...]
Phase 1: shards of every test except tools/infra/mutators.txt modules. Phase 2: the mutators, one process, run concurrently in a private copy of the checkout.
Processes are started with Popen (not shell &), so SIGINT keeps its default disposition (tests/quantize/test_firstlight.py needs it).
Env: PY (python with pytest), OUT (result dir). Prints a JSON summary: per-shard elapsed, phase times, pass/fail counts."""
import argparse, json, os, pathlib, subprocess, sys, time
HERE = pathlib.Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("n", type=int)
ap.add_argument("--durations", action="append", required=True)
ap.add_argument("--skip-res", action="store_true"); ap.add_argument("--no-ns", action="store_true")
ap.add_argument("--ids-file"); ap.add_argument("--weights")
ap.add_argument("--no-mutators", action="store_true", help="skip phase 2 (another node runs it)")
a = ap.parse_args()
PY = os.environ.get("PY", sys.executable); OUT = pathlib.Path(os.environ.get("OUT", os.path.expanduser("~/ff-meas"))); OUT.mkdir(parents=True, exist_ok=True)
repo = HERE.parent.parent; os.chdir(repo)
env = dict(os.environ, PYTHONPATH=str(HERE) + os.pathsep + os.environ.get("PYTHONPATH", ""), PATH=f"{pathlib.Path(PY).parent}:{os.path.expanduser('~/ff-procps/bin')}:{os.environ['PATH']}")
lines = lambda f: [l.strip() for l in open(f) if l.strip() and not l.startswith("#")]
mut = lines(HERE / "mutators.txt"); res = lines(HERE / "needs-resources.txt") if a.skip_res else []
wrap = [] if a.no_ns else [str(HERE / "ns_run.sh")]
base = wrap + [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "shard_plugin", "-p", "nixos_ps_plugin"]
def deselect(): return [x for r in res for x in ("--deselect", r)]
if a.ids_file:
    ids_file = a.ids_file
else:
    ids_file = str(OUT / "collected.txt")
    open(ids_file, "w").write(subprocess.run([PY, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], capture_output=True, text=True, env=env).stdout)
drop = OUT / "drop.txt"; drop.write_text("\n".join(mut + res) + "\n")
plan = OUT / f"{a.name}.shard"
cmd = [PY, str(HERE / "shard.py"), "--ids", ids_file, "--shards", str(a.n), "--out", str(plan), "--no-exclusive", "--drop", str(drop), "--repo", str(repo)]
for d in a.durations: cmd += ["--junit", d]
if a.weights: cmd += ["--weights", a.weights]
subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
t0 = time.time(); procs = []
mut_proc = None
if mut and not a.no_mutators:
    # mutators rewrite tracked files, so they run concurrently with phase 1 but in a private copy of the checkout (cp -a, a few seconds)
    cp_dir = pathlib.Path(os.path.expanduser(f"~/ff-stage-mut-{a.name}"))
    subprocess.run(["rm", "-rf", str(cp_dir)], check=True); subprocess.run(["cp", "-a", str(repo), str(cp_dir)], check=True)
    mut_proc = (time.time(), subprocess.Popen(base + [f"--junitxml={OUT}/{a.name}.p2.xml"] + deselect() + mut, cwd=cp_dir, env=dict(env, PYTHONDONTWRITEBYTECODE="1"), stdout=open(f"{OUT}/{a.name}.p2.log", "w"), stderr=subprocess.STDOUT))
for k in range(a.n):
    procs.append((k, time.time(), subprocess.Popen(base + [f"--junitxml={OUT}/{a.name}.s{k}.xml", f"--shard-file={plan}.{k}"] + sorted({l.split("::")[0] for l in open(f"{plan}.{k}") if "::" in l}), env=env, stdout=open(f"{OUT}/{a.name}.s{k}.log", "w"), stderr=subprocess.STDOUT)))
done = {}
while len(done) < a.n:
    for k, ts, p in procs:
        if k not in done and p.poll() is not None:
            done[k] = round(time.time() - ts, 1)
    time.sleep(0.5)
p1 = round(time.time() - t0, 1)
rc2, p2 = 0, 0.0
if mut_proc:
    rc2 = mut_proc[1].wait(); p2 = round(time.time() - mut_proc[0], 1)
    subprocess.run(["rm", "-rf", str(cp_dir)])
print(json.dumps({"name": a.name, "shards": a.n, "phase1_s": p1, "phase2_s": p2, "total_s": round(time.time() - t0, 1), "shard_s": [done[k] for k in range(a.n)], "rc": [p.returncode for _, _, p in procs] + [rc2], "plan": json.load(open(f"{plan}.plan.json"))}))
sys.exit(1 if any(r not in (0, 5) for _, _, q in procs for r in [q.returncode]) or rc2 not in (0, 5) else 0)   # pytest 5 = nothing collected; any other nonzero fails the node
