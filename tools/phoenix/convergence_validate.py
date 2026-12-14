#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE evidence recorder (CPU only; reads the files a cell produced, runs nothing). breakout_validate.py's machinery unchanged (guard, gate, precondition, summary, engine identity, VRAM floor,
declared outputs, the generate / score / regress / parity checks) plus the kinds the CONVERGENCE cells add:
  breakout-occ     occupied-context bursts (occ_load.py): per level the common-saturation rates (tokens inside the interval all sessions decode in), per-session rates, fairness, TTFT, whole-request rate,
                   occupied prompt tokens (a cell whose prompts do not reach 85 % of the request FAILS: configured context is not occupied context), the active-session assertion (a level of N >= 2 needs a burst
                   in which N sessions decoded at the same time), output consistency across levels, kernel families of an attached node-level trace.
  breakout-pool    serve-mode allocation probe: per arm (N slots, N sessions active) the engine's allocation lines and the per-slot overhead.
  breakout-spec    MTP benches per arm: acceptance, committed tokens per window, drafter latency, committed tokens per window millisecond (the draft log), generated text hashes.
  breakout-e2e     the expert reference harness's JSON (schema, arms, dumps); the float64 comparison is a CPU step after the window.
  breakout-gputest, breakout-hc8   exit codes and output of a GPU test program / of the pack comparison.
  convergence_validate.py gate|guard|precondition|summary|...      breakout_validate.py's
  convergence_validate.py memgate --run-root R --plan-id P --gate-id G --cell C --min-free-mib N --sessions S      writes gates/G.verdict.json (`pass` or `not_promising`)
  convergence_validate.py outputs-compare --run-root R --a CELL --b CELL      per (level, burst, agent) whether the generated texts of two cells are identical (U7 against BATCH-A)
A recorded measurement is never a pass or a qualification; a failed test, a numerical difference or a configuration that does not fit is a MEASUREMENT of its cell. Missing or malformed evidence fails."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import breakout_validate as bv  # noqa: E402
import convergence_cells as cc  # noqa: E402
import dispatch_families as dfam  # noqa: E402
import gridlock_accounting as ga  # noqa: E402
import kv_measure  # noqa: E402
import parse_nsys as pn  # noqa: E402
import runtime_context as rctx  # noqa: E402
import stage1_validate as sv  # noqa: E402
Evidence = sv.Evidence
OCCUPIED_MIN = 0.85
PACKED_RE = re.compile(r"(seg|batch|window)", re.I)
def _cells() -> dict:
    d = dict(cc.cells())
    for n, gates in cc.MEMGATES.items():
        for layer, (gid, *_rest) in gates.items():
            d[gid] = {"id": gid, "kind": "breakout-memgate", "workload": {"layer": layer}, "outputs": []}
    return d
bv.CELLS = _cells()
def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None
def read_json(c: sv.Ctx, *parts: str):
    return sv.read_json(c.hashed(c.path(*parts)))
def read_text(c: sv.Ctx, *parts: str, optional: bool = False) -> str:
    try:
        return sv.read_text(c.hashed(c.path(*parts)))
    except Evidence:
        if optional:
            return ""
        raise
# ---------------------------------------------------------------------------------------------------------------------------- occupied-context bursts
def level_record(a: dict, rows: list[dict], level: int, repeats: int, target: int, problems: list[str], max_new: int = 512) -> dict:
    lv = (a["patterns"].get("conc") or {}).get(level) or {}
    cs = lv.get("common_saturation") or {"bursts": []}
    good = [b for b in cs["bursts"] if not b["incomplete"]]
    ok = [r for r in rows if r.get("ok")]
    prompts = [r["prompt_tokens"] for r in ok if r.get("prompt_tokens")]
    occupied = [r["prompt_tokens"] + r["completion_tokens"] for r in ok if r.get("prompt_tokens") and r.get("completion_tokens") is not None]
    ttft_client = [r["stamps"][0] - r["t_submit"] for r in ok if r.get("stamps")]
    rec = {"sessions": level, "requests": len(rows), "completed": len(ok), "expected": level * repeats, "occupied_prompt_tokens": [min(prompts), med(prompts), max(prompts)] if prompts else None,
           "occupied_context_tokens_max": max(occupied) if occupied else None, "target_context": target,
           "aggregate_decode_tok_s": cs.get("aggregate_tok_s_median"), "aggregate_basis": "common saturation interval (tokens generated while every session decodes)",
           "per_session_decode_tok_s_median": cs.get("per_session_tok_s_median"), "fairness_jain_median": cs.get("fairness_jain_median"),
           "canonical_aggregate_tok_s": (lv.get("canonical") or {}).get("aggregate_tok_s_median"),
           "whole_request_tok_s": ((lv.get("all") or {}).get("whole_request_wall") or {}).get("tok_s"), "server_decode_union_tok_s_historical": ((lv.get("all") or {}).get("server_decode_union") or {}).get("tok_s"),
           "ttft_server_s_median": med([b.get("ttft_s_median") for b in good]), "ttft_server_s_max": max([b["ttft_s_max"] for b in good if b.get("ttft_s_max") is not None], default=None),
           "ttft_client_s_median": med(ttft_client), "ttft_client_s_max": max(ttft_client) if ttft_client else None,
           "bursts_with_common_interval": [len(good), len(cs["bursts"])], "tokens_outside_interval_total": cs.get("tokens_outside_interval_total"),
           "per_burst": [{"window_s": b["window_s"], "aggregate_tok_s": b.get("aggregate_tok_s"), "per_session_tok_s": [round(x["tok_s_in_interval"], 1) for x in b["per_session"]]} for b in good]}
    if len(ok) < level * repeats:
        problems.append(f"level {level}: {len(ok)} of {level * repeats} requests completed (a server that does not fit or a session that failed: evidence incomplete)")
    if level >= 2 and not good and len(ok) >= level * repeats:
        problems.append(f"level {level}: no burst had all {level} sessions decoding at the same time: the active session count is not demonstrated")
    if prompts and min(prompts) < OCCUPIED_MIN * (target - max_new - 40):
        problems.append(f"level {level}: the smallest prompt holds {min(prompts)} tokens, below {int(OCCUPIED_MIN * 100)} % of the {target - max_new - 40} requested: the context is configured, not occupied")
    return rec
def consistency(rows: list[dict]) -> dict:
    """The same agent index sends the same prompt at every level and burst: its generated text must not depend on how many other sessions run (greedy). Distinct hashes per agent."""
    by: dict = {}
    for r in rows:
        if r.get("ok"):
            by.setdefault(r["agent"], {}).setdefault(r["text_sha256"], []).append([r["level"], r["burst"]])
    return {str(a): {"distinct_texts": len(h), "groups": [{"sha256": k[:12], "at_level_burst": v} for k, v in h.items()]} for a, h in sorted(by.items())}
def trace_record(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    f = [o for o in cell["outputs"] if o.endswith(".sqlite")]
    if not f:
        problems.append("a traced cell declares no sqlite export")
        return
    p = bv.run_path(c.run_root, f[0])
    try:
        c.hashed(p)
        fam = dfam.enumerate_trace(pn.load(p))
    except (Evidence, rctx.ContextError, Exception) as e:                    # noqa: BLE001 - an unreadable export is missing evidence
        problems.append(f"nsys export {pathlib.Path(p).name}: {e}")
        return
    names = {k: n for v in fam["families"].values() for k, n in v["kernels"].items()}
    seg = sorted(k for k in names if re.search(r"_seg\b|seg_|segment", k))
    packed_families = {n: v["launches"] for n, v in fam["families"].items() if n in ("attention_prelude/segment_prelude", "gdn_mid_layer/seg_split_recurrence")}
    measured["kernel_families"] = fam
    measured["packed_kernels_seen"] = {"segment_table_kernel_names": seg[:20], "launches_by_kernel": {k: names[k] for k in seg[:20]}, "segment_families_launches": packed_families}
    measured["packed_kernel_reading"] = ("segment-table (packed) kernels launched in the captured window" if seg or packed_families else "no segment-table kernel name in the captured window: packed execution is NOT shown by this trace")
    if not fam["kernels_total"]:
        problems.append("the trace holds no kernel launches")
    try:
        rep = sv.read_json(c.hashed(c.path("report.json")))
        measured["profiler_lifecycle"] = rep.get("profiler_lifecycle")
    except (Evidence, rctx.ContextError):
        measured["profiler_lifecycle"] = None
def check_occ(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    bo = cell["breakout"]
    reqs = sv.read_json(c.hashed(c.path("requests.json")))
    server = read_text(c, "server.stdout")
    err = read_text(c, "server.stderr", optional=True)
    a = ga.analyze_cell(reqs, server)
    rows_out = sv.read_json(c.hashed(c.path("outputs.json")))
    tgt = sv.read_json(c.hashed(c.path("target.json")))
    measured.update(target=tgt, kv=bo["kv"], configured_context=bo["ctx"], spec=bo["spec"], max_running=bo["max_running"], server_lines=a["server_lines"], matched_server_lines=a["matched"], flag_counts=a["flag_counts"],
                    note_flag="numerator_outside_interval stays set on every request (hidden reasoning tokens precede the first streamed event); the rates below do not use that numerator: they count only tokens generated inside the common saturation interval")
    measured["levels"] = {str(L): level_record(a, [r for r in reqs if r.get("level") == L], L, bo["repeats"], bo["target_context"], problems, bo.get("max_new", 512)) for L in bo["levels"]}
    measured["output_consistency_by_agent"] = consistency(rows_out)
    measured["outputs"] = [{k: r[k] for k in ("level", "burst", "agent", "prompt_tokens", "completion_tokens", "text_sha256")} for r in rows_out]
    measured["engine_residency_lines"] = [ln.strip()[:200] for ln in (server + "\n" + err).splitlines() if bv.LOAN_RE.search(ln) or bv.RESIDENCY_RE.search(ln)][:16]
    measured["kv_alloc"] = kv_measure.parse_alloc_log(err)
    if a["matched"] < len([r for r in reqs if r.get("ok")]):
        measured["warning"] = "some requests have no matched server done line: their sessions are listed incomplete in the common-saturation block"
    if bo["nsys"]:
        trace_record(c, cell, measured, problems)
def check_pool(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    bo = cell["breakout"]
    runs = read_json(c, "runs.json")
    pts = []
    for name in bo["arms"]:
        cmd = (runs.get("commands") or {}).get(name)
        if cmd is None:
            problems.append(f"arm {name} did not run")
            continue
        reqs = sv.read_json(c.hashed(c.path(name, "requests.json")))
        err = read_text(c, name, "server.stderr", optional=True)
        argv = cmd["argv"]
        slots = int(argv[argv.index("--max-running") + 1]) if "--max-running" in argv else None
        ok = [r for r in reqs if r.get("ok")]
        alloc = kv_measure.parse_alloc_log(err)
        a = ga.analyze_cell(reqs, read_text(c, name, "server.stdout"))
        lv = (a["patterns"].get("conc") or {}).get(slots) or {}
        good = [b for b in (lv.get("common_saturation") or {"bursts": []})["bursts"] if not b["incomplete"]]
        if cmd.get("returncode") != 0:
            problems.append(f"arm {name}: the client exited {cmd.get('returncode')}")
        if slots and slots >= 2 and not good:
            problems.append(f"arm {name}: {slots} sessions were not shown decoding at the same time (the requested active count is not asserted)")
        pts.append({"arm": name, "max_running": slots, "sessions_completed": len(ok), "simultaneous_decode_shown": bool(good), "main_bytes": alloc.get("main_bytes"), "draft_bytes": alloc.get("draft_bytes"),
                    "verify_bytes": alloc.get("verify_bytes"), "expert_cache_slots": alloc.get("expert_cache_slots"), "expert_cache_bytes": alloc.get("expert_cache_bytes"),
                    "alloc_lines": [ln.strip()[:220] for ln in err.splitlines() if bv.ALLOC_RE.search(ln)][:24]})
    measured["points"] = pts
    one = next((p for p in pts if p["max_running"] == 1), None)
    per = {}
    for p in pts:
        if one and p["max_running"] and p["max_running"] > 1:
            per[f"slots{p['max_running']}"] = {k: (None if p[k] is None or one[k] is None else (p[k] - one[k]) / (p["max_running"] - 1)) for k in ("main_bytes", "draft_bytes", "verify_bytes", "expert_cache_bytes")}
    measured["per_slot_overhead_bytes"] = per or "no 1-slot arm or no larger arm: nothing is inferred"
    measured["indexer"] = bo["indexer"]
    measured["reading"] = "serve mode: the allocation of N configured slots with N sessions simultaneously active; fixed = the 1-slot allocation, marginal = (N-slot - 1-slot) / (N-1); free-VRAM samples are the cell's own"
# ---------------------------------------------------------------------------------------------------------------------------- MTP benches
W_LINE = re.compile(r"^W (\d+) (\d+) (\d) ([\d.]+) ([\d.]+) ([\d.]+)", re.M)
def draft_metrics(text: str) -> dict:
    w = [(int(m[1]), int(m[2]), float(m[4]), float(m[5]), float(m[6])) for m in W_LINE.finditer(text)]
    if not w:
        return {"windows": 0}
    offered, accepted = sum(t - 1 for t, *_ in w), sum(a for _, a, *_ in w)
    committed = accepted + len(w)
    ms = sum(p + wn + po for *_, p, wn, po in w)
    return {"windows": len(w), "drafts_offered": offered, "drafts_accepted": accepted, "natural_acceptance": accepted / offered if offered else None, "committed_tokens": committed,
            "committed_per_window": committed / len(w), "drafter_ms_mean": sum(p for *_, p, _, _ in w) / len(w), "verify_ms_mean": sum(wn for *_, wn, _ in w) / len(w), "post_ms_mean": sum(po for *_, po in w) / len(w),
            "window_ms_total": ms, "committed_tokens_per_window_ms": committed / ms if ms else None, "width_hist": {str(t): sum(1 for x in w if x[0] == t) for t in sorted({x[0] for x in w})}}
def check_spec(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    bo = cell["breakout"]
    runs = read_json(c, "runs.json")
    arms = {}
    for i, name in enumerate(bo["arms"]):
        sub = () if i == 0 else (name,)
        try:
            doc = sv.read_json(c.hashed(c.path(*sub, "bench.json")))
            dl = read_text(c, f"{name}.draft.log")
        except (Evidence, rctx.ContextError) as e:
            problems.append(f"arm {name}: {e}")
            continue
        reqs = doc.get("requests") or []
        bad = [r.get("id") for r in reqs if not r.get("counts_valid")]
        if bad:
            problems.append(f"arm {name}: invalid counts for {bad}")
        done = [r.get("done") for r in reqs if r.get("done")]
        m = draft_metrics(dl)
        if not m["windows"]:
            problems.append(f"arm {name}: the draft log holds no window line (no speculation observed)")
        arms[name] = dict(m, requests=len(reqs), completion_tokens=sum(r.get("completion_tokens") or 0 for r in reqs), decode_tok_s_server_median=med([r.get("engine_decode_tok_s") for r in reqs]),
                          done_gate=doc.get("done_gate", {}).get("result"), texts={r["id"]: __import__("hashlib").sha256((r.get("completion_text") or "").encode()).hexdigest() for r in reqs if "id" in r},
                          prompt_tokens=[r.get("prompt_tokens") for r in reqs])
    measured["arms"] = arms
    measured["commands"] = {k: v.get("returncode") for k, v in (runs.get("commands") or {}).items()}
    base = bo["base_arm"]
    if base in arms:
        measured["text_identical_to_base"] = {n: (a["texts"] == arms[base]["texts"]) for n, a in arms.items() if n != base}
    measured["basis"] = ("window_ms_total is the sum of the three phases of every `W` line of the engine's draft log (drafter and lookup preparation, verifier run, commit and next draft): the engine's own timers, so "
                         "committed_tokens_per_window_ms is committed tokens per measured window millisecond, not per nvidia-smi or kernel-busy millisecond")
# ---------------------------------------------------------------------------------------------------------------------------- bench, e2e, gpu test, hc8
def exec_doc(c: sv.Ctx, problems: list[str]) -> dict | None:
    try:
        d = read_json(c, "runs.json")
        return (d.get("commands") or {}).get("exec")
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return None
def check_gputest(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    e = exec_doc(c, problems)
    if e is None:
        return
    out = read_text(c, "exec.stdout")
    err = read_text(c, "exec.stderr")
    rc = e.get("returncode")
    measured.update(test=cell["breakout"]["test"], args=cell["breakout"]["args"], returncode=rc, stdout_tail=out.splitlines()[-12:], stderr_tail=err.splitlines()[-6:],
                    result={0: "PASSED", 77: "SKIPPED (the test did not run: not evidence of a pass)"}.get(rc, f"FAILED (exit {rc})"))
    if rc is None:
        problems.append("the test program could not be started")
def check_hc8(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    e = exec_doc(c, problems)
    if e is None:
        return
    rc = e.get("returncode")
    if rc not in (0, 1):
        problems.append(f"hc8_verify exited {rc} (unreadable input)")
        return
    doc = read_json(c, "hc8_verify.json")
    measured.update(returncode=rc, claim_drafter_only=doc.get("claim_drafter_only"), sections={k: v["identical_by_header_digest"] for k, v in doc.get("sections", {}).items()},
                    hc8=doc.get("hc8"), reading=("drafter-only change established target-side (every non-MTP section identical by digest, hc8 differs only in the MTP block)" if doc.get("claim_drafter_only")
                                                  else "the drafter-only claim is NOT established: see the sections and the hc8 blocks"))
def check_e2e(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    import expert_e2e.results as r  # noqa: E402
    runs = read_json(c, "runs.json")
    rc = ((runs.get("commands") or {}).get("bench") or {}).get("returncode")
    measured["bench_returncode"] = rc
    if rc != 0:
        problems.append(f"the expert harness exited {rc}")
    doc = read_json(c, "expert_e2e.json")
    errs = r.validate_result(doc)
    if errs:
        problems.append("expert_e2e.json does not validate: " + "; ".join(errs[:3]))
    cases = doc.get("cases") or []
    measured.update(layer=doc.get("layer"), gpu=doc.get("gpu"), cases=[c_["label"] for c_ in cases], arms_per_case={c_["label"]: sorted(c_["arms"]) for c_ in cases},
                    latency_us_median=r.latency_table(doc) if not errs else None)
    missing = [(c_["label"], a) for c_ in cases for a in ("2", "3") if a not in c_["arms"]]
    if missing:
        problems.append(f"arms 2 (INT8 MMQ) and 3 (native NVFP4) are missing in {missing[:4]}")
    dumps = [c_["arms"][a].get("output") for c_ in cases for a in c_["arms"]]
    miss = [f for f in dumps if f and not pathlib.Path(c.path(f)).is_file()]
    if miss:
        problems.append(f"output dumps missing: {miss[:3]}")
    measured["reading"] = "latency and arm availability only: the float64 comparison of every arm's dumped output (convergence_e2e_report.py) runs after the window on the Gremlins"
def check_retrieval(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    bo = cell["breakout"]
    d = read_json(c, "retrieval.json")
    rows = d.get("rows") or []
    measured.update(indexer=bo["indexer"], target_context=bo["target_context"], configured_context=bo["ctx"], depths=[r["depth_percent"] for r in rows],
                    retrieved={str(r["depth_percent"]): r["retrieved"] for r in rows}, prompt_tokens={str(r["depth_percent"]): r["prompt_tokens"] for r in rows},
                    completion_tokens={str(r["depth_percent"]): r["completion_tokens"] for r in rows}, ttft_s={str(r["depth_percent"]): r["ttft_s"] for r in rows},
                    answers={str(r["depth_percent"]): r["text_head"][:80] for r in rows}, retrieved_count=sum(1 for r in rows if r["retrieved"]))
    done = [r for r in rows if r["ok"]]
    measured["levels"] = {"1": {"completed": len(done), "expected": 3}}
    if len(rows) != 3 or len(done) != 3:
        problems.append(f"{len(done)} of 3 depths completed a request (a prompt that does not fit or a failed request is incomplete evidence)")
    if done and min(r["prompt_tokens"] for r in done) < 0.85 * (bo["target_context"] - 512):
        problems.append("a prompt holds fewer than 85 % of the requested tokens: the context is configured, not occupied")
    measured["reading"] = "retrieval is a measurement: a missed needle is a recorded result, never a harness failure; the FP32 and FP8 cells of one context and one engine binary are the matched pair"
CHECKS = {"breakout-retrieval": check_retrieval, "breakout-occ": check_occ, "breakout-pool": check_pool, "breakout-spec": check_spec, "breakout-gputest": check_gputest, "breakout-hc8": check_hc8, "breakout-e2e": check_e2e}
bv.CHECKS.update(CHECKS)
# the parity check of BK / BF engines: the upstream summary line (batch check: N windows compared, M differ, U not repeatable alone, C differ in the control pass: FAILED|PASSED)
_PARITY = bv.CHECKS["breakout-parity"]
SUMMARY = re.compile(r"batch check: (\d+) windows compared, (\d+) differ, (\d+) not repeatable alone, (\d+) differ in the control pass: (FAILED|PASSED)")
def check_parity(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    _PARITY(c, cell, measured, problems)
    doc = bv.read_runs(c, [])
    if not doc:
        return
    r = doc["runs"][0]
    text = sv.read_text(c.hashed(c.path(r["stdout"]))) + "\n" + sv.read_text(c.hashed(c.path(r["stderr"])))
    ms = SUMMARY.findall(text)
    if not ms:
        measured["summary"] = None
        problems.append("the engine printed no upstream batch-check summary (`... not repeatable alone, ... differ in the control pass`): the cell needs a BK or BF engine")
        return
    n, d, u, ctl, verdict = ms[-1]
    problems[:] = [p for p in problems if not p.startswith("the cell's command exited 1")]       # the engine exits 1 when windows differ: that is the measurement this cell exists to take
    s_ = {"windows": int(n), "differ": int(d), "not_repeatable_alone": int(u), "differ_in_control_pass": int(ctl), "engine_verdict": verdict}
    measured["summary"] = s_
    if s_["not_repeatable_alone"]:
        reading = "a window is not repeatable alone: the comparison with the batch cannot discriminate (state carried or nondeterminism), whatever `differ` says"
    elif s_["differ_in_control_pass"]:
        reading = "windows differ in the control pass only: a late commit or other state landing between runs (the PR #1838 lifecycle); compare the same cell on BK and BF"
    elif s_["differ"]:
        reading = "windows repeat alone and in the control pass but the batch differs from the solo window: a real batch-kernel difference of this path"
    else:
        reading = "every window identical alone, in company and in the control pass"
    measured["check_reading"] = reading
bv.CHECKS["breakout-parity"] = check_parity
# ---------------------------------------------------------------------------------------------------------------------------- commands
def memgate(a) -> int:
    gid = a.gate_id
    probs: list[str] = []
    basis: dict = {}
    try:
        d = sv.read_json(pathlib.Path(a.run_root) / "gates" / f"{a.cell}.verdict.json")
        m = d.get("measured") or {}
        free = (m.get("vram") or {}).get("min_free_mib")
        done = max((int(k) for k, v in (m.get("levels") or {}).items() if v.get("completed", 0) >= v.get("expected", 1)), default=0)
        basis = {"cell": a.cell, "verdict": d.get("verdict"), "problems": d.get("problems"), "min_free_mib": free, "largest_complete_level": done, "required_sessions": a.sessions, "required_min_free_mib": a.min_free_mib}
        if d.get("verdict") not in sv.OK_VERDICTS or d.get("problems"):
            probs.append(f"{a.cell} has verdict {d.get('verdict')!r} with problems")
        elif free is None or free < a.min_free_mib:
            probs.append(f"minimum free VRAM {free} MiB is below {a.min_free_mib} MiB")
        elif done < a.sessions:
            probs.append(f"only {done} of {a.sessions} sessions completed")
    except (OSError, ValueError, Evidence) as e:
        probs.append(f"{a.cell} has no readable verdict: {type(e).__name__}: {e}")
    verdict = "pass" if not probs else "not_promising"
    out = {"schema": bv.SCHEMA, "cell": gid, "plan_id": a.plan_id, "run_root": str(a.run_root), "kind": "record", "verdict": verdict, "threshold": None, "problems": [] if verdict == "pass" else probs,
           "measured": basis, "reading": f"the cells that require {gid} run only on `pass`: the named cell left the memory"}
    sv.write_verdict(a.run_root, out)
    print(json.dumps({"cell": gid, "verdict": verdict, "basis": basis}, sort_keys=True))
    return 0
def outputs_compare(a) -> int:
    rows = {}
    for tag, cell in (("a", a.a), ("b", a.b)):
        d = sv.read_json(pathlib.Path(a.run_root) / cell / "outputs.json")
        rows[tag] = {(r["level"], r["burst"], r["agent"]): r for r in d}
    keys = sorted(set(rows["a"]) & set(rows["b"]))
    same = [k for k in keys if rows["a"][k]["text_sha256"] == rows["b"][k]["text_sha256"] and rows["a"][k]["prompt_tokens"] == rows["b"][k]["prompt_tokens"]]
    first = {}
    for k in keys:
        if k not in same:
            ta, tb = rows["a"][k]["text_head"], rows["b"][k]["text_head"]
            first[f"L{k[0]}b{k[1]}a{k[2]}"] = next((i for i in range(min(len(ta), len(tb))) if ta[i] != tb[i]), min(len(ta), len(tb)))
    print(json.dumps({"a": a.a, "b": a.b, "compared": len(keys), "identical": len(same), "differing": [f"L{k[0]}b{k[1]}a{k[2]}" for k in keys if k not in same], "first_differing_char_in_head": first}, sort_keys=True))
    return 0
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("memgate", "outputs-compare"):
        ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        sub = ap.add_subparsers(dest="cmd", required=True)
        m = sub.add_parser("memgate")
        for f in ("run-root", "plan-id", "cell"):
            m.add_argument("--" + f, required=True)
        m.add_argument("--gate-id", default="CV-GL-mem128")
        m.add_argument("--min-free-mib", type=int, required=True)
        m.add_argument("--sessions", type=int, required=True)
        o = sub.add_parser("outputs-compare")
        for f in ("run-root", "a", "b"):
            o.add_argument("--" + f, required=True)
        a = ap.parse_args(argv)
        return memgate(a) if a.cmd == "memgate" else outputs_compare(a)
    return bv.main(argv)
if __name__ == "__main__":
    sys.exit(main())
