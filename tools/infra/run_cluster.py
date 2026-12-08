#!/usr/bin/env python3
"""Run the regression suite across ssh hosts: duration-balanced node shards, then namespace-isolated shards per node (run_shards.py).
usage: run_cluster.py NAME --hosts gremlin-2,gremlin-4 --workers 8 --durations A.xml [--local-py PYTHON] [--stage DIR]
Planning (collect + LPT) happens on this machine; each host must already hold the staged tree (stage.sh) and ~/ff-pyenv (pyenv.nix).
The first host also runs the mutator modules (in a private copy). Tests that need unshippable inputs run here, concurrently.
Hosts are an argument, not a fixed assignment: pass whichever are idle (`uptime`/`kubectl top` first)."""
import argparse, json, os, pathlib, subprocess, sys, time
HERE = pathlib.Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("--hosts", required=True); ap.add_argument("--workers", type=int, default=8)
ap.add_argument("--durations", required=True); ap.add_argument("--local-py", default=sys.executable)
ap.add_argument("--stage", default="ff-stage"); ap.add_argument("--out", default="/tmp/ff-meas")
a = ap.parse_args()
hosts = a.hosts.split(","); out = pathlib.Path(a.out); out.mkdir(exist_ok=True)
repo = HERE.parent.parent; os.chdir(repo)
lines = lambda f: [l.strip() for l in open(f) if l.strip() and not l.startswith("#")]
mut = lines(HERE / "mutators.txt"); res = lines(HERE / "needs-resources.txt")
env = dict(os.environ, PYTHONPATH=str(HERE))
ids = out / "collected.txt"
if not ids.exists():
    ids.write_text(subprocess.run([a.local_py, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], capture_output=True, text=True, env=env).stdout)
drop = out / "drop.txt"; drop.write_text("\n".join(mut + res) + "\n")
plan = out / f"{a.name}.node"
subprocess.run([a.local_py, str(HERE / "shard.py"), "--ids", str(ids), "--shards", str(len(hosts)), "--out", str(plan), "--no-exclusive", "--drop", str(drop), "--junit", a.durations, "--repo", str(repo)], check=True, stdout=subprocess.DEVNULL)
t0 = time.time(); jobs = []
for k, h in enumerate(hosts):
    subprocess.run(["scp", "-q", f"{plan}.{k}", a.durations, f"{h}:ff-meas/"], check=True)
    remote = (f"cd {a.stage} && ~/ff-pyenv/bin/python tools/infra/measure.py ~/ff-meas/{a.name}-{h}.meas.json -- env PY=~/ff-pyenv/bin/python ~/ff-pyenv/bin/python tools/infra/run_shards.py {a.name}-{h} {a.workers} "
              f"--durations ~/ff-meas/{pathlib.Path(a.durations).name} --ids-file ~/ff-meas/{pathlib.Path(str(plan)).name}.{k} --skip-res" + ("" if k == 0 else " --no-mutators"))
    jobs.append((h, time.time(), subprocess.Popen(["ssh", h, remote], stdout=subprocess.PIPE, text=True)))
# the 10 resource tests read the 44 GB packs and safetensors that only the main checkout holds: in a git worktree, link the missing ignored dirs for the local run and remove the links afterwards
linked = []
common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True).stdout.strip()
main = pathlib.Path(common).parent if common else repo
if main.resolve() != repo.resolve():
    for rel in ("work/packs", "work/models", "third_party/basalt"):
        if not (repo / rel).exists() and (main / rel).exists():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True); (repo / rel).symlink_to(main / rel); linked.append(repo / rel)
loc = subprocess.Popen([a.local_py, "-m", "pytest", "-q", "-p", "no:cacheprovider", *res], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
results = {}
for h, ts, p in jobs:
    o = p.communicate()[0]; ls = o.strip().splitlines()
    results[h] = {"wall_s": round(time.time() - ts, 1), "rc": p.returncode, "summary": json.loads(ls[-2]) if len(ls) > 1 else None, "host_usage": json.loads(ls[-1]) if ls else None}
lo = loc.communicate()[0]
for l in linked: l.unlink()
total = round(time.time() - t0, 1)
print(json.dumps({"name": a.name, "hosts": hosts, "workers_per_host": a.workers, "total_s": total, "local_res_tests": lo.strip().splitlines()[-1], "nodes": results}))
sys.exit(1 if any(r["rc"] for r in results.values()) or loc.returncode not in (0, 5) else 0)   # a failed shard, node or local test fails the run
