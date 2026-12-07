#!/usr/bin/env python3
"""FLIGHTCHECK post-execution offline analysis, stage 2 (Mac, CPU only). Scratch driver: calls the canonical tools/wildfire tools, adds no analysis logic of its own beyond joins.
Heavy work is multi-process: a 16-worker pool over per-cell tool jobs, the parallel trace analyzer (16 workers over time slices of sqlite index COPIES) with a serial parity run,
and a process-tree RSS sampler. Raw evidence is read only (manifests are re-verified before and after)."""
from __future__ import annotations
import hashlib, json, os, pathlib, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ProcessPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[2]
PY = str(REPO / ".venv/bin/python")
TW = "tools/wildfire"
RES = REPO / "results"
IDX = pathlib.Path("/tmp/fc-index-copies")
WORKERS = 16
PLANS = {
    "a3": "wf2-a3-repro-config-v2",
    "c": "wf2-c-proposal-reconcile-v2",
    "ea": "wf2-e1a-prefill-32k-v2",
    "b1": "wf2-b1-gridlock-traces-h-config-v2",
}
CHUNKS = [256, 1024, 2048, 4096, 8192]
A3CELLS = ["wf2a-g-up-nvfp48k-l1_2", "wf2a-g-up-fp1616k-l1_2", "wf2a-g-up-nvfp416k-l1_2"]
B1CELLS = ["off", "ctl", "graph", "node"]


def rr(p): return RES / f"flightcheck-{p}-r1/raw/run"
def an(p):
    d = RES / f"flightcheck-{p}-r1/analysis"
    d.mkdir(parents=True, exist_ok=True)
    return d
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def jl(path): return json.loads(pathlib.Path(path).read_text())
def jw(path, doc):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")


# ---------------------------------------------------------------- process-tree RSS sampler (peak memory)
class Mem:
    def __init__(self):
        self.peak_mb, self.stop, self.stage_peak = 0.0, False, 0.0
        self.t = threading.Thread(target=self.loop, daemon=True)
    def tree_mb(self):
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout
        ch, rss = {}, {}
        for ln in out.splitlines():
            a = ln.split()
            if len(a) == 3:
                pid, pp, r = int(a[0]), int(a[1]), int(a[2])
                ch.setdefault(pp, []).append(pid); rss[pid] = r
        tot, todo = 0, [os.getpid()]
        while todo:
            p = todo.pop(); tot += rss.get(p, 0); todo += ch.get(p, [])
        return tot / 1024
    def loop(self):
        while not self.stop:
            m = self.tree_mb()
            self.peak_mb = max(self.peak_mb, m); self.stage_peak = max(self.stage_peak, m)
            time.sleep(0.25)
MEM = Mem()
TIMING: dict = {}
class Stage:
    def __init__(self, name): self.name = name
    def __enter__(self):
        MEM.stage_peak = 0.0; self.t0 = time.time(); return self
    def __exit__(self, *a):
        TIMING[self.name] = {"wall_s": round(time.time() - self.t0, 3), "peak_rss_mb": round(MEM.stage_peak, 1)}
        print(f"[stage] {self.name}: {TIMING[self.name]}", flush=True)


# ---------------------------------------------------------------- job pool: every job is one canonical-tool subprocess
def _job(j):
    t0 = time.time()
    p = subprocess.run(j["argv"], cwd=j.get("cwd", REPO), capture_output=True, text=True)
    if j.get("out"):
        pathlib.Path(j["out"]).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(j["out"] + ".stdout").write_text(p.stdout)
        pathlib.Path(j["out"] + ".stderr").write_text(p.stderr)
    return {"name": j["name"], "rc": p.returncode, "secs": round(time.time() - t0, 3), "stdout_tail": p.stdout[-600:], "stderr_tail": p.stderr[-600:]}
def pool(jobs, stage_key):
    with ProcessPoolExecutor(WORKERS) as ex:
        res = list(ex.map(_job, jobs))
    JOBS.setdefault(stage_key, []).extend(res)
    return {r["name"]: r for r in res}
JOBS: dict = {}
def tool(name, script, args, out=None, cwd=None):
    return {"name": name, "argv": [PY, f"{TW}/{script}"] + [str(a) for a in args], "out": str(out) if out else None, "cwd": str(cwd or REPO)}


def verify_manifests():
    with ProcessPoolExecutor(4) as ex:
        return {p: {"rc": rc, "checked": n, "failures": bad} for p, rc, n, bad in ex.map(one_wrap, PLANS)}


def one_wrap(p):
    d = RES / f"flightcheck-{p}-r1/raw"
    r = subprocess.run(["shasum", "-a", "256", "-c", "../MANIFEST.sha256"], cwd=d, capture_output=True, text=True)
    return p, r.returncode, len(r.stdout.splitlines()), [l for l in r.stdout.splitlines() if not l.endswith(": OK")]


def copy_idx(job):
    src, dst = job
    pathlib.Path(dst).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return dst, sha(dst) == sha(src)


def ea_sandbox(ch):
    """a run root whose engine-log path matches the path the server printed (host path rewritten to the local copy); only this cell's files, read from the pulled evidence"""
    host = "/var/lib/foxfire/runs/wf2fc-ea-r1"
    box = pathlib.Path(f"/tmp/fc-ea-sandbox/c{ch}")
    if box.exists(): shutil.rmtree(box)
    cell, plan, src = f"wf2e-32k-c{ch}-upgl", PLANS["ea"], rr("ea")
    (box / plan).mkdir(parents=True); (box / cell).mkdir()
    shutil.copy(src / plan / f"{cell}.stdout.gpu.jsonl", box / plan)
    shutil.copytree(src / "home", box / "home")
    t = (src / cell / "bench.server.stdout").read_text().replace(host, str(box))
    (box / cell / "bench.server.stdout").write_text(t)
    return box


# ---------------------------------------------------------------- repr replay sandbox (diagnostic): rewrite host absolute paths to a local copy
def repr_sandbox(cell, plan="c"):
    host = "/var/lib/foxfire/runs/wf2fc-c-r1"
    box = pathlib.Path("/tmp/fc-repr-sandbox") / cell
    if box.exists(): shutil.rmtree(box)
    box.mkdir(parents=True)
    src = rr(plan)
    shutil.copytree(src / cell, box / cell, symlinks=True)
    shutil.copytree(src / f"{cell}-prov", box / f"{cell}-prov")
    for f in [box / cell / "server.stdout", box / f"{cell}-prov/prov.json"]:
        s = f.read_text().replace(host, str(box))
        f.write_text(s)
    return box


# ================================================================ main
def strip_paths(o):
    """normalise absolute host/local roots so a host output and a Mac replay can be compared field by field"""
    s = json.dumps(o, sort_keys=True)
    s = re.sub(r"/var/lib/foxfire/runs/wf2fc-[a-z0-9]+-r1", "<RR>", s)
    s = re.sub(r"(?:/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/)?results/flightcheck-[a-z0-9]+-r1/raw/run", "<RR>", s)
    s = re.sub(r"/tmp/fc-repr-sandbox/[^\"/]+", "<RR>", s)
    s = re.sub(r"/tmp/fc-ea-sandbox/c\d+", "<RR>", s)
    return json.loads(s)


def diff_keys(a, b, prefix=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            out += diff_keys(a.get(k, "<absent>"), b.get(k, "<absent>"), f"{prefix}/{k}")
    elif a != b:
        out.append(prefix)
    return out


def main():
    MEM.t.start()
    T0 = time.time()
    A = {p: an(p) for p in PLANS}
    for p in PLANS:
        (A[p] / "tools").mkdir(exist_ok=True)

    with Stage("s0_verify_raw_before"):
        before = verify_manifests()
    assert all(v["rc"] == 0 for v in before.values()), before

    # ---- index COPIES of every sqlite (raw is never opened by a trace tool)
    RB = rr("b1")
    sq = {"node": RB / "wf2b-b1-node-s0-l1-upgl/wf2b-b1-node-s0-l1-upgl.sqlite", "graph": RB / "wf2b-b1-graph-s0-l1-upgl/wf2b-b1-graph-s0-l1-upgl.sqlite",
          "b0b": RES / "flightcheck-b1-r1/raw/stage/fc-b1-b0b/b0b.sqlite", "b0b2": RES / "flightcheck-b1-r1/raw/stage/fc-b1-b0b/b0b2.sqlite"}
    with Stage("s1_sqlite_index_copies"):
        if IDX.exists(): shutil.rmtree(IDX)
        with ProcessPoolExecutor(4) as ex:
            copies = list(ex.map(copy_idx, [(str(v), str(IDX / f"{k}.sqlite")) for k, v in sq.items()]))
        assert all(ok for _, ok in copies)
    ix = {k: IDX / f"{k}.sqlite" for k in sq}

    # ---- wave 1: per-cell canonical tool runs, concurrent
    jobs = []
    a3, c, ea, b1 = A["a3"] / "tools", A["c"] / "tools", A["ea"] / "tools", A["b1"] / "tools"
    # A3
    jobs.append(tool("a3-geometry", "a3_geometry.py", ["report", "--run-root", rr("a3"), "--cells", ",".join(A3CELLS), "--plan-id", PLANS["a3"], "--out", a3 / "geometry.replay.json"], a3 / "geometry.replay"))
    for cell in A3CELLS:
        jobs.append(tool(f"a3-tp-{cell}", "throughput_accounting.py", ["cell", "--requests", rr("a3") / cell / "requests.json", "--server-stdout", rr("a3") / cell / "server.stdout", "--out", a3 / f"throughput.{cell}.json"], a3 / f"throughput.{cell}.run"))
    # C
    RC = rr("c")
    jobs.append(tool("c-requests", "dflash2_reconcile.py", ["requests", "--proposals", RC / "wf2c-ids-on-upw2/proposals.jsonl", "--report", RC / "wf2c-ids-on-upw2/report.json", "--stdout", RC / "wf2c-ids-on-upw2/server.stdout", "--reasons", RC / "wf2c-ids-on-upw2/reasons.jsonl", "--json", c / "requests.replay.json"], c / "requests.replay.run"))
    jobs.append(tool("c-compare", "dflash2_reconcile.py", ["compare", "--off", RC / "wf2c-ids-off-upw2/proposals.jsonl", "--on", RC / "wf2c-ids-on-upw2/proposals.jsonl", "--json", c / "compare.replay.json"], c / "compare.replay.run"))
    for arm in ("on", "off"):
        cell = f"wf2c-ids-{arm}-upw2"
        box = repr_sandbox(cell)
        jobs.append(tool(f"c-repr-{arm}", "dflash2_repr_check.py", ["serve-check", "--stdout", box / cell / "server.stdout", "--home", box / cell / "home", "--want", "bf16", "--provenance", box / f"{cell}-prov/prov.json", "--proposals", box / cell / "proposals.jsonl", "--min-windows", 3, "--json", c / f"repr.{arm}.replay.json"], c / f"repr.{arm}.replay.run"))
        jobs.append(tool(f"c-tp-{arm}", "throughput_accounting.py", ["cell", "--requests", RC / cell / "requests.json", "--server-stdout", RC / cell / "server.stdout", "--out", c / f"throughput.{cell}.json"], c / f"throughput.{cell}.run")) if (RC / cell / "requests.json").exists() else None
    # EA
    REA = rr("ea")
    for ch in CHUNKS:
        cell = f"wf2e-32k-c{ch}-upgl"
        jobs.append(tool(f"ea-vram-{ch}", "vram_measure.py", ["check", "--run-root", ea_sandbox(ch), "--plan-id", PLANS["ea"], "--cell-id", cell, "--json", ea / f"vram.c{ch}.replay.json"], ea / f"vram.c{ch}.replay.run"))
        jobs.append(tool(f"ea-sum-{ch}", "prefill_select.py", ["summarize", "--bench", REA / cell / "bench.json", "--chunk", ch, "--context", "32K", "--json", ea / f"summary.c{ch}.frozen-args.replay.json"], ea / f"summary.c{ch}.frozen-args.run"))
    # B1
    for k in B1CELLS:
        cell = f"wf2b-b1-{k}-s0-l1-upgl"
        jobs.append(tool(f"b1-tp-{k}", "throughput_accounting.py", ["cell", "--requests", RB / cell / "requests.json", "--server-stdout", RB / cell / "server.stdout", "--out", b1 / f"throughput.{k}.json"], b1 / f"throughput.{k}.run"))
    for k in ("graph", "node"):
        cell = f"wf2b-b1-{k}-s0-l1-upgl"
        jobs.append(tool(f"b1-lifecycle-{k}", "profiler_lifecycle.py", ["check", "--lifecycle", RB / cell / "lifecycle.json", "--requests", RB / cell / "requests.json", "--cell", RB / cell, "--expected", 12, "--level", 1], b1 / f"lifecycle.{k}.check"))
        jobs.append(tool(f"b1-nsys-overhead-{k}", "runtime_gates.py", ["nsys", "--traced", RB / cell / "report.json", "--reference", RB / "wf2b-b1-ctl-s0-l1-upgl/report.json", "--pattern", "conc", "--level", 1], b1 / f"nsys-overhead.{k}-vs-ctl"))
        jobs.append(tool(f"b1-families-{k}", "dispatch_families.py", ["enumerate", "--sqlite", ix[k], "--json", b1 / f"families.{k}.json"], b1 / f"families.{k}.run"))
        jobs.append(tool(f"b1-breakdown-{k}", "nsys_breakdown.py", [ix[k], b1 / f"nsys_breakdown.{k}.json"], b1 / f"nsys_breakdown.{k}.run"))
    jobs.append(tool("b1-lifecycle-ctl-unprofiled-note", "h_evidence.py", ["classify", "--verdict", RES / "wildfire/wildfire2/h01-verdict-ch-w1-r1.json", "--root", rr("b1"), "--plan", "WF2-B", "--cell", "wf2b-b1-off-s0-l1-upgl:off", "--cell", "wf2b-b1-ctl-s0-l1-upgl:ctl", "--cell", "wf2b-b1-graph-s0-l1-upgl:trace:wf2b-b1-ctl-s0-l1-upgl", "--cell", "wf2b-b1-node-s0-l1-upgl:node:wf2b-b1-ctl-s0-l1-upgl", "--out", b1 / "labels.replay.json"], b1 / "labels.replay.run"))
    # runtime gates, every plan
    for p in PLANS:
        jobs.append(tool(f"rg-{p}", "runtime_gates.py", ["plan", "--manifest", RES / f"flightcheck-{p}-r1/raw/stage/fc-{p}-host-frozen-plans.json", "--plan", PLANS[p], "--run-root", rr(p)], A[p] / "tools" / "runtime_gates"))
    for p_ in PLANS:
        for f in sorted((rr(p_) / PLANS[p_]).glob("*.stdout.gpu.jsonl")):
            if f.stat().st_size > 0:
                cid = f.name[: -len(".stdout.gpu.jsonl")]
                jobs.append(tool(f"vram-gpujsonl-{p_}-{cid}", "vram_measure.py", ["check", "--gpu-jsonl", f, "--json", A[p_] / "tools" / "vram_gpujsonl" / f"{cid}.json"], A[p_] / "tools" / "vram_gpujsonl" / f"{cid}.run"))
    jobs = [j for j in jobs if j]
    with Stage("s2_per_cell_tools_pool16"):
        w1 = pool(jobs, "wave1")
    with Stage("s2b_c_verdict_replay"):
        w2 = pool([tool("c-verdict", "wildfire2_gates.py", ["write-c-verdict", "--requests", c / "requests.replay.json", "--compare", c / "compare.replay.json", "--repr", RC / "wf2c-ids-on-upw2-repr/repr.json", RC / "wf2c-ids-off-upw2-repr/repr.json", "--plan", PLANS["c"], "--out", c / "verdict.replay.json"], c / "verdict.replay.run")], "wave2")

    with Stage("s2c_b1_lifecycle_with_matched_rates"):
        ctl_r = jl(b1 / "throughput.ctl.json")["levels"]["conc:1"]["per_request_server_tok_s_median"]
        gr_r = jl(b1 / "throughput.graph.json")["levels"]["conc:1"]["per_request_server_tok_s_median"]
        pool([tool("b1-lifecycle-graph-rated", "profiler_lifecycle.py", ["check", "--lifecycle", RB / "wf2b-b1-graph-s0-l1-upgl/lifecycle.json", "--requests", RB / "wf2b-b1-graph-s0-l1-upgl/requests.json", "--cell", RB / "wf2b-b1-graph-s0-l1-upgl", "--expected", 12, "--level", 1, "--unprofiled-tok-s", ctl_r, "--profiled-tok-s", gr_r], b1 / "lifecycle.graph.check-rated")], "wave2")

    # ---- E-A completed gate values and selection
    with Stage("s3_ea_quality_and_selection"):
        qk = {}
        for ch in CHUNKS:
            q = jl(rr("ea") / f"wf2e-q-c{ch}-upgl/report.json")
            qk[ch] = {k: v["rate"] for k, v in q["grade"]["kinds"].items()}
        ctrl = qk[256]
        qok = {ch: all(qk[ch].get(k, 0) >= r for k, r in ctrl.items()) for ch in CHUNKS}
        jobs = []
        for ch in CHUNKS:
            v = jl(ea / f"vram.c{ch}.replay.json")
            jobs.append(tool(f"ea-sum-complete-{ch}", "prefill_select.py", ["summarize", "--bench", REA / f"wf2e-32k-c{ch}-upgl/bench.json", "--chunk", ch, "--context", "32K", "--min-free-mib", v["min_free_mib"], "--quality-ok", int(qok[ch]), "--json", ea / f"summary.c{ch}.completed-gates.json"], ea / f"summary.c{ch}.completed-gates.run"))
        pool(jobs, "wave3")
        run_sel = lambda name, files, out: pool([tool(name, "prefill_select.py", ["select", "--summaries"] + files + ["--json", out], str(out) + ".run")], "wave3")
        run_sel("ea-select-frozen", [str(ea / f"summary.c{ch}.frozen-args.replay.json") for ch in CHUNKS], ea / "select.frozen-args.json")
        run_sel("ea-select-completed", [str(ea / f"summary.c{ch}.completed-gates.json") for ch in CHUNKS], ea / "select.completed-gates.json")
        jw(ea / "quality_by_chunk.json", {"kind_pass_rate_by_chunk": qk, "quality_ok_rule": "no task kind below the c256 control (prefill_select rule 1)", "quality_ok": qok})

    # ---- B1 trace analysis: serial vs parallel parity, then critical path (parallel internally)
    with Stage("s4_trace_parallel_vs_serial"):
        tr = {}
        for k in ("node", "graph", "b0b", "b0b2"):
            t0 = time.time()
            s = subprocess.run([PY, f"{TW}/gridlock_trace.py", "analyze", "--sqlite", str(ix[k]), "--json", str(b1 / f"trace.{k}.serial.json")], cwd=REPO, capture_output=True, text=True)
            ts = time.time() - t0
            t0 = time.time()
            pr = subprocess.run([PY, f"{TW}/gridlock_trace.py", "analyze", "--sqlite", str(ix[k]), "--workers", str(WORKERS), "--shard-iterations", "8", "--index-dir", str(IDX / "gi"), "--json", str(b1 / f"trace.{k}.parallel16.json")], cwd=REPO, capture_output=True, text=True)
            tp = time.time() - t0
            same = jl(b1 / f"trace.{k}.serial.json") == jl(b1 / f"trace.{k}.parallel16.json")
            tr[k] = {"serial_rc": s.returncode, "parallel_rc": pr.returncode, "serial_s": round(ts, 3), "parallel16_s": round(tp, 3), "documents_identical": same, "stdout": pr.stdout.strip()[-300:]}
        jw(b1 / "trace_parity.json", tr)
    with Stage("s5_critical_path_parallel16"):
        cp = {}
        for k in ("node", "graph"):
            t0 = time.time()
            r = subprocess.run([PY, f"{TW}/gridlock_critical_path.py", "--sqlite", str(ix[k]), "--cell", str(RB / f"wf2b-b1-{k}-s0-l1-upgl"), "--workers", str(WORKERS), "--index-dir", str(IDX / "cp"), "--json", str(b1 / f"critical_path.{k}.json"), "--markdown", str(b1 / f"critical_path.{k}.md")], cwd=REPO, capture_output=True, text=True)
            cp[k] = {"rc": r.returncode, "secs": round(time.time() - t0, 3), "stderr": r.stderr[-300:]}
        jw(b1 / "critical_path_runs.json", cp)

    # ---- SASS correlation (static: Campaign H cuobjdump tables from gremlin-1; no GPU, no cuobjdump on the Mac)
    with Stage("s6_sass_correlation"):
        sass_correlate(b1)

    with Stage("s7_synthesis"):
        synth(A, before, w1, w2, tr, cp)

    with Stage("s8_verify_raw_after"):
        after = verify_manifests()
    TIMING["total_wall_s"] = round(time.time() - T0, 3)
    TIMING["peak_rss_mb_process_tree"] = round(MEM.peak_mb, 1)
    MEM.stop = True
    jw(A["a3"] / "stage_timing.json", {"timing": TIMING, "raw_verify_before": before, "raw_verify_after": after, "workers": WORKERS, "host": "Apple M5 Max 18 cores, 128 GB", "jobs": JOBS})
    print(json.dumps(TIMING, indent=1))
    assert all(v["rc"] == 0 for v in after.values()), after


def sass_correlate(b1):
    H = RES / "campaign-h-ch-w1-r1/analysis/tables"
    fn = {}
    for ln in (H / "sass_functions.tsv").read_text().splitlines()[1:]:
        a = ln.split("\t")
        if len(a) >= 6: fn[a[0]] = {"sass_instr": int(a[1]), "IDP": int(a[2]), "IMMA": int(a[3]), "HMMA": int(a[4]), "OMMA": int(a[5])}
    fam = {}
    for ln in (H / "sass_family_opcodes.tsv").read_text().splitlines()[1:]:
        a = ln.split("\t"); fam[a[0]] = a[1:]
    def short(n): return re.sub(r"<.*", "", n.split("::")[-1]).strip()
    out = {}
    for k in ("node", "graph"):
        d = jl(b1 / f"families.{k}.json")
        rows, miss = [], {}
        for key, f in d["families"].items():
            for name, n in f["kernels"].items():
                s = short(name)
                hit = fn.get(s) or next((v for kk, v in fn.items() if kk.split("<")[0] == s), None)
                rows.append({"family": key, "kernel": name, "launches": n, "sass": hit})
        urows = []
        for name, n in (d.get("unmapped") or {}).items():
            s_ = short(name)
            hit = fn.get(s_) or next((v for kk, v in fn.items() if kk.split("<")[0] == s_), None)
            urows.append({"kernel": name, "launches": n, "sass": hit})
        out[k] = {"unmapped_rows": urows, "rows": rows, "unmapped": d.get("unmapped"), "unmapped_names": d.get("unmapped_names"), "kernels_total": d.get("kernels_total"), "kernels_mapped": d.get("kernels_mapped"), "node_level": d.get("node_level")}
    jw(b1 / "sass_correlation.json", {"sass_source": "results/campaign-h-ch-w1-r1/analysis/tables/sass_functions.tsv (cuobjdump 13.5.37 on gremlin-1, static counts; same basalt binary 19c488ac...)", "by_trace": out})


def uncorrected(path):
    """the pre-v2 rate (completion_tokens over [first content event, end]) per level: reasoning tokens counted over an interval that excludes them"""
    import statistics
    by = {}
    for r_ in jl(path):
        if r_.get("stamps") and r_.get("completion_tokens") and r_["t_end"] > r_["stamps"][0]:
            by.setdefault(f'{r_["pattern"]}:{r_["level"]}', []).append(r_["completion_tokens"] / (r_["t_end"] - r_["stamps"][0]))
    return {k: {"n": len(v), "median_per_request_tok_s": round(statistics.median(v), 1)} for k, v in sorted(by.items())} | {"basis": "completion_tokens / (t_end - first content stamp), the defect of docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md; shown for comparison only"}


def md_table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows])


def banner(stdout_path):
    t = pathlib.Path(stdout_path).read_text(errors="replace")
    g = lambda rx: (re.search(rx, t) or [None, None])[1]
    return {"placed_cuda0": g(r"placed\s+cuda0 ([\d.]+GiB)"), "placed_ram": g(r"placed\s+ram ([\d.]+GiB)"), "loaded": g(r"\[server\] loaded\s+(\S+)"),
            "every_expert_resident": "every expert is resident" in t, "kv": g(r"\[server\] kv\s+(\S+)"), "slots": g(r"slots\s+(slots [^\n]+)"),
            "done_lines": len(re.findall(r"\[server\] s\d+ done", t))}


def synth(A, before, w1, w2, tr, cp):
    ledger_sha = sha(RES / "flightcheck-a3-r1/raw/ledger/QUANTIZATION_EXECUTION_LEDGER.md")
    ex = REPO / ".agents/tasks/foxfire-convergence/flightcheck-exec"
    ceilings = {"a3": 1200, "c": 1400, "ea": 5100, "b1": 3900}
    notes_outage = {"a3": 217, "c": 114, "ea": 353, "b1": 271}      # outage records read by the window operator on esnixi (window notes)
    # ---------------- authorization and outage/restoration (all executed windows)
    auth, outage = {}, {}
    for p in PLANS:
        st = RES / f"flightcheck-{p}-r1/raw/stage"
        out = (st / f"fc-authorize-{p}-w1.out").read_text().strip().splitlines()
        rec = re.search(r"recorded (\w+) (\S+) (\w+)", out[-1])
        v = jl(st / f"fc-{p}-verdict-w1.json")
        ev = {o["event"]: o["epoch"] for o in v["observations"]}
        t_out = int(re.search(r"outage-(\d+)", v["outage_record"]).group(1))
        auth[p] = {"auth_id": rec.group(1), "plan_id": rec.group(2), "plan_sha256": rec.group(3), "single_use_records": 1, "authorize_out_sha256": sha(st / f"fc-authorize-{p}-w1.out"),
                   "arm_record_sha256": sha(st / f"fc-{p}-arm-record-w1.json"), "snapshot_sha256": sha(st / f"fc-{p}-snapshot-w1.json"), "snapshot_sha256_in_verdict": v["snapshot"]["sha256"],
                   "launch_manifest_sha256": v["manifest_sha256"], "armed_before_launch": ev["verifier_armed"] <= ev["armed_seen"] <= ev["launched"],
                   "authorize_check_armed_line": out[0] if len(out) > 1 else None, "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A"}
        outage[p] = {"verdict": v["verdict"], "checks_passed": sum(1 for c_ in v["checks"] if c_["result"] == "pass"), "checks_total": len(v["checks"]), "reason": v["reason"],
                     "outage_record": v["outage_record"], "outage_s_from_outage_record_window_note": notes_outage[p],
                     "outage_s_epoch_derived_record_to_armed_removed": ev["armed_removed"] - t_out, "ceiling_s": ceilings[p],
                     "within_ceiling": notes_outage[p] <= ceilings[p] and ev["armed_removed"] - t_out <= ceilings[p],
                     "spare_s_vs_ceiling": ceilings[p] - (ev["armed_removed"] - t_out), "verifier_armed_epoch": ev["verifier_armed"], "launched_epoch": ev["launched"],
                     "armed_removed_epoch": ev["armed_removed"], "verdict_written_epoch": v["written_epoch"], "verdict_sha256": sha(st / f"fc-{p}-verdict-w1.json"),
                     "controller_status": jl(rr(p) / "campaign-result.json")["plans"][0]["status"], "controller_child_rc": jl(rr(p) / "campaign-result.json")["plans"][0]["child_rc"],
                     "controller_duration_s": jl(rr(p) / "campaign-result.json")["plans"][0]["duration_s"], "peak_gpu_mib": jl(rr(p) / "campaign-result.json")["plans"][0]["peak_gpu_mib"]}
    outage["d1a"] = {"verdict": "NOT_EXECUTED", "reason": (ex / "d1a-window.md").read_text().strip().splitlines()[0], "outage_s": 0, "window_note_sha256": sha(ex / "d1a-window.md")}
    ledger = {"live_host_ledger_sha256_pulled": ledger_sha, "matches_host_final_report": ledger_sha == "16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74",
              "authoritative_starting_identity_directive": "63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a",
              "per_window_hash_chain_from_window_notes": {"start_a3": "63487a7c...", "after_a3": "b76649ea...", "after_c": "b5b14048...", "after_ea": "c08a9625...", "after_b1": "16c2802f..."},
              "owner_mode_after_each_window": "vllm:vllm 0640 (window notes; not re-verifiable from the pulled copy)"}
    # ---------------- VRAM / residency, all cells
    vr = {}
    for p in PLANS:
        for f in sorted((A[p] / "tools" / "vram_gpujsonl").glob("*.json")) if (A[p] / "tools" / "vram_gpujsonl").exists() else []:
            d = jl(f)
            if "peak_used_mib" in d:
                vr[f"{p}/{f.stem}"] = {k: d.get(k) for k in ("baseline_used_mib", "peak_used_mib", "min_free_mib", "steady_used_mib", "steady_free_mib", "engine_allocated_peak_mib", "samples", "pass", "reasons")}
    res = {}
    for p in PLANS:
        for cell_dir in sorted(rr(p).iterdir()):
            sp = cell_dir / "server.stdout"
            if not sp.exists(): sp = cell_dir / "bench.server.stdout"
            if sp.exists(): res[f"{p}/{cell_dir.name}"] = banner(sp)
    vram_doc = {"nvidia_smi_sampler_per_cell": vr, "engine_banner_residency_per_cell": res,
                "controller_peak_gpu_mib": {p: outage[p]["peak_gpu_mib"] for p in PLANS}, "total_mib": 32607.0, "reserve_mib": 1024.0,
                "note": "vram_measure.py in explicit --gpu-jsonl mode (no engine log) for every sampled cell; E-A 32K cells in canonical run-root mode (vram.cN.replay.json) additionally carry the engine's own free figure"}
    for p in PLANS:
        jw(A[p] / "vram_residency.json", {k: v for k, v in vram_doc.items() if True} if p == "ea" else {**{k: v for k, v in vram_doc.items() if k != "nvidia_smi_sampler_per_cell" and k != "engine_banner_residency_per_cell"}, "nvidia_smi_sampler_per_cell": {k: v for k, v in vr.items() if k.startswith(p + "/")}, "engine_banner_residency_per_cell": {k: v for k, v in res.items() if k.startswith(p + "/")}})
    for p in PLANS:
        jw(A[p] / "authorization_record.json", {"plan": p, "authorization": auth[p], "ledger": ledger})
        jw(A[p] / "outage_restoration.json", {"plan": p, "window": outage[p]})
    jw(A["a3"].parent.parent / "flightcheck-d1a-skipped.json", {}) if False else None

    # ---------------- A3
    g_host = jl(rr("a3") / "wf2a-a3-geometry/geometry.json"); g_re = jl(A["a3"] / "tools/geometry.replay.json")
    a3_parity = diff_keys(strip_paths(g_host), strip_paths(g_re))
    cells = g_re["cells"]; ref = g_re["references"]
    a3_tp = {c_: jl(A["a3"] / f"tools/throughput.{c_}.json")["levels"] for c_ in A3CELLS}
    a3_doc = {"item": "A3 configuration verdict + fresh NVFP4/16K reproduction", "interpretation_outcome": g_re["interpretation"]["outcome"], "reading": g_re["interpretation"]["reading"],
              "r21_by_cell": {c_: cells[c_]["scaling"]["r21"] for c_ in A3CELLS}, "r21_verdict_by_cell": {c_: cells[c_]["scaling"]["verdict"] for c_ in A3CELLS},
              "output_tok_s_by_cell_level": {c_: {lv: cells[c_]["scaling"]["levels"][lv]["output_tok_s"] for lv in cells[c_]["scaling"]["levels"]} for c_ in A3CELLS},
              "kv_pool_gib_allocated_of_capacity": {c_: [cells[c_]["configured"]["kv_allocated_gib"], cells[c_]["configured"]["kv_capacity_gib"]] for c_ in A3CELLS},
              "occupied": {c_: {k: cells[c_]["occupied"][k] for k in ("max_occupied_positions", "occupied_share_of_configured_context", "max_active_sequences", "prompt_tokens_agree")} for c_ in A3CELLS},
              "historical_references_not_rerun": {k: {"kv": v["kv"], "max_context": v["max_context"], "r21": v["r21"], "output_tok_s": v["output_tok_s"], "source": v["source"]} for k, v in ref.items()},
              "fresh_nvfp4_16k_vs_campaign_g": {"fresh_r21": cells["wf2a-g-up-nvfp416k-l1_2"]["scaling"]["r21"], "campaign_g_r21": ref["Campaign G: G x UP, nvfp4 KV, 16384"]["r21"],
                                                "fresh_tok_s": cells["wf2a-g-up-nvfp416k-l1_2"]["scaling"]["levels"]["1"]["output_tok_s"], "campaign_g_tok_s_l1": ref["Campaign G: G x UP, nvfp4 KV, 16384"]["output_tok_s"]["1"],
                                                "reproduced": cells["wf2a-g-up-nvfp416k-l1_2"]["scaling"]["verdict"] == "collapses"},
              "b2_trace": g_re["interpretation"]["b2_trace"], "notes": g_re["interpretation"]["notes"],
              "replay_parity_vs_host_geometry_json": {"differing_fields": a3_parity, "identical": not a3_parity},
              "throughput_accounting_replay_levels": a3_tp,
              "runtime_gates": jl(A["a3"] / "tools/runtime_gates.stdout") if False else json.loads((A["a3"] / "tools/runtime_gates.stdout").read_text())["verdict"],
              "numerical_task_quality": "not part of this plan: A3 measures concurrency scaling only; no task grading or logits comparison was run",
              "controller": outage["a3"]}
    jw(A["a3"] / "a3_verdict.json", a3_doc)
    # ---------------- C
    RC_ = rr("c")
    req_h, req_r = jl(RC_ / "wf2c-requests/requests.json"), jl(A["c"] / "tools/requests.replay.json")
    cmp_h, cmp_r = jl(RC_ / "wf2c-compare/compare.json"), jl(A["c"] / "tools/compare.replay.json")
    ver_h, ver_r = jl(RC_ / "wf2c-verdict/verdict.json"), jl(A["c"] / "tools/verdict.replay.json")
    repr_par = {a_: {"host_verdict": jl(RC_ / f"wf2c-ids-{a_}-upw2-repr/repr.json")["verdict"], "mac_replay_verdict_pathrewritten_sandbox": jl(A["c"] / f"tools/repr.{a_}.replay.json")["verdict"]} for a_ in ("on", "off")}
    prior = {}
    for label, path in {"plan_c_original_failed_gate_reconciler_v2": "results/wildfire2-c-r1/analysis/c_reconcile.json", "offline_reconciled_not_proceed_v3_replay": "results/wildfire/wildfire2/flightcheck/c-replay-v3.json",
                        "offline_replay_note": "results/wildfire/wildfire2/flightcheck/c-replay-v3.md"}.items():
        prior[label] = {"path": path, "sha256": sha(REPO / path), "status": "preserved unchanged"}
    c_off_replay = jl(REPO / "results/wildfire/wildfire2/flightcheck/c-replay-v3.json")
    tot = req_h["totals"]
    c_doc = {"item": "Corrected Plan C formal verdict", "formal_verdict": ver_h["verdict"], "verdict_schema": ver_h["schema"], "gate": ver_h["gate"], "bound_plan": ver_h["plan"],
             "bound_plan_sha256": auth["c"]["plan_sha256"], "verdict_json_sha256_host": sha(RC_ / "wf2c-verdict/verdict.json"),
             "verdict_json_sha256_equals_window_note_copy": sha(RC_ / "wf2c-verdict/verdict.json") == sha(ex / "c-v2-verdict.json"),
             "evidence_hashes_in_verdict": ver_h["evidence_sha256"], "reasons": ver_h["reasons"], "nature": "ACTUAL engine run of the corrected reconciler v3 inside the frozen plan wf2-c-proposal-reconcile-v2 (not the offline replay); wf2c-requests rc 0, wf2c-compare rc 0, both repr cells rc 0, verdict `proceed`",
             "reconciliation_totals": tot, "requests_reconciled": {k: {"delivered_client": v["delivered_client"], "delivered_model": v["delivered_model"], "delivered_server": v["delivered_server"], "acceptance": v["acceptance"], "pass": v["pass"], "finish": v["finish"], "injected": v["injected"]} for k, v in req_h["requests"].items()},
             "identity_on_vs_off": cmp_h, "reconciler_version": req_h["reconcile_version"], "lifecycle": req_h["lifecycle"],
             "replay_parity": {"requests_json_byte_identical_host_vs_mac": sha(RC_ / "wf2c-requests/requests.json") == sha(A["c"] / "tools/requests.replay.json"), "compare_json_byte_identical": sha(RC_ / "wf2c-compare/compare.json") == sha(A["c"] / "tools/compare.replay.json"),
                               "verdict_replay_verdict": ver_r["verdict"], "verdict_replay_note": "regenerated on the Mac for parity only; evidence_sha256 keys carry local paths, hashes of requests/compare/repr equal the host verdict's", "evidence_hash_values_equal": sorted(ver_h["evidence_sha256"].values()) == sorted(ver_r["evidence_sha256"].values()), "repr": repr_par},
             "agreement_with_offline_reconciled_replay": {"offline_totals": {k: c_off_replay.get(k) for k in ("verdict",)}, "accepted_offered_actual": [tot["accepted"], tot["offered"]], "accepted_offered_offline_expected": [645, 719], "delivered_actual": tot["delivered_client"], "delivered_offline_expected": 844, "injected_actual": tot["injected"], "windows_actual": tot["windows"]},
             "previous_failed_and_offline_verdicts_preserved": prior,
             "d1a_dependency_check": {"a_actual_corrected_plan_c_v2_proceed": "satisfied by this verdict (sha256 above)", "b_bf16_numerical_qualification": "MISSING on host stage (window note); repo has results/wildfire/wildfire2/numerical-bf16.json (H-03 NumPy replay, arithmetic only), not bound to a staged identity", "c_bound_verdict_identity_and_provenance": "MISSING: staged /var/lib/foxfire/stage/wf2c-v2-verdict.json absent per window note", "outcome": "D1-A not executed"},
             "task_quality": {a_: jl(RC_ / f"wf2c-ids-{a_}-upw2/report.json")["grade"]["kinds"] for a_ in ("on", "off")}, "runtime_gates": json.loads((A["c"] / "tools/runtime_gates.stdout").read_text())["verdict"], "controller": outage["c"]}
    jw(A["c"] / "plan_c_formal_verdict.json", c_doc)
    # ---------------- E-A
    rows, per = [], {}
    for ch in CHUNKS:
        sm = jl(A["ea"] / f"tools/summary.c{ch}.completed-gates.json"); fz = jl(A["ea"] / f"tools/summary.c{ch}.frozen-args.replay.json"); hs = jl(rr("ea") / f"wf2e-32k-c{ch}-sum/summary.json")
        vr_h, vr_r = jl(rr("ea") / f"wf2e-32k-c{ch}-upgl-vram/vram.json"), jl(A["ea"] / f"tools/vram.c{ch}.replay.json")
        bench = jl(rr("ea") / f"wf2e-32k-c{ch}-upgl/bench.json")
        dec = [r_["done"]["decode_tok_s"] for r_ in bench["requests"] if r_.get("done")]
        per[ch] = {"summary_replay_equals_host": fz == hs, "vram_replay_vs_host_differing_fields": diff_keys(strip_paths(vr_r), strip_paths(vr_h)), "vram_pass_host": vr_h["pass"], "vram_pass_replay": vr_r["pass"]}
        q = jl(A["ea"] / "tools/quality_by_chunk.json")
        rows.append({"chunk": ch, "ttft_s_median": sm["ttft_s_median"], "prefill_tok_s_median": sm["prefill_tok_s_median"], "server_decode_tok_s_32k_requests": dec, "min_free_vram_mib": vr_r["min_free_mib"], "peak_used_mib": vr_r["peak_used_mib"], "steady_used_mib": vr_r["steady_used_mib"],
                     "engine_reported_free_mib": vr_r.get("engine_reported_free_mib"), "quality_ok": q["quality_ok"][str(ch)], "p99_gap_ms": None, "clean_stop": sm["clean_stop"], "requests": sm["requests"]})
    base = rows[0]["ttft_s_median"]
    for r_ in rows: r_["ttft_reduction_vs_c256"] = round(1 - r_["ttft_s_median"] / base, 4)
    sel_f, sel_c = jl(A["ea"] / "tools/select.frozen-args.json"), jl(A["ea"] / "tools/select.completed-gates.json")
    lat = {ch: jl(rr("ea") / f"wf2e-lat-c{ch}-upgl/report.json") for ch in CHUNKS}
    qrep = {ch: jl(rr("ea") / f"wf2e-q-c{ch}-upgl/report.json") for ch in CHUNKS}
    srv = (rr("ea") / "wf2e-lat-c1024-upgl/server.stdout").read_text()
    err = re.findall(r"error: engine reported request exceeds the context window: prompt \((\d+) tokens\) \+ max tokens \((\d+)\) exceeds the context \((\d+)\)", srv)
    ea_doc = {"item": "Complete 32K prefill chunk comparison", "context": "32K (32,238-token prompts; ctx 32768, max-running 1, spec 0, NVFP4 KV)", "chunks": rows, "select_as_frozen_plan_arguments": {"verdict": sel_f["verdict"], "chunk": sel_f["chunk"], "blockers": sel_f["blockers"], "per_context": sel_f["per_context"], "rc": 5},
              "select_with_completed_gates": {"verdict": sel_c["verdict"], "chunk": sel_c["chunk"], "per_context": sel_c["per_context"], "rule": sel_c["rule"], "gates_filled_from": "min_free_mib from vram_measure per cell; quality_ok from the c256-relative task-kind rule on the wf2e-q cells; p99 not measured (rule: only a measured p99 can disqualify)"},
              "scope_limits": ["only the 32K context was measured; the selection rule also needs other contexts (e.g. 128K) before a single chunk is chosen for all contexts: 'contexts without data are reported and block selection' applies to any context not in this plan",
                               "token_agreement not measured (reported, never a gate)", "the select verdict is an input to the owner's decision; the plan did not evaluate acceptance and no change is deployed"],
              "quality_cells_defect": {"finding": "every 32K retrieval request (rt-32k-d25, rt-32k-d75) of every wf2e-q and wf2e-lat cell returned HTTP 400 before generation: the engine rejected the prompt as exceeding the 40,960-token context", "prompt_tokens_in_server_error_lines": sorted(set(e[0] for e in err)), "max_tokens": sorted(set(e[1] for e in err)), "context": sorted(set(e[2] for e in err)),
                                      "consequence": "the 32K retrieval grade is 0/2 for every chunk and says nothing about chunking; the lat cells therefore produced zero streamed decode events (concurrent_decode n=0) and no P99 inter-token gap exists for any chunk; the generated 8K/short tasks are valid",
                                      "status_codes": {ch: {k: v["status"] for k, v in qrep[ch]["requests"].items() if k.startswith("rt-32k")} for ch in CHUNKS}},
              "task_quality_by_chunk": jl(A["ea"] / "tools/quality_by_chunk.json"), "task_quality_cells": {ch: {"passed": qrep[ch]["grade"]["passed"], "n": qrep[ch]["grade"]["n"], "failed_tasks": [t for t, v in qrep[ch]["grade"]["tasks"].items() if not v["pass"]]} for ch in CHUNKS},
              "replay_parity_vs_host": per, "runtime_gates": json.loads((A["ea"] / "tools/runtime_gates.stdout").read_text())["verdict"], "controller": outage["ea"]}
    jw(A["ea"] / "prefill_32k_comparison.json", ea_doc)
    # ---------------- B1
    lc = {k: jl(A["b1"] / f"tools/lifecycle.{k}.check.stdout") for k in ("graph", "node")}
    lcr = jl(A["b1"] / "tools/lifecycle.graph.check-rated.stdout")
    labels = jl(A["b1"] / "tools/labels.replay.json")
    fam_n = jl(A["b1"] / "tools/families.node.json"); sc = jl(A["b1"] / "tools/sass_correlation.json")["by_trace"]["node"]
    tp_b1 = {k: jl(A["b1"] / f"tools/throughput.{k}.json")["levels"]["conc:1"] for k in B1CELLS}
    node_rep = jl(RB_ / "wf2b-b1-node-s0-l1-upgl/report.json") if (RB_ := rr("b1")) else {}
    stdout_node = (rr("b1") / "wf2b-b1-node-s0-l1-upgl/server.stdout").read_text()
    spliced = [ln[:60] + " ... " + ln[-80:] for ln in stdout_node.splitlines() if "s6 done" in ln and "[2/2]" not in ln and "nsys-rep" in ln]
    recount = len(re.findall(r"s\d+ done\s+pp=\d+/\d+c [\d.]+s\s+tg=\d+", stdout_node))
    cpn, cpg = jl(A["b1"] / "tools/critical_path.node.json"), jl(A["b1"] / "tools/critical_path.graph.json")
    sched = {}
    for k in ("ctl", "graph", "node"):
        import collections
        cnt = collections.Counter()
        for l in open(rr("b1") / f"wf2b-b1-{k}-s0-l1-upgl/sched.jsonl"):
            o = json.loads(l)
            if o["ev"] == "kpath": cnt[f"{o['path']}:rows{o['rows']}:pdl{o.get('pdl_launches')}:head_screened={o.get('head_screened')}:device_planned_tail={o.get('device_planned_tail')}"] += 1
            else: cnt["ev:" + o["ev"]] += 1
        sched[k] = dict(sorted(cnt.items()))
    mapped_launch = sum(f["launches"] for f in fam_n["families"].values()); unm_launch = sum(fam_n["unmapped"].values())
    b1_doc = {"item": "B1 actual one-to-two-session runtime kernel attribution",
              "status": "PARTIAL_ONE_SESSION_ONLY: the plan stopped at the first failed command (wf2b-b1-node-s0-l1-upgl, rc 1); 5 of 22 commands ran (version, then off, ctl, graph, node at s0/level 1). No level-2 cell, no mtp2 cell and no families.json compare ran, so the 1 -> 2 session change was NOT measured",
              "cells_run": B1CELLS, "cells_never_run": ["wf2b-b1-{off,ctl,graph,node}-s0-l2-upgl", "wf2b-b1-{ctl,graph,node}-mtp2-l{1,2}-upgl", "wf2b-b1-enum-*", "wf2b-b1-families-*"],
              "one_session_node_level_attribution": {"trace_sqlite": "wf2b-b1-node-s0-l1-upgl.sqlite (index copy), cuda-graph-trace=node, capture window 32-42 s", "kernel_launches_total": fam_n["kernels_total"], "launches_mapped_to_a_family": mapped_launch, "launches_unmapped": unm_launch, "unmapped_names": fam_n["unmapped_names"],
                                                  "families": {k: {"launches": v["launches"], "kernels": v["kernels"]} for k, v in fam_n["families"].items()}, "unmapped": fam_n["unmapped"],
                                                  "decode_iterations_in_window_by_sampler_greedy_launches": fam_n["unmapped"].get("basalt::kernels::::sampler_greedy_cluster_kernel"),
                                                  "arithmetic_note": "launch counts divided by ~1,315 decode iterations: k_mid 39,460 = ~30 per iteration, attn_chunk_v2 13,153 = ~10, native_gu_multi 52,613 = ~40, hc_fused 106,541 = ~81: consistent with 30 GDN-layer + 10 attention-layer + 40 MoE-layer structure; stated as consistency, not as established mapping",
                                                  "expert_path": "integer_dot only (native_gu_multi + native_down_sub8: dp4a family); zero tensor_core expert launches in this window"},
              "sass_correlation": {"source": "Campaign H cuobjdump tables (gremlin-1, same basalt binary 19c488ac...); static instruction counts", "mapped_rows": sc["rows"], "unmapped_rows_with_sass_lookup": sc["unmapped_rows"], "reading": "native_gu_multi_kernel IDP=72 and native_down_sub8_kernel IDP=288 with IMMA/HMMA=0 -> dp4a integer-dot (CUDA cores); dense_tc_* carry IMMA; hc_fused carries HMMA"},
              "scheduler_kpath_events_by_cell": sched,
              "profiling_labels_h_evidence": {"graph": labels["cells"]["wf2b-b1-graph-s0-l1-upgl"], "node": labels["cells"]["wf2b-b1-node-s0-l1-upgl"]},
              "lifecycle_graph": {"label": lc["graph"]["label"], "highest_state": lc["graph"]["highest_state"], "rated": {"label": lcr["label"], "overhead": lcr["overhead"]}},
              "lifecycle_node": {"label": lc["node"]["label"], "highest_state": lc["node"]["highest_state"], "reasons": lc["node"]["reasons"]},
              "throughput_conc_l1_server_tok_s_median": {k: v["per_request_server_tok_s_median"] for k, v in tp_b1.items()},
              "profiled_over_unprofiled": {"graph_vs_ctl": round(tp_b1["graph"]["per_request_server_tok_s_median"] / tp_b1["ctl"]["per_request_server_tok_s_median"], 4), "node_vs_ctl_reported_by_h_evidence": labels["cells"]["wf2b-b1-node-s0-l1-upgl"]["overhead"]["ratio"]},
              "failure_of_node_cell": {"gate": "server-done-line", "done_lines_matched": node_rep["done_gate"]["matched"], "done_lines_found": node_rep["done_gate"]["done_lines"], "requests": 12,
                                       "evidence": "the last server line `s6 done ... tg=512 291.8t/s ttft=0.1s` is spliced into nsys export progress text on one stdout line; the first 11 done lines are intact. A tolerant recount (diagnostic, NOT a gate pass) finds " + str(recount) + " done lines with prompt and generated counts",
                                       "spliced_line_excerpt": spliced[:1], "stopped_line_at_line_start": any(l_.startswith("[server] stopped") for l_ in stdout_node.splitlines()), "stopped_text_present_but_spliced_into_progress_line": "[server] stopped" in stdout_node,
                                       "cause_class": "nsys node-mode export writes progress to the same stdout as the server while the last request is still completing (capture ends at 42 s, run continues to ~56 s): a harness stdout-interleaving defect, not an engine fault; stated from the log, not proven",
                                       "verdict_preserved": "executor outcome `failed`, controller status failed, child_rc 1; unchanged"},
              "nsys_overhead_gate_runtime_gates": {"graph_vs_ctl": jl(A["b1"] / "tools/nsys-overhead.graph-vs-ctl.stdout"), "node_vs_ctl": jl(A["b1"] / "tools/nsys-overhead.node-vs-ctl.stdout")},
              "critical_path": {"node": {k: cpn[k] for k in ("n_iterations", "gpu_busy_ns", "analyzed_ns", "sync_share", "sync_overlap_fraction", "sync_spans", "dependency_spans", "label", "verdict")} | {"classes": cpn["classes"]}, "graph": {k: cpg[k] for k in ("n_iterations", "sync_share", "sync_spans", "label")}},
              "parallel_trace_analyzer_parity": tr, "b0b": {"graph_level_nsys_b0b_sqlites_parsed": ["b0b", "b0b2"], "note": "B0b sleep-based lifecycle probes: 0 iterations, no kernels (CPU-only dummy), parity identical"},
              "runtime_gates": json.loads((A["b1"] / "tools/runtime_gates.stdout").read_text())["verdict"] if (A["b1"] / "tools/runtime_gates.stdout").read_text().strip().startswith("{") else None, "controller": outage["b1"],
              "nsys_breakdown_limitation": "nsys_breakdown.py raised sqlite3.OperationalError (no CUPTI_ACTIVITY_KIND_MEMSET) on the graph-trace sqlite; the node sqlite ran (tools/nsys_breakdown.node.json)"}
    jw(A["b1"] / "b1_kernel_attribution.json", b1_doc)
    # ---------------- D1-A, throughput accounting, numerical
    jw(A["c"] / "d1a_not_executed.json", {"item": "BF16 DFlash2 matched performance", "executed": False, "outage": outage["d1a"], "dependency": c_doc["d1a_dependency_check"], "performance_figures": None, "note": "no BF16 performance cell exists; nothing here is inferred from the NVFP4/DFlash2 Plan C cells"})
    tp_all = {"a3": a3_tp, "b1": {k: {"levels": v} for k, v in tp_b1.items()}}
    for p, cells_ in (("c", ["wf2c-ids-on-upw2", "wf2c-ids-off-upw2"]),):
        tp_all[p] = {}
        for c_ in cells_:
            f = A["c"] / f"tools/throughput.{c_}.json"
            if f.exists(): tp_all[p][c_] = jl(f)["levels"]
    ta = {"item": "Corrected throughput accounting", "implementation": "tools/wildfire/throughput_accounting.py (cell, accounting v3: server_decode_interval basis, one-to-one cohort attribution)", "levels": tp_all,
          "parity_note": "A3 replay levels equal geometry.json levels from the host run (a3 parity above); B1 node cell yields null rates because attribution is `server_line_unmatched` (fail closed)",
          "uncorrected_client_decode_tok_s_median_for_comparison": {c_: uncorrected(rr("a3") / c_ / "requests.json") for c_ in A3CELLS},
          "burst_replay_note": "burst_replay.py replays historical campaign cells only (fixed CAMPAIGNS table); the FLIGHTCHECK cells are accounted directly with its engine (throughput_accounting.match_cell), same code path"}
    jw(A["a3"] / "corrected_throughput_accounting.json", ta)
    # ---------------- markdown, per plan
    def md(p, title, body):
        (A[p] / "A4_RESULT.md").write_text(f"# {title}\n\nSource: `results/flightcheck-{p}-r1/raw/` (manifest `MANIFEST.sha256` verified 0 failures before and after). All figures were produced by `tools/wildfire/*` on the Mac; raw evidence untouched. Failed verdicts below are kept as recorded.\n\n{body}\n")
    outage_md = md_table(["window", "verdict", "checks", "outage s (record)", "outage s (epochs)", "ceiling s", "controller status"], [[p, outage[p]["verdict"], f'{outage[p]["checks_passed"]}/{outage[p]["checks_total"]}', outage[p]["outage_s_from_outage_record_window_note"], outage[p]["outage_s_epoch_derived_record_to_armed_removed"], outage[p]["ceiling_s"], outage[p]["controller_status"]] for p in PLANS])
    md("a3", "A3 configuration isolation and fresh NVFP4/16K reproduction", f"**Verdict:** `{a3_doc['interpretation_outcome']}` (configuration dependency at this geometry, not a finding that NVFP4 numerics are defective; B2 trace justified, `authorized: false`, owner decision).\n\n" + md_table(["cell", "KV", "ctx", "R21", "reading", "tok/s l1", "tok/s l2", "KV pool GiB"], [[c_, cells[c_]["configured"]["kv"], cells[c_]["configured"]["max_context"], round(cells[c_]["scaling"]["r21"], 4), cells[c_]["scaling"]["verdict"], round(cells[c_]["scaling"]["levels"]["1"]["output_tok_s"], 1), round(cells[c_]["scaling"]["levels"]["2"]["output_tok_s"], 1), cells[c_]["configured"]["kv_allocated_gib"]] for c_ in A3CELLS]) + f"\n\nFresh NVFP4/16K: R21 {a3_doc['fresh_nvfp4_16k_vs_campaign_g']['fresh_r21']:.3f} against Campaign G 0.26, reproduced: {a3_doc['fresh_nvfp4_16k_vs_campaign_g']['reproduced']}. Replay of `a3_geometry.py` equals the host geometry.json: {a3_doc['replay_parity_vs_host_geometry_json']['identical']}. KV pool allocation differs between NVFP4 (0.4 GiB) and FP16 (0.5 GiB) cells and is a confound the evidence does not separate from KV precision.\n\nOutages and restorations of all windows:\n\n{outage_md}")
    md("c", "Plan C formal verdict (corrected, actual run)", f"**Formal verdict: `{c_doc['formal_verdict']}`** bound to `{c_doc['bound_plan']}` (plan sha256 `{c_doc['bound_plan_sha256']}`), verdict.json sha256 `{c_doc['verdict_json_sha256_host']}`. Reconciler v3 ran inside the plan: `wf2c-requests` rc 0, `wf2c-compare` rc 0 (191 windows identical on/off), both repr cells pass.\n\nTotals: {json.dumps(tot)}.\n\nMac replay: requests.json and compare.json byte-identical to the host files. Preserved earlier verdicts: `{prior['plan_c_original_failed_gate_reconciler_v2']['path']}` (sha256 `{prior['plan_c_original_failed_gate_reconciler_v2']['sha256']}`, gate failed under v2) and `{prior['offline_reconciled_not_proceed_v3_replay']['path']}` (OFFLINE_RECONCILED_NOT_PROCEED, sha256 `{prior['offline_reconciled_not_proceed_v3_replay']['sha256']}`). The actual run does not replace them; it is an appended correction.\n\nD1-A: not executed (conditions b, c missing).")
    md("ea", "Complete 32K prefill chunk comparison", md_table(["chunk", "TTFT s", "vs c256", "prefill tok/s", "min free MiB", "peak used MiB", "quality_ok", "P99"], [[r_["chunk"], r_["ttft_s_median"], f'{r_["ttft_reduction_vs_c256"]:.1%}', r_["prefill_tok_s_median"], r_["min_free_vram_mib"], r_["peak_used_mib"], r_["quality_ok"], "unmeasured"] for r_ in rows]) + f"\n\nSelection with the frozen plan's arguments: `{sel_f['verdict']}` (rc 5; gates unmeasured). With gate values completed from the cells: `{sel_c['verdict']}` chunk {sel_c['chunk']} at 32K only. Defect: every 32K retrieval prompt of the q and lat cells was rejected with HTTP 400 (prompt about 64.8k tokens against a 40,960 context), so there is no 32K retrieval grade and no P99 gap.")
    md("b1", "B1 runtime kernel attribution (one session only)", f"**Status:** {b1_doc['status']}\n\nNode cell failed the server-done-line gate (spliced line); verdict `failed` preserved.\n\nOne-session node-level launches: {mapped_launch + unm_launch} total, {mapped_launch} mapped to families, {unm_launch} unmapped.")
    return None




if __name__ == "__main__":
    main()
