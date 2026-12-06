#!/usr/bin/env python3
"""FIREBREAK speculation report (CPU; reads spec_bench_client.py outputs, runs nothing).
  spec_report.py --workloads DIR --bench FILE [FILE ...] --out DIR [--pack PACK --checkpoint DIR --tools DIR]
Writes DIR/report.json, DIR/report.md and DIR/depth_policy.json.
Arms are named by the bench client's --arm: s0 (no speculation), mtp2, mtp4, mtp8, a `-nolookup` suffix for prompt lookup disabled (`--suffix-draft 0`), dflash2-* (only
after correctness recovery). Everything is reported per request first; the aggregates are built from those rows:
  general coding score    per arm: the MEAN over the novel classes of the per-class MEDIAN decode tok/s. A class counts once however many requests it has, and a median
                          ignores one extreme request, so a copy-heavy request cannot lift it. Requests of the copy-heavy class never enter it.
  reclassification        a request of a novel class whose MEASURED recoverability (completion retokenized, 4-grams with a letter, against the prompt ids) is at least
                          RECLASSIFY_AT moves to the copy-like table and out of the general score, and is listed. The class label is a pre-run estimate; this is the measurement.
  copy-heavy table        reported alone, never averaged into the general score.
  invalid requests        counts_valid false (no usage), an error, or a prompt-token count more than 3 % from the workload's: listed, excluded from every aggregate.
  depth policy            per class, the arm with the highest median tok/s among arms that completed every request of the class, with the margin over the runner-up. Advisory:
                          nothing applies it; a promotion decision needs the owner."""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_spec_workloads as gw  # noqa: E402
RECLASSIFY_AT = 0.50
PROMPT_TOLERANCE = 0.03
def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None
def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None
def measured_recoverability(prompt_ids, completion_ids, is_alpha):
    return (gw.recoverability(prompt_ids, completion_ids, 4, None, is_alpha), gw.recoverability(prompt_ids, completion_ids, 8))
def request_row(rec: dict, item: dict, retokenize=None, prompt_ids=None, is_alpha=None) -> dict:
    """One per-request row: the bench record plus the workload's identity and the measured recoverability (None when no tokenizer is given)."""
    errs = []
    if not rec.get("counts_valid"):
        errs.append(rec.get("error") or "no usage counts")
    dev = rec.get("prompt_tokens_deviation")
    if dev is not None and abs(dev) > PROMPT_TOLERANCE:
        errs.append(f"prompt tokens {rec.get('prompt_tokens')} are {dev:+.1%} from the workload's {rec.get('expected_prompt_tokens')}")
    row = {"id": rec["id"], "arm": rec["arm"], "cls": item["cls"], "label": item["label"], "k": item["k"], "copy_heavy": item["copy_heavy"],
           "prompt_tokens": rec.get("prompt_tokens"), "completion_tokens": rec.get("completion_tokens"), "ttft_s": rec.get("ttft_s"),
           # the server's committed-token rate when its done line matched (throughput_accounting basis); the client event-span rate counts reasoning tokens the stream never
           # shows, so it is read only when no server rate exists, and `rate_source` says which one a figure is
           "decode_tok_s": rec["engine_decode_tok_s"] if rec.get("engine_decode_tok_s") is not None else rec.get("decode_tok_s"),
           "rate_source": "server_done_line" if rec.get("engine_decode_tok_s") is not None else "client_event_span_uncorrected",
           "engine_decode_tok_s": rec.get("engine_decode_tok_s"), "finish_reason": rec.get("finish_reason"),
           "reference_recoverability_4gram": item["recoverability_4gram"], "measured_recoverability_4gram": None, "measured_recoverability_8gram": None,
           "valid": not errs, "invalid_reasons": errs}
    done = rec.get("done")
    if done and done.get("drafts_offered"):
        row["draft_acceptance"] = done["drafts_accepted"] / done["drafts_offered"]
        row["windows"] = done.get("windows")
    if retokenize and prompt_ids and rec.get("completion_text"):
        m4, m8 = measured_recoverability(prompt_ids(item), retokenize(rec["completion_text"]), is_alpha)
        row["measured_recoverability_4gram"], row["measured_recoverability_8gram"] = m4, m8
    row["copy_like"] = bool(item["copy_heavy"] or (row["measured_recoverability_4gram"] is not None and row["measured_recoverability_4gram"] >= RECLASSIFY_AT))
    row["reclassified"] = bool(not item["copy_heavy"] and row["copy_like"])
    return row
def aggregate_arm(rows: list[dict]) -> dict:
    """Aggregates of one arm's rows. The general score takes only valid, novel, non-reclassified rows."""
    valid = [r for r in rows if r["valid"]]
    novel = [r for r in valid if not r["copy_like"]]
    copy = [r for r in valid if r["copy_like"]]
    by_cls: dict[str, dict] = {}
    for cls in sorted({r["cls"] for r in novel}):
        sel = [r for r in novel if r["cls"] == cls]
        by_cls[cls] = {"requests": len(sel), "median_tok_s": median(r["decode_tok_s"] for r in sel), "mean_tok_s": mean(r["decode_tok_s"] for r in sel),
                       "median_ttft_s": median(r["ttft_s"] for r in sel), "completion_tokens": sum(r["completion_tokens"] for r in sel)}
    by_label = {}
    for label in sorted({r["label"] for r in novel}, key=lambda s: gw.CONTEXTS[s]):
        meds = [median(r["decode_tok_s"] for r in novel if r["cls"] == c and r["label"] == label) for c in sorted({r["cls"] for r in novel if r["label"] == label})]
        by_label[label] = {"general_coding_score_tok_s": mean(meds), "classes": len(meds)}
    cmeds = [v["median_tok_s"] for v in by_cls.values() if v["median_tok_s"] is not None]
    copy_by_label = {}
    for label in sorted({r["label"] for r in copy}, key=lambda s: gw.CONTEXTS[s]):
        copy_by_label[label] = {"requests": len([r for r in copy if r["label"] == label]), "median_tok_s": median(r["decode_tok_s"] for r in copy if r["label"] == label)}
    return {"requests": len(rows), "valid": len(valid), "invalid": [{"id": r["id"], "reasons": r["invalid_reasons"]} for r in rows if not r["valid"]],
            "general_coding_score_tok_s": mean(cmeds) if cmeds else None, "novel_classes": by_cls, "novel_by_label": by_label,
            "copy_like": {"requests": len(copy), "median_tok_s": median(r["decode_tok_s"] for r in copy), "by_label": copy_by_label,
                          "never_in_general_score": True},
            "reclassified": [r["id"] for r in valid if r["reclassified"]],
            "median_draft_acceptance_novel": median(r.get("draft_acceptance") for r in novel), "median_draft_acceptance_copy": median(r.get("draft_acceptance") for r in copy)}
def depth_policy(per_arm: dict[str, dict], rows_by_arm: dict[str, list[dict]]) -> dict:
    """Per class and copy-like group: the best arm among arms that completed every request of the group."""
    groups: dict[str, dict[str, list[dict]]] = {}
    for arm, rows in rows_by_arm.items():
        for r in rows:
            g = "copy_heavy:" + r["cls"] if r["copy_like"] else "novel:" + r["cls"]
            groups.setdefault(g, {}).setdefault(arm, []).append(r)
    expected = {g: max(len(v) for v in arms.values()) for g, arms in groups.items()}
    out = {}
    for g, arms in sorted(groups.items()):
        cand = {}
        for arm, rs in arms.items():
            if len(rs) == expected[g] and all(r["valid"] for r in rs):
                cand[arm] = median(r["decode_tok_s"] for r in rs)
        cand = {a: v for a, v in cand.items() if v is not None}
        ranked = sorted(cand.items(), key=lambda kv: -kv[1])
        out[g] = {"ranked": [{"arm": a, "median_tok_s": v} for a, v in ranked], "best_arm": ranked[0][0] if ranked else None,
                  "margin_over_runner_up": (ranked[0][1] / ranked[1][1] - 1.0) if len(ranked) > 1 and ranked[1][1] else None,
                  "arms_excluded_incomplete": sorted(set(rows_by_arm) - set(cand))}
    return {"advisory": True, "applied_by": None, "note": "nothing consumes this file; adopting a depth policy is an owner decision", "groups": out}
def build_report(bench_docs: list[dict], index: dict, retokenize=None, prompt_ids=None, is_alpha=None) -> dict:
    rows_by_arm: dict[str, list[dict]] = {}
    for doc in bench_docs:
        for rec in doc["requests"]:
            item = index.get(rec["id"])
            if item is None:
                continue
            rows_by_arm.setdefault(doc["arm"], []).append(request_row(rec, item, retokenize, prompt_ids, is_alpha))
    per_arm = {arm: aggregate_arm(rows) for arm, rows in rows_by_arm.items()}
    base = per_arm.get("s0")
    for arm, agg in per_arm.items():
        agg["general_score_vs_s0"] = (agg["general_coding_score_tok_s"] / base["general_coding_score_tok_s"]
                                      if base and base["general_coding_score_tok_s"] and agg["general_coding_score_tok_s"] else None)
        agg["copy_median_vs_s0"] = (agg["copy_like"]["median_tok_s"] / base["copy_like"]["median_tok_s"]
                                    if base and base["copy_like"]["median_tok_s"] and agg["copy_like"]["median_tok_s"] else None)
    return {"definitions": __doc__, "arms": sorted(rows_by_arm), "per_request": [r for arm in sorted(rows_by_arm) for r in rows_by_arm[arm]],
            "per_arm": per_arm, "depth_policy": depth_policy(per_arm, rows_by_arm)}
def fmt(x, spec=".1f"):
    return "-" if x is None else format(x, spec)
def render_md(rep: dict) -> str:
    L = ["# Speculation report", "", "## Per request", "", "| arm | id | prompt | completion | TTFT s | tok/s | measured rec4 | accept | valid |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rep["per_request"]:
        L.append(f"| {r['arm']} | {r['id']} | {r['prompt_tokens']} | {r['completion_tokens']} | {fmt(r['ttft_s'], '.2f')} | {fmt(r['decode_tok_s'])} | "
                 f"{fmt(r['measured_recoverability_4gram'], '.2f')} | {fmt(r.get('draft_acceptance'), '.2f')} | {'yes' if r['valid'] else 'NO'} |")
    L += ["", "## General coding score (novel classes only; mean of per-class medians)", "", "| arm | score tok/s | vs s0 | classes | reclassified |", "|---|---|---|---|---|"]
    for arm, a in rep["per_arm"].items():
        L.append(f"| {arm} | {fmt(a['general_coding_score_tok_s'])} | {fmt(a['general_score_vs_s0'], '.2f')} | {len(a['novel_classes'])} | {', '.join(a['reclassified']) or '-'} |")
    L += ["", "## Copy-heavy and copy-like requests (reported alone)", "", "| arm | requests | median tok/s | vs s0 |", "|---|---|---|---|"]
    for arm, a in rep["per_arm"].items():
        L.append(f"| {arm} | {a['copy_like']['requests']} | {fmt(a['copy_like']['median_tok_s'])} | {fmt(a['copy_median_vs_s0'], '.2f')} |")
    L += ["", "## Depth policy (advisory)", "", "| group | best arm | margin | ranked |", "|---|---|---|---|"]
    for g, v in rep["depth_policy"]["groups"].items():
        L.append(f"| {g} | {v['best_arm']} | {fmt(v['margin_over_runner_up'], '.1%') if v['margin_over_runner_up'] is not None else '-'} | "
                 + ", ".join(f"{x['arm']} {x['median_tok_s']:.1f}" for x in v["ranked"]) + " |")
    return "\n".join(L) + "\n"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workloads", required=True)
    ap.add_argument("--bench", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pack")
    ap.add_argument("--checkpoint")
    ap.add_argument("--tools", default=str(HERE.parents[1] / "third_party" / "basalt" / "tools"))
    a = ap.parse_args(argv)
    wl = pathlib.Path(a.workloads)
    index = json.loads((wl / "workloads.json").read_text())["items"]
    docs = [json.loads(pathlib.Path(p).read_text()) for p in a.bench]
    retok = prompt_ids = is_alpha = None
    if a.pack and a.checkpoint:
        tok, enc, _ = gw.make_encoder(pathlib.Path(a.pack), pathlib.Path(a.checkpoint), pathlib.Path(a.tools))
        is_alpha = gw.alpha_test(tok)
        def retok(text):
            return tok.encode(text, parse_special=False)
        cache: dict[str, list[int]] = {}
        def prompt_ids(item):
            if item["id"] not in cache:
                f = wl / f"{item['id']}.ids"
                cache[item["id"]] = ([int(x) for x in f.read_text().replace("\n", "").split(",") if x] if f.exists()
                                     else enc.render_tokens(gw.messages_for(item["recipe"]), None, add_generation_prompt=True))
            return cache[item["id"]]
    rep = build_report(docs, index, retok, prompt_ids, is_alpha)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    (out / "report.md").write_text(render_md(rep))
    (out / "depth_policy.json").write_text(json.dumps(rep["depth_policy"], indent=1, sort_keys=True) + "\n")
    print(render_md(rep))
    return 0
if __name__ == "__main__":
    sys.exit(main())
