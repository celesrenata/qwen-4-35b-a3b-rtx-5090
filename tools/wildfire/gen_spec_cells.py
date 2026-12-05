#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/spec-cells.json and the short-answer ids files: the speculation EOS and depth cells (FEAT-004; data only,
nothing here runs an engine or a server).
  gen_spec_cells.py [--check]    write, or with --check exit 1 when a committed file differs
Engine UP (91d60ed1, FEAT-001: no repin, no UP2) is the primary engine; the control A appears in a few reference-only 8K cells. Pack R0 (the MTP
drafter; DFlash 2 and the R0D pack belong to FEAT-003's cells). Every MTP cell passes --drafter mtp explicitly.
Flags (work/upstream/basalt cli/options.cpp normalize_speculation_options, decode.cpp:226):
  --spec S              the verifier width. With prompt lookup on (the default, --suffix-draft 3) and --mtp-max-t unset: MTP windows up to S, lookup windows up
                        to min(S + 2, 8). With --suffix-draft 0: windows up to S.
  --mtp-max-t M         MTP windows capped at M (S_mtp = min(M, S)); an explicit M disables the +2 widening, so with --spec 8 lookup windows may be up to 8 wide
                        while the MTP's own windows are at most M. M = 1 leaves the drafter running every round (not a true no-speculation arm).
  serve --spec 0|1      the only true no-speculation arm (no drafter loaded).
Arms (generate, 8K): d{S}/d{S}nl for S in 2,3,4,6,8 (lookup on / off); t{M}l = --spec 8 --mtp-max-t M with lookup on, M in 1,2,3,4,6; t1nl = O-02's
  --spec 2 --suffix-draft 0 --mtp-max-t 1. Every class (coding, structured, reasoning, tools, conversation) gets all 16 arms at a fixed length
(--max-new 256, greedy); EOS-natural cells (--eos-ids, --max-new = the prompt's reserve) for d2, d2nl, d8; forced-EOS construction from the two short
answer prompts of results/firstlight/prompts.json (greedy_short stops by itself: O-02 server end=stop at 54 tokens on the control).
Server cells: EOS depth cells (scenario eos at spec 2/4/8, lookup on/off, and --spec 8 --mtp-max-t 1 where every window is a lookup window) against a
--spec 0 reference, spec-rejection at 4 and 8, and the long-context comparisons at 8K, 32K and 128K (scenario seq-short-then-long, --long-tokens N
--max-tokens 256) for arms s0, d2, d2nl, d4, d8, d8nl, each against a same-engine fresh-server --spec 0 reference.
Allocation: the 128K cells (and every context) are gated by `fit_check`: the measured linear fits of Campaign O (docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md
section 6, engine A) and the engine-derived model tools/quantize/kv_alloc.py against the 10,046 MiB free at zero context of Campaign R (1,024 MiB reserve
kept). A context that does not fit is recorded under `not_fitting` with its numbers and gets no cell. These are control-engine numbers: the UP
allocation is unmeasured (the cells record load VRAM).
est_s/worst_s are ASSUMPTIONS from the O-01/O-02 step walls (nothing was run): generate cells reuse gen_dflash2_cells.bounds, serve cells the
FEAT-002 constants (load 45 s, exit 15 s, 5 s per request) with the prefill at no less than 1,000 tokens/s."""
import argparse
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT))
import gen_dflash2_cells as g2  # noqa: E402
import gen_server_cells as gs  # noqa: E402
import prepare_prompts_v2 as pv2  # noqa: E402
from server_regress.workload import hash_ids, spec_config_from_argv  # noqa: E402
from tools.quantize import kv_alloc as ka  # noqa: E402
OD2 = g2.OD2
OUT = OD2 / "spec-cells.json"
PACK = "${FOXFIRE_PACK}"
PROFILE = g2.PROFILE
EOS_IDS = "248046,248044"
MAX_NEW = 256
MIB = 1 << 20
FREE_MIB = 10046             # Campaign R: free at zero context, fp16 whole-card fit, 1,024 MiB reserve kept (docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 6)
RESERVE_MIB = 1024
# measured Campaign O fits (engine A, main + draft): fixed bytes and bytes per position
MEASURED = {"fp16": (73_574_656 + 3_488, 22_030 + 2_177), "nvfp4": (73_575_424 + 3_552, 7_310 + 705)}
SHORT_ANSWERS = {"greedy_short": "short_answer_greedy_short.txt", "json_structured": "short_answer_json_structured.txt"}
# arm -> (spec, prompt lookup, mtp_max_t or None)
ARMS = {}
for _s in (2, 3, 4, 6, 8):
    ARMS[f"d{_s}"] = (_s, True, None)
    ARMS[f"d{_s}nl"] = (_s, False, None)
for _m in (1, 2, 3, 4, 6):
    ARMS[f"t{_m}l"] = (8, True, _m)
ARMS["t1nl"] = (2, False, 1)
NATURAL_ARMS = ("d2", "d2nl", "d8")
FORCED_ARMS = ("d2", "d2nl", "d4", "d8", "d8nl")
A_ARMS = ("d2", "d2nl", "t1nl", "d4", "d8")
EOS_SERVER_ARMS = (("s2", 2, True, None), ("s2nl", 2, False, None), ("s4", 4, True, None), ("s4nl", 4, False, None), ("s8", 8, True, None), ("s8nl", 8, False, None),
                   ("s8t1", 8, True, 1))
LONG_ARMS = (("s0", 0, True, None), ("d2", 2, True, None), ("d2nl", 2, False, None), ("d4", 4, True, None), ("d8", 8, True, None), ("d8nl", 8, False, None))
LONG_CTX = {"8K": (8192, 7680, "fp16"), "32K": (32768, 31744, "fp16"), "128K": (131072, 129024, "nvfp4")}      # label -> (--max-context, --long-tokens, --kv)
SERVER_BATCH = 2
def verify_width(spec, lookup, mtp_max_t):
    """Largest verify window the flags allow (source-derived upper bound). An explicit --mtp-max-t M stops the +2 widening: lookup windows (when
    lookup is on) go up to --spec, the MTP's own windows to min(M, spec)."""
    if spec < 2:
        return 1
    if mtp_max_t is not None:
        return spec if lookup else min(mtp_max_t, spec)
    return min(spec + 2, 8) if lookup else spec
def fit_check(kv, positions, slots=SERVER_BATCH):
    """Does `positions` of KV `kv` fit beside the weights? Two numbers: the measured linear fit (engine A, one sequence) and the engine-derived
    model of tools/quantize/kv_alloc.py (adds per-session state, granule waste and planner reserves for `slots`); the verdict uses the larger."""
    fixed, per = MEASURED[kv]
    measured_mib = (fixed + per * positions) / MIB
    a = ka.allocation(kv, positions, slots=slots)
    derived_mib = a.derived_total / MIB                  # [D] already contains the payload rows (payload_total is the [T] view of the same bytes)
    need = max(measured_mib, derived_mib)
    weights_equiv_bytes = (ka.DEVICE_MIB - RESERVE_MIB - FREE_MIB) * MIB            # chosen so that the free memory equals Campaign R's 10,046 MiB
    safe = ka.positions_that_fit(weights_equiv_bytes, kv, RESERVE_MIB * MIB, slots=slots)
    return {"kv": kv, "positions": positions, "slots": slots, "measured_fit_mib": round(measured_mib, 1), "derived_model_mib": round(derived_mib, 1),
            "free_mib_at_zero_context": FREE_MIB, "headroom_mib": round(FREE_MIB - need, 1), "fits": need < FREE_MIB,
            "largest_safe_positions_derived": safe, "basis": "measured fit and kv_alloc.py derived model (the larger is used); engine A numbers, UP allocation unmeasured"}
def short_answer_ids():
    p = json.loads((ROOT / "results" / "firstlight" / "prompts.json").read_text())["prompts"]
    return {k: [int(x) for x in p[k]["token_ids"]] for k in SHORT_ANSWERS}
def gen_argv(arm, ids, max_context, n_new, kv="fp16", natural=False, draft_log=None, engine="UP"):
    spec, lookup, mt = ARMS[arm]
    a = ["--model", PACK, "--tokens-file", ids, "--max-context", str(max_context), "--kv", kv, "--spec", str(spec)]
    if engine == "UP":
        a += ["--drafter", "mtp"]
    a += ["--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", PROFILE]
    if not lookup:
        a += ["--suffix-draft", "0"]
    if mt is not None:
        a += ["--mtp-max-t", str(mt)]
    a += ["--stats"] if engine == "UP" else []
    if natural:
        a += ["--eos-ids", EOS_IDS]
    if draft_log and engine == "UP" and spec >= 2:
        a += ["--draft-log", "${FOXFIRE_RUN_ROOT}/%s/%s.draft.log" % (draft_log, draft_log)]
    return a + ["--max-new", str(n_new)]
def workload(argv, wl, n_new, end=None, natural=False, min_generated=16):
    d = {k: v for k, v in spec_config_from_argv(argv).items() if v is not None}
    d.update(prompt_ids_sha256=wl["sha"], prompt_tokens=wl["n_tokens"], max_tokens=n_new)
    if end == "length":
        d.update(end="length", generated_tokens=n_new)
    elif end == "stop":
        d.update(end="stop", generated_min=1)
    else:
        d.update(generated_min=1 if natural else min_generated)
    return d
def accounting(arm, n_new, natural):
    cmd = f"python3 tools/wildfire/spectre_reconcile.py STDOUT --max-new {n_new}" + (f" --eos-ids {EOS_IDS} --stop-eos" if natural else "") + " --declare-json DECLARED --observe-json OBSERVED"
    return {"reconcile": cmd, "identity": "committed = rounds + accepted; delivered = committed - truncated; truncated = EOS-cut + --max-new-cut (patch 0004's `spectre counters` line, present in UP)",
            "per_window": "draft log W lines (spec_counters.py --draft-log): width, accepted, lookup flag, pre/window/post ms" if ARMS[arm][0] >= 2 else "none (no speculation)",
            "unmeasured": "lookup proposal timer, rollback counter (docs/SPECTRE_COUNTERS.md phase 2)"}
def cell(cid, kind, engine, mode, argv, inputs, est, worst, evidence, assertions, acceptance, group, extra=None, controls=None):
    c = {"id": cid, "feat": "FEAT-004", "kind": kind, "comparison": True, "engine_key": engine, "mode": mode, "argv": argv, "pack": "r0", "inputs": inputs + [PROFILE],
         "est_s": est, "worst_s": worst, "evidence_class": evidence, "controls": controls or g2.CONTROLS, "assertions": assertions, "acceptance": acceptance, "group": group}
    c.update(extra or {})
    return c
def gen_cells_for(wl_key, wl, engine="UP", arms=None, kind="spec-depth", natural=False, ids_override=None, end_override=None, n_new=None, max_context=None, tag=None):
    cls, label = wl_key
    out = []
    n_new = n_new or wl["new"]
    ctx = max_context or wl["max_context"]
    end = None if natural else wl["end"]
    for arm in (arms or ARMS):
        spec, lookup, mt = ARMS[arm]
        pre = {"spec-depth": "spec-g", "spec-natural-eos": "spec-gn", "spec-forced-eos": "spec-gf", "spec-reference-a": "spec-ga"}[kind]
        cid = f"{pre}-{arm}-{tag or cls + label}-{engine.lower()}"
        argv = gen_argv(arm, wl["ids"], ctx, n_new, natural=natural, draft_log=cid, engine=engine)
        est, worst = g2.bounds(wl["n_tokens"], n_new, spec)
        width = verify_width(spec, lookup, mt)
        decl = workload(argv, wl, n_new, end=end_override if end_override is not None else end, natural=natural)
        if engine == "A":
            decl.pop("drafter", None)
        a = ["exit 0", "workload identity valid (declared prompt ids SHA-256, prompt tokens, max new, end reason, speculation configuration): an invalid_workload cell is excluded from every performance number",
             "stderr: all experts resident, prefill 'on the CPU 0', adaptive tier 0 swapped"]
        if engine == "UP":
            a.append("stderr has 'basalt mtp: draft layer loaded' (the MTP head is the active drafter) and stdout has the `spectre counters` line (patch 0004 is in series.upstream)")
            a.append(f"largest W in the draft log <= {width} (verify width cap from the flags)")
        else:
            a.append("control engine, reference only: no --drafter and no --draft-log flag (not in the control's option set); stock report lines, no `spectre counters` line (the cut cause is inferred)")
        if mt == 1:
            a.append("--mtp-max-t 1: the drafter still runs every round; this arm is NOT a true no-speculation reference (the only true arm is serve --spec 0)")
        if natural:
            a.append(f"--eos-ids {EOS_IDS}: the run stops at the first EOS id; the output's last id and `decode` token count give the end reason (stop when fewer than --max-new tokens)")
        if end_override == "stop":
            a.append("the short-answer prompt must end by itself: end=stop declared, a run that reaches --max-new is invalid_workload (the construction failed), not a speculation result")
        acc = ["committed tokens per round, accepted per round histogram, window width histogram, delivered and truncated tokens (spectre_reconcile.py) recorded; decode ms for committed tokens per GPU ms",
               f"output ids recorded and compared with the same engine's d2 output for the same prompt: equal ids, or the first differing index (a speculation arm must reproduce the non-speculative greedy sequence; "
               "UP vs the control differ from token 20, cause undetermined (docs/UPSTREAM_DIVERGENCE.md), and are never compared across engines)"]
        if natural or end_override == "stop":
            acc.append("EOS accounting: truncated tokens with the cause (EOS-cut vs --max-new cut) from the `spectre counters` line; EOS as bonus, as an accepted draft, or in a lookup window is read from the draft log's last W line")
        if kind == "spec-depth" and spec >= 2 and mt is None:
            acc.append(f"compare measured committed tokens per GPU ms with results/wildfire/overdrive2/depth-model.json depth {spec} (MODEL, never a measurement): the model's assumptions are tested, not its numbers assumed")
        f = {"arm": arm, "spec": spec, "prompt_lookup": lookup, "mtp_max_t": mt, "verify_width_cap": width, "workload_class": cls, "context": label, "kv": "fp16",
             "natural_eos": natural, "workload": decl, "accounting": accounting(arm, n_new, natural), "reference_only": engine == "A",
             "pr1337_comparison": "the same prompt, flags except the arm, engine and pack at every arm of the group: placement, residency, chunk 256 and conversation restore are the PR 1337 controls",
             "model_depth": spec if (mt is None and spec >= 2) else None, "hardware_step_scale": "one cell = one fresh engine process"}
        out.append(cell(cid, kind, engine, "generate", argv, [wl["ids"]], est, worst, "qualified performance", a, acc, f"{kind}-{engine.lower()}-{tag or cls + label}", f))
    return out
def server_cmd(spec, extra, draft_log, max_context, batch):
    return gs.server_cmd("UP", spec, extra, draft_log, max_context=max_context, batch=batch)
def srv_flags(spec, lookup, mt, kv=None):
    x = []
    if not lookup:
        x += ["--suffix-draft", "0"]
    if mt is not None:
        x += ["--mtp-max-t", str(mt)]
    if kv:
        x += ["--kv", kv]
    return x
def srv_declared(spec, lookup, mt):
    d = {"spec": spec}
    if spec >= 2:
        d["prompt_lookup"] = lookup
        if not lookup:
            d["suffix_draft"] = 0
        if mt is not None:
            d["mtp_max_t"] = mt
    return d
def srv_run_argv(cid, names, ref, spec, lookup, mt, max_context, batch, kv=None, extra_cli=(), extra_server=()):
    dl = f"{gs.RUNROOT}/{cid}/{cid}.draft.log"
    a = ["${FOXFIRE_PY}", "tools/wildfire/server_regress.py", "run", "--base-url", f"http://127.0.0.1:{gs.PORT}", "--scenarios", ",".join(names), "--out", f"{gs.RUNROOT}/{cid}",
         "--reference", f"{gs.RUNROOT}/{ref}", "--draft-log", dl, "--engine-log", f"{gs.RUNROOT}/{cid}/server.stderr",
         "--declare-json", json.dumps(srv_declared(spec, lookup, mt), sort_keys=True), *extra_cli, "--"]
    return a + server_cmd(spec, srv_flags(spec, lookup, mt, kv) + list(extra_server), dl, max_context, batch)
def srv_ref_argv(rid, names, spec, max_context, batch, kv=None, extra_cli=()):
    a = ["${FOXFIRE_PY}", "tools/wildfire/server_regress.py", "reference", "--base-url", f"http://127.0.0.1:{gs.PORT}", "--scenarios", ",".join(names), "--out", f"{gs.RUNROOT}/{rid}",
         "--fresh", "request", "--declare-json", json.dumps({"spec": spec}), "--engine-log", f"{gs.RUNROOT}/{rid}/server.stderr", *extra_cli, "--"]
    return a + server_cmd(spec, srv_flags(spec, True, None, kv), None, max_context, batch)
SERVER_ASSERT = ["server healthy, SIGINT exit 0 (server_stop in run.json)", "scenario json status pass (exit 0); invalid_workload is exit 3 and excluded from performance numbers",
                 "workload identity (prompt tokens, requested and generated tokens, end reason, speculation configuration) valid for every request", "MANIFEST.sha256 written for the output directory"]
def srv_bounds(n_req, prompt_tokens_total, new_total, n_cancel=0):
    worst = gs.LOAD_WORST_S + gs.SHUTDOWN_S + 5 * n_req + prompt_tokens_total / 1000 + new_total / 50
    worst = int(round(worst + 9, -1))
    return worst // 2, worst
def eos_server_cells():
    out = []
    ref_id = "spec-srv-eos-ref-up"
    est, worst = gs.ref_bounds(gs.SIZES["eos"][0])
    out.append(cell(ref_id, "spec-server-reference", "UP", "serve", srv_ref_argv(ref_id, ["eos"], 0, 40960, 6), gs.CODE, est, worst, "measured numerical correctness",
                    ["every request status 200", "reference.json and MANIFEST.sha256 written", "requests_with_cache_hits recorded (a nonzero count marks a request that was not fresh)"],
                    ["non-speculative (--spec 0) same-engine reference for the eos scenario: each request on a freshly started server"], "spec-server-eos", {"feat_ref": "FEAT-002 harness", "spec": 0},
                    controls=gs.ALL_RESIDENT))
    for name, spec, lookup, mt in EOS_SERVER_ARMS:
        cid = f"spec-srv-eos-{name}-up"
        e, w = srv_bounds(*gs.SIZES["eos"][:3])
        width = verify_width(spec, lookup, mt)
        a = SERVER_ASSERT + [f"draft log W lines present; largest W <= {width}", "DONE lines in the server stdout carry the windows column (spec_counters.py --done-log)"]
        if mt == 1:
            a.append("--mtp-max-t 1 with --spec 8: every window wider than 1 is a lookup window (from_lookup = 1 in the draft log)")
        acc = ["EOS inside a speculative window: generation stops at the EOS, tokens after it in the same window are not delivered; token-exact (text, completion count, finish reason) to " + ref_id,
               "server accounting: per request committed = accepted + windows, undelivered = committed - generated, finish=stop for EOS ends and length for the --max-new cut (spec_counters.derive_done)",
               "the reconcile of the draft log, /metrics and the DONE lines agree on windows, offered and accepted drafts"]
        f = {"arm": name, "scenario": "eos", "spec": spec, "prompt_lookup": lookup, "mtp_max_t": mt, "verify_width_cap": width, "reference_cell": ref_id, "declared": srv_declared(spec, lookup, mt),
             "accounting": {"done": "python3 tools/wildfire/spec_counters.py STDOUT --done-log SERVER_STDOUT --draft-log DRAFT_LOG --metrics METRICS", "model": "tools/wildfire/spec_sim.py (CPU model of the same counters)"}}
        out.append(cell(cid, "spec-server-eos", "UP", "serve", srv_run_argv(cid, ["eos"], ref_id, spec, lookup, mt, 40960, 6), gs.CODE, e, w, "measured numerical correctness", a, acc,
                        "spec-server-eos", f, controls=gs.ALL_RESIDENT))
    for spec in (4, 8):
        cid = f"spec-srv-rejection-s{spec}-up"
        e, w = srv_bounds(*gs.SIZES["spec-rejection"][:3])
        ref = "srv-ref-UP-spec0"
        f = {"arm": f"s{spec}", "scenario": "spec-rejection", "spec": spec, "prompt_lookup": True, "mtp_max_t": None, "verify_width_cap": verify_width(spec, True, None),
             "reference_cell": ref, "declared": srv_declared(spec, True, None)}
        out.append(cell(cid, "spec-server-rejection", "UP", "serve", srv_run_argv(cid, ["spec-rejection"], ref, spec, True, None, 40960, 6), gs.CODE, e, w, "measured numerical correctness",
                        SERVER_ASSERT + [f"largest W in the draft log <= {f['verify_width_cap']}"],
                        [f"rejected drafts at depth {spec} leave the state equal to the non-speculative run: every token equal to the FEAT-002 reference {ref}", "draft log offered > accepted observed (natural rejections)"],
                        "spec-server-eos", f, controls=gs.ALL_RESIDENT))
    return out
def long_server_cells():
    out, not_fitting, fits = [], [], []
    for label, (ctx, long_n, kv) in LONG_CTX.items():
        fit = fit_check(kv, ctx)
        fits.append(dict(fit, label=label, long_tokens=long_n, max_context=ctx))
        if not fit["fits"]:
            not_fitting.append(dict(fit, label=label, max_context=ctx, largest_safe_context=fit["largest_safe_positions_derived"],
                                    reason=f"{kv} KV at {ctx} positions needs {max(fit['measured_fit_mib'], fit['derived_model_mib']):.0f} MiB against {FREE_MIB} MiB free"))
            continue
        ref_id = f"spec-srv-ref-{label.lower()}-up"
        cli = ["--long-tokens", str(long_n), "--max-tokens", str(MAX_NEW)]
        names = ["seq-short-then-long"]
        n_req, p_tot, new_tot = 4, 2 * long_n + 100, 4 * MAX_NEW
        e, w = srv_bounds(n_req, p_tot, new_tot)
        re_, rw = gs.ref_bounds(3)
        rw = int(round(rw + long_n / 1000 + 3 * MAX_NEW / 50, -1))
        re_ = rw // 2
        ctl = gs.controls(gs.ALL_RESIDENT["expert_placement"], gs.ALL_RESIDENT["cache_residency"])
        ctl["prefill_chunking"] = "--prefill 256 on the server of the reference and every arm; --kv %s and --max-context %d on every side; --max-running %d" % (kv, ctx, SERVER_BATCH)
        out.append(cell(ref_id, "spec-server-reference", "UP", "serve", srv_ref_argv(ref_id, names, 0, ctx, SERVER_BATCH, kv, cli), gs.CODE, re_, rw, "measured numerical correctness",
                        ["every request status 200", "reference.json and MANIFEST.sha256 written",
                         f"the long request's prompt token count within 3% of {long_n} and its prompt ids SHA-256 recorded per request (/tokenize)"],
                        [f"non-speculative same-engine reference at {label}: fresh server per request, the long prompt issued once"], f"spec-server-long-{label}",
                        {"spec": 0, "context": label, "kv": kv, "long_tokens": long_n, "fit": fit}, controls=ctl))
        for name, spec, lookup, mt in LONG_ARMS:
            cid = f"spec-srv-long-{label.lower()}-{name}-up"
            width = verify_width(spec, lookup, mt)
            a = SERVER_ASSERT + [f"the long prompt (about {long_n} tokens) is real: prompt_tokens within 3% of {long_n} and the prompt ids SHA-256 equal to the one recorded by {ref_id}",
                                 "the long request generates real text: completion_tokens >= 64 with finish_reason recorded (length or stop); a run that stops earlier is a stop-reason finding and is excluded from the throughput comparison",
                                 f"engine log: --kv {kv}, --max-context {ctx}, all experts resident (placement control), load VRAM recorded against the allocation fit"]
            if spec >= 2:
                a.append(f"draft log W lines present; largest W <= {width}")
            else:
                a.append("--spec 0: the drafter is not loaded; every draft-log window is width 1")
            acc = [f"server-mode speculation at {label}: committed tokens per GPU ms from the draft log (window ms + pre + post) against the --spec 0 arm of this context; token-exact to {ref_id}",
                   "decode tok/s of the first long request (cold conversation cache) and of the repeat (cached_tokens recorded): a repeat with a cache hit is a different workload and is reported apart",
                   "acceptance and window-width histograms at this context (draft log), compared with the 8K arm: does acceptance or width cost change with context"]
            f = {"arm": name, "scenario": "seq-short-then-long", "spec": spec, "prompt_lookup": lookup, "mtp_max_t": mt, "verify_width_cap": width, "context": label, "kv": kv,
                 "long_tokens": long_n, "max_context": ctx, "max_tokens": MAX_NEW, "reference_cell": ref_id, "declared": srv_declared(spec, lookup, mt), "fit": fit,
                 "model_depth": spec if (spec >= 2 and mt is None) else None,
                 "workload_note": "the server API takes string prompts (FEAT-002): the filler prompt is calibrated through /tokenize and its ids hash is recorded, not fixed in advance"}
            out.append(cell(cid, "spec-server-long", "UP", "serve", srv_run_argv(cid, names, ref_id, spec, lookup, mt, ctx, SERVER_BATCH, kv, cli), gs.CODE, e, w, "qualified performance", a, acc,
                            f"spec-server-long-{label}", f, controls=ctl))
    return out, fits, not_fitting
def short_answer_workloads():
    ids = short_answer_ids()
    out = {}
    for k, fname in SHORT_ANSWERS.items():
        out[k] = {"ids": f"results/wildfire/overdrive2/{fname}", "n_tokens": len(ids[k]), "sha": hash_ids(ids[k]), "max_context": 1024, "new": MAX_NEW, "end": None}
    return out
def build_cells():
    wls = g2.workloads()
    cells = []
    classes = [(k, wls[k]) for k in (("coding", "8K"), ("structured", "8K"), ("reasoning", "8K"), ("tools", "8K"), ("conversation", "short"))]
    for key, wl in classes:
        cells += gen_cells_for(key, wl)
    for key, wl in classes:
        res = min(pv2.RESERVE, wl["max_context"] // 4)
        cells += gen_cells_for(key, wl, arms=NATURAL_ARMS, kind="spec-natural-eos", natural=True, n_new=res)
    for k, wl in short_answer_workloads().items():
        cells += gen_cells_for(("short", k), wl, arms=FORCED_ARMS, kind="spec-forced-eos", natural=True, n_new=MAX_NEW, tag=k.replace("_", ""),
                               end_override="stop" if k == "greedy_short" else None)
    cells += gen_cells_for(("coding", "8K"), wls[("coding", "8K")], engine="A", arms=A_ARMS, kind="spec-reference-a")
    cells += eos_server_cells()
    long_cells, fits, nf = long_server_cells()
    return cells + long_cells, fits, nf
def document():
    cells, fits, nf = build_cells()
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "engine_keys": sorted({c["engine_key"] for c in cells}), "primary_engine": "UP", "repin": "none (FEAT-001): UP 91d60ed1 is the primary engine key, there is no UP2",
            "pack": "r0 (work/packs/qwen4-radixark-nvfp4-text.basalt, FOXFIRE_PACK); --drafter mtp explicit in every UP generate cell",
            "arms": {k: {"spec": v[0], "prompt_lookup": v[1], "mtp_max_t": v[2], "verify_width_cap": verify_width(*v)} for k, v in ARMS.items()},
            "pr1337": "every comparison cell declares the four controls; a speculative output is compared with the non-speculative output of the SAME engine only (UP vs control A diverge from token 20)",
            "pr1303": "owned by FEAT-003 (dflash2-cells.json): no cell here",
            "allocation_fits": fits, "not_fitting": nf,
            "allocation_alternatives": [dict(fit_check("fp16", 131072), label="128K", note="fp16 KV at 131072 positions, not used by a cell (the 128K cells use --kv nvfp4 as FEAT-003's do); recorded so the largest safe context of each format is on file")],
            "model": "results/wildfire/overdrive2/depth-model.json (MODEL, labeled; the depth cells measure what it assumes)",
            "limits": ["est_s and worst_s are assumptions (nothing was run)", "acceptance beyond the first draft is unmeasured at every depth above 2: these cells measure it",
                       "the fits are control-engine numbers; the UP allocation is unmeasured and the server cells record load VRAM",
                       "the server API takes string prompts: the long-context prompt is calibrated filler text, not the committed ids files",
                       "no conversation prompt longer than 51 tokens exists"],
            "cells": cells}
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(document(), indent=1) + "\n"
    ids = short_answer_ids()
    files = {OD2 / fn: ",".join(str(i) for i in ids[k]) for k, fn in SHORT_ANSWERS.items()}
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text and all(p.exists() and p.read_text() == t for p, t in files.items()) else 1
    for p, t in files.items():
        p.write_text(t)
    OUT.write_text(text)
    print(f"{len(json.loads(text)['cells'])} cells -> {OUT}")
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
