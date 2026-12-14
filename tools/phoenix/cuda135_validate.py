#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5 comparison evidence recorder (CPU only; reads the files a cell produced, runs nothing). It is breakout_validate.py (guard, gate, per-cell checks, unchanged) over the
cuda135_cells.py cell table, plus two steps:
  cuda135_validate.py chunk   --run-root R --plan-id P --breakout-root B --out FILE --default N   choose the large-chunk size from BREAKOUT's BO-PF-32K / BO-PF-rep verdicts (read only)
  cuda135_validate.py compare --run-root R --plan-id P                                              the matched 13.3 / 13.5 comparison and the pre-registered PASS_RULE
Every other command (guard, gate, summary, precondition) is the one of stage1_validate.py / breakout_validate.py."""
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
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import agreement_parse as ap_  # noqa: E402
import breakout_validate as bv  # noqa: E402
import cuda135_cells as cc  # noqa: E402
import divergence  # noqa: E402
import parse_nsys as pn  # noqa: E402
import stage1_validate as sv  # noqa: E402
bv.bc = cc                                                       # the cell table, sc, n_ids that breakout_validate's checks read
bv.SCORE_REF.update({"CX-TF-33-w1-b": "CX-TF-33-w1-a", "CX-TF-35-w1-a": "CX-TF-33-w1-a", "CX-TF-35-w3-a": "CX-TF-33-w3-a"})
SCHEMA = sv.SCHEMA
FAMILIES = ("gr_down_staged", "hc_fused", "dm_gu", "dm_peer", "dm_glue_gu", "native_down_sub8", "native_down_multi", "q80p_rows", "mul_mat_q", "prefill::fp4", "prefill::i8")
PDL_FAMILIES = ("gr_down_staged", "hc_fused")
def jload(p) -> dict | None:
    try:
        return json.loads(pathlib.Path(p).read_text())
    except (OSError, ValueError):
        return None
# ---------------------------------------------------------------------------------------------------------------------------- chunk
def chunk(a) -> int:
    """fastest chunk in CHUNK_CHOICES by the mean of the median 32K prefill rates BREAKOUT measured (BO-PF-32K sweep, BO-PF-rep repeats); chunks whose ids differed from BREAKOUT's chunk-256
    control are excluded unless none is left; the default stands when BREAKOUT has no usable result. Read only on BREAKOUT's run root."""
    root = pathlib.Path(a.breakout_root)
    sweep = jload(root / "gates" / "BO-PF-32K.verdict.json")
    rep = jload(root / "gates" / "BO-PF-rep.verdict.json")
    doc = {"schema": SCHEMA, "cell": "CX-chunk", "plan_id": a.plan_id, "run_root": str(a.run_root), "kind": "decision", "measured": {}, "problems": [], "evidence_sha256": {}}
    table: dict[str, list[float]] = {}
    ids_ok: dict[str, bool] = {}
    for name, d in (("BO-PF-32K", sweep), ("BO-PF-rep", rep)):
        if not d or d.get("verdict") not in ("recorded", "pass"):
            continue
        m = d.get("measured", {})
        for var, st in (m.get("prefill_tok_s_by_variant") or {}).items():
            ch = {"base": "256" if name == "BO-PF-32K" else "4096"}.get(var, var[1:] if var.startswith("c") else None)
            if ch in cc.CHUNK_CHOICES and st.get("median"):
                table.setdefault(ch, []).append(float(st["median"]))
        for p in m.get("pairs") or []:
            if p.get("kind") == "arm_vs_base":
                v = p["b"].split(".")[1]
                ch = v[1:] if v.startswith("c") else None
                if ch in cc.CHUNK_CHOICES:
                    ids_ok[ch] = ids_ok.get(ch, True) and bool(p.get("ids_identical"))
    score = {c: round(statistics.mean(v), 1) for c, v in table.items()}
    eligible = {c: s for c, s in score.items() if ids_ok.get(c, True)}
    note = None
    if score and not eligible:
        eligible, note = score, "every large chunk produced ids that differ from BREAKOUT's chunk-256 control (S1-09 chunk-dependent drift): the fastest is used and the difference is recorded, not hidden"
    if eligible:
        best = max(eligible, key=lambda c: eligible[c])
        src = "BREAKOUT BO-PF-32K" + (" + BO-PF-rep" if rep else "") + f": mean median prefill tok/s by chunk {score}"
    else:
        best, src = a.default, "no usable BREAKOUT prefill result: the cell default"
    out = {"chunk": best, "source": src, "scores_tok_s": score, "ids_identical_to_chunk256": ids_ok, "note": note, "breakout_root": str(root)}
    p = pathlib.Path(sv_path(a.out, a.run_root))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    doc.update(verdict="recorded", measured=out, qualification={"status": "UNQUALIFIED", "reason": "choice of an experiment parameter"})
    sv.write_verdict(a.run_root, doc)
    print(json.dumps({"cell": "CX-chunk", "chunk": best, "from": "breakout" if eligible else "default"}, sort_keys=True))
    return 0
def sv_path(p: str, run_root: str) -> str:
    return p.replace("${FOXFIRE_RUN_ROOT}", str(run_root))
# ---------------------------------------------------------------------------------------------------------------------------- compare
def verdict_of(rr: pathlib.Path, cid: str) -> dict | None:
    return jload(rr / "gates" / f"{cid}.verdict.json")
def run_ids(rr: pathlib.Path, cid: str) -> dict:
    """{(variant, ids stem): [id lists in run order]} from a generate cell's runs.json and its stdout files."""
    d = jload(rr / cid / "runs.json")
    out: dict = {}
    for r in (d or {}).get("runs", []):
        try:
            p = divergence.parse_stdout((rr / cid / r["stdout"]).read_text())
        except OSError:
            continue
        out.setdefault((r["variant"], r["ids"]), []).append(p.get("output_ids"))
    return out
def tc(cid: str) -> str:
    return "33" if "-33" in cid else "35"
def first_diff(a, b):
    if a is None or b is None:
        return -1
    n = min(len(a), len(b))
    return next((i for i in range(n) if a[i] != b[i]), None if len(a) == len(b) else n)
def ids_agreement(rr, cells33: list[str], cells35: list[str]) -> dict:
    g33: dict = {}
    g35: dict = {}
    for cs, g in ((cells33, g33), (cells35, g35)):
        for cid in cs:
            for k, lists in run_ids(rr, cid).items():
                g.setdefault(k, []).extend(lists)
    res = {}
    for k in sorted(set(g33) & set(g35)):
        a, b = g33[k], g35[k]
        d33 = {json.dumps(x) for x in a}
        d35 = {json.dumps(x) for x in b}
        same = len(d33) == 1 and d33 == d35
        res[f"{k[0]}:{k[1]}"] = {"runs_33": len(a), "runs_35": len(b), "distinct_33": len(d33), "distinct_35": len(d35), "identical_across_toolchains": same,
                                 "first_difference": None if same else first_diff(a[0], b[0])}
    return res
def rates(rr, cells: list[str], key: str) -> dict:
    """{variant: [rates]} of the runs of the cells (verdict.measured.runs)."""
    out: dict = {}
    for cid in cells:
        v = verdict_of(rr, cid)
        for r in (v or {}).get("measured", {}).get("runs", []):
            if r.get(key):
                out.setdefault(r["variant"], []).append(float(r[key]))
    return out
def med(xs):
    return round(statistics.median(xs), 3) if xs else None
def abba_order(rr, cells: list[str], key: str, variant: str) -> dict:
    out = {}
    for cid in cells:
        v = verdict_of(rr, cid)
        xs = [r[key] for r in (v or {}).get("measured", {}).get("runs", []) if r.get("variant") == variant and r.get(key)]
        out[cid] = med(xs)
    return out
def tf_stats(rr, ref: str, new: str) -> dict | None:
    try:
        r = ap_.parse_score_tsv((rr / ref / "score.tsv").read_text())
        n = ap_.parse_score_tsv((rr / new / "score.tsv").read_text())
    except OSError:
        return None
    common = sorted(set(r) & set(n))
    if not common:
        return None
    d = [abs(r[p]["nll"] - n[p]["nll"]) for p in common]
    flips = []
    for p in common:
        ra, na = r[p]["alts"], n[p]["alts"]
        if not ra or not na:
            continue
        top_r, top_n = max(ra, key=ra.get), max(na, key=na.get)
        if top_r != top_n:
            vals = sorted(ra.values(), reverse=True)
            flips.append({"pos": p, "ref_margin_nats": round(vals[0] - vals[1], 5) if len(vals) > 1 else None})
    return {"positions": len(common), "max_dnll": max(d), "mean_dnll": sum(d) / len(d), "bitwise_identical": r == n, "top1_flips": flips[:10], "top1_flip_count": len(flips),
            "flips_with_margin_ge_0.05": [f for f in flips if f["ref_margin_nats"] is None or f["ref_margin_nats"] >= 0.05][:5]}
def family_times(path: str) -> dict:
    tr = pn.load(path)
    out: dict = {"kernels_total": len(tr.kernels), "names": sorted({k.name for k in tr.kernels})}
    fam = {}
    for f in FAMILIES:
        ks = [k for k in tr.kernels if f in k.name]
        fam[f] = {"launches": len(ks), "summed_ns": sum(k.dur for k in ks), "mean_ns": round(sum(k.dur for k in ks) / len(ks), 1) if ks else None}
    out["families"] = fam
    out["busy_union_ns"] = pn.union_ns((k.start, k.end) for k in tr.kernels)
    return out
def nsys_compare(rr, c33: str, c35: str) -> dict | None:
    try:
        a, b = family_times(str(rr / c33 / "trace.sqlite")), family_times(str(rr / c35 / "trace.sqlite"))
    except Exception as e:                                          # noqa: BLE001 - an unreadable export is missing evidence
        return {"error": f"{type(e).__name__}: {str(e)[:160]}"}
    fam = {}
    for f in FAMILIES:
        x, y = a["families"][f], b["families"][f]
        fam[f] = {"launches": [x["launches"], y["launches"]], "summed_ms": [round(x["summed_ns"] / 1e6, 3), round(y["summed_ns"] / 1e6, 3)],
                  "ratio_35_over_33": round(y["summed_ns"] / x["summed_ns"], 4) if x["summed_ns"] else None, "mean_us": [x["mean_ns"] and round(x["mean_ns"] / 1e3, 2), y["mean_ns"] and round(y["mean_ns"] / 1e3, 2)]}
    return {"kernels_total": [a["kernels_total"], b["kernels_total"]], "busy_union_ms": [round(a["busy_union_ns"] / 1e6, 2), round(b["busy_union_ns"] / 1e6, 2)], "families": fam,
            "only_in_33": [n for n in a["names"] if n not in set(b["names"])][:20], "only_in_35": [n for n in b["names"] if n not in set(a["names"])][:20]}
def line(ok, **kw) -> dict:
    return dict(result=("pass" if ok else "fail") if ok is not None else "not_evaluated", **kw)
def compare(a) -> int:
    rr = pathlib.Path(a.run_root)
    L: dict = {}
    dm33, dm35 = ["CX-DM-33-a", "CX-DM-33-b"], ["CX-DM-35-a", "CX-DM-35-b"]
    pf33, pf35 = ["CX-PF-33-a", "CX-PF-33-b"], ["CX-PF-35-a", "CX-PF-35-b"]
    ids = {"decode_and_mtp": ids_agreement(rr, dm33, dm35), "prefill": ids_agreement(rr, pf33, pf35)}
    allsame = [v["identical_across_toolchains"] for g in ids.values() for v in g.values()]
    L["ids"] = line(all(allsame) if allsame else None, detail=ids)
    tf = {"w1_noise_33_repeat": tf_stats(rr, "CX-TF-33-w1-a", "CX-TF-33-w1-b"), "w1_35_vs_33": tf_stats(rr, "CX-TF-33-w1-a", "CX-TF-35-w1-a"), "w3_35_vs_33": tf_stats(rr, "CX-TF-33-w3-a", "CX-TF-35-w3-a")}
    cross = [tf["w1_35_vs_33"], tf["w3_35_vs_33"]]
    if all(cross):
        ok = all(c["max_dnll"] <= 0.05 and c["mean_dnll"] <= 0.005 and not c["flips_with_margin_ge_0.05"] for c in cross)
    else:
        ok = None
    L["teacher_forced"] = line(ok, detail=tf)
    dec, mtp = {}, {}
    for variant, store in (("base", dec), ("mtp", mtp)):
        r33, r35 = rates(rr, dm33, "decode_tok_s").get(variant, []), rates(rr, dm35, "decode_tok_s").get(variant, [])
        store.update(median_33=med(r33), median_35=med(r35), n=[len(r33), len(r35)], ratio_35_over_33=round(med(r35) / med(r33), 4) if r33 and r35 else None,
                     abba_cells={c: abba_order(rr, [c], "decode_tok_s", variant)[c] for c in dm33 + dm35})
    L["decode_native"] = line(None if dec["ratio_35_over_33"] is None else dec["ratio_35_over_33"] >= 0.98, detail=dec)
    L["decode_mtp"] = line(None if mtp["ratio_35_over_33"] is None else mtp["ratio_35_over_33"] >= 0.98, detail=mtp)
    p33, p35 = rates(rr, pf33, "prefill_tok_s").get("base", []), rates(rr, pf35, "prefill_tok_s").get("base", [])
    pf = {"median_33": med(p33), "median_35": med(p35), "n": [len(p33), len(p35)], "ratio_35_over_33": round(med(p35) / med(p33), 4) if p33 and p35 else None,
          "abba_cells": {c: abba_order(rr, [c], "prefill_tok_s", "base")[c] for c in pf33 + pf35}, "chunk": (jload(rr / "CX-chunk" / "chunk.json") or {})}
    L["prefill"] = line(None if pf["ratio_35_over_33"] is None else pf["ratio_35_over_33"] >= 0.98, detail=pf)
    mem = {}
    peaks, frees = {"33": [], "35": []}, {"33": [], "35": []}
    for v in sorted(p.name.removesuffix(".verdict.json") for p in (rr / "gates").glob("CX-*.verdict.json")):
        d = verdict_of(rr, v)
        vr = (d or {}).get("measured", {}).get("vram")
        if vr and re.match(r"CX-(TF|DM|PF|MEM|NSYS)", v):
            peaks[tc(v)].append(vr["peak_used_mib"])
            frees[tc(v)].append(vr["min_free_mib"])
    mem["peak_used_mib_max"] = {k: max(v) if v else None for k, v in peaks.items()}
    mem["min_free_mib_min"] = {k: min(v) if v else None for k, v in frees.items()}
    pts = {k: ((verdict_of(rr, f"CX-MEM-{k}") or {}).get("measured", {}).get("allocation_points") or []) for k in ("33", "35")}
    alloc = []
    for x, y in zip(pts["33"], pts["35"]):
        for f in ("main_bytes", "draft_bytes"):
            if x.get(f) and y.get(f):
                alloc.append({"variant": x["variant"], "max_context": x["max_context"], "field": f, "bytes": [x[f], y[f]], "rel_diff": round((y[f] - x[f]) / x[f], 5)})
    mem["allocation_points"] = alloc
    if mem["peak_used_mib_max"]["33"] is None or mem["peak_used_mib_max"]["35"] is None or not alloc:
        mok = None
    else:
        mok = (mem["peak_used_mib_max"]["35"] <= mem["peak_used_mib_max"]["33"] + 256 and min(mem["min_free_mib_min"].values()) >= 1024 and all(abs(x["rel_diff"]) <= 0.01 for x in alloc))
    L["memory"] = line(mok, detail=mem)
    ns_dec, ns_pf = nsys_compare(rr, "CX-NSYS-DEC-33", "CX-NSYS-DEC-35"), nsys_compare(rr, "CX-NSYS-PF-33", "CX-NSYS-PF-35")
    pd = None
    if ns_dec and "families" in ns_dec:
        a_, b_ = (sum(ns_dec["families"][f]["summed_ms"][i] for f in PDL_FAMILIES) for i in (0, 1))
        pd = {"summed_ms_33": round(a_, 3), "summed_ms_35": round(b_, 3), "ratio": round(b_ / a_, 4) if a_ else None}
    L["pdl"] = line(None if not pd or pd["ratio"] is None else pd["ratio"] <= 1.05, detail={"pdl_families_decode": pd, "decode_trace": ns_dec, "prefill_trace": ns_pf})
    res = [v["result"] for v in L.values()]
    overall = "not_evaluated" if "not_evaluated" in res else ("pass" if all(r == "pass" for r in res) else "fail")
    doc = {"schema": SCHEMA, "cell": "CX-compare", "plan_id": a.plan_id, "run_root": str(a.run_root), "kind": "record", "verdict": "recorded", "problems": [],
           "qualification": {"status": "UNQUALIFIED", "reason": "diagnostic comparison; the rule result below decides the toolchain default, no cell qualifies a candidate"},
           "measured": {"pass_rule": cc.PASS_RULE, "rule_result": overall, "lines": L, "pdl_static_context": "docs/phoenix/PDL_AUDIT_DISCREPANCY.md: ten gr_down_staged* kernels lose the p+48 pre-wait load, six hc_fused_kernel entries gain loads"},
           "evidence_sha256": {}}
    out = rr / "CX-compare"
    out.mkdir(parents=True, exist_ok=True)
    (out / "compare.json").write_text(json.dumps(doc["measured"], indent=1, sort_keys=True) + "\n")
    doc["evidence_sha256"] = {"CX-compare/compare.json": sv.sha256_file(out / "compare.json")}
    sv.write_verdict(a.run_root, doc)
    print(json.dumps({"cell": "CX-compare", "rule_result": overall, "lines": {k: v["result"] for k, v in L.items()}}, sort_keys=True))
    return 0
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("chunk", "compare"):
        ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        sub = ap.add_subparsers(dest="cmd", required=True)
        c = sub.add_parser("chunk")
        c.add_argument("--run-root", required=True)
        c.add_argument("--plan-id", required=True)
        c.add_argument("--breakout-root", required=True)
        c.add_argument("--out", required=True)
        c.add_argument("--default", required=True)
        k = sub.add_parser("compare")
        k.add_argument("--run-root", required=True)
        k.add_argument("--plan-id", required=True)
        a = ap.parse_args(argv)
        return chunk(a) if a.cmd == "chunk" else compare(a)
    return bv.main(argv)
if __name__ == "__main__":
    sys.exit(main())
