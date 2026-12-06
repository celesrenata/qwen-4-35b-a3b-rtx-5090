#!/usr/bin/env python3
"""FOXFIRE runtime evidence gates (CPU only; reads run artifacts, never starts an engine, a server or ssh).
The six GPU-only contracts of preflight.GPU_ONLY_CONTRACTS each get an explicit result: `pass`, `fail` (the evidence exists and contradicts the contract) or
`inconclusive` (the evidence is absent or cannot decide). The harness exit code, initialised CUDA kernels, `evidence_complete` (every FOXFIRE_MEASURE line present)
and the presence of report files are never a pass: only the contract's own artifact is.
  engine-log-lines       repr.json of `dflash2_repr_check.py serve-check`: verdict pass, one load line, the engine log named by the server under the cell's HOME
  proposal-log-in-serve  the same repr.json: >= 3 natural dflash2 windows AND >= 3 whose proposals the verifier consumed
  no-pool-residency      the same repr.json of a g02-dump cell: facts.residency.line_found (`every expert is resident`); a repr.json without the fact is inconclusive
  server-done-line       report.json / bench.json `done_gate`: every counted request has its `[server] sN done` line with equal prompt and generated counts
  ctx-allocation         bench.json: a request that used >= 85 % of the configured context completed with status 200 and no allocation failure in the server stderr
  nsys-overhead          traced vs untraced report.json of the same pattern, level and arm: server inter-token time within +10 % of the untraced reference
  runtime_gates.py plan --manifest FILE --plan ID --run-root DIR [--root DIR]   gates of one executed plan (run after the window, on the run root; the controller is not changed)
  runtime_gates.py nsys --traced REPORT --reference REPORT --pattern decode|conc|arrival --level N
Exit 0 every gate pass, 1 any fail, 3 no fail but some inconclusive, 2 usage."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE = "pass", "fail", "inconclusive", "not_applicable"
GATES = ("engine-log-lines", "proposal-log-in-serve", "no-pool-residency", "server-done-line", "ctx-allocation", "nsys-overhead")
CAMPAIGN_H_GATES = ("expert-residency-lines", "decode-overlap")   # only the cells of RESIDENCY_LINES_CELL_PREFIXES; the frozen Campaign G plans have none of them
MIN_WINDOWS = 3
CTX_PROOF_FRACTION = 0.85          # a request this close to the configured context proves the allocation; less proves only a lower bound
CTX_REQUIRED_FROM = 65536          # below this the allocation is not the risk (16K and 8K contexts ran in Campaign F); the gate is reported, not required
NSYS_LIMIT = 0.10
ALLOC_FAIL_RE = re.compile(r"out of memory|cudaErrorMemoryAllocation|CUDA_ERROR_OUT_OF_MEMORY|failed to allocate|cannot allocate", re.I)
# a failed gate of this kind invalidates the accounting of every later plan of the window (same server, same done-line parser): the window ends.
STOP_WINDOW_GATES = ("server-done-line",)
NO_POOL_CELL_PREFIXES = ("g02-dump",)
# FOXFIRE Stage C: cells that need the verifier's profile-filled VRAM expert tier (the captured first-draft cell) prove it from the engine log, not from --no-pool's message
RESIDENCY_LINES_CELL_PREFIXES = ("h03-first-draft",)
# a cell that runs the verifier (a dflash2 or mtp drafter with spec >= 2 under --serve) cannot carry these flags: token_path.cpp leaves the device residency table null
VERIFIER_INCOMPATIBLE_FLAGS = ("--no-capture", "--no-pool")


def _g(gate: str, result: str, reasons: list[str], **facts) -> dict:
    return {"gate": gate, "result": result, "reasons": reasons, **facts}


def gate_engine_log_lines(repr_doc: dict | None) -> dict:
    if repr_doc is None:
        return _g("engine-log-lines", INCONCLUSIVE, ["no serve-check result (repr.json): the engine-log evidence was not produced"])
    f = repr_doc.get("facts") or {}
    why = list(repr_doc.get("reasons") or [])
    if repr_doc.get("verdict") == "pass" and f.get("load_lines") == 1 and f.get("engine_log"):
        return _g("engine-log-lines", PASS, [], engine_log=f["engine_log"])
    if f.get("evidence_absent") and ("engine-log-name" in f["evidence_absent"] or "engine-log-file" in f["evidence_absent"]):
        return _g("engine-log-lines", INCONCLUSIVE, why or ["the engine log is absent"], evidence_absent=f["evidence_absent"])
    return _g("engine-log-lines", FAIL, why or [f"serve-check verdict {repr_doc.get('verdict')!r} with load_lines={f.get('load_lines')!r}"])


def gate_proposal_log(repr_doc: dict | None) -> dict:
    if repr_doc is None:
        return _g("proposal-log-in-serve", INCONCLUSIVE, ["no serve-check result (repr.json): the proposal evidence was not produced"])
    pf = (repr_doc.get("facts") or {}).get("proposals")
    if pf is None:
        return _g("proposal-log-in-serve", INCONCLUSIVE, ["no proposal log was read: initialisation and a first dispatch prove neither proposals nor verifier consumption"])
    why = []
    if pf.get("dflash2_windows", 0) < MIN_WINDOWS:
        why.append(f"{pf.get('dflash2_windows', 0)} natural dflash2 windows, at least {MIN_WINDOWS} required")
    if pf.get("verified", 0) < MIN_WINDOWS:
        why.append(f"{pf.get('verified', 0)} windows show verifier consumption (target_rows and accepted+1 committed), at least {MIN_WINDOWS} required")
    if pf.get("malformed"):
        why.append(f"{pf['malformed']} malformed proposal lines")
    return _g("proposal-log-in-serve", PASS if not why else FAIL, why, dflash2_windows=pf.get("dflash2_windows"), verified=pf.get("verified"))


def gate_no_pool_residency(repr_doc: dict | None) -> dict:
    if repr_doc is None:
        return _g("no-pool-residency", INCONCLUSIVE, ["no serve-check result (repr.json)"])
    res = (repr_doc.get("facts") or {}).get("residency")
    if res is None:
        return _g("no-pool-residency", INCONCLUSIVE, ["the serve-check recorded no residency fact: the cell is not a no-pool cell or the check predates the gate"])
    if res.get("line_found"):
        return _g("no-pool-residency", PASS, [])
    return _g("no-pool-residency", FAIL, ["no `every expert is resident` line: the --no-pool cell did not run with every expert resident"])


def check_diagnostic_flags(argv: list[str]) -> list[str]:
    """Problems with a server command's diagnostic flags (static, no artifact). `--no-capture` without `--no-pool` is refused by the engine (generate/token_path.cpp: the
    routed experts would silently contribute nothing); either flag with a drafter runs the verifier without its VRAM expert tier (the tier's table is filled only
    when graphs are captured with the pool on), and the engine stops with a message that blames VRAM. The relationship is kept: a cell may use --no-capture only with
    --no-pool and only without a drafter."""
    a = [str(x) for x in argv]
    why = []
    if "--no-capture" in a and "--no-pool" not in a:
        why.append("--no-capture without --no-pool: the engine refuses it (no CPU expert pool hook in the uncaptured token path)")
    drafter = _flag(a, "--drafter")
    spec = _flag(a, "--spec")
    uses_verifier = drafter in ("dflash2", "mtp") and not (spec is not None and spec.isdigit() and int(spec) < 2)
    bad = [f for f in VERIFIER_INCOMPATIBLE_FLAGS if f in a]
    if uses_verifier and bad:
        why.append(f"{' and '.join(bad)} with --drafter {drafter}: the verifier needs the profile-filled VRAM expert tier, which these flags leave null "
                   "(the engine then stops with `verify: needs the profile-filled VRAM expert tier`, whatever --expert-cache says)")
    return why
def gate_expert_residency_lines(engine_log: str | None) -> dict:
    """The corrected first-draft cell's residency proof from the engine log: `expert cache N slots`, `pre-filled N of N slots from the profile`, `100% VRAM resident`,
    the fill equal to the cache, and no `verify: needs the profile-filled VRAM expert tier` line."""
    if engine_log is None:
        return _g("expert-residency-lines", INCONCLUSIVE, ["the engine log is absent"])
    import dflash2_vram_budget as vb                      # sibling module (same directory)
    r = vb.residency_check(engine_log)
    if vb.ERR_RE.search(engine_log):
        return _g("expert-residency-lines", FAIL, ["the engine refused the verifier: no profile-filled VRAM expert tier"], **r["facts"])
    return _g("expert-residency-lines", PASS if r["pass"] else FAIL, [f"missing or unequal: {w}" for w in r["missing_or_unequal"]], **r["facts"])
OVERLAP_MIN = 0.80
def gate_decode_overlap(report: dict | None, minimum: float = OVERLAP_MIN) -> dict:
    """Campaign H concurrency cells: every burst of level >= 2 must have all its sessions decoding together for at least `minimum` of the union of their active intervals
    (agent_load.burst_metrics `overlap`: saturation window / union of [first token, end]). A burst without an overlap value (no saturation window: a session ended before the
    last first token) fails; level 1 is trivially overlapped and not counted."""
    if report is None:
        return _g("decode-overlap", INCONCLUSIVE, ["report.json is missing"])
    bursts = [b for b in report.get("bursts") or [] if (b.get("level") or 0) >= 2]
    if not bursts:
        return _g("decode-overlap", INCONCLUSIVE, ["no burst of level >= 2 in the report"])
    low = [(b["level"], b.get("overlap")) for b in bursts if b.get("overlap") is None or b["overlap"] < minimum]
    facts = {"minimum": minimum, "bursts": len(bursts), "lowest": min((b.get("overlap") if b.get("overlap") is not None else 0.0) for b in bursts)}
    if low:
        return _g("decode-overlap", FAIL, [f"level {lv}: overlap {ov if ov is not None else 'none'} < {minimum}: the sessions did not decode together, the level is not a concurrency measurement" for lv, ov in low], **facts)
    return _g("decode-overlap", PASS, [], **facts)
def gate_server_done_line(doc: dict | None) -> dict:
    if doc is None:
        return _g("server-done-line", INCONCLUSIVE, ["no report: the server accounting was not produced"])
    dg = doc.get("done_gate")
    if dg is None:
        return _g("server-done-line", INCONCLUSIVE, ["the report carries no done_gate: it predates the gate; per-request done_matched is not a verdict"])
    res = dg.get("result")
    if res == NOT_APPLICABLE:
        return _g("server-done-line", INCONCLUSIVE, dg.get("reasons") or ["no server was started by the cell"])
    return _g("server-done-line", res if res in (PASS, FAIL, INCONCLUSIVE) else INCONCLUSIVE, dg.get("reasons") or [], requests=dg.get("requests"))


def gate_ctx_allocation(bench: dict | None, context: int | None, server_stderr: str = "") -> dict:
    if bench is None or not context:
        return _g("ctx-allocation", INCONCLUSIVE, ["no bench.json or no configured context: the allocation was not observed"])
    if ALLOC_FAIL_RE.search(server_stderr or ""):
        return _g("ctx-allocation", FAIL, ["the server stderr reports an allocation failure"])
    recs = bench.get("requests") or []
    used = [(r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in recs if r.get("counts_valid") and r.get("status") == 200]
    if not used:
        bad = [r.get("id") for r in recs]
        return _g("ctx-allocation", FAIL if recs else INCONCLUSIVE,
                  [f"no request completed with usage and status 200 ({bad[:4]}): the server did not serve the configured context"] if recs else ["no request was made"])
    top = max(used)
    if top >= CTX_PROOF_FRACTION * context:
        return _g("ctx-allocation", PASS, [], proven_positions=top, context=context)
    return _g("ctx-allocation", INCONCLUSIVE, [f"the largest served request used {top} of {context} positions (< {CTX_PROOF_FRACTION:.0%}): the allocation is proven only to that lower bound"],
              proven_positions=top, context=context)


NSYS_PATTERNS = ("decode", "conc", "arrival")                  # agent_load --burst patterns; B1 (WILDFIRE II) and Campaign H run `conc`
CLEAN_FACTS = ("supervisor_exited", "group_empty", "port_free")
def _burst_rows(report: dict, pattern: str, level: int) -> list[dict]:
    return [b for b in report.get("bursts") or [] if b.get("pattern") == pattern and b.get("level") == level]
def _rates(report: dict, pattern: str, level: int) -> list[float]:
    coh = report.get("_cohort")
    if coh is not None:                                       # recomputed from the cell's own requests.json + server.stdout (match_cell), preferred
        return [r for b in _burst_rows(report, pattern, level) for r in coh["rates"].get(f"{pattern}:{level}:{b.get('burst')}", [])]
    return [r for b in _burst_rows(report, pattern, level) for r in b.get("server_decode_tok_s_per_request") or []]
def _cell_evidence(rep: dict, pattern: str, level: int, traced: bool) -> list[str]:
    """Why this cell's report cannot qualify an overhead measurement (empty = it can): the request cohort is complete and attributed to its own done lines, no foreign
    request reached the server, the server was this cell's (identity verified), it shut down cleanly, and (traced) the trace was exported."""
    why: list[str] = []
    if (rep.get("done_gate") or {}).get("result") != PASS:
        why.append("the server-done-line gate is not pass: its rates are not server accounting")
    rows = _burst_rows(rep, pattern, level)
    if not rows:
        return why + [f"no burst of pattern {pattern!r} level {level}"]
    if any(b.get("accounting_version", 0) < 3 or "attribution" not in b for b in rows):
        why.append("the bursts predate the corrected cohort attribution (accounting_version < 3: each burst was matched against the whole cell's done lines)")
    else:
        bad = sorted({f"{b.get('burst')}:{b['attribution']}" for b in rows if b["attribution"] != "exact"})
        if bad:
            why.append(f"burst attribution is not exact ({', '.join(bad)}): " + "; ".join(sorted({x for b in rows for x in b.get("attribution_reasons", [])}))[:300])
    short = [b.get("burst") for b in rows if b.get("requests") != level or b.get("done_matched") != level]
    if short:
        why.append(f"incomplete request execution: bursts {short} did not complete and match exactly {level} request(s)")
    if rep.get("repeats") is None or len(rows) != rep["repeats"]:
        why.append(f"{len(rows)} burst(s) of the cell, {rep.get('repeats')} planned: the cohort is not complete")
    sent = sum(b.get("requests") or 0 for b in rep.get("bursts") or [])
    coh = rep.get("_cohort") or {}
    if rep.get("done_lines") is None or rep["done_lines"] != sent:
        why.append(f"{rep.get('done_lines')} server done lines for {sent} requests: lines of requests this cell did not send (a stale server or foreign traffic)")
    if (rep.get("unmatched_done_lines") or coh.get("unmatched_done") or 0) > 0:
        why.append(f"{rep.get('unmatched_done_lines') or coh.get('unmatched_done')} done line(s) belong to no request of this cell")
    if coh.get("disagrees"):
        why.append("the report's burst rates differ from the rates recomputed from its own requests.json and server.stdout: " + "; ".join(coh["disagrees"][:3]))
    ident = rep.get("server_identity")
    if not ident:
        why.append("no server identity evidence: the report does not show that its requests reached this cell's server")
    elif not ident.get("identity_verified") or ident.get("identity_issues") or ident.get("refused"):
        why.append(f"the server identity was not verified: {ident.get('identity_issues') or ident.get('refused') or 'identity_verified is false'}")
    st = rep.get("server_stop")
    if not st:
        why.append("no server_stop record: a clean shutdown was not observed")
    else:
        cl = st.get("cleanup") or {}
        if not st.get("clean") or st.get("killed_after_grace") or st.get("escalation") in ("sigkill",) or any(cl.get(k) is not True for k in CLEAN_FACTS) or cl.get("gpu_released") is False:
            why.append(f"the server did not shut down cleanly (clean={st.get('clean')}, escalation={st.get('escalation')}, cleanup={cl})")
    if traced:
        pl = rep.get("profiler_lifecycle")
        if not pl:
            why.append("no profiler lifecycle evidence for the traced cell")
        else:
            miss = [x for x in ("requests_complete", "clean_shutdown", "export") if x not in (pl.get("states_reached") or [])]
            if miss:
                why.append(f"the trace lifecycle did not reach {miss}: " + "; ".join(str((pl.get("reasons") or {}).get(x)) for x in miss if (pl.get("reasons") or {}).get(x)))
    return why
def gate_nsys_overhead(traced: dict | None, reference: dict | None, pattern: str, level: int, limit: float = NSYS_LIMIT) -> dict:
    """Inter-token time = 1 / server decode rate per request (the `[server] sN done` rate, never client event spacing); medians over the requests of the same
    pattern and level (decode, conc or arrival), each read from its own burst cohort (throughput_accounting.match_cell). overhead = traced time / reference time - 1;
    pass when it is <= limit (10%). A measurement qualifies only when BOTH cells' evidence does (`_cell_evidence`): otherwise `inconclusive`, with the figure kept as
    `diagnostic_overhead` and never as a result. A cell whose requests reached a stale server or whose evidence belongs to another process cannot qualify."""
    if traced is None or reference is None:
        return _g("nsys-overhead", INCONCLUSIVE, ["the traced or the untraced reference report is missing"])
    if pattern not in NSYS_PATTERNS:
        return _g("nsys-overhead", INCONCLUSIVE, [f"unknown burst pattern {pattern!r} (decode, conc, arrival)"])
    t, r = _rates(traced, pattern, level), _rates(reference, pattern, level)
    if not t or not r:
        return _g("nsys-overhead", INCONCLUSIVE, [f"no per-request server rates at pattern {pattern!r} level {level} (traced {len(t)}, reference {len(r)})"])
    itl_t, itl_r = 1.0 / statistics.median(t), 1.0 / statistics.median(r)
    over = itl_t / itl_r - 1.0
    facts = {"traced_requests": len(t), "reference_requests": len(r), "pattern": pattern, "level": level, "limit": limit}
    why = [f"{name}: {w}" for name, rep, tr in (("traced", traced, True), ("reference", reference, False)) for w in _cell_evidence(rep, pattern, level, tr)]
    ids = [(x.get("server_identity") or {}).get("cell_id") for x in (traced, reference)]
    if ids[0] and ids[0] == ids[1]:
        why.append(f"traced and reference carry the same cell identity {ids[0]}: one process's evidence is presented as two cells")
    if why:
        return _g("nsys-overhead", INCONCLUSIVE, why, diagnostic_overhead=round(over, 4), **facts)
    if over <= limit:
        return _g("nsys-overhead", PASS, [], overhead=round(over, 4), **facts)
    return _g("nsys-overhead", FAIL, [f"tracing raised inter-token time by {over:.1%}, limit {limit:.0%}: trace-derived shares are not valid for the untraced path"], overhead=round(over, 4), **facts)
def _with_cohort(rep: dict | None, path: pathlib.Path) -> dict | None:
    """Attach the cohort recomputed from the cell's own requests.json and server.stdout next to the report (the canonical match, once per cell)."""
    if rep is None:
        return None
    req, so = path.parent / "requests.json", path.parent / "server.stdout"
    if not (req.is_file() and so.is_file()):
        return rep
    import throughput_accounting as ta
    recs = json.loads(req.read_text())
    done = ta.parse_done_lines(so.read_text(errors="replace"))
    cell = ta.match_cell(recs, done)
    rates, disagrees = {}, []
    for name, c in cell["cohorts"].items():
        rates[name] = [cell["matches"][k]["decode_tok_s"] for k in c["keys"] if k in cell["matches"]] if c["attribution"] == "exact" else []
    for b in rep.get("bursts") or []:
        name = f"{b.get('pattern')}:{b.get('level')}:{b.get('burst')}"
        mine, theirs = sorted(rates.get(name, [])), sorted(b.get("server_decode_tok_s_per_request") or [])
        if mine != theirs:
            disagrees.append(f"{name}: report {theirs} vs recomputed {mine}")
    return dict(rep, _cohort={"rates": rates, "unmatched_done": len(cell["unmatched_done"]), "disagrees": disagrees,
                              "attribution": {n: c["attribution"] for n, c in cell["cohorts"].items()}})
# ---------------------------------------------------------------- plan evaluation (the controller's hook)
def _load(path: pathlib.Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _wrapped(argv: list[str]) -> list[str]:
    """The command a baseline_harness `run ... --step ID ... -- CMD` wraps (the first `--`), else argv itself."""
    return argv[argv.index("--") + 1:] if "--" in argv and any(a.endswith("baseline_harness.py") for a in argv) else argv


def _flag(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def _sub(path: str, run_root: str) -> str:
    return path.replace("${FOXFIRE_RUN_ROOT}", run_root)


def plan_gates(spec: dict, run_root: str) -> list[dict]:
    """Each applicable gate of the plan's commands, from the artifacts the frozen commands write (paths read from the frozen argv). Commands that write none of the
    gate artifacts (loaders, version probes, CPU comparisons) contribute nothing, so plans of earlier campaigns have no gates."""
    out = []
    for c in spec.get("commands", []):
        argv = [str(a) for a in c["argv"]]
        w = _wrapped(argv)
        names = [pathlib.Path(a).name for a in w]
        tag = {"cell": c["id"]}
        if "dflash2_repr_check.py" in names and "serve-check" in w:
            j = _flag(w, "--json")
            doc = _load(pathlib.Path(_sub(j, run_root))) if j else None
            out += [{**gate_engine_log_lines(doc), **tag}, {**gate_proposal_log(doc), **tag}]
            if c["id"].startswith(NO_POOL_CELL_PREFIXES):
                out.append({**gate_no_pool_residency(doc), **tag})
            if c["id"].startswith(RESIDENCY_LINES_CELL_PREFIXES):
                log = (doc or {}).get("facts", {}).get("engine_log")
                try:
                    text = pathlib.Path(_sub(log, run_root)).read_text(errors="replace") if log else None
                except OSError:
                    text = None
                out.append({**gate_expert_residency_lines(text), **tag})
        elif "agent_load.py" in names:
            d = _flag(w, "--out")
            rep = _load(pathlib.Path(_sub(d, run_root)) / "report.json") if d else None
            out.append({**gate_server_done_line(rep), **tag})
            if _flag(w, "--burst") == "conc":
                out.append({**gate_decode_overlap(rep), **tag})
        elif "spec_bench_client.py" in names:
            o = _flag(w, "--out")
            p = pathlib.Path(_sub(o, run_root)) if o else None
            bench = _load(p) if p else None
            out.append({**gate_server_done_line(bench), **tag})
            ctx = _flag(w, "--max-context")
            ctx = int(ctx) if ctx and ctx.isdigit() else None
            err = ""
            if p is not None:
                try:
                    err = (p.parent / (p.stem + ".server.stderr")).read_text(errors="replace")
                except OSError:
                    pass
            g = gate_ctx_allocation(bench, ctx, err)
            g["required"] = bool(ctx and ctx >= CTX_REQUIRED_FROM)
            out.append({**g, **tag})
        if any(a == "${FOXFIRE_NSYS_BIN}" or pathlib.Path(a).name == "nsys" for a in argv):
            out.append({**_g("nsys-overhead", INCONCLUSIVE, ["pending: the untraced reference is a different plan (GL-A / GL-B) of another window; run `runtime_gates.py nsys` with both reports"],
                             pending_reference=True), **tag})
    return out


def verdict_of(gates: list[dict]) -> dict:
    """The plan's status effect: fail > inconclusive (required gates only) > pass. Pending-reference and not-required gates are reported, never blocking."""
    blocking = [g for g in gates if not g.get("pending_reference") and g.get("required", True)]
    failed = [g for g in blocking if g["result"] == FAIL]
    inconc = [g for g in blocking if g["result"] == INCONCLUSIVE]
    return {"result": FAIL if failed else (INCONCLUSIVE if inconc else PASS), "failed": [f"{g['gate']}@{g['cell']}" for g in failed],
            "inconclusive": [f"{g['gate']}@{g['cell']}" for g in inconc], "stop_window": any(g["gate"] in STOP_WINDOW_GATES for g in failed)}


def apply_to_record(spec: dict, run_root: str, rec: dict) -> dict:
    """What the gates do to one controller plan record. `evidence_complete` (every FOXFIRE_MEASURE line present) is replaced by `gate_failed` / `gate_inconclusive`
    when a required gate fails / cannot decide, and an unreadable artifact is `gate_inconclusive`, never a pass. Records of other statuses are returned unchanged.
    The controller does not call this (its identity is pinned by earlier campaigns' tests); `plan` and the report builder do."""
    if rec.get("status") != "evidence_complete":
        return rec
    try:
        gates = plan_gates(spec, run_root)
        v = verdict_of(gates)
    except Exception as e:                             # noqa: BLE001
        return {**rec, "status": "gate_inconclusive", "reason": f"runtime gates could not be evaluated: {type(e).__name__}: {e}"}
    rec = {**rec, "gates": gates, "gate_verdict": v}
    if v["result"] == FAIL:
        rec.update(status="gate_failed", reason="runtime gate failed: " + ", ".join(v["failed"]))
    elif v["result"] == INCONCLUSIVE:
        rec.update(status="gate_inconclusive", reason="runtime gate inconclusive: " + ", ".join(v["inconclusive"]))
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--manifest", required=True)
    p.add_argument("--plan", required=True)
    p.add_argument("--run-root", required=True)
    p.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parents[2]))
    n = sub.add_parser("nsys")
    n.add_argument("--traced", required=True)
    n.add_argument("--reference", required=True)
    n.add_argument("--pattern", required=True, choices=NSYS_PATTERNS)
    n.add_argument("--level", type=int, required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if a.cmd == "nsys":
        tp, rp = pathlib.Path(a.traced), pathlib.Path(a.reference)
        g = gate_nsys_overhead(_with_cohort(_load(tp), tp), _with_cohort(_load(rp), rp), a.pattern, a.level)
        print(json.dumps(g, indent=1, sort_keys=True))
        return {PASS: 0, FAIL: 1}.get(g["result"], 3)
    import yaml
    m = json.loads(pathlib.Path(a.manifest).read_text())
    plan = next((x for x in m["plans"] if x["experiment_id"] == a.plan), None)
    if plan is None:
        print(f"runtime_gates: no plan {a.plan!r} in the manifest", file=sys.stderr)
        return 2
    spec = yaml.safe_load((pathlib.Path(a.root) / plan["spec_path"]).read_text())
    gates = plan_gates(spec, a.run_root)
    v = verdict_of(gates)
    print(json.dumps({"plan": a.plan, "gates": gates, "verdict": v}, indent=1, sort_keys=True))
    return {PASS: 0, FAIL: 1}.get(v["result"], 3)


if __name__ == "__main__":
    sys.exit(main())
