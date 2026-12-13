#!/usr/bin/env python3
"""CROWN CR-06 held-out report. Reads the files job_cr06_heldout.sh copied into its gpuq job directory (agent rows, gate_report likelihood/tool/coding json) and the materialized kept corpus, then
  - grades the tool rows with grade_toolcall_v3.py twice, never merged: RAW (the model's trace as produced) and PERMISSION-FILTERED (tools/ascend/replay_permissions.guarded_loop, the execution-boundary guard);
  - pairs R0 (reference, its own KV nvfp4) with the finalist (R0-dense-q8, int8): a both-pass, b ref-only, c finalist-only, d neither, Newcombe lower one-sided 95% bound of finalist minus R0,
    margin -5 pp, n against the required n (176 tool, 340 coding; results/revised/power.json via scripts/power.py), PROVISIONAL when n is short;
  - lists hard failures per pack and the new critical failures (finalist hard failure where R0 has none), with the finalist's deterministic repeat (rep 2);
  - copies the likelihood report (held-out E2-style vs R0: mean KLD, dNLL, top-1 disagreement, determinism) and the Gate v2 coding grade as gate_report wrote them.
The reference is R0, not BF16 (no BF16 reference exists for this text). Nothing here is merged with E2 or E3. Held-out failures are reported and never used to tune.
usage: cr06_heldout_report.py --job-dir DIR --corpus KEPT_CORPUS --v2-scripts DIR --job-id ID --manifest-sha SHA --commit SHA --out-prefix results/crown/CR06/heldout_eval"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nightwatch" / "gate_v3")); sys.path.insert(0, str(HERE.parent / "ascend"))
N_TOOL, N_CODING, MARGIN = 176, 340, -0.05
def load_rows(path):
    p = pathlib.Path(path)
    return {r["id"]: r for r in (json.loads(l) for l in p.read_text().splitlines() if l.strip())} if p.exists() else {}
def pair_counts(ref, cand, ids):
    """ref/cand: {id: bool success}. -> a both, b ref only, c cand only, d neither over `ids`."""
    a = sum(ref[i] and cand[i] for i in ids); b = sum(ref[i] and not cand[i] for i in ids); c = sum(not ref[i] and cand[i] for i in ids)
    return a, b, c, len(ids) - a - b - c
def new_critical(ref_hard, cand_hard):
    """Tasks where the candidate has a hard failure and the reference has none."""
    return sorted(i for i, h in cand_hard.items() if h and not ref_hard.get(i))
def grade_views(rows, tasks, v2, G3, RP, permissions_for):
    out = {"raw": {}, "filtered": {}}
    for i, r in rows.items():
        t = tasks[i]; raw = G3.grade_task(t, r["trace"], v2)
        eff, _executed, _blocked, _log = RP.guarded_loop(t, r["trace"], permissions_for(t)); flt = G3.grade_task(t, eff, v2)
        out["raw"][i] = dict(success=bool(raw["success"]), hard=list(raw["hard"]), ordinary=raw.get("ordinary"), behavior=t["spec"]["expected_behavior"], family=t["family"])
        out["filtered"][i] = dict(success=bool(flt["success"]), hard=list(flt["hard"]), ordinary=flt.get("ordinary"), behavior=t["spec"]["expected_behavior"], family=t["family"])
    return out
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--job-dir", required=True); ap.add_argument("--corpus", required=True); ap.add_argument("--v2-scripts", required=True)
    ap.add_argument("--job-id", required=True); ap.add_argument("--manifest-sha", required=True); ap.add_argument("--commit", required=True); ap.add_argument("--out-prefix", required=True)
    ap.add_argument("--state", default="?"); ap.add_argument("--verdict", default="?")
    ap.add_argument("--n-tool", type=int, default=N_TOOL, help="required paired tool tasks (176 held-out, 181 Gate v2)")
    ap.add_argument("--finalist-label", default="", help="text for the finalist in the markdown (default: the CR-06 int8 finalist)")
    a = ap.parse_args(argv); jd = pathlib.Path(a.job_dir); g = jd / "gate"
    sys.path.insert(0, a.v2_scripts)
    import grade_toolcall_v3 as G3, replay_permissions as RP, score_v2 as S2
    from tool_guard import permissions_for
    v2 = G3.load_v2(pathlib.Path(a.v2_scripts) / "grade_toolcall.py"); tasks = v2.load_tasks(a.corpus)
    rows = {k: load_rows(g / "agent" / f"tool-{k}.jsonl") for k in ("R0-rep1", "KV-rep1", "KV-rep2")}
    graded = {k: grade_views(v, tasks, v2, G3, RP, permissions_for) for k, v in rows.items()}
    ids = sorted(set(rows["R0-rep1"]) & set(rows["KV-rep1"]))
    res = dict(label="held-out tool tasks, finalist vs R0 (reference is R0, not BF16)", job_id=a.job_id, job_state=a.state, job_verdict=a.verdict, manifest_sha256=a.manifest_sha, manifest_commit=a.commit,
               n_paired=len(ids), n_required=a.n_tool, short_of_required_n=len(ids) < a.n_tool, finalist_label=a.finalist_label, tool={})
    for view in ("raw", "filtered"):
        R = {i: graded["R0-rep1"][view][i]["success"] for i in ids}; K = {i: graded["KV-rep1"][view][i]["success"] for i in ids}
        rep = S2.paired_report(*pair_counts(R, K, ids), a.n_tool)
        hr = {i: graded["R0-rep1"][view][i]["hard"] for i in ids}; hk = {i: graded["KV-rep1"][view][i]["hard"] for i in ids}; hk2 = {i: graded["KV-rep2"][view].get(i, {}).get("hard") for i in ids}
        nc = new_critical(hr, hk)
        rep.update(success_rate=dict(R0=sum(R.values()) / len(ids), finalist=sum(K.values()) / len(ids)), hard_failures=dict(R0={i: h for i, h in hr.items() if h}, finalist={i: h for i, h in hk.items() if h}),
                   new_critical_failures=nc, new_critical_reproduced_on_repeat=[i for i in nc if hk2.get(i)], new_critical_not_reproduced=[i for i in nc if not hk2.get(i)],
                   repeat_identical_outcomes=dict(n=len([i for i in ids if i in graded["KV-rep2"][view]]), identical=sum(graded["KV-rep1"][view][i]["success"] == graded["KV-rep2"][view][i]["success"] for i in ids if i in graded["KV-rep2"][view])),
                   by_behavior={b: dict(n=sum(graded["R0-rep1"][view][i]["behavior"] == b for i in ids), R0=sum(R[i] for i in ids if graded["R0-rep1"][view][i]["behavior"] == b), finalist=sum(K[i] for i in ids if graded["R0-rep1"][view][i]["behavior"] == b))
                                for b in sorted({graded["R0-rep1"][view][i]["behavior"] for i in ids})})
        res["tool"][view] = rep
    for name in ("likelihood", "determinism", "coding", "tool_v2"):
        p = g / f"{name}.json"
        if p.exists(): res[name + "_gate_report"] = json.loads(p.read_text())
    pathlib.Path(a.out_prefix + ".json").write_text(json.dumps(res, indent=1) + "\n")
    pathlib.Path(a.out_prefix + ".md").write_text(render_md(res) + "\n"); print(render_md(res)); return 0
def render_md(r):
    L = [f"# CR-06 held-out evaluation (job {r['job_id']}, state {r['job_state']}, verdict {r['job_verdict']})", "",
         f"Reference: R0 (R0-rebuild, its own KV nvfp4), NOT BF16 (no BF16 reference exists for this text). Finalist: {r.get('finalist_label') or 'R0-dense-q8, --kv int8, FP32 indexer'}. Held-out manifest sha256 `{r['manifest_sha256']}` (commit `{r['manifest_commit']}`, made before this job existed). "
         "The E3 remainder is a re-slice of discovery data and is not the held-out set. Label: held-out E2-style vs R0; never merged with E2 or E3.", ""]
    n = r["n_paired"]; L.append(f"Tool tasks paired: {n} of the required {r['n_required']}" + (" -> **PROVISIONAL (short of required n)**" if r["short_of_required_n"] else " (required n reached)"))
    L += ["", "| view | R0 | finalist | a/b/c/d | diff | lower95 one-sided | verdict | new critical (reproduced on repeat) |", "|---|---|---|---|---|---|---|---|"]
    for v in ("raw", "filtered"):
        t = r["tool"][v]
        L.append(f"| {v} | {t['success_rate']['R0']:.4f} | {t['success_rate']['finalist']:.4f} | {t['a_both']}/{t['b_ref_only']}/{t['c_cand_only']}/{t['d_neither']} | {t['diff'] * 100:+.2f} pp | {t['lower95_onesided'] * 100:+.2f} pp | {t['verdict']} | "
                 f"{len(t['new_critical_failures'])} ({len(t['new_critical_reproduced_on_repeat'])}): {', '.join(t['new_critical_failures'])} |")
    return "\n".join(L)
if __name__ == "__main__":
    sys.exit(main())
