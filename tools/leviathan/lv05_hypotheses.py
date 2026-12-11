#!/usr/bin/env python3
"""LV-05: the six hypotheses for the FP8 indexer's L6 difference (147 vs 145 validated tasks), each with its test, its numbers and its verdict,
computed from the recorded data.  Writes tools/leviathan/data/lv05_hypotheses.json.
Inputs (all in the repo): data/lv05_taskdiff.json, data/lv05_trace_report.json (job lv05-trace), .agents/tasks/lv05/raw/aux/pw (when present)
(job lv05-aux, kept in data/lv05_rndcheck.json and data/lv05_pw.json), data/lv05_qref_paired.json (job lv05-qref34k), data/lv05_ctx_analysis.json (jobs lv05-ctx, lv05-ctx2, when present)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "tools/leviathan/data"
sys.path.insert(0, str(ROOT / "tools/leviathan"))
import lv05_trace_report as R   # out_text, corpus


def load(p):
    return json.load(open(p))


td = load(D / "lv05_taskdiff.json"); tr = load(D / "lv05_trace_report.json")
rc = load(D / "lv05_rndcheck.json")["total"]
qp = load(D / "lv05_qref_paired.json")
ctx = load(D / "lv05_ctx_analysis.json") if (D / "lv05_ctx_analysis.json").exists() else None
c32, c8 = R.corpus("as-hk-fp32-D8"), R.corpus("as-hk-fp8-D8")
pw = {}
RAWPW = ROOT / ".agents/tasks/lv05/raw/aux/pw"
if RAWPW.exists():   # computed from the job's responses, then kept in data/ so the tool also runs from a clean checkout
    for t in tr["named"]:
        a = load(RAWPW / f"fp32/{t}/rep0/response.json"); b = load(RAWPW / f"fp8/{t}/rep0/response.json")
        pw[t] = {"fp32_equals_corpus": R.out_text(a["message"]) == R.out_text(c32[t]), "fp8_equals_corpus": R.out_text(b["message"]) == R.out_text(c8[t]),
                 "prompt_tokens": (a.get("usage") or {}).get("prompt_tokens")}
    (D / "lv05_pw.json").write_text(json.dumps(pw, indent=1))
else:
    pw = load(D / "lv05_pw.json")
sm = {t: e["selmatch"] for t, e in tr["named"].items()}
S = tr["summary"]
cached = {a: sum((json.loads(l).get("usage", {}).get("prompt_tokens_details") or {}).get("cached_tokens", 0) for l in open(R.RAW / a / "L6-full/responses.jsonl"))
          for a in ("as-hk-fp32-D8", "as-hk-fp8-D8", "as-int-fp8-D8")}


def rng(key, f=min):
    return f(s[key]["p0" if key == "selection_overlap" else "p50"] for s in sm.values())


H = [
    {"id": "H1", "name": "key rounding (scale-free E4M3 pooled keys)", "verdict": "CONFIRMED (root cause of the output change)",
     "test": "lv05dbgrnd: FP32 storage and FP32 kernels, pooled keys replaced by their E4M3-rounded values (code then decode). If rounding alone causes the difference, it must equal real FP8 storage.",
     "evidence": {"tasks_lost_and_gained_run": S["tasks_with_rounding_only"], "rounding_only_output_equals_fp8": S["rounding_only_equals_fp8"],
                  "score_arrays_compared": rc["layer_rows"], "score_arrays_bit_equal_rounding_only_vs_fp8": rc["score_arrays_equal"], "max_abs_score_difference": rc["max_abs_score_diff"],
                  "selections_identical": rc["selection_equal"], "fp32_vs_fp8_score_arrays_bit_equal": rc["fp32_vs_fp8_score_arrays_equal"],
                  "per_layer_row_score_error": {t: {"rel_to_abs_p50": s["score_error_rel_to_abs"]["p50"], "rel_to_abs_p90": s["score_error_rel_to_abs"]["p90"], "sigma_z_rms": s["rounding_sigma_z_rms"]} for t, s in sm.items()}}},
    {"id": "H2", "name": "selection change at the cutoff", "verdict": "CONFIRMED (the mechanism from rounded keys to different outputs)",
     "test": "per layer and row, FP32 vs FP8 selected block sets from the engine's own selection trace (BASALT_QWEN4_QSA_TRACE) and block scores (lv05dbg score trace), up to the first decorrelated window",
     "evidence": {"tasks": {t: {"layer_rows": s["rows_layers_compared"], "paired_windows": s["paired_windows"], "overlap_mean": s["selection_overlap"]["mean"], "overlap_min": s["selection_overlap"]["p0"],
                                "share_layer_rows_identical": s["selection_overlap"]["share_identical"], "symmetric_difference_blocks_median": s["symmetric_difference_blocks"]["p50"],
                                "changed_blocks_within_3sigma_of_cutoff": s["share_changed_within_3sigma"], "all_blocks_within_3sigma_of_cutoff": s["share_all_blocks_within_3sigma"],
                                "dropped_block_rank_minus_K_median": s["dropped_rank_minus_K"]["p50"], "added_block_rank_minus_K_median": s["added_rank_minus_K"]["p50"]} for t, s in sm.items()},
                  "note": "no layer-row of those compared kept its FP32 selection; the changed blocks sit at the cutoff (98-99% within 3 sigma of it, against 13-43% of all blocks), where the score density is high, so a score error of 0.11-0.23 std moves hundreds of blocks."}},
    {"id": "H3", "name": "score accumulation (decode order, precision, kernel variant)", "verdict": "EXCLUDED",
     "test": "the FP32-storage rounding-only engine runs the FP32 score kernels, the FP8 engine the E4M3 kernel template. Equal scores float for float rule out any accumulation difference.",
     "evidence": {"layer_rows": rc["layer_rows"], "bit_equal": rc["score_arrays_equal"], "max_abs_score_difference": rc["max_abs_score_diff"],
                  "code": "qsa_fp8.cuh: the FP8 template decodes four codes to FP32 and feeds the same FP32 dot products in the same order (kernel body unchanged)"}},
    {"id": "H4", "name": "pooled layout (one-byte rows, stride, spare row)", "verdict": "EXCLUDED",
     "test": "the rounding-only engine keeps the FP32 row layout (4 bytes a value, own stride and spare row); the FP8 engine uses 1-byte rows. Outputs and scores are identical.",
     "evidence": {"outputs_equal": f"{S['rounding_only_equals_fp8']}/{S['tasks_with_rounding_only']}", "scores_bit_equal": f"{rc['score_arrays_equal']}/{rc['layer_rows']}"}},
    {"id": "H5", "name": "snapshot / lifecycle (conversation snapshot, restore, parked reuse of FP8 rows)", "verdict": "EXCLUDED for the L6 difference",
     "test": "(a) L6 requests use fresh prompts: cached tokens summed over all 185 responses of each arm; (b) the rounding-only engine shares none of the FP8 coding/restore code yet reproduces FP8; (c) solo fresh-server runs reproduce the six-worker corpus output; (d) AS-01 state probe `as01-state2` (isolation, parking reuse, cancellation) passed on the FP8 engines (docs/aftershock/AS01_HAWKEYE.md).",
     "evidence": {"cached_tokens_in_responses": cached, "solo_run_equals_corpus_fp8": S["named_fp8_equals_corpus"], "of": S["named_tasks"], "rounding_only_equals_fp8": S["rounding_only_equals_fp8"]}},
    {"id": "H6", "name": "different prompt execution path (chunked prefill vs BASALT_QWEN4_PROMPT_WHOLE)", "verdict": "EXCLUDED",
     "test": "the four named tasks with BASALT_QWEN4_PROMPT_WHOLE=1 on the lv05dbg engine reproduce the corpus (chunked) output for FP32 and for FP8; both arms use the same prompt path in the corpus.",
     "evidence": {"pw_equals_corpus": pw}},
]
result = {
    "summary": (
        "The FP8 indexer changes outputs because it stores unscaled E4M3 pooled keys: the rounded values move the block scores by a median {p50:.0f}-{p50b:.0f}% of their value "
        "(p90 {p90:.0f}-{p90b:.0f}%), so on average {lo:.0f}-{hi:.0f}% of the selected blocks of a layer row are swapped around the selection cutoff (no layer row of the {n} compared kept its FP32 selection), "
        "and a different attended block set moves the decode path at output token {toks} of the four named tasks (decisions between near-duplicate values: onyx vs onix code, DELETE vs PUT, prod vs dev). "
        "Storage layout, score accumulation, snapshots and the prompt path are excluded. The same mechanism flips tasks both ways: {lost} lost, {gained} gained, sign test p={p:.2f}; "
        "FP32 output is reproducible run to run. The L6 net {a} vs {b} is too small to show a systematic loss; the long-context probe (lv05_ctxprobe.py) does measure one with reasoning: {r32}/{rn} slots exact for FP32 against {r8}/{rn} for FP8 (FP32-only {rf} slots, FP8-only {rg}, McNemar p={rp:.4f}), and a null without reasoning ({n32}/{nn} against {n8}/{nn}).").format(
        r32=ctx["reasoning_low"]["pooled"]["fp32_ok"], r8=ctx["reasoning_low"]["pooled"]["fp8_ok"], rn=ctx["reasoning_low"]["pooled"]["slots"], rf=ctx["reasoning_low"]["pooled"]["fp32_only_ok"],
        rg=ctx["reasoning_low"]["pooled"]["fp8_only_ok"], rp=ctx["reasoning_low"]["pooled"]["mcnemar_exact_p"],
        n32=ctx["no_reasoning"]["pooled"]["fp32_ok"], n8=ctx["no_reasoning"]["pooled"]["fp8_ok"], nn=ctx["no_reasoning"]["pooled"]["slots"],
        p50=100 * min(s_["score_error_rel_to_abs"]["p50"] for s_ in sm.values()), p50b=100 * max(s_["score_error_rel_to_abs"]["p50"] for s_ in sm.values()),
        p90=100 * min(s_["score_error_rel_to_abs"]["p90"] for s_ in sm.values()), p90b=100 * max(s_["score_error_rel_to_abs"]["p90"] for s_ in sm.values()),
        lo=100 * (1 - max(s_["selection_overlap"]["mean"] for s_ in sm.values())), hi=100 * (1 - min(s_["selection_overlap"]["mean"] for s_ in sm.values())),
        n=sum(s_["rows_layers_compared"] for s_ in sm.values()), toks=sorted({e["fp32_vs_fp8_first_diverging_token"] for e in tr["named"].values()}),
        lost=td["lost_count"], gained=td["gained_count"], p=td["sign_test_lost_vs_gained_p"], a=td["validated"]["as-hk-fp32-D8"], b=td["validated"]["as-hk-fp8-D8"]),
    "named_task_divergence": {t: {"prompt_tokens": e["prompt_tokens"], "first_diverging_output_token": e["fp32_vs_fp8_first_diverging_token"], "first_token_equal": e["first_token_equal"],
                                  "fp32_stable_rep0_eq_rep1": e["fp32_stable_rep0_eq_rep1"], "solo_equals_corpus_fp32": e["fp32_equals_corpus_fp32"], "solo_equals_corpus_fp8": e["fp8_equals_corpus_fp8"]}
                              for t, e in tr["named"].items()},
    "hypotheses": H,
    "bf16_reference_check": {"job": "lv05-qref34k", "note": "the BF16 reference holds 417 short chat conversations; only one (8.5K to 32K tokens) is long enough for FP8 selection to differ, so lost/gained L6 prompts cannot be scored against BF16 (no BF16 run of them exists)",
                             "paired": {k: qp[k] for k in qp if k != "differing_conversations"}, "differing_conversation": qp["differing_conversations"]},
    "ctx_probe": {k: ctx[k]["pooled"] for k in ("no_reasoning", "reasoning_low")} if ctx else None,
}
(D / "lv05_hypotheses.json").write_text(json.dumps(result, indent=1))
print(json.dumps({h["id"]: h["verdict"] for h in H}, indent=1))
print(result["summary"])
