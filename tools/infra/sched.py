#!/usr/bin/env python3
"""Dynamic gremlin allocation for test and build jobs over plain ssh. No daemon, no K3s, no fixed node-to-job mapping.
usage:
  sched.py status                          per node: load, available memory, leases, reservation, eligible or why not
  sched.py pick [--jobs test:8,build:20]   print the node chosen for each job (kind:GB), claiming a lease for each
  sched.py reserve HOST [--hours 12] [--why TEXT] | unreserve HOST      keep a node free (for example one building for BREAKOUT)
  sched.py release ID                      drop leases (normally automatic)
  sched.py test [--ref HEAD] [--nodes 1] [--workers 8] [--durations XML]   stage once, shard over the picked nodes, release
  sched.py quarantine                      per node: state of each path in quarantine.tsv (divergent bit-copies are never candidates); exit 1 if one is present
  sched.py build TREE ATTR [ATTR...]       one source_to_closure.sh per attr, each on its own picked node (attrs in parallel)
A node is skipped when: it is reserved (~/.foxfire-reserved, optional "until <epoch>" line, or env FOXFIRE_RESERVED=h1,h2),
its 1-minute load is above LOAD_FRAC (0.5) of its cores, a compiler/ninja process is running (someone else's build),
or MemAvailable minus the memory already claimed by live leases minus HEADROOM_GB (10) cannot hold the job.
gremlin-1 holds the primary candidate store and is skipped unless FOXFIRE_HOSTS lists it. Leases are files in ~/.foxfire-leases on the
node with an expiry (default 3 h), so a crashed run frees its claim by itself. Only reads /proc, writes its own lease and reservation files.
Staging sends the tree from the Mac at most once (the Mac to gremlin link is 16.5 MB/s); other nodes copy gremlin to gremlin (258 MB/s)."""
import argparse, concurrent.futures as cf, json, os, pathlib, subprocess, sys, time, uuid
HERE = pathlib.Path(__file__).resolve().parent
REPO = pathlib.Path(os.environ.get("FOXFIRE_REPO") or HERE.parent.parent)   # FOXFIRE_REPO: the git checkout when run from the packaged copy
HOSTS = os.environ.get("FOXFIRE_HOSTS", "gremlin-2 gremlin-3 gremlin-4").split()
LOAD_FRAC = float(os.environ.get("FOXFIRE_LOAD_FRAC", "0.5"))
HEADROOM_GB = float(os.environ.get("FOXFIRE_HEADROOM_GB", "10"))
LEASE_H = float(os.environ.get("FOXFIRE_LEASE_HOURS", "3"))
MEM = {"test": 8.0, "build": 20.0}   # measured: 8 test shards peak 3 GB over baseline, one engine build 8 to 16 GB over baseline
LOCAL_PY = os.environ.get("FOXFIRE_LOCAL_PY", str(REPO.parent.parent / ".venv/bin/python") if (REPO.parent.parent / ".venv/bin/python").exists() else sys.executable)
DURATIONS = REPO.parent.parent / ".agents/tasks/foxfire-infra/measurements/raw-tests/mac-serial-full.xml"

PROBE = r'''
now=$(date +%s); mkdir -p ~/.foxfire-leases; claimed=0; leases=""
for f in ~/.foxfire-leases/*; do [ -e "$f" ] || continue
  read -r gb exp what < "$f"; if [ "$exp" -le "$now" ]; then rm -f "$f"; else claimed=$(awk "BEGIN{print $claimed+$gb}"); leases="$leases $(basename "$f")"; fi; done
res=""; if [ -e ~/.foxfire-reserved ]; then u=$(awk '/^until /{print $2}' ~/.foxfire-reserved); if [ -z "$u" ] || [ "$u" -gt "$now" ]; then res=$(head -c 120 ~/.foxfire-reserved | tr '\n' ' '); else rm -f ~/.foxfire-reserved; fi; fi
busy=$(pgrep -c -x 'ninja|nvcc|cc1plus|cicc|ptxas' || true)
echo "$(cut -d' ' -f1 /proc/loadavg) $(nproc) $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) $claimed ${busy:-0}|$res|$leases"
'''

def ssh(host, cmd, check=True, **kw):
    return subprocess.run(["ssh", "-n", "-o", "ConnectTimeout=6", "-o", "BatchMode=yes", host, cmd], capture_output=True, text=True, check=check, **kw)

def probe(host):
    try:
        out = ssh(host, PROBE).stdout.strip()
    except Exception as e:
        return {"host": host, "why": f"unreachable ({type(e).__name__})"}
    head, res, leases = out.split("|", 2)
    load, cores, avail, claimed, busy = head.split()
    n = {"host": host, "load": float(load), "cores": int(cores), "avail_gb": float(avail), "claimed_gb": float(claimed), "busy_procs": int(busy), "reserved": res.strip(), "leases": leases.split()}
    n["free_gb"] = round(n["avail_gb"] - n["claimed_gb"] - HEADROOM_GB, 1)
    envres = os.environ.get("FOXFIRE_RESERVED", "").split(",")
    n["why"] = ("reserved: " + (n["reserved"] or "FOXFIRE_RESERVED") if n["reserved"] or host in envres
                else f"load {n['load']} > {LOAD_FRAC * n['cores']:.1f}" if n["load"] > LOAD_FRAC * n["cores"]
                else f"{n['busy_procs']} compiler/ninja processes running" if n["busy_procs"] else "")
    return n

def probe_all():
    with cf.ThreadPoolExecutor(len(HOSTS)) as ex:
        return list(ex.map(probe, HOSTS))

def claim(host, gb, what, lid=None):
    lid = lid or uuid.uuid4().hex[:8]
    exp = int(time.time() + LEASE_H * 3600)
    ssh(host, f"mkdir -p ~/.foxfire-leases && echo '{gb} {exp} {what}' > ~/.foxfire-leases/{lid}")
    return lid

def release(host, lid):
    ssh(host, f"rm -f ~/.foxfire-leases/{lid}", check=False)

def pick(jobs):
    """jobs: [(kind, gb)] -> [(host, lease_id)]. Greedy: each job to the eligible node with the most unclaimed memory, then lowest load."""
    nodes = [n for n in probe_all() if not n["why"]]
    out = []
    for kind, gb in jobs:
        ok = [n for n in nodes if n["free_gb"] >= gb]
        if not ok:
            for lh, lid in out: release(lh, lid)
            sys.exit(f"no node can take a {kind} job of {gb} GB right now; `sched.py status` shows why")
        n = max(ok, key=lambda n: (n["free_gb"], -n["load"]))
        n["free_gb"] = round(n["free_gb"] - gb, 1)
        out.append((n["host"], claim(n["host"], gb, kind)))
    return out

def stage(ref, hosts):
    sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", ref], capture_output=True, text=True, check=True).stdout.strip()
    has = {h: ssh(h, "cat ff-stage/.ff-ref 2>/dev/null || true").stdout.strip() == sha for h in hosts}
    src = next((h for h, v in has.items() if v), None)
    t0 = time.time(); how = []
    if src is None:   # nobody has it: one transfer from the Mac, to the first node
        subprocess.run(["bash", str(HERE / "stage.sh"), sha, f"{hosts[0]}:ff-stage"], check=True, cwd=REPO)
        ssh(hosts[0], f"echo {sha} > ff-stage/.ff-ref"); src = hosts[0]; has[src] = True; how.append(f"mac->{src}")
    for h in hosts:
        if not has[h]:
            ssh(src, f"rsync -a --delete -e 'ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new' --exclude=.ff-ref ff-stage/ {h}:ff-stage/ && ssh -o StrictHostKeyChecking=accept-new {h} 'echo {sha} > ff-stage/.ff-ref'")
            how.append(f"{src}->{h}")
    return sha, round(time.time() - t0, 1), how or ["already staged"]

QUARANTINE = HERE / "quarantine.tsv"
def quarantine_entries():
    return [l.split("\t") for l in QUARANTINE.read_text().splitlines() if l and not l.startswith("#")]
def quarantined(host, path):
    """True if `path` on `host` currently has the divergent narHash listed in quarantine.tsv (never a candidate, never replicated or rooted)."""
    for p, bad, good, _ in quarantine_entries():
        if p == path:
            r = ssh(host, f"nix-store -q --hash {p} 2>/dev/null || true", check=False)
            return r.stdout.strip() == bad
    return False
def cmd_quarantine(a):
    rc = 0
    for h in HOSTS + ["gremlin-1"]:
        for p, bad, good, _ in quarantine_entries():
            have = ssh(h, f"nix-store -q --hash {p} 2>/dev/null || true", check=False).stdout.strip()
            state = "ABSENT" if not have else "DIVERGENT (quarantined)" if have == bad else "canonical" if have == good else "UNKNOWN narHash " + have
            if state.startswith(("DIVERGENT", "UNKNOWN")): rc = 1
            print(f"{h:10} {state:24} {p}")
    return rc
def cmd_status(a):
    for n in probe_all():
        if "load" not in n: print(f"{n['host']:10} {n['why']}"); continue
        print(f"{n['host']:10} load {n['load']:5.2f}/{n['cores']}  avail {n['avail_gb']:5.1f} GB  claimed {n['claimed_gb']:4.1f}  free-for-jobs {n['free_gb']:5.1f}  leases {len(n['leases'])}  " + ("ELIGIBLE" if not n["why"] else "SKIP: " + n["why"]))

def cmd_pick(a):
    jobs = [(j.split(":")[0], float(j.split(":")[1]) if ":" in j else MEM[j]) for j in a.jobs.split(",")]
    for (h, lid), (k, gb) in zip(pick(jobs), jobs): print(h, lid, k, gb)

def cmd_reserve(a):
    until = int(time.time() + a.hours * 3600)
    ssh(a.host, f"printf '%s\\nuntil %s\\n' {json.dumps(a.why)} {until} > ~/.foxfire-reserved")
    print(f"{a.host} reserved for {a.hours} h")

def cmd_unreserve(a):
    ssh(a.host, "rm -f ~/.foxfire-reserved"); print(f"{a.host} released")

def cmd_release(a):
    for h in HOSTS: release(h, a.id)

def cmd_test(a):
    picks = pick([("test", MEM["test"])] * a.nodes)
    hosts = [h for h, _ in picks]
    try:
        print("nodes:", ",".join(hosts), flush=True)
        for h in hosts: ssh(h, "mkdir -p ff-meas")
        sha, secs, how = stage(a.ref, hosts)
        print(f"staged {sha[:8]} in {secs} s ({', '.join(how)})", flush=True)
        r = subprocess.run([LOCAL_PY, str(HERE / "run_cluster.py"), f"sched-{int(time.time())}", "--hosts", ",".join(hosts), "--workers", str(a.workers),
                            "--durations", a.durations, "--local-py", LOCAL_PY, "--out", a.out])   # foreground: test_firstlight needs SIGINT
        return r.returncode
    finally:
        for h, lid in picks: release(h, lid)

def cmd_build(a):
    picks = pick([("build", MEM["build"])] * len(a.attrs))
    def one(attr, host, lid):
        try:
            return subprocess.run(["bash", str(HERE / "source_to_closure.sh"), a.tree, attr, host], capture_output=True, text=True)
        finally:
            release(host, lid)
    rc = 0
    with cf.ThreadPoolExecutor(len(a.attrs)) as ex:
        for f in [ex.submit(one, at, h, l) for at, (h, l) in zip(a.attrs, picks)]:
            r = f.result()
            try:
                j = json.loads(r.stdout.strip().splitlines()[-1])
                if quarantined(j["host"], j["out"]): print(f"REFUSED {j['out']} on {j['host']}: quarantined divergent narHash"); rc |= 1; continue
            except (ValueError, KeyError, IndexError): pass
            print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()); rc |= r.returncode
    return rc

ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
sub.add_parser("status").set_defaults(f=cmd_status)
p = sub.add_parser("pick"); p.add_argument("--jobs", default="test"); p.set_defaults(f=cmd_pick)
p = sub.add_parser("reserve"); p.add_argument("host"); p.add_argument("--hours", type=float, default=12); p.add_argument("--why", default="reserved"); p.set_defaults(f=cmd_reserve)
p = sub.add_parser("unreserve"); p.add_argument("host"); p.set_defaults(f=cmd_unreserve)
p = sub.add_parser("release"); p.add_argument("id"); p.set_defaults(f=cmd_release)
p = sub.add_parser("test"); p.add_argument("--ref", default="HEAD"); p.add_argument("--nodes", type=int, default=1); p.add_argument("--workers", type=int, default=8)
p.add_argument("--durations", default=str(DURATIONS)); p.add_argument("--out", default="/tmp/ff-meas"); p.set_defaults(f=cmd_test)
sub.add_parser("quarantine").set_defaults(f=cmd_quarantine)   # exit 1 if any node holds a divergent copy
p = sub.add_parser("build"); p.add_argument("tree"); p.add_argument("attrs", nargs="+"); p.set_defaults(f=cmd_build)
a = ap.parse_args()
sys.exit(a.f(a) or 0)
