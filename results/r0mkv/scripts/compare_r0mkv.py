#!/usr/bin/env python3
"""R0M-KV gate comparison (CPU only). Implements docs/phoenix/R0MKV_FIDELITY_GATE.md sections 3 to 6.

  compare_r0mkv.py --ref DIR --new DIR --out OUT.json [--meta PROMPTS.json] [--tasks VERDICT.json ...]
                   [--retrieval REF.json NEW.json] [--md OUT.md] [--boot 10000] [--seed 20261208]

DIR holds teacher-forced score rows, one file per stream: tf_<stream>.tsv (positions to compare), and
optionally fv_<stream>.tsv (full-vocabulary rows for the representative subset).
Stream -> category: PROMPTS.json["tf_meta"][stream]["category"] if present, else the file-name prefix
(prose* -> prose, code* -> python, <test>-... -> toolcall/codeedit/needle).
--tasks takes s1_20_verdict.py output (rows[].test, rows[].control.score, rows[].candidate.score; control = ref).
--retrieval takes two JSON files {cell_id: {"pass": bool, "depth":..,"ctx":..}}.
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r0mkv_stats as S

KLD_T, KLD_PREF, DNLL_T, DNLL_PREF, CAT_T, FLIP_T = 0.04, 0.02, 0.01, 0.005, 0.06, 0.10
MARGIN_EDGES = (0.1, 0.25, 0.5, 1.0, 2.0)

def category(stream, meta):
    m = (meta or {}).get("tf_meta", {}).get(stream)
    if m: return m["category"]
    for pre, c in (("prose", "prose"), ("code", "python"), ("toolcall", "toolcall"), ("codeedit", "codeedit"), ("needle", "needle")):
        if stream.startswith(pre): return c
    return "other"

def load_streams(d, prefix="tf_"):
    return {f.name[len(prefix):-4]: S.read_rows(f) for f in sorted(pathlib.Path(d).glob(prefix + "*.tsv"))}

def ci_block(clusters, thr, pref, n_boot, seed, n_pos, min_pos=None):
    ci = S.cluster_bootstrap(clusters, None, n_boot=n_boot, seed=seed)
    v = S.verdict_upper(ci, thr)
    if v == "PASS" and min_pos and n_pos < min_pos: v = "PROVISIONAL"
    out = dict(mean=ci[0], lo=ci[1], hi=ci[2], n_positions=n_pos, n_clusters=len(clusters), threshold=thr, verdict=v)
    if pref is not None: out["preferred"] = dict(threshold=pref, verdict=S.verdict_upper(ci, pref))
    return out

def compare_streams(ref, new, meta, n_boot, seed):
    per = {}   # stream -> [(pos, metrics)]
    for s in sorted(set(ref) & set(new)):
        per[s] = S.paired_rows(ref[s], new[s])
    cats = {}
    for s, rows in per.items(): cats.setdefault(category(s, meta), {})[s] = rows
    def clusters(streams, key):
        return {s: [float(m[key]) for _, m in rows] for s, rows in streams.items() if rows}
    allst = per
    n_all = sum(len(r) for r in allst.values())
    rep = {"n_positions": n_all, "n_streams": len(allst), "seed": seed, "n_boot": n_boot}
    if not n_all: return rep, per
    rep["kld"] = ci_block(clusters(allst, "kld"), KLD_T, KLD_PREF, n_boot, seed, n_all)
    rep["dnll"] = ci_block(clusters(allst, "dnll"), DNLL_T, DNLL_PREF, n_boot, seed, n_all)
    rep["top1_disagreement"] = ci_block(clusters(allst, "flip"), FLIP_T, None, n_boot, seed, n_all)
    rep["categories"] = {}
    for c, st in sorted(cats.items()):
        n = sum(len(r) for r in st.values())
        k = ci_block(clusters(st, "kld"), CAT_T, None, n_boot, seed, n, min_pos=1000)
        k["mass_mean"] = S.mass_summary([m["mass"] for r in st.values() for _, m in r])
        rep["categories"][c] = k
    flat = [((s, p), m) for s, rows in per.items() for p, m in rows]
    rep["margin_buckets"] = {k: dict(n=v[0], flips=v[1], flip_rate=(v[1] / v[0] if v[0] else None), frac_of_positions=v[0] / n_all)
                             for k, v in S.margin_buckets([m for _, m in flat], MARGIN_EDGES).items()}
    rep["covered_mass"] = dict(**S.mass_summary([m["mass"] for _, m in flat]), below_0_9=sum(1 for _, m in flat if m["mass"] < 0.9))
    def row(k, m): return dict(stream=k[0], pos=k[1], tok=m["tok"], ref_top1=m["ref_top1"], new_top1=m["new_top1"], margin=m["margin"],
                              dnll=m["dnll"], kld=m["kld"], nll_ref=m["nll_ref"], nll_new=m["nll_new"],
                              context_ids=None)
    rep["flips_ge_1nat"] = [row(k, m) for k, m in S.high_confidence_flips(flat, 1.0)]
    ex = S.extreme_dnll(flat, 20, 3.0)
    rep["extreme_dnll_top20"] = [row(k, m) for k, m in ex["top"]]
    rep["extreme_dnll_ge_3"] = [row(k, m) for k, m in ex["beyond"]]
    return rep, per

def attach_context(rep, meta, k=12):
    ids = (meta or {}).get("tf", {})
    for key in ("flips_ge_1nat", "extreme_dnll_top20", "extreme_dnll_ge_3"):
        for r in rep.get(key, []):
            s = ids.get(r["stream"])
            if s is not None and not isinstance(s, dict): r["context_ids"] = s[max(0, r["pos"] - k):r["pos"] + 1]
            elif isinstance(s, dict) and "ids" in s: r["context_ids"] = s["ids"][max(0, r["pos"] - k):r["pos"] + 1]

FV_VOCAB = 248320

def read_fv_binary(path, vocab=FV_VOCAB):
    """score_top=0 rows: int64 pos, int32 target, `vocab` float32 log-probs per record. Returns {pos: (target, float32 array)}."""
    import numpy as np
    raw = pathlib.Path(path).read_bytes(); rs = 12 + 4 * vocab
    if len(raw) % rs: raise ValueError(f"{path}: {len(raw)} bytes is not a multiple of the record size {rs}")
    out = {}
    for r in range(len(raw) // rs):
        rec = raw[r * rs:(r + 1) * rs]
        out[int(np.frombuffer(rec[:8], np.int64)[0])] = (int(np.frombuffer(rec[8:12], np.int32)[0]), np.frombuffer(rec[12:], np.float32))
    return out

def fv_position(ra, rb, k=256):
    """Full-vocabulary KLD(ref||new), the top-k shared-set estimate on the same two rows, and the full-vocab dNLL of the target."""
    import numpy as np
    ta, la = ra; tb, lb = rb
    la = la.astype(np.float64); lb = lb.astype(np.float64)
    la -= np.logaddexp.reduce(la); lb -= np.logaddexp.reduce(lb)
    pa = np.exp(la); full = float(np.sum(pa * (la - lb)))
    ia = set(np.argpartition(-la, k)[:k].tolist()); ib = set(np.argpartition(-lb, k)[:k].tolist()); sh = np.array(sorted(ia & ib))
    qa, qb = np.exp(la[sh]), np.exp(lb[sh]); za, zb = qa.sum(), qb.sum(); qa /= za; qb /= zb
    return dict(full=full, t256=float(np.sum(qa * np.log(qa / qb))), dnll=float(la[ta] - lb[ta]), flip=int(np.argmax(la)) != int(np.argmax(lb)),
                mass=float(min(za, zb)))

def full_vocab(ref_dir, new_dir, meta, n_boot, seed, vocab=FV_VOCAB):
    """Representative subset scored with whole-row log-probs: KLD vs the top-256 shared-set estimate on the same positions, per category."""
    ref_dir, new_dir = pathlib.Path(ref_dir), pathlib.Path(new_dir)
    names = sorted({f.name[3:-4] for f in ref_dir.glob("fv_*.tsv")} & {f.name[3:-4] for f in new_dir.glob("fv_*.tsv")})
    out = {}
    for n in names:
        ra, rb = read_fv_binary(ref_dir / f"fv_{n}.tsv", vocab), read_fv_binary(new_dir / f"fv_{n}.tsv", vocab)
        c = out.setdefault(category(n.split("@")[0], meta), dict(full={}, t256={}, dnll={}, n=0))
        pos = sorted(set(ra) & set(rb)); ms = [fv_position(ra[p], rb[p]) for p in pos]
        c["full"][n] = [m["full"] for m in ms]; c["t256"][n] = [m["t256"] for m in ms]; c["dnll"][n] = [m["dnll"] for m in ms]; c["n"] += len(pos)
    res = {}
    for c, d in sorted(out.items()):
        if not d["n"]: continue
        f = S.cluster_bootstrap(d["full"], None, n_boot=n_boot, seed=seed); t = S.cluster_bootstrap(d["t256"], None, n_boot=n_boot, seed=seed)
        res[c] = dict(n=d["n"], n_clusters=len(d["full"]), kld_full=dict(mean=f[0], lo=f[1], hi=f[2]), kld_top256_same_positions=dict(mean=t[0], lo=t[1], hi=t[2]),
                      gap_full_minus_top256=f[0] - t[0], meets_200_per_category=d["n"] >= 200)
    return res

def paired_rates(pairs, label):
    """pairs: list of (ref_pass, new_pass)."""
    a = sum(1 for r, n in pairs if r and n); b = sum(1 for r, n in pairs if r and not n)
    c = sum(1 for r, n in pairs if not r and n); d = sum(1 for r, n in pairs if not r and not n)
    n = a + b + c + d
    if not n: return dict(n=0)
    diff, lo, hi = S.newcombe_paired(a, b, c, d)
    o = dict(n=n, both=a, ref_only=b, new_only=c, neither=d, ref_rate=(a + b) / n, new_rate=(a + c) / n,
             diff=diff, newcombe_lo=lo, newcombe_hi=hi, mcnemar_p=S.mcnemar_exact(b, c),
             wilson_new=S.wilson(a + c, n), provisional_n=n < 20)
    if b + c < 10: o["note"] = "fewer than 10 discordant pairs: quote exact McNemar only"
    return o

def task_rates(paths):
    res = {}
    by = {}
    for p in paths:
        for r in json.load(open(p))["rows"]:
            by.setdefault(r["test"], []).append((r["control"]["score"] == 1.0, r["candidate"]["score"] == 1.0))
    for t, prs in sorted(by.items()):
        o = paired_rates(prs, t)
        if t == "codeedit" and o.get("n"):
            o["noninferior_5pp"] = o["newcombe_lo"] >= -0.05
            o["verdict"] = ("PROVISIONAL" if o["provisional_n"] else "PASS") if o["noninferior_5pp"] else ("FAIL" if o["diff"] < -0.05 else "PROVISIONAL")
        if t == "toolcall" and o.get("n"):
            o["verdict"] = "FAIL" if o["newcombe_hi"] < 0 else ("PROVISIONAL" if o["ref_only"] or o["provisional_n"] else "PASS")
            o["critical_regression_candidates"] = o["ref_only"]
        if t == "needle" and o.get("n"):
            o["verdict"] = "PROVISIONAL" if o["provisional_n"] else ("PASS" if o["ref_only"] == 0 else "PROVISIONAL")
        res[t] = o
    return res

def retrieval_rates(ref_p, new_p):
    """Cells hold {"passes": [bool per repeat]}. Reference passes = every repeat passes; candidate passes = any repeat passes,
    so a regression is a cell R0 passes and R0M-KV fails on every repeat (gate section 1)."""
    a, b = json.load(open(ref_p)), json.load(open(new_p))
    cells = sorted(set(a) & set(b))
    rp = {c: all(a[c]["passes"]) for c in cells}; npass = {c: any(b[c]["passes"]) for c in cells}
    out = dict(cells={c: dict(ref=rp[c], new=npass[c], ref_passes=a[c]["passes"], new_passes=b[c]["passes"]) for c in cells})
    out["overall"] = paired_rates([(rp[c], npass[c]) for c in cells], "retrieval")
    out["regressions"] = [c for c in cells if rp[c] and not npass[c]]
    out["by_ctx"] = {x: dict(ref=sum(rp[c] for c in cells if a[c]["ctx"] == x), new=sum(npass[c] for c in cells if a[c]["ctx"] == x),
                              n=sum(1 for c in cells if a[c]["ctx"] == x)) for x in sorted({a[c]["ctx"] for c in cells})}
    out["verdict"] = "FAIL" if out["regressions"] else ("PASS" if len(cells) >= 27 else "PROVISIONAL")
    return out

def to_md(rep):
    L = ["# R0M-KV vs R0 comparison (generated)", ""]
    for k in ("kld", "dnll", "top1_disagreement"):
        if k in rep:
            r = rep[k]; L.append(f"- {k}: {r['mean']:.5f} CI [{r['lo']:.5f}, {r['hi']:.5f}] thr {r['threshold']} -> **{r['verdict']}**" + (f" (preferred {r['preferred']['threshold']}: {r['preferred']['verdict']})" if "preferred" in r else "") + f" (n={r['n_positions']}, clusters={r['n_clusters']})")
    for c, r in rep.get("categories", {}).items():
        L.append(f"- category {c}: KLD {r['mean']:.5f} [{r['lo']:.5f}, {r['hi']:.5f}] thr {r['threshold']} -> **{r['verdict']}** (n={r['n_positions']})")
    if "covered_mass" in rep: L.append(f"- covered mass mean {rep['covered_mass']['mean']:.4f}, p5 {rep['covered_mass']['p5']:.4f}, positions <0.9: {rep['covered_mass']['below_0_9']}")
    L += ["", "| margin bucket | n | flips | flip rate |", "|---|---:|---:|---:|"]
    for k, v in rep.get("margin_buckets", {}).items(): L.append(f"| {k} | {v['n']} | {v['flips']} | {v['flip_rate'] if v['flip_rate'] is None else round(v['flip_rate'], 4)} |")
    L.append(f"\nFlips with margin >= 1 nat: {len(rep.get('flips_ge_1nat', []))}; positions with |dNLL| >= 3: {len(rep.get('extreme_dnll_ge_3', []))}")
    for k in ("tasks", "retrieval", "full_vocab"):
        if k in rep: L += ["", f"## {k}", "```json", json.dumps(rep[k], indent=1, default=list), "```"]
    return "\n".join(L) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True); ap.add_argument("--new", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--meta"); ap.add_argument("--tasks", nargs="*", default=[]); ap.add_argument("--retrieval", nargs=2)
    ap.add_argument("--md"); ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--seed", type=int, default=20261208)
    a = ap.parse_args()
    meta = json.load(open(a.meta)) if a.meta else None
    ref, new = load_streams(a.ref), load_streams(a.new)
    rep, _ = compare_streams(ref, new, meta, a.boot, a.seed)
    attach_context(rep, meta)
    if list(pathlib.Path(a.ref).glob("fv_*.tsv")) and list(pathlib.Path(a.new).glob("fv_*.tsv")): rep["full_vocab"] = full_vocab(a.ref, a.new, meta, a.boot, a.seed)
    else: rep["full_vocab"] = "not run: no fv_*.tsv rows in both directories"
    if a.tasks: rep["tasks"] = task_rates(a.tasks)
    if a.retrieval: rep["retrieval"] = retrieval_rates(*a.retrieval)
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, default=list) + "\n")
    if a.md: pathlib.Path(a.md).write_text(to_md(rep))
    print(to_md(rep))

if __name__ == "__main__":
    main()
