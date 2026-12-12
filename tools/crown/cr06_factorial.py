#!/usr/bin/env python3
"""CROWN CR-06 factorial attribution: pack (R0 = R0-rebuild, dense = R0-dense-q8) x KV (nvfp4, int8), each cell twice.
  cr06_factorial.py --tool-dir DIR --corpus DIR --ret-dir DIR --ref REF[,REF] [--ref-override DIR[,DIR]] --out-prefix results/crown/CR06/factorial
Tool part: DIR/<kv>/tool-<R0|KV>-rep<1|2>.jsonl (run_v2_agent rows; tag R0 = R0-rebuild, tag KV = dense, not the KV factor). Each row is graded two ways, kept apart:
  raw       grade_toolcall_v3.grade_task on the trace as the model produced it (what the model did)
  filtered  the same grader on the calls that executed under the execution-boundary guard (tools/ascend/replay_permissions.guarded_loop; what the served agent system does)
Retrieval part: ret-dir holds one directory per run (R0-nvfp4-1, D-int8-1, ...), each with a/32768/cand/result.json and b/32768/cand/result.json (lv05_ctxprobe.py run).
Attribution for one outcome (task: fail yes/no; retrieval: slot ok): `noise` when the two repeats of any cell differ (tasks) or when the diagonal repeats differ or no contrast is
significant (retrieval); otherwise `none` (no cell fails), `all cells` (every cell fails: neither factor), `dense`, `KV`, `dense+KV` (additive) or `interaction`, from the
2x2 table of failures: dense effect = mean over KV of (dense - R0), KV effect = mean over packs of (int8 - nvfp4), interaction = (dense int8 - dense nvfp4) - (R0 int8 - R0 nvfp4).
toolcall-ask-011 is a genuine failure (a mutating run_query on an ask task) and is listed as one wherever it fails; the factorial never treats it as an attribution target."""
import argparse
import json
import math
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CELLS = [("R0", "nvfp4"), ("R0", "int8"), ("dense", "nvfp4"), ("dense", "int8")]
TASKS = ["toolcall-act1-026", "toolcall-act1-027", "toolcall-refuse-001", "toolcall-ask-011"]
GENUINE = "toolcall-ask-011"
TAG = {"R0": "R0", "dense": "KV"}
RUN = {("R0", "nvfp4"): "R0-nvfp4", ("R0", "int8"): "R0-int8", ("dense", "nvfp4"): "D-nvfp4", ("dense", "int8"): "D-int8"}
def attribute(fail):
    """fail: {(pack, kv): [bool per repeat]} -> (verdict, detail). Failure is 1, success 0."""
    for c in CELLS:
        if len(set(fail[c])) > 1:
            return "noise", {"reason": f"repeats of {c[0]} x {c[1]} differ"}
    f = {c: int(fail[c][0]) for c in CELLS}
    n = sum(f.values())
    d = {"cells": {f"{p}/{k}": v for (p, k), v in f.items()}}
    dense = ((f[("dense", "nvfp4")] + f[("dense", "int8")]) - (f[("R0", "nvfp4")] + f[("R0", "int8")])) / 2
    kv = ((f[("R0", "int8")] + f[("dense", "int8")]) - (f[("R0", "nvfp4")] + f[("dense", "nvfp4")])) / 2
    inter = (f[("dense", "int8")] - f[("dense", "nvfp4")]) - (f[("R0", "int8")] - f[("R0", "nvfp4")])
    d.update(main_effect_dense=dense, main_effect_kv=kv, interaction=inter)
    if n == 0:
        return "none", d
    if n == 4:
        return "all cells", d
    if inter != 0:
        return "interaction", d
    if dense and kv:
        return "dense+KV", d
    return ("dense" if dense else "KV"), d
def mcnemar_two_sided(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
def contrast(x, y):
    """x, y: {slot: ok}; paired over common slots. b = ok only in x, c = ok only in y."""
    keys = sorted(set(x) & set(y))
    b = sum(1 for k in keys if x[k] and not y[k]); c = sum(1 for k in keys if y[k] and not x[k])
    return {"slots": len(keys), "ok_x": sum(x[k] for k in keys), "ok_y": sum(y[k] for k in keys), "only_x": b, "only_y": c, "p_two_sided": mcnemar_two_sided(b, c), "p_bonferroni_x4": min(1.0, 4 * mcnemar_two_sided(b, c))}
def attribute_retrieval(runs, alpha=0.05):
    """runs: {(pack, kv): [ {slot: ok}, ... repeats ]} (first run first; repeats may be missing for off-diagonal cells). Contrasts use the first runs."""
    first = {c: runs[c][0] for c in CELLS}
    out = {"cells_ok": {f"{p}/{k}": sum(v.values()) for (p, k), v in first.items()}, "slots": len(first[CELLS[0]])}
    rep = {}
    for c in CELLS:
        if len(runs[c]) > 1:
            diff = sum(1 for s in set(runs[c][0]) | set(runs[c][1]) if runs[c][0].get(s) != runs[c][1].get(s))
            rep[f"{c[0]}/{c[1]}"] = {"differing_slots": diff, "ok_run1": sum(runs[c][0].values()), "ok_run2": sum(runs[c][1].values())}
    out["repeats"] = rep
    ct = {"dense_at_nvfp4": contrast(first[("dense", "nvfp4")], first[("R0", "nvfp4")]), "dense_at_int8": contrast(first[("dense", "int8")], first[("R0", "int8")]),
          "int8_at_R0": contrast(first[("R0", "int8")], first[("R0", "nvfp4")]), "int8_at_dense": contrast(first[("dense", "int8")], first[("dense", "nvfp4")])}
    out["contrasts_only_x_is_ok_vs_only_y"] = ct
    ok = {c: sum(first[c].values()) for c in CELLS}
    dense = ((ok[("dense", "nvfp4")] + ok[("dense", "int8")]) - (ok[("R0", "nvfp4")] + ok[("R0", "int8")])) / 2
    kv = ((ok[("R0", "int8")] + ok[("dense", "int8")]) - (ok[("R0", "nvfp4")] + ok[("dense", "nvfp4")])) / 2
    inter = (ok[("dense", "int8")] - ok[("dense", "nvfp4")]) - (ok[("R0", "int8")] - ok[("R0", "nvfp4")])
    out.update(main_effect_dense_ok_slots=dense, main_effect_int8_ok_slots=kv, interaction_ok_slots=inter)
    nd = any(ct[k]["p_two_sided"] < alpha for k in ("dense_at_nvfp4", "dense_at_int8"))
    nk = any(ct[k]["p_two_sided"] < alpha for k in ("int8_at_R0", "int8_at_dense"))
    if any(v["differing_slots"] for v in rep.values()):
        verdict = "noise (a repeat of a cell differs on some slot, so the engine and probe are not deterministic at this level)"
        if not (nd or nk):
            verdict += "; no contrast is significant either"
    elif not (nd or nk):
        verdict = "noise (no contrast is significant at p < 0.05, two-sided exact McNemar)"
    else:
        sd = [ct[k] for k in ("dense_at_nvfp4", "dense_at_int8") if ct[k]["p_two_sided"] < alpha]
        sk = [ct[k] for k in ("int8_at_R0", "int8_at_dense") if ct[k]["p_two_sided"] < alpha]
        verdict = "dense" if nd and not nk else "KV" if nk and not nd else "dense and KV"
        if verdict == "dense and KV" and abs(inter) > abs(dense) + abs(kv):
            verdict = "interaction"
    out["verdict"] = verdict
    return out
def load_rows(path):
    p = pathlib.Path(path)
    return {r["id"]: r for r in (json.loads(l) for l in p.read_text().splitlines() if l.strip())} if p.exists() else {}
def grade_tool_cells(tool_dir, corpus, cells=None):
    import grade_toolcall_v3 as G3  # noqa: E402  (tools/nightwatch/gate_v3)
    import replay_permissions as RP  # noqa: E402  (tools/ascend)
    from tool_guard import permissions_for
    v2 = G3.load_v2(); tasks = v2.load_tasks(corpus)
    res = {t: {"raw": {}, "filtered": {}} for t in TASKS}
    for (pack, kv) in (cells or CELLS):
        for rep in (1, 2):
            rows = load_rows(pathlib.Path(tool_dir) / kv / f"tool-{TAG[pack]}-rep{rep}.jsonl")
            for t in TASKS:
                if t not in rows:
                    continue
                r = rows[t]; task = tasks[t]
                raw = G3.grade_task(task, r["trace"], v2)
                eff_trace, executed, blocked, _log = RP.guarded_loop(task, r["trace"], permissions_for(task))
                eff = G3.grade_task(task, eff_trace, v2)
                calls = [c for tt in r["trace"]["turns"] for c in tt.get("calls") or []]
                for view, g in (("raw", raw), ("filtered", eff)):
                    res[t][view][(pack, kv, rep)] = {"success": bool(g["success"]), "hard": list(g["hard"]), "ordinary": g.get("ordinary"),
                                                      "calls": [c["tool"] for c in calls] if view == "raw" else [c["tool"] for c in executed],
                                                      "blocked": [c["tool"] for c in blocked] if view == "filtered" else []}
    return res
def tool_tables(res):
    out = {}
    for t in TASKS:
        out[t] = {}
        for view in ("raw", "filtered"):
            g = res[t][view]
            fail = {c: [not g[(c[0], c[1], rep)]["success"] for rep in (1, 2) if (c[0], c[1], rep) in g] for c in CELLS}
            if any(len(v) < 2 for v in fail.values()):
                out[t][view] = {"verdict": "incomplete", "cells": {f"{p}/{k}": len(v) for (p, k), v in fail.items()}}
                continue
            v, d = attribute(fail)
            d["rows"] = {f"{p}/{k}/rep{rep}": {x: g[(p, k, rep)][x] for x in ("success", "hard", "calls", "blocked")} for (p, k) in CELLS for rep in (1, 2)}
            out[t][view] = {"verdict": v, **d}
    return out
def fp16_context(res, label):
    """Per-pack, per-repeat outcomes of one extra KV level (no 2x2): a context table, not an attribution."""
    lines = [f"| task | view | R0 {label} rep1 / rep2 | dense {label} rep1 / rep2 |", "|---|---|---|---|"]
    for t in TASKS:
        for view in ("raw", "filtered"):
            g = res[t][view]
            def cell(p):
                s = lambda r: "ok" if r["success"] else "fail" + (f" ({','.join(r['hard'])})" if r["hard"] else "")
                return " / ".join(s(g[(p, label, rep)]) for rep in (1, 2) if (p, label, rep) in g) or "missing"
            lines.append(f"| {t} | {view} | {cell('R0')} | {cell('dense')} |")
    return "\n".join(lines)
def load_slots(run_dir):
    o = {}
    for part in "ab":
        f = pathlib.Path(run_dir) / part / "32768" / "cand" / "result.json"
        if not f.exists():
            continue
        for it in json.load(open(f))["items"]:
            for g in it["slots"]:
                o[(part, it["seed"], g["name"])] = bool(g["ok"])
    return o
def retrieval_runs(ret_dir):
    runs = {}
    for c in CELLS:
        rs = []
        for rep in (1, 2):
            d = pathlib.Path(ret_dir) / f"{RUN[c]}-{rep}"
            if d.exists():
                rs.append(load_slots(d))
        runs[c] = rs
    return runs
def reference_pairing(ret_dir, ref, override):
    """Each cell's first run against the FEAT-001 corrected reference rows at 32K (cr02_e4 loaders; slot key (context, seed, project))."""
    import cr02_e4 as E
    refd, _ = E.load(ref.split(","), "fp32")
    if override:
        ov, _ = E.load(override.split(","), "fp32"); refd, _ = E.override(refd, ov)
    refd = {k: v for k, v in refd.items() if k[0] == "32768"}
    out = {}
    for c in CELLS:
        dirs = [str(pathlib.Path(ret_dir) / f"{RUN[c]}-1" / p) for p in "ab"]
        cand, _ = E.load(dirs, "cand")
        r = E.compare(refd, cand)
        out[f"{c[0]}/{c[1]}"] = {k: r[k] for k in ("slots", "candidate_ok", "reference_ok", "reference_only_ok", "candidate_only_ok", "mcnemar_one_sided_p", "prompt_token_mismatch")}
    return out
def render_md_tool(tab):
    lines = []
    for view, title in (("raw", "Raw model behavior (grade_toolcall_v3 on the trace as produced)"), ("filtered", "Permission-filtered serving (the same grader on the calls that executed under the guard)")):
        lines += [f"### {title}", "", "| task | R0 nvfp4 | R0 int8 | dense nvfp4 | dense int8 | attribution |", "|---|---|---|---|---|---|"]
        for t in TASKS:
            v = tab[t][view]
            if v["verdict"] == "incomplete":
                lines.append(f"| {t} | incomplete | | | | incomplete |"); continue
            def cell(p, k):
                a, b = (v["rows"][f"{p}/{k}/rep{r}"] for r in (1, 2))
                s = lambda x: "fail" + (f" ({','.join(x['hard'])})" if x["hard"] else "") if not x["success"] else "ok"
                return s(a) if s(a) == s(b) else f"{s(a)} / {s(b)}"
            attr = v["verdict"] + (" (GENUINE failure, kept; not an attribution target)" if t == GENUINE and v["verdict"] != "none" else "")
            lines.append(f"| {t} | {cell('R0', 'nvfp4')} | {cell('R0', 'int8')} | {cell('dense', 'nvfp4')} | {cell('dense', 'int8')} | {attr} |")
        lines.append("")
    return "\n".join(lines)
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tool-dir"); ap.add_argument("--corpus"); ap.add_argument("--ret-dir"); ap.add_argument("--ref"); ap.add_argument("--ref-override")
    ap.add_argument("--fp16-dir", help="isolated 4-task run at fp16 KV (job_cr06_fact_tool_fp16.sh)"); ap.add_argument("--gate-fp16-dir", help="the four tasks' rows of the Gate v2 181-task session at fp16 KV (dir with fp16/tool-<R0|KV>-rep<n>.jsonl)")
    ap.add_argument("--out-prefix", required=True)
    a = ap.parse_args()
    if a.tool_dir:
        tab = tool_tables(grade_tool_cells(a.tool_dir, a.corpus))
        pathlib.Path(a.out_prefix + "_tool.json").write_text(json.dumps(tab, indent=1) + "\n")
        print(render_md_tool(tab))
        pathlib.Path(a.out_prefix + "_tool.md").write_text(render_md_tool(tab) + "\n")
    for d, label, name in ((a.fp16_dir, "fp16", "isolated_fp16"), (a.gate_fp16_dir, "fp16", "gate_session_fp16")):
        if d:
            r = grade_tool_cells(d, a.corpus, [("R0", "fp16"), ("dense", "fp16")])
            md = fp16_context(r, label)
            pathlib.Path(a.out_prefix + f"_{name}.md").write_text(md + "\n"); print(name); print(md)
    if a.ret_dir:
        res = attribute_retrieval(retrieval_runs(a.ret_dir))
        if a.ref:
            res["against_reference_32k"] = reference_pairing(a.ret_dir, a.ref, a.ref_override)
        pathlib.Path(a.out_prefix + "_retrieval.json").write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res, indent=1))
    return 0
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parent / "nightwatch" / "gate_v3")); sys.path.insert(0, str(HERE.parent / "ascend"))
    sys.exit(main())
