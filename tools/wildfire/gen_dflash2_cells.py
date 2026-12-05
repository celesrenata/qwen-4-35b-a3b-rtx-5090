#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/dflash2-cells.json and the conversation ids file: the DFlash 2 qualification cells (FEAT-003; data only,
nothing here runs an engine or a server).
  gen_dflash2_cells.py [--check]    write, or with --check exit 1 when a committed file differs
Matrix (source: upstream bd262913, see docs/DFLASH2_INTEGRATION.md): engine keys of identities.json (UP; UP135 joins when FEAT-005 adds it to
identities.json, until then it is listed in `pending_engine_keys`) x pack {R0, R0D = R0 + dflash2 section} x arms x workload classes.
Rules the cells follow:
  * `--drafter mtp` is explicit in every cell that is not a DFlash 2 arm (the upstream default on a pack with both drafters is dflash2:
    qfn_run.cpp `o.drafter.empty() && one_card`). tests/wildfire/test_o2_cells.py asserts it for every cell of this file.
  * verify width cap, from cli/options.cpp normalize_speculation_options: --spec 0|1 -> 1; prompt lookup on (default) and spec >= 2 ->
    min(spec + 2, 8) (kVerifySegMaxT) with the drafter's own window --spec; lookup off (--suffix-draft 0) -> spec. DFlash 2 drafts block - 1 = 7.
  * each cell declares its workload (tools/wildfire/server_regress/workload.py check_workload keys) so a substituted workload invalidates it.
  * est_s/worst_s are ASSUMPTIONS (nothing was run): worst = 60 s load + prompt/1000 + new/60 + 30 s exit, est = 25 + prompt/4000 + new/(200 or 120).
Workload classes: coding, structured, reasoning, tools (ids tool_call_*), conversation (multi_turn of results/firstlight/prompts.json, 51 tokens:
the only conversation prompt that exists; there is no long conversation corpus, recorded as a limit)."""
import argparse
import copy
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_server_cells as gs  # noqa: E402
from server_regress.workload import hash_ids, spec_config_from_argv  # noqa: E402

OD2 = ROOT / "results" / "wildfire" / "overdrive2"
OUT = OD2 / "dflash2-cells.json"
CONV_IDS = OD2 / "conversation_multi_turn.txt"
PROFILE = "results/firstlight/expert-profile-qwen4exp-40x256.prof"
PACKS = {"r0": "${FOXFIRE_PACK}", "r0d": "${FOXFIRE_PACK_DFLASH2}"}
ROUND_MS_REF = 5.02            # owner amendment: UP median round period at 4.556 ms in the control matrix, 5.02 ms the requirement basis
CONTROLS = {
    "expert_placement": "all 10240 expert slots resident in the GPU cache (--expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof, --vram-reserve-mib 1024); "
                        "assert 'on the CPU 0' and 'every expert is resident' in the engine log",
    "cache_residency": "same pack file for the two sides of a comparison (R0D for every arm of a group), page cache warm from the preceding cell, 0 adaptive swaps",
    "prefill_chunking": "--prefill 256 on every cell (the same chunk on both sides of every comparison)",
    "conversation_restore": "fresh process per generate cell, slot 0, no prompt-cache root, no conversation checkpoint restore; serve cells: the harness records cached_tokens",
}
# (name, drafter, spec, lookup, extra argv)
ARMS = {
    "s0": ("mtp", 0, True, ()),
    "mtp2": ("mtp", 2, True, ()),            # Campaign O configuration: cap 4
    "mtp4": ("mtp", 4, True, ()),
    "mtp8": ("mtp", 8, True, ()),            # upstream default window of an MTP pack
    "mtp2nl": ("mtp", 2, False, ()),
    "mtp8nl": ("mtp", 8, False, ()),
    "d8": ("dflash2", 8, True, ()),          # 7 proposals + verify width 8: the upstream default of a pack that has the section
    "d6": ("dflash2", 6, True, ()),
    "d4": ("dflash2", 4, True, ()),
    "d2": ("dflash2", 2, True, ()),
    "d8nl": ("dflash2", 8, False, ()),
    "d4nl": ("dflash2", 4, False, ()),
    "d2nl": ("dflash2", 2, False, ()),
    "d8w4": ("dflash2", 8, True, ("--dflash2-weights", "nvfp4")),     # PR 1341: separate candidate, same pack
}
FULL_ARMS = list(ARMS)
CORE_ARMS = ["s0", "mtp2", "mtp8", "d8", "d4"]
PACK_NEUTRAL_ARMS = ["s0", "mtp2", "mtp8"]
# workload class -> (ids file stem, label, max_context, new tokens, end)
IDS = {"coding": "coding", "structured": "structured", "reasoning": "reasoning", "tools": "tool_call"}
CTX = {"8K": 8192, "32K": 32768, "128K": 131072}
NEW = {"8K": 256, "32K": 256, "128K": 128}

def lookup_width(spec, lookup):
    """Largest verify window the flags allow (source-derived upper bound; the draft policy may never fill it)."""
    if spec < 2:
        return 1
    return min(spec + 2, 8) if lookup else spec

def requirement(tok_s, round_ms=ROUND_MS_REF):
    return round(tok_s * round_ms / 1000.0, 3)

def read_ids(path):
    return [int(x) for x in pathlib.Path(path).read_text().replace(",", " ").split()]

def conversation_ids():
    p = json.loads((ROOT / "results" / "firstlight" / "prompts.json").read_text())["prompts"]["multi_turn"]
    return [int(x) for x in p["token_ids"]]

def workloads():
    """(class, ctx label) -> {ids, n_tokens, sha, max_context, new, end, source}"""
    out = {}
    pv2 = json.loads((ROOT / "results" / "wildfire" / "prompts_v2.json").read_text())["prompts"]
    for cls, stem in IDS.items():
        for label, maxc in CTX.items():
            f = ROOT / "results" / "wildfire" / "ids" / f"{stem}_{label}.txt"
            if not f.exists():
                continue
            ids = read_ids(f)
            out[(cls, label)] = {"ids": f"results/wildfire/ids/{stem}_{label}.txt", "n_tokens": len(ids), "sha": hash_ids(ids), "max_context": maxc,
                                 "new": NEW[label], "end": "length" if cls in ("coding", "reasoning") else None}
    ids = conversation_ids()
    out[("conversation", "short")] = {"ids": "results/wildfire/overdrive2/conversation_multi_turn.txt", "n_tokens": len(ids), "sha": hash_ids(ids), "max_context": 1024,
                                      "new": 256, "end": None}
    return out

def bounds(n_tokens, new, spec):
    worst = 60 + n_tokens / 1000 + new / 60 + 30
    est = 25 + n_tokens / 4000 + new / (120 if spec < 2 else 200)
    return round(est, 1), int(round(worst + 4.5, -1))

def arm_argv(pack_key, arm, wl, kv, draft_log, extra=()):
    drafter, spec, lookup, flags = ARMS[arm]
    argv = ["--model", PACKS[pack_key], "--tokens-file", wl["ids"], "--max-context", str(wl["max_context"]), "--kv", kv, "--spec", str(spec),
            "--drafter", drafter, "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", PROFILE]
    if not lookup:
        argv += ["--suffix-draft", "0"]
    argv += list(flags) + ["--stats"]
    if spec >= 2:
        argv += ["--draft-log", "${FOXFIRE_RUN_ROOT}/%s/%s.draft.log" % (draft_log, draft_log)]
    argv += list(extra) + ["--max-new", str(wl["new"])]
    return argv

def declared(argv, wl, arm):
    d = {k: v for k, v in spec_config_from_argv(argv).items() if v is not None}
    d.update(prompt_ids_sha256=wl["sha"], prompt_tokens=wl["n_tokens"], max_tokens=wl["new"])
    if wl["end"]:
        d.update(end=wl["end"], generated_tokens=wl["new"])
    else:
        d.update(generated_min=16)
    if ARMS[arm][1] < 2:
        d["max_verify_width"] = 1
    return d

def measure_block(arm):
    drafter, spec, lookup, _ = ARMS[arm]
    m = {"vram": "nvidia-smi memory.used at 1 Hz (the .gpu.jsonl sampler of Campaign O) and the engine's load VRAM lines (experts, drafter, KV)",
         "decode": "stdout `decode` seconds and generated ids (baseline_harness parse)", "gpu_seconds": "wall of the engine process, the denominator of validated tasks per GPU-hour"}
    if spec >= 2:
        m.update(round_duration_ms="draft log W lines: pre + window + post ms per round (spec_counters.parse_draft_log)",
                 committed_per_round="accepted + 1 per window (spec_counters), also the `speculation` line tokens per round",
                 verify_width_cost="window ms by W from the draft log (the window cost at widths 2..8)",
                 drafting_latency="draft log pre_ms (the drafter runs before the window); " +
                 ("`mtp` line ms/round drafting" if drafter == "mtp" else "no engine line prints Dflash2Drafter::ms_draft (report.cpp prints the MTP only): pre_ms is the only runtime figure"),
                 throughput_requirement={"round_ms": ROUND_MS_REF, "committed_per_round_for_412_tok_s": requirement(412), "committed_per_round_for_600_tok_s": requirement(600),
                                         "note": "throughput requirements (owner amendment), not predictions: tokens/s = committed per round / round seconds"})
    return m

def common(cid, engine, mode, argv, wl_inputs, est, worst, evidence, assertions, acceptance, group, kind, pack_key, extra=None):
    c = {"id": cid, "feat": "FEAT-003", "kind": kind, "comparison": True, "engine_key": engine, "mode": mode, "argv": argv, "pack": pack_key,
         "inputs": wl_inputs + [PROFILE], "est_s": est, "worst_s": worst, "evidence_class": evidence, "controls": CONTROLS, "assertions": assertions,
         "acceptance": acceptance, "group": group}
    c.update(extra or {})
    return c

def arm_cell(engine, pack_key, arm, cls, label, wl, kv, kind="dflash2-arm", group=None, extra_acc=(), extra_fields=None, extra_argv=()):
    ek = engine.lower()
    cid = f"df2-{pack_key}-{arm}-{cls}{label}-{ek}" + ("" if kv == "fp16" else f"-kv{kv}")
    argv = arm_argv(pack_key, arm, wl, kv, cid, extra_argv)
    drafter, spec, lookup, _ = ARMS[arm]
    est, worst = bounds(wl["n_tokens"], wl["new"], spec)
    a = ["exit 0", "workload identity valid (declared prompt ids SHA-256, prompt tokens, max new, end reason, speculation configuration): an invalid_workload cell is excluded from every performance number",
         "stderr: all experts resident, prefill 'on the CPU 0', adaptive tier 0 swapped"]
    if drafter == "mtp" and spec >= 2:
        a.append("stderr has 'basalt mtp: draft layer loaded' (the MTP head is the active drafter)")
    elif drafter == "dflash2":
        a.append("stderr has NO 'basalt mtp: draft layer loaded' line (the engine loads one drafter only: qfn_run.cpp) and the draft log has T > 1 windows")
    else:
        a.append("no drafter is loaded (--spec 0)")
    if arm == "d8w4":
        a.append("stderr has 'dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)'")
    if spec >= 2:
        a.append(f"largest W in the draft log <= {lookup_width(spec, lookup)} (verify width cap from the flags)")
    acc = [f"decode seconds, committed tokens per round and round duration recorded for validated-tasks-per-GPU-hour inputs; output ids recorded for the {cls} {label} prompt"] + list(extra_acc)
    f = {"arm": arm, "drafter": drafter, "verify_width_cap": lookup_width(spec, lookup), "prompt_lookup": lookup, "workload_class": cls, "context": label, "kv": kv,
         "workload": declared(argv, wl, arm), "measure": measure_block(arm), "hardware_step_scale": "one cell = one fresh engine process"}
    f.update(extra_fields or {})
    return common(cid, engine, "generate", argv, [wl["ids"]], est, worst, "qualified performance", a, acc, group or f"sel-{cls}-{label}", kind, pack_key, f)

def pack_neutral_cells(engine, wls):
    out = []
    wl = wls[("coding", "8K")]
    for arm in PACK_NEUTRAL_ARMS:
        out.append(arm_cell(engine, "r0", arm, "coding", "8K", wl, "fp16", kind="dflash2-pack-neutrality", group=f"packneutral-{arm}-{engine.lower()}",
                            extra_acc=[f"token-identical to df2-r0d-{arm}-coding8K-{engine.lower()} (same engine, same flags; the pack differs only by the unread dflash2 section and meta.dflash2): "
                                       "a difference would mean the added section changes target behavior"]))
    return out

def matrix_cells(engine, wls):
    out = []
    wl = wls[("coding", "8K")]
    for arm in FULL_ARMS:
        extra = []
        if arm.startswith("d"):
            extra.append(f"greedy ids compared with df2-r0d-s0-coding8K-{engine.lower()} (the same engine's non-speculative output): equal ids = target sampling equivalence holds on this prompt; "
                         "a first difference is classified by the teacher-forced pair df2-tf-* (numerics) versus a state error, never assumed")
        if arm == "d8w4":
            extra.append("output compared with df2-r0d-d8-coding8K (BF16 DFlash2): the rounding changes drafts only, the target verifies each one; VRAM difference recorded against the d8 cell")
        out.append(arm_cell(engine, "r0d", arm, "coding", "8K", wl, "fp16",
                            group="depth-coding-8K" if arm.startswith(("d", "s0")) else "sel-coding-8K", extra_acc=extra,
                            kind="dflash2-pr1341" if arm == "d8w4" else "dflash2-arm",
                            extra_fields={"candidate": "pr1341-nvfp4-projections", "qualify_after": [f"df2-r0d-d8-coding8K-{engine.lower()}"],
                                          "no_target_requantized_proof": "results/wildfire/overdrive2/dflash2-pack.json (target-equiv EQUAL, original pack hash unchanged); load-time rounding touches only the drafter's projections in device memory"} if arm == "d8w4" else None))
    for (cls, label), w in sorted(wls.items()):
        if (cls, label) == ("coding", "8K"):
            continue
        kv = "nvfp4" if label == "128K" else "fp16"
        arms = CORE_ARMS if cls == "coding" or label in ("8K", "short") else ["s0", "mtp8", "d8"]
        for arm in arms:
            out.append(arm_cell(engine, "r0d", arm, cls, label, w, kv))
    return out

def kv_nvfp4_cells(engine, wls):
    out = []
    w = wls[("coding", "8K")]
    for arm in ("s0", "mtp8", "d8"):
        out.append(arm_cell(engine, "r0d", arm, "coding", "8K", w, "nvfp4", kind="dflash2-kv", group="kv-coding-8K",
                            extra_acc=["the native NVFP4 KV (--kv nvfp4): output and acceptance compared with the fp16 cell of the same arm; the DFlash 2 ring is a fixed 16-bit cache "
                                       "(Ring {uint16_t*}, dflash2.hpp), so --kv changes only the target's cache the drafter taps read from"]))
    return out

def alloc_cells(engine, wls):
    """Load-time allocation cells: VRAM after load for each drafter choice, at two contexts (decode of 16 tokens only)."""
    out = []
    w = wls[("coding", "8K")]
    for arm in ("s0", "mtp8", "d8", "d8w4"):
        for label, maxc, kv in (("8K", 8192, "fp16"), ("128K", 131072, "nvfp4"), ("128K", 131072, "fp16")):
            w2 = dict(w, max_context=maxc, new=16)
            ek = engine.lower()
            cid = f"df2-alloc-{arm}-{label}-kv{kv}-{ek}"
            argv = arm_argv("r0d", arm, w2, kv, cid)
            drafter, spec, lookup, _ = ARMS[arm]
            est, worst = bounds(w["n_tokens"], 16, spec)
            a = ["exit 0", "engine load lines recorded: dense, head, experts, MTP head ('basalt mtp: draft layer loaded, N MiB of VRAM') or none, KV bytes",
                 "nvidia-smi memory.used samples every second from process start to exit; the plateau after load is the cell's VRAM"]
            acc = [("does --drafter dflash2 remove the persistent MTP draft KV (3,552 + 705 N) and the 279 MiB MTP head: the MTP load line is absent and the plateau minus the s0 cell's plateau "
                    "is the DFlash 2 allocation (source: weights 790,326,352 B + ring 10,813,440 B per slot + lanes 293,650,432 B + head screen), compare with docs/DFLASH2_INTEGRATION.md"
                    if drafter == "dflash2" else
                    "MTP head and draft KV present for mtp8; none for s0: the plateau difference mtp8 - s0 is the MTP allocation at this context")]
            f = {"arm": arm, "drafter": drafter, "context": label, "kv": kv, "alloc_context": maxc, "workload": declared(argv, w2, arm),
                 "measure": {"vram": "nvidia-smi memory.used at 1 Hz and the engine load VRAM lines"}, "capacity_model": "tools/wildfire/dflash2_capacity.py"}
            out.append(common(cid, engine, "generate", argv, [w["ids"]], est, worst, "runtime dispatch", a, acc, f"alloc-{label}-kv{kv}", "dflash2-alloc", "r0d", f))
    return out

def tf_cells(engine):
    """Teacher-forced pair with the DFlash 2 pack: window width 1 (--drafter mtp, spec off) against width 8 (--drafter dflash2, the DFlash 2 verify width).
    Reuses the forced ids of FEAT-001 (control's 128 ids) and the same thresholds."""
    base = json.loads((OD2 / "correctness-cells.json").read_text())["cells"]
    src = {c["id"]: c for c in base}
    out = []
    for spec, tag, drafter, width in (("off", "t1", "mtp", 1), ("on", "t8", "dflash2", 8)):
        c = copy.deepcopy(src[f"tf-{engine.lower()}-c256-{'t1' if spec == 'off' else 't4'}"])
        c["id"] = f"df2-tf-{engine.lower()}-c256-{tag}"
        c["feat"] = "FEAT-003"
        c["pack"] = "r0d"
        c["argv"] = [PACKS["r0d"] if a == "${FOXFIRE_PACK}" else a for a in c["argv"]] + ["--drafter", drafter]
        c["group"] = f"df2-tf-{engine.lower()}-c256"
        c["spec"] = spec
        c["stdin"] = c["stdin"].replace("ppl_t=1", f"ppl_t={width}").replace("ppl_t=4", f"ppl_t={width}")
        c["spec_note"] = f"window width {width} through the verify path (ppl_t={width}); --drafter {drafter} selects which drafter is loaded beside it"
        c["acceptance"] = [x.replace("ppl_t=1 and ppl_t=4", f"ppl_t=1 and ppl_t=8") for x in c["acceptance"]]
        c["assertions"] = c["assertions"] + [f"engine load: {'MTP head loaded' if drafter == 'mtp' else 'no MTP head line (DFlash 2 selected)'}"]
        out.append(c)
    return out

def serve_cells(engine):
    """Rejection and rollback, EOS, slot and cache state with the DFlash 2 drafter: the FEAT-002 harness on pack R0D, reference = the same
    engine with --spec 0 (one fresh server per request)."""
    names = ["seq-long-then-short", "spec-rejection", "eos", "cache-reuse", "cancel-slot-reuse", "six-sessions", "long-retrieval"]
    out = []
    ref_id = f"df2-srv-ref-{engine.lower()}-spec0"
    n_ref = sum(gs.SIZES[n][0] for n in names)
    ref = gs.ref_cell(ref_id, names, engine, 0, "non-speculative same-engine reference on pack R0D (--spec 0 --drafter mtp: no drafter is loaded)", n_ref,
                      extra_server=["--drafter", "mtp"])
    out.append(ref)
    for n in names + ["spec-rejection-forced"]:
        scen = "spec-rejection" if n == "spec-rejection-forced" else n
        extra_cli = ["--expect-rejections"] if n == "spec-rejection-forced" else []
        extra_srv = ["--drafter", "dflash2"] + (["--spec-corrupt", "3"] if n == "spec-rejection-forced" else [])
        cid = f"df2-srv-{n}-{engine.lower()}"
        c = gs.serve_cell(cid, scen, engine, ref_id, f"{n} with the DFlash 2 drafter (--spec 8, block 8: 7 proposals, verify width 8)", spec=8, extra_server=extra_srv,
                          extra_cli=extra_cli, declared={"spec": 8, "drafter": "dflash2"},
                          extra_assert=["no 'basalt mtp: draft layer loaded' line in the server stderr", *( ["rejections-observed: draft log offered > accepted (the engine corrupts every 3rd draft)"] if extra_cli else [])],
                          extra_accept=["rollback: after a rejected draft the state (KV, GDN recurrent state, the DFlash 2 ring) equals the non-speculative run's: every later token equal",
                                        "EOS inside a window: generation stops at EOS, tokens after it in the same window are not delivered (scenario eos)"] if scen in ("eos", "spec-rejection") else [])
        c["feat"] = "FEAT-003"
        c["pack"] = "r0d"
        c["argv"] = [PACKS["r0d"] if a == "${FOXFIRE_PACK}" else a for a in c["argv"]]
        c["kind"] = "dflash2-server"
        c["group"] = "dflash2-server"
        out.append(c)
    ref["feat"] = "FEAT-003"
    ref["pack"] = "r0d"
    ref["argv"] = [PACKS["r0d"] if a == "${FOXFIRE_PACK}" else a for a in ref["argv"]]
    ref["kind"] = "dflash2-server-reference"
    return out

def pr1303_cells(engine):
    """PR 1303 (merged, a community row: docs/community/runs/qwen4-35b-a3b/e9d9f84496d1.json): `basalt-bench --community`, preset community-1: the
    three decode fixtures conv (1200 new, T 0.6), struct (8192 new, greedy), prose (1200 new, T 0.6) and a 16384 and a 65536 token prefill, each in a
    fresh engine process, engine args `--gpu 0 --max-context 66661 --kv int8`, drafting at its default. The PR's data is a claim about that host
    (RTX 5090, 247 GiB RAM, commit 9de6226b27): secondary, never our headline metric (validated tasks per GPU-hour). Structured-output throughput is
    never reported as coding throughput. The bench binary is bin/basalt-bench of the UP store path."""
    out = []
    for key, drafter, community in (("community", None, True), ("mtp", "mtp", False), ("dflash2", "dflash2", False)):
        cid = f"df2-pr1303-{key}-{engine.lower()}"
        if community:
            argv = ["--model", PACKS["r0d"], "--submitter", "foxfire-secondary", "--community-dir", "${FOXFIRE_RUN_ROOT}/" + cid + "/community", "--fixtures", "${FOXFIRE_REPO_ROOT}/third_party/upstream-bench-fixtures",
                    "--logs", "${FOXFIRE_RUN_ROOT}/" + cid + "/logs"]
        else:
            argv = ["--model", PACKS["r0d"], "-t", "conv,struct,prose", "-p", "16384,65536", "--seed", "1", "--fixtures", "${FOXFIRE_REPO_ROOT}/third_party/upstream-bench-fixtures",
                    "--logs", "${FOXFIRE_RUN_ROOT}/" + cid + "/logs", "--", "--gpu", "0", "--max-context", "66661", "--kv", "int8", "--drafter", drafter]
        a = ["exit 0 (the community preset may refuse to print a row when experts would be read from the SSD: that is an outcome to record, not a failure of the cell)",
             "the bench prints its engine command lines (--print-command): recorded, and the engine args equal `--gpu 0 --max-context 66661 --kv int8` (+ --drafter for the non-community cells)"]
        acc = ["decode_conv_tps, decode_struct_tps, decode_prose_tps, accept_*_pct, draft_len_*, prefill_16k_tps, prefill_64k_tps recorded and reported per fixture",
               "labelled SECONDARY: external numbers (PR 1303 row: decode 783.8 tok/s, conv 507.7, struct 1040.2, prose 403.8, accept 74.6/96.2/66.4 %, draft len 2.1/6.6/1.4, prefill 15,243/18,102 tok/s) are the submitter's claims on another host",
               "structured-output (struct) tokens/s never enters a coding-throughput number"]
        if not community:
            acc.append("--drafter " + drafter + " with the same R0D pack and flags: the MTP/DFlash2 pair per fixture")
        c = common(cid, engine, "bench", argv, ["${FOXFIRE_REPO_ROOT}/third_party/upstream-bench-fixtures (work/upstream/basalt data/bench: conv.ids struct.ids prose.ids prefill.ids)"], 600 if not community else 900,
                   2400, "qualified performance", a, acc, "pr1303-secondary", "dflash2-pr1303", "r0d",
                   {"binary": "bin/basalt-bench", "secondary": True, "pr": 1303, "claim_source": "work/upstream/basalt docs/community/runs/qwen4-35b-a3b/e9d9f84496d1.json",
                    "preset": "community-1", "engine_args_of_the_claim": "--gpu 0 --max-context 66661 --kv int8",
                    **({"drafter_selected_by_default": "dflash2 (upstream default of a pack that has the section on one card; the community preset accepts no --drafter)"} if community else {})})
        out.append(c)
    return out

def build_cells(engines):
    wls = workloads()
    cells = []
    for e in engines:
        cells += matrix_cells(e, wls) + pack_neutral_cells(e, wls) + kv_nvfp4_cells(e, wls) + alloc_cells(e, wls) + tf_cells(e) + serve_cells(e) + pr1303_cells(e)
    return cells

def engines_from_identities():
    ident = json.loads((OD2 / "identities.json").read_text())["engines"]
    # FEAT-005 built UP135 and recorded it in identities.json, but DFlash 2 cells are not doubled for it: they wait for the 13.3/13.5 verdict of cuda135-cells.json
    # (its tf-up135 source cells do not exist either). UP135 stays pending until a later step decides, so this document is unchanged by FEAT-005.
    return ["UP"], ["UP135"]

def document():
    have, pending = engines_from_identities()
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "engine_keys": have, "pending_engine_keys": pending,
            "pending_note": "UP135 (upstream built with CUDA 13.5, FEAT-005, in identities.json) gets no DFlash 2 cells until the 13.3/13.5 ABBA of cuda135-cells.json says 13.5 is retained; then add it to engines_from_identities() and the correctness source cells tf-up135-*",
            "packs": {"r0": "work/packs/qwen4-radixark-nvfp4-text.basalt (FOXFIRE_PACK)", "r0d": "work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt (FOXFIRE_PACK_DFLASH2), identity in identities.json pack.r0_dflash2"},
            "throughput_requirement": {"round_ms": ROUND_MS_REF, "committed_per_round_for_412_tok_s": requirement(412), "committed_per_round_for_600_tok_s": requirement(600)},
            "limits": ["no conversation prompt longer than 51 tokens exists: the conversation class has a short context only",
                       "est_s and worst_s are assumptions (nothing was run)",
                       "128K cells use --kv nvfp4: allocation at 131072 positions with fp16 KV is exercised by the df2-alloc cells only"],
            "cells": build_cells(have)}

def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    ids_text = ",".join(str(i) for i in conversation_ids())
    text = json.dumps(document(), indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text and CONV_IDS.exists() and CONV_IDS.read_text() == ids_text else 1
    CONV_IDS.write_text(ids_text)
    OUT.write_text(text)
    print(f"{len(json.loads(text)['cells'])} cells -> {OUT}")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
