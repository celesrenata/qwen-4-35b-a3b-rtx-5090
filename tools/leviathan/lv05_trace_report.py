#!/usr/bin/env python3
"""LV-05: report of the fetched lv05_trace job tree (esnixi /var/lib/foxfire/leviathan/lv05/trace) against the L6 corpus arms.
  lv05_trace_report.py TREE [--out tools/leviathan/data/lv05_trace_report.json]
Reads TREE/{named,dbg18,rnd18}/<arm>/<task>/rep<k>/response.json (the engine's own reply), TREE/selmatch-<task>.json and the grade files.
Questions it answers from data:
  1. Does a solo spec-0 run on the lv05dbg engine reproduce the corpus (spec 8, six workers) output of each arm?  (FP32 and FP8, per task)
  2. Is the FP32 output stable run to run (rep0 == rep1), so a FP32/FP8 divergence is attributable?
  3. Where do FP32 and FP8 first diverge: output token index (engine's /tokenize ids) and character, against the prompt length.
  4. Rounding-only (FP32 storage holding E4M3-rounded values, FP32 scores) against real FP8 storage: equal outputs on the 18 lost/gained tasks?
"""
import argparse, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / ".agents/tasks/overclock/raw/a01/r1"


def out_text(r):
    parts = ["R:" + (r.get("reasoning") or r.get("reasoning_content") or ""), "C:" + (r.get("content") or "")]
    for tc in r.get("tool_calls") or []:
        f = tc.get("function", {})
        parts.append("T:" + f.get("name", "") + "(" + f.get("arguments", "") + ")")
    return "\n".join(parts)


def corpus(arm):
    return {json.loads(l)["id"]: json.loads(l) for l in open(RAW / arm / "L6-full/responses.jsonl")}


def first_diff(a, b):
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def load(tree, grp, arm, task, rep=0):
    p = tree / grp / arm / task / f"rep{rep}" / "response.json"
    return json.load(open(p)) if p.exists() else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("tree"); ap.add_argument("--out", default=str(ROOT / "tools/leviathan/data/lv05_trace_report.json"))
    a = ap.parse_args(); tree = pathlib.Path(a.tree)
    c32, c8 = corpus("as-hk-fp32-D8"), corpus("as-hk-fp8-D8")
    td = json.load(open(ROOT / "tools/leviathan/data/lv05_taskdiff.json"))
    lost = [x["id"] for x in td["lost"]]; gained = [x["id"] for x in td["gained"]]
    res = {"named": {}, "all18": {}, "summary": {}}
    for t in sorted(p.name for p in (tree / "named/fp32").iterdir()):
        r32 = [load(tree, "named", "fp32", t, k) for k in (0, 1)]; r8 = [load(tree, "named", "fp8", t, k) for k in (0, 1)]
        ids32 = (r32[0] or {}).get("gen_token_ids"); ids8 = (r8[0] or {}).get("gen_token_ids")
        tok_div = first_diff(ids32, ids8) if ids32 and ids8 else None
        txt32, txt8 = out_text(r32[0]["message"]), out_text(r8[0]["message"])
        e = {
            "prompt_tokens": (r32[0].get("usage") or {}).get("prompt_tokens"),
            "fp32_stable_rep0_eq_rep1": out_text(r32[0]["message"]) == out_text(r32[1]["message"]) and (r32[0].get("gen_token_ids") == r32[1].get("gen_token_ids")),
            "fp8_stable_rep0_eq_rep1": out_text(r8[0]["message"]) == out_text(r8[1]["message"]) and (r8[0].get("gen_token_ids") == r8[1].get("gen_token_ids")),
            "fp32_equals_corpus_fp32": txt32 == out_text(c32[t]), "fp8_equals_corpus_fp8": txt8 == out_text(c8[t]),
            "fp32_vs_fp8_first_diverging_token": tok_div, "fp32_vs_fp8_first_diverging_char": first_diff(txt32, txt8),
            "fp32_tokens": len(ids32 or []), "fp8_tokens": len(ids8 or []),
            "first_token_equal": bool(ids32 and ids8 and ids32[0] == ids8[0]),
        }
        sm = tree / f"selmatch-{t}.json"
        if sm.exists():
            e["selmatch"] = json.load(open(sm))
        res["named"][t] = e
    ok_f32 = ok_f8 = ok_rnd = n = n_rnd = 0
    for t in lost + gained:
        r32 = load(tree, "dbg18", "fp32", t); r8 = load(tree, "dbg18", "fp8", t); rr = load(tree, "rnd18", "rnd", t)
        if not (r32 and r8):
            continue
        n += 1
        t32, t8 = out_text(r32["message"]), out_text(r8["message"])
        e = {"set": "lost" if t in lost else "gained", "fp32_equals_corpus_fp32": t32 == out_text(c32[t]), "fp8_equals_corpus_fp8": t8 == out_text(c8[t]),
             "fp32_neq_fp8": t32 != t8}
        ok_f32 += e["fp32_equals_corpus_fp32"]; ok_f8 += e["fp8_equals_corpus_fp8"]
        if rr:
            n_rnd += 1
            tr = out_text(rr["message"])
            e["rounding_only_equals_fp8"] = tr == t8
            e["rounding_only_equals_fp32"] = tr == t32
            ok_rnd += e["rounding_only_equals_fp8"]
            e["rounding_only_token_ids_equal_fp8"] = rr.get("gen_token_ids") == r8.get("gen_token_ids")
        res["all18"][t] = e
    res["summary"] = {
        "tasks_with_dbg18_pair": n, "dbg_fp32_equals_corpus_fp32": ok_f32, "dbg_fp8_equals_corpus_fp8": ok_f8,
        "dbg_fp32_differs_from_dbg_fp8": sum(1 for e in res["all18"].values() if e["fp32_neq_fp8"]),
        "tasks_with_rounding_only": n_rnd, "rounding_only_equals_fp8": ok_rnd,
        "named_fp32_stable": sum(1 for e in res["named"].values() if e["fp32_stable_rep0_eq_rep1"]), "named_tasks": len(res["named"]),
        "named_fp32_equals_corpus": sum(1 for e in res["named"].values() if e["fp32_equals_corpus_fp32"]),
        "named_fp8_equals_corpus": sum(1 for e in res["named"].values() if e["fp8_equals_corpus_fp8"]),
    }
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res["summary"], indent=1))
    for t, e in res["named"].items():
        print(t, {k: e[k] for k in ("prompt_tokens", "fp32_stable_rep0_eq_rep1", "fp32_equals_corpus_fp32", "fp8_equals_corpus_fp8", "fp32_vs_fp8_first_diverging_token", "first_token_equal")})


if __name__ == "__main__":
    main()
