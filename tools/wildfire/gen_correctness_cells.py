#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/correctness-cells.json: the token-20 localization cells (data only; nothing here runs an engine).
  gen_correctness_cells.py [--check]    write, or with --check exit 1 when the committed file differs

Question the cells answer: why does UP (bd262913 + 0004) diverge from the control at generated token index 20 (greedy, 8K coding prompt,
c256, MTP speculation on) while a ghostwire run of the control does not, and is it numerical variation, state corruption or speculative
sampling error?  The control is not assumed to be an oracle: it is one side of every comparison, never the reference of record.

Cell families (every one is a comparison cell and declares the PR 1337 controls):
  gen-*  free-running greedy ids: spec 0 (serve, no drafter) and spec 2 (MTP, the Campaign O setting) per engine and chunk. Within-engine
         spec 0 vs spec 2 must be token-identical (speculative sampling error otherwise); across engines the first differing index is the datum.
  tf-*   teacher-forced scoring of the control's 128 generated ids (`GEN 1 temperature=0 score=N score_top=K`, rows to --ppl-out, read by
         the vendored PR 1292 forced_score_agreement metrics): "spec off" = windows of 1 token (ppl_t=1), "spec on" = windows of 4 (ppl_t=4,
         the speculation window width). Within an engine the two must agree within the noise bound (window width invariance).
  pf-*   prefill-only state: the distribution after the identical prompt (first generated token's top-20) at both chunk sizes.
  *-updiag-*   UPDIAG (series.upstream-diag, BASALT_QWEN4_DIAG_DISABLE) with the fused hyper-connection read and/or the mid chain turned off, same
         inputs: bisects which UP-only fused path moves the first differing index."""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "wildfire" / "overdrive2" / "correctness-cells.json"
FORCED = "forced_ctrl_8K_c256_128.txt"
FORCED_SHA256 = "d93155b90e78fb6d0adf43ad453ee0f7ebe65389ff67524ae109c1236dd24c1e"
SCORE_FROM = 7662            # index of the prompt's last token (7663 ids); rows from here predict generated tokens 0..127
N_FORCED = 128
PROMPT_IDS = "results/wildfire/ids/coding_8K.txt"
CONTROLS = {
    "expert_placement": "all 10240 expert slots resident in the GPU cache (--expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof, "
                        "--vram-reserve-mib 1024) on both engines; assert 'on the CPU 0' in the prefill log line and 'device-planned MoE tail is off: every expert is resident'",
    "cache_residency": "same pack file, page cache warm from the preceding cell, 0.31 GiB RAM complement with 0 adaptive swaps (assert 'adaptive tier 0 experts swapped')",
    "prefill_chunking": "--prefill 256 (30 chunks) or --prefill 1024 (8 chunks) exactly as the cell names it; the two sides of a comparison use the same value",
    "conversation_restore": "fresh process per cell, slot 0, no prompt-cache root and no conversation checkpoint restore; solo request",
}
THRESHOLDS_TF = {"noise_max_dnll_nats": 0.05, "suspect_up_to_dnll_nats": 1.0, "corruption_from_dnll_nats": 1.0,
                 "state_corruption_growth": "max |dNLL| over rows 96..127 > 2 x max |dNLL| over rows 0..31 + 0.01 nats, or any row >= 1 nat",
                 "top1_flips_allowed": 0, "set_before_running": True}
THRESHOLDS_GEN = {"within_engine_spec0_vs_spec2": "token-identical (any difference = speculative sampling error)",
                  "across_engines": "report the first differing index; no pass/fail", "set_before_running": True}
THRESHOLDS_PF = {"top1": "same token", "top20_overlap_min": 19, "max_abs_dlogprob_nats": 0.05, "set_before_running": True}


def argv_serve(chunk, extra=()):
    return ["--serve", "--model", "${FOXFIRE_PACK}", "--max-context", "8192", "--kv", "fp16", "--prefill", str(chunk), "--greedy", "--gpu", "0",
            "--vram-reserve-mib", "1024", "--expert-profile", "results/firstlight/expert-profile-qwen4exp-40x256.prof",
            "--ppl-out", "${RUN}/${CELL}.ppl.tsv", *extra]


def argv_gen(chunk, spec, new, extra=()):
    return ["--model", "${FOXFIRE_PACK}", "--tokens-file", PROMPT_IDS, "--max-context", "8192", "--kv", "fp16", "--spec", str(spec),
            "--prefill", str(chunk), "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile",
            "results/firstlight/expert-profile-qwen4exp-40x256.prof", *extra, "--max-new", str(new)]


def base(cid, engine, mode, argv, group, spec, kind_inputs, est, worst, assertions, acceptance, thresholds, metric, env=None, forced=True, spec_note=None):
    c = {"id": cid, "feat": "FEAT-001", "kind": "correctness", "comparison": True, "engine_key": engine, "mode": mode,
         "argv": argv, "inputs": kind_inputs, "est_s": est, "worst_s": worst, "evidence_class": "measured numerical correctness",
         "assertions": assertions, "acceptance": acceptance, "controls": CONTROLS, "group": group, "spec": spec,
         "metric": metric, "thresholds": thresholds}
    if forced:
        c["teacher_forced_input"] = {"file": f"results/wildfire/overdrive2/{FORCED}", "sha256": FORCED_SHA256, "score_from": SCORE_FROM,
                                     "rows": N_FORCED, "source": "prompt ids of results/wildfire/ids/coding_8K.txt + the 128 generated ids of corr_ctrl_8K_c256 (Campaign O o-07)",
                                     "regenerate": "tools/wildfire/divergence.py EVIDENCE_DIR --write-forced FILE"}
    else:
        c["teacher_forced_input"] = {"file": PROMPT_IDS, "note": "free-running generation from the prompt ids alone: the engine's own greedy ids are the datum"}
    if env:
        c["env"] = env
    if spec_note:
        c["spec_note"] = spec_note
    return c


def gen_cell(engine, chunk, spec, new, env=None, tag=""):
    cid = f"gen-{engine.lower()}{tag}-c{chunk}-s{spec}"
    group = f"gen-{engine.lower()}{tag}-c{chunk}"
    return base(cid, engine, "generate", argv_gen(chunk, spec, new), group, "off" if spec == 0 else "on",
                [PROMPT_IDS], 30 + new / 100, 60 + new, ["exit 0", f"output line carries {new} generated ids",
                                                           "stderr: all experts resident, prefill 'on the CPU 0', adaptive tier 0 swapped"],
                [f"spec {spec}: the {new} generated ids are recorded; first differing index versus the same engine's other spec value and versus the control spec 0 run are computed by tools/wildfire/divergence.py",
                 "within-engine spec 0 and spec 2 ids identical (else: speculative sampling error, not numerics)",
                 "state corruption signature: first differing index at a window boundary with the following ids unrelated; numeric variation signature: near-tie flip with the ids after it still plausible and the teacher-forced |dNLL| below the noise bound"],
                THRESHOLDS_GEN, "first differing index of the greedy ids", env=env, forced=False)


def tf_cell(engine, chunk, width, env=None, tag=""):
    spec = "off" if width == 1 else "on"
    cid = f"tf-{engine.lower()}{tag}-c{chunk}-t{width}"
    group = f"tf-{engine.lower()}{tag}-c{chunk}"
    stdin = f"GEN 1 temperature=0 score={SCORE_FROM} score_top=256 ppl_t={width} <{FORCED} ids>"
    c = base(cid, engine, "serve", argv_serve(chunk), group, spec, [FORCED, PROMPT_IDS], 40, 90,
             ["exit 0 after QUIT", f"the TSV has {N_FORCED} rows (positions {SCORE_FROM}..{SCORE_FROM + N_FORCED - 1}), each with 256 id:logprob pairs",
              "stderr: all experts resident, prefill chunks equal for both engines"],
             ["rows are compared to the control (engine A) ppl_t=1 TSV of the same chunk with tools/wildfire/agreement_parse.forced_score_compare: max |dNLL| below the noise bound and zero top-1 flips = acceptable numerical variation",
              "error growing with position (state_corruption_growth) or any row >= 1 nat = state corruption",
              "within an engine, ppl_t=1 and ppl_t=4 rows agree within the noise bound (window width invariance, the speculation verify width)"],
             THRESHOLDS_TF, "max |dNLL| and top-1 flips per row against the control's forced-score TSV", env=env, spec_note="spec off = windows of 1 token, spec on = windows of 4 (the speculation verify width)")
    c["stdin"] = stdin
    return c


def pf_cell(engine, chunk, spec):
    cid = f"pf-{engine.lower()}-c{chunk}-s{spec}"
    c = base(cid, engine, "serve", argv_serve(chunk, ["--spec", str(spec)]), f"pf-{engine.lower()}-c{chunk}", "off" if spec == 0 else "on",
             [FORCED, PROMPT_IDS], 30, 80, ["exit 0", "one TSV row at position 7662 with 20 id:logprob pairs", "stderr: prefill 7662 tokens in 30 (c256) or 8 (c1024) chunks"],
             ["the row is compared across engines A and UP and across spec 0 and 2 (the prefill does not depend on the drafter): top-1 equal, top-20 overlap >= 19, max |dlogprob| below the bound",
              "a difference here puts the divergence in the prefill (chunking, MMQ, PLE), not in the decode windows"],
             THRESHOLDS_PF, "distribution after the identical prompt (first generated token)")
    c["stdin"] = f"GEN 1 temperature=0 score={SCORE_FROM} score_top=20 ppl_t=1 <first {SCORE_FROM + 2} ids of {FORCED}>"
    c["teacher_forced_input"]["rows"] = 1
    c["teacher_forced_input"]["slice"] = f"first {SCORE_FROM + 2} ids"
    return c


def cells():
    out = []
    for e in ("A", "UP"):
        for chunk, new in ((256, 128), (1024, 32)):
            out += [gen_cell(e, chunk, 0, new), gen_cell(e, chunk, 2, new)]
        for chunk in (256, 1024):
            out += [tf_cell(e, chunk, 1), tf_cell(e, chunk, 4)]
            out += [pf_cell(e, chunk, 0), pf_cell(e, chunk, 2)]
    for tag, env in (("-nohc", "hc"), ("-nomid", "mid"), ("-nohcmid", "hc,mid")):
        e = {"BASALT_QWEN4_DIAG_DISABLE": env}
        out += [gen_cell("UPDIAG", 256, 0, 128, env=e, tag=tag), gen_cell("UPDIAG", 256, 2, 128, env=e, tag=tag)]
        out += [tf_cell("UPDIAG", 256, 1, env=e, tag=tag), tf_cell("UPDIAG", 256, 4, env=e, tag=tag)]
    # unset env on UPDIAG must dispatch as UP: the same cell as UP with the diag build
    out += [gen_cell("UPDIAG", 256, 0, 128, tag="-unset"), gen_cell("UPDIAG", 256, 2, 128, tag="-unset")]
    return out


def document():
    return {"schema": 1,
            "run": "never run by this tool; each cell is data for a later authorized window (FEAT-009 stages them). No GPU use on this host.",
            "question": "first divergence of UP from the control at generated token index 20 of 128 (corr_up_8K_c256 vs corr_ctrl_8K_c256, acceptance 0.766 vs 0.871)",
            "not_defined": {
                "layer_dump": "no engine switch dumps layer outputs (BASALT_QSA_DUMP is QSA-only); a BASALT_QWEN4_DUMP_LAYERS patch needs device-to-host copies recorded inside the captured verify graphs and cannot be exercised on this host, so it is not written",
                "single_layer_float64_oracle": "needs the layer dump above; the CPU side exists (tools/wildfire/hc_contracts.py) and its synthetic bounds are in hc-contracts.json"},
            "cells": cells()}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(document(), indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    print(f"{len(document()['cells'])} cells -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
