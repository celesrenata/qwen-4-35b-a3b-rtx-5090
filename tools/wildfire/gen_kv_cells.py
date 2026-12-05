#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/kv-cells.json: the HAWKEYE allocation-report cells, the Four Over Six writer cells (K-only, V-only, combined,
rollback, interaction) and the FP8 indexer cells (blocked: patch 0009 was not reached). Data only: nothing here starts an engine (FEAT-007).
  gen_kv_cells.py [--check]    write, or with --check exit 1 when the committed file differs
Engine keys (results/wildfire/overdrive2/identities.json): UP (control of the family), UPKVREPORT (0004 + 0006, report only), UPF6 (0004 + 0010,
BASALT_QWEN4_KV_F6=off|k|v|kv), UPKV (0004 + 0006 + 0010, the interaction build; 0009 is not in it). Every cell is one fresh engine process.
Rules: the unset env of a candidate must dispatch as UP (cells `kvf6-ids-upf6-unset` against `kvf6-ids-up`); the report line is log only, so every
existing stderr line of UPKVREPORT equals UP's; est_s and worst_s are ASSUMPTIONS (nothing was run), derived as in gen_dflash2_cells.bounds."""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_dflash2_cells as g2  # noqa: E402
from server_regress.workload import hash_ids  # noqa: E402

OD2 = ROOT / "results" / "wildfire" / "overdrive2"
OUT = OD2 / "kv-cells.json"
PROFILE = g2.PROFILE
CONTROLS = g2.CONTROLS
F6_ENV = "BASALT_QWEN4_KV_F6"
IDX_ENV = "BASALT_QWEN4_INDEXER_FP8"
F6_MODES = ("off", "k", "v", "kv")


def ids(label):
    f = ROOT / "results" / "wildfire" / "ids" / f"coding_{label}.txt"
    arr = g2.read_ids(f)
    return {"file": f"results/wildfire/ids/coding_{label}.txt", "n": len(arr), "sha": hash_ids(arr)}


def argv(wl, max_context, kv, spec, new, extra=()):
    a = ["--model", "${FOXFIRE_PACK}", "--tokens-file", wl["file"], "--max-context", str(max_context), "--kv", kv, "--spec", str(spec)]
    if spec >= 2:
        a += ["--drafter", "mtp"]
    a += ["--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", PROFILE, "--stats"]
    a += list(extra) + ["--max-new", str(new)]
    return a


def cell(cid, engine, a, wl, max_context, new, spec, evidence, assertions, acceptance, group, kind, env=None, comparison=True, extra=None):
    est, worst = g2.bounds(wl["n"], new, spec)
    c = {"id": cid, "feat": "FEAT-007", "kind": kind, "comparison": comparison, "engine_key": engine, "mode": "generate", "argv": a, "pack": "r0",
         "inputs": [wl["file"], PROFILE], "est_s": est, "worst_s": worst, "evidence_class": evidence, "assertions": assertions, "acceptance": acceptance, "group": group}
    if comparison:
        c["controls"] = CONTROLS
    if env:
        c["env"] = env
    c["workload"] = {"prompt_ids_sha256": wl["sha"], "prompt_tokens": wl["n"], "max_tokens": new, "max_context": max_context, "spec": spec}
    c.update(extra or {})
    return c


STD = ["exit 0", "stderr: all experts resident, prefill 'on the CPU 0', adaptive tier 0 swapped",
       "workload identity (prompt ids SHA-256, prompt tokens, max new) as declared; an invalid_workload cell is excluded from every comparison"]


def alloc_cells():
    out = []
    plan = [("8K", 8192, "8K", "nvfp4"), ("32K", 32768, "32K", "nvfp4"), ("64K", 65536, "32K", "nvfp4"), ("32K-fp16", 32768, "32K", "fp16")]
    for label, maxc, prompt, kv in plan:
        wl = ids(prompt)
        a = argv(wl, maxc, kv, 2, 16)
        out.append(cell(f"kvr-alloc-{label}-upkvreport", "UPKVREPORT", a, wl, maxc, 16, 2, "engine-log claim",
                        STD + ["stderr has `basalt kv: components cuda0 tokens=%d ...` and `basalt kv: components draft cuda0 tokens=%d ...`" % (maxc, maxc),
                               "`total=` of the cuda0 components line equals the second field of `basalt load: kv cuda0` and every term of tools/wildfire/alloc_breakdown.py (session) at %d tokens" % maxc,
                               "`total=` of the draft components line equals `basalt load: kv draft cuda0`"],
                        ["the engine's own split of the allocation (indexer keys `idx_pooled`, K/V pool, RoPE, GDN state, scratch) replaces the inferred one: compare every term "
                         "with `alloc_breakdown.py table` (docs/HAWKEYE_ALLOCATION.md); a term that differs is a finding", "answers whether `kv cuda0` contains the indexer keys (source says yes)"],
                        f"kvr-alloc-{label}", "kv-alloc-report", comparison=False,
                        extra={"measure": {"kv_line": "stderr `basalt load: kv cuda0` and the new `basalt kv: components` lines", "model": "tools/wildfire/alloc_breakdown.py"}}))
    wl = ids("8K")
    a = argv(wl, 8192, "nvfp4", 2, 16)
    out.append(cell("kvr-base-8K-up", "UP", a, wl, 8192, 16, 2, "engine-log claim",
                    STD + ["the stderr and stdout of UP at the same argv, the baseline of kvr-alloc-8K-upkvreport"],
                    ["every stderr line of kvr-alloc-8K-upkvreport except the two `basalt kv: components` lines is equal to this cell's (after removing timings and pids), and the generated ids are identical"],
                    "kvr-alloc-8K", "kv-alloc-report", comparison=True))
    return out


def f6_cells():
    out = []
    wl = ids("8K")
    base = {"decode": "stdout `decode` seconds", "ids": "stdout `output` ids"}
    ids_acc_equal = "the 128 generated ids equal the UP cell's (dispatch of an unset env is the base's)"
    # spec 0 id cells: UP, UPF6 unset/off/k/v/kv
    out.append(cell("kvf6-ids-up", "UP", argv(wl, 8192, "nvfp4", 0, 128), wl, 8192, 128, 0, "measured numerical correctness", STD,
                    ["the base arm: 128 greedy ids recorded"], "kvf6-ids", "kv-f6-ids"))
    for mode in (None,) + F6_MODES:
        cid = "kvf6-ids-upf6-" + (mode or "unset")
        env = {F6_ENV: mode} if mode else None
        legacy = mode in (None, "off")
        acc = ([ids_acc_equal] if legacy else
               ["first differing index of the 128 greedy ids versus kvf6-ids-up is reported (no pass/fail: the bytes of the cache differ by design; K = %s rows, V = %s rows take the f6 scale rule)" %
                (("f6" if mode in ("k", "kv") else "legacy"), ("f6" if mode in ("v", "kv") else "legacy")),
                "within-engine: the same arm with --spec 2 (kvf6-mtp-*) has the same ids as this one (speculation must not change greedy ids)"])
        asr = STD + (["stderr has `Four Over Six writer on (BASALT_QWEN4_KV_F6=%s)` with K rows %s and V rows %s" %
                      (mode, "f6" if mode in ("k", "kv") else "legacy", "f6" if mode in ("v", "kv") else "legacy")] if not legacy else
                     ["stderr has NO `Four Over Six writer on` line (the flag is off)"])
        out.append(cell(cid, "UPF6", argv(wl, 8192, "nvfp4", 0, 128), wl, 8192, 128, 0, "measured numerical correctness", asr, acc, "kvf6-ids", "kv-f6-ids", env=env,
                        extra={"f6_rule": {"K": "f6" if mode in ("k", "kv") else "legacy", "V": "f6" if mode in ("v", "kv") else "legacy"}, "measure": base}))
    # speculation parity and MTP acceptance
    out.append(cell("kvf6-mtp-up", "UP", argv(wl, 8192, "nvfp4", 2, 128), wl, 8192, 128, 2, "measured numerical correctness", STD,
                    ["the base arm with speculation: ids, `speculation` accepted/drafted counts and tokens per round recorded"], "kvf6-mtp", "kv-f6-mtp"))
    for mode in F6_MODES:
        env = {F6_ENV: mode}
        out.append(cell(f"kvf6-mtp-upf6-{mode}", "UPF6", argv(wl, 8192, "nvfp4", 2, 128), wl, 8192, 128, 2, "measured numerical correctness",
                        STD + ["stderr has `basalt mtp: draft layer loaded` (the MTP head drafts into the f6-written draft cache too: mtp/forward.cpp uses kv_append_q4_step)"],
                        ["ids equal the same mode's spec 0 cell kvf6-ids-upf6-%s (speculation parity), else the failure is rollback or verify-window, not numerics" % mode,
                         "acceptance (accepted of drafted, tokens per round) compared with kvf6-mtp-up: f6 is not promoted if acceptance is lower by more than the pre-set margin of docs/SPEC_FOUR_OVER_SIX.md"],
                        "kvf6-mtp", "kv-f6-mtp", env=env))
    # rollback (tools/wildfire/rollback_check.py steps rb_off, rb_on, rb_forced_3, rb_forced_1, rb_rerun) on the combined writer
    steps = [("rb_off", 0, []), ("rb_on", 2, []), ("rb_forced_3", 2, ["--spec-corrupt", "3"]), ("rb_forced_1", 2, ["--spec-corrupt", "1"]), ("rb_rerun", 2, [])]
    for step, spec, extra in steps:
        out.append(cell(f"kvf6-{step.replace('_', '-')}-upf6-kv", "UPF6", argv(wl, 8192, "nvfp4", spec, 64, extra), wl, 8192, 64, spec, "measured numerical correctness",
                        STD, [f"rollback_check.py step `{step}`: the staging step copies this cell's stdout as <dir>/{step}.stdout and runs `tools/wildfire/rollback_check.py <dir>`; "
                              "greedy ids with forced rejections equal the speculation-off reference (rollback leaves no rejected row in the f6-written cache: a rejected draft never shares a scale with a kept row)"],
                        "kvf6-rollback", "kv-f6-rollback", env={F6_ENV: "kv"}, extra={"rollback_step": step}))
    return out


def interaction_cells():
    out = []
    wl = ids("8K")
    out.append(cell("kvx-interaction-upkv-kv", "UPKV", argv(wl, 8192, "nvfp4", 2, 128), wl, 8192, 128, 2, "measured numerical correctness",
                    STD + ["stderr has the `basalt kv: components` lines (0006) and `Four Over Six writer on (BASALT_QWEN4_KV_F6=kv)` (0010)"],
                    ["ids and speculation counts equal kvf6-mtp-upf6-kv (the report cannot change the output)", "the components line is identical to kvr-alloc-8K-upkvreport's apart from timings: f6 does not change a byte count"],
                    "kvx", "kv-interaction", env={F6_ENV: "kv"},
                    extra={"interaction": "0006 + 0010; the FP8 indexer (0009) is not part of this build, so the planned f6 x FP8 indexer interaction cell is blocked (see blocked_cells)"}))
    out.append(cell("kvx-interaction-upkv-unset", "UPKV", argv(wl, 8192, "nvfp4", 2, 128), wl, 8192, 128, 2, "measured numerical correctness", STD,
                    ["ids and speculation counts equal kvf6-mtp-up (an unset env dispatches as UP in the combined build too)"], "kvx", "kv-interaction"))
    return out


def blocked_cells():
    """FP8 indexer cells. engine_key UPFP8IDX does not exist: patch 0009 was not reached (docs/HAWKEYE_ALLOCATION.md section 7), so these are
    specifications and NOT cells of this file's `cells` (load_all does not see them). Variants are separately selectable by env."""
    out = []
    spec_prompts = [("32K", ids("32K"), 32768), ("128K", ids("128K"), 131072)]
    for label, wl, maxc in spec_prompts:
        for mode in ("off", "row", "g32"):
            out.append({"id": f"kvidx-ids-{label}-{mode}", "feat": "FEAT-007", "engine_key": "UPFP8IDX (not built)", "mode": "generate", "env": {IDX_ENV: mode},
                        "argv": argv(wl, maxc, "nvfp4", 0, 128), "inputs": [wl["file"], PROFILE], "evidence_class": "measured numerical correctness",
                        "paired_with": f"kvidx-ids-{label}-off", "blocked_on": "patch 0009 not reached",
                        "assertions": STD, "acceptance": ["block-set recall against the FP32 indexer is not measurable from ids: this cell records the greedy ids; the recall comes from the paired retrieval cell"
                                                         if mode != "off" else "the FP32 reference arm of the pair"]})
    out.append({"id": "kvidx-alloc-8K", "feat": "FEAT-007", "engine_key": "UPFP8IDX (not built)", "mode": "generate", "env": {IDX_ENV: "row"},
                "argv": argv(ids("8K"), 8192, "nvfp4", 2, 16), "evidence_class": "engine-log claim", "blocked_on": "patch 0009 not reached",
                "acceptance": ["`idx_pooled` of the 0006 components line drops from 1,280 B per position to 330 B (row) or 360 B (g32): the saving is read, not inferred; counted once"]})
    out.append({"id": "kvidx-retrieval-serve", "feat": "FEAT-007", "engine_key": "UPFP8IDX (not built)", "mode": "serve", "scenario": "long-retrieval",
                "env": {IDX_ENV: "row"}, "paired_with": "the same scenario with the env unset on UP (server-cells.json `long-retrieval`)", "blocked_on": "patch 0009 not reached",
                "acceptance": ["needle retrieved at 8192 and 32768 positions as in the FP32 arm; paired prompts, same engine flags"]})
    out.append({"id": "kvx-f6-x-fp8idx", "feat": "FEAT-007", "engine_key": "UPKV + 0009 (not built)", "mode": "generate", "env": {F6_ENV: "kv", IDX_ENV: "row"},
                "blocked_on": "patch 0009 not reached", "acceptance": ["interaction of the two storage changes on one prompt: ids versus each alone"]})
    return out


def build():
    cells = alloc_cells() + f6_cells() + interaction_cells()
    return cells


def document():
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "engine_keys": ["UP", "UPKVREPORT", "UPF6", "UPKV"],
            "env": {F6_ENV: "off|k|v|kv (patch 0010; unset = off = UP dispatch)", IDX_ENV: "off|row|g32 (patch 0009: NOT REACHED)"},
            "selectable_separately": {"f6": "UPF6 engine, env BASALT_QWEN4_KV_F6 = k | v | kv (series.upstream-f6)", "report": "UPKVREPORT engine (series.upstream-kvreport)",
                                      "fp8_indexer": "blocked: patch 0009 not reached", "interaction": "UPKV (series.upstream-kv: report + f6)"},
            "not_defined": [
                {"what": "attention_fidelity inputs from the engine (pre-quantization Q/K/V of the 10 attention layers)",
                 "reason": "no engine dump exists for Qwen4: it needs device-to-host copies inside captured verify graphs (the same reason FEAT-001 did not define BASALT_QWEN4_DUMP_LAYERS); "
                           "tools/quantize/kv_profiles.py attention_fidelity runs on synthetic data on this host (tests/quantize), not on captures"},
                {"what": "teacher-forced logit-level f6 error (docs/SPEC_FOUR_OVER_SIX.md: 'check logit-level error, not only block SSE')",
                 "reason": "needs the forced-score serve protocol of correctness-cells.json (tf-*) with a per-mode engine: a later step can add tf-f6-* cells after the id cells above show which modes differ"}],
            "limits": ["est_s and worst_s are assumptions (nothing was run)", "the id cells compare greedy ids at 8K (one prompt); retrieval and tool-call accuracy at 16K to 256K need cells of the planned size in a later step",
                       "numerics of the fused decode TU (built --use_fast_math) can differ from kv_q4.cu's by approximate division in the amax/6 and E2M1 steps; golden vectors cover the IEEE kv_q4.cu rule"],
            "cells": build(), "blocked_cells": blocked_cells()}


def main(argv_):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv_)
    text = json.dumps(document(), indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    print(f"{len(json.loads(text)['cells'])} cells, {len(json.loads(text)['blocked_cells'])} blocked -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
