#!/usr/bin/env python3
"""FOXFIRE KLD-tail audit (CPU, from existing HAWKEYE3 evidence; no GPU).

Inputs (read only): HAWKEYE3 results dir with nn1/{manifest.json,A,B,C/{retrieve,watch},kld/<case>/{A,A2,B,C}.scores.tsv}.
Outputs (OUT dir, gitignored raw): positions.csv (one row per case x arm x scored row), audit.json, manifest.sha256 (SHA-256 of every input read and output written).
Per-case work runs in a multiprocessing pool.

Row convention (third_party/basalt ppl_gate.hpp): a row `pos` is the logits at source position pos; `target` is the token at pos+1.
KLD is agreement_parse.kld (KL(A||X) over the ids both rows list, renormalised). Extra metrics here: shared-id covered mass, KLD with a tail bucket,
top-1 agreement, EOS mass. rel = pos - (p-1) where p = prompt_tokens (first answer token index); rel -63..-1 question/template rows, rel 0..5 answer rows.
"""
import argparse, csv, glob, hashlib, json, math, multiprocessing as mp, os, pathlib, statistics as st, sys

EOS = 248044  # <|endoftext|> in the Qwen3.5 vocabulary (248045 <|im_start|>, 248046 <|im_end|>)
ARMS = ("A2", "B", "C")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def parse(path):
    rows = {}
    for line in open(path):
        f = line.rstrip("\n").split("\t")
        if len(f) < 4:
            continue
        alts = {}
        for x in f[4:]:
            t, _, v = x.partition(":")
            alts[int(t)] = float(v)
        rows[int(f[0])] = {"target": int(f[1]), "nll": float(f[2]), "lse": float(f[3]), "alts": alts}
    return rows


def kld_shared(p, q):
    sh = set(p) & set(q)
    if not sh:
        return float("nan")
    zp = sum(math.exp(p[t]) for t in sh)
    zq = sum(math.exp(q[t]) for t in sh)
    return sum((math.exp(p[t]) / zp) * math.log((math.exp(p[t]) / zp) / (math.exp(q[t]) / zq)) for t in sh)


def kld_noeos(p, q):
    return kld_shared({t: v for t, v in p.items() if t != EOS}, {t: v for t, v in q.items() if t != EOS})


def region(rel):
    """by what the target is: F1 rel -63..-51 final filler block (text differs per ctx/depth), F2 -50..-36 fixed text ending the filler / up to 'Question:', Q -35..-1 question and chat-template tail, ANS 0..5 answer digits.
    Boundaries come from the data: targets are identical across all 18 cases from rel -50 on (digits aside), and the reference's <|endoftext|> mass drops to 0 at rel -35."""
    return "F1" if rel <= -51 else "F2" if rel <= -36 else "Q" if rel <= -1 else "ANS"


def kld_bucket(p, q):
    """KL over union ids + one 'rest' bucket. Each row's missing ids are given the row's smallest listed prob (an upper bound on the unlisted
    mass per id is not known, so the rest bucket carries 1 - listed mass). Distribution over union U plus rest."""
    u = set(p) | set(q)
    def dist(r):
        floor = math.exp(min(r.values()))
        d = {t: (math.exp(r[t]) if t in r else floor) for t in u}
        s = sum(d.values())
        rest = max(1e-12, 1.0 - s)
        d["rest"] = rest
        z = s + rest
        return {k: v / z for k, v in d.items()}
    P, Q = dist(p), dist(q)
    return sum(P[k] * math.log(P[k] / Q[k]) for k in P if P[k] > 0)


def case_rows(args):
    kdir, case, ptoks, expected = args
    ref = parse(f"{kdir}/{case}/A.scores.tsv")
    arm = {a: parse(f"{kdir}/{case}/{a}.scores.tsv") for a in ARMS}
    p = ptoks
    out, checks = [], {"case": case, "p": p, "rows": len(ref), "first": min(ref), "last": max(ref)}
    checks["row_set_equal"] = all(set(arm[a]) == set(ref) for a in ARMS)
    checks["target_equal"] = all(arm[a][k]["target"] == ref[k]["target"] for a in ARMS for k in ref)
    checks["first_row_is_p_minus_64"] = min(ref) == p - 64
    checks["answer_targets_match_expected"] = [ref[p - 1 + i]["target"] for i in range(6)] == [15 + int(d) for d in expected]
    checks["tail_template_targets"] = [ref[k]["target"] for k in range(p - 7, p - 1)]
    checks["A_eq_A2"] = None
    checks["kld_BC"] = [(k - (p - 1), kld_shared(arm["B"][k]["alts"], arm["C"][k]["alts"])) for k in sorted(ref)]
    for a in ARMS:
        for k in sorted(ref):
            r, x = ref[k], arm[a][k]
            if a == "A2":
                continue
            sh = set(r["alts"]) & set(x["alts"])
            mA = sum(math.exp(r["alts"][t]) for t in sh)
            mB = sum(math.exp(x["alts"][t]) for t in sh)
            totA = sum(math.exp(v) for v in r["alts"].values())
            totB = sum(math.exp(v) for v in x["alts"].values())
            ta = max(r["alts"], key=r["alts"].get)
            tb = max(x["alts"], key=x["alts"].get)
            out.append({
                "case": case, "arm": a, "pos": k, "rel": k - (p - 1), "target": r["target"],
                "A_nll": r["nll"], "X_nll": x["nll"]  # column 3 of the TSV is the target log-prob (negative), named nll as in agreement_parse
                , "A_top1": ta, "X_top1": tb, "top1_same": int(ta == tb),
                "A_p_top1": math.exp(r["alts"][ta]), "A_p_eos": math.exp(r["alts"].get(EOS, -99.0)), "X_p_eos": math.exp(x["alts"].get(EOS, -99.0)),
                "A_listed_mass": totA, "X_listed_mass": totB,
                "shared": len(sh), "A_mass_on_shared": mA, "X_mass_on_shared": mB,
                "kld": kld_shared(r["alts"], x["alts"]), "kld_noeos": kld_noeos(r["alts"], x["alts"]), "region": region(k - (p - 1)), "kld_bucket": kld_bucket(r["alts"], x["alts"]),
                "dnll": x["nll"] - r["nll"],
            })
    a2 = parse(f"{kdir}/{case}/A2.scores.tsv")
    checks["A_eq_A2"] = all(a2[k]["alts"] == ref[k]["alts"] and a2[k]["nll"] == ref[k]["nll"] for k in ref)
    return out, checks


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))] if v else float("nan")


def summ(v):
    return {"n": len(v), "mean": sum(v) / len(v) if v else float("nan"), "median": st.median(v) if v else float("nan"), "p90": pct(v, 0.9), "max": max(v) if v else float("nan"), "sum": sum(v)}


def watch_summary(res, cases, ptoks):
    """Per arm: watch records (retrieval run, not the KLD run) at the prompt-tail decode windows (pos p-4..p-1) vs generated windows, and prefill row."""
    out = {}
    for arm in "ABC":
        tail, gen, pre = [], [], []
        for c in cases:
            f = f"{res}/nn1/{arm}/watch/{c}/watch.json"
            if not os.path.exists(f):
                continue
            w = json.load(open(f)); p = ptoks[c]
            for r in w["records"]:
                if r["phase"] == "prefill":
                    pre.append(r); continue
                (tail if r["pos"] < p else gen).append(r)
        def agg(rs):
            return {"records": len(rs), "member": (sum(1 for r in rs if r["selected"]) / len(rs)) if rs else None,
                    "margin_min": min((r["score"] - r["cut"]) for r in rs) if rs else None,
                    "rank_max": max(r["rank"] for r in rs) if rs else None}
        by = {}
        for r in tail:
            by.setdefault("pos_rel_%d" % (r["pos"] - 0), []).append(r)
        out[arm] = {"prefill_row": agg(pre), "prompt_tail_decode(pos<p)": agg(tail), "generated_decode(pos>=p)": agg(gen)}
        # per-case prompt tail: which cases had a miss in the tail windows
        out[arm]["tail_cases_with_miss"] = sorted({c for c in cases if any(
            (not r["selected"]) for r in json.load(open(f"{res}/nn1/{arm}/watch/{c}/watch.json"))["records"] if r["phase"] == "decode" and r["pos"] < ptoks[c])})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, help="HAWKEYE3 results dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    a = ap.parse_args()
    res, out = pathlib.Path(a.results), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    man = json.load(open(res / "nn1/manifest.json"))
    kdir = str(res / "nn1/kld")
    cases = sorted(os.path.basename(d) for d in glob.glob(kdir + "/c*"))
    info = {c["id"]: c for c in man["cases"]}
    ptoks = {c: json.load(open(res / f"nn1/A/retrieve/{c}/result.json"))["prompt_tokens"] for c in cases}
    with mp.Pool(a.jobs) as pool:
        results = pool.map(case_rows, [(kdir, c, ptoks[c], info[c]["expected"]) for c in cases])
    rows = [r for rs, _ in results for r in rs]
    checks = [c for _, c in results]
    with open(out / "positions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    R = {"n_cases": len(cases), "n_rows": len(rows), "alignment": {}, "regimes": {}, "by_rel": {}, "outliers": {}, "shared": {}, "by_depth": {}, "seed_repro": {}}
    R["alignment"] = {
        "all_row_sets_equal_across_arms": all(c["row_set_equal"] for c in checks),
        "all_targets_equal_across_arms": all(c["target_equal"] for c in checks),
        "first_scored_row_is_p_minus_64_all": all(c["first_row_is_p_minus_64"] for c in checks),
        "answer_rows_targets_equal_expected_digits_all": all(c["answer_targets_match_expected"] for c in checks),
        "A_equals_A2_bit_exact_all": all(c["A_eq_A2"] for c in checks),
        "template_tail_targets_distinct_sets": sorted({tuple(c["tail_template_targets"]) for c in checks}),
        "prompt_tokens": {c: ptoks[c] for c in cases},
        "watch_prefill_n_kv_minus_prompt_tokens": {},
    }
    for c in cases:
        w = json.load(open(res / f"nn1/A/watch/{c}/watch.json"))
        nkv = {r["n_kv"] for r in w["records"] if r["phase"] == "prefill"}
        R["alignment"]["watch_prefill_n_kv_minus_prompt_tokens"][c] = [ptoks[c] - n for n in sorted(nkv)]

    def sel(arm, f=lambda r: True):
        return [r for r in rows if r["arm"] == arm and f(r)]
    for arm in ("B", "C"):
        allk = [r["kld"] for r in sel(arm)]
        tail = [r["kld"] for r in sel(arm, lambda r: -63 <= r["rel"] <= -1)]
        ans = [r["kld"] for r in sel(arm, lambda r: r["rel"] >= -0)]
        R["regimes"][arm] = {"all_rows": summ(allk), "question_rows(rel -63..-1)": summ(tail), "answer_rows(rel 0..5)": summ(ans)}
        # split of the tail by the reference's behaviour
        # EOS-regime: the FP32 reference puts >=0.5 of its mass on <|endoftext|> at a question position, i.e. it does not predict the text
        t = sel(arm, lambda r: -63 <= r["rel"] <= -1)
        groups = {
            "ref_top1_is_target": [r for r in t if r["A_top1"] == r["target"]],
            "ref_top1_is_EOS": [r for r in t if r["A_top1"] == EOS],
            "ref_top1_other_not_target": [r for r in t if r["A_top1"] not in (EOS, r["target"])],
        }
        R["regimes"][arm]["by_reference_top1"] = {k: {**summ([r["kld"] for r in v]), "share_of_tail_kld": (sum(r["kld"] for r in v) / sum(r["kld"] for r in t)) if t else None} for k, v in groups.items()}
        R["regimes"][arm]["ref_nll_gt5_rows"] = {**summ([r["kld"] for r in t if abs(r["A_nll"]) > 5]),
                                                 "share_of_tail_kld": sum(r["kld"] for r in t if abs(r["A_nll"]) > 5) / sum(r["kld"] for r in t)}
        # top-1 flips and EOS involvement
        R["regimes"][arm]["top1_differs"] = {"rows": sum(1 for r in t if not r["top1_same"]), "of": len(t),
                                             "kld_share_of_top1_differs": sum(r["kld"] for r in t if not r["top1_same"]) / sum(r["kld"] for r in t)}
        R["regimes"][arm]["tail_concentration"] = {
            "top5pct_rows_share_of_kld": sum(sorted((r["kld"] for r in t), reverse=True)[:max(1, len(t) // 20)]) / sum(r["kld"] for r in t),
            "top10pct_rows_share_of_kld": sum(sorted((r["kld"] for r in t), reverse=True)[:max(1, len(t) // 10)]) / sum(r["kld"] for r in t),
            "rows_kld_gt_1": sum(1 for r in t if r["kld"] > 1.0), "rows_kld_gt_3": sum(1 for r in t if r["kld"] > 3.0)}
        R.setdefault("by_region", {})[arm] = {}
        for g in ("F1", "F2", "Q", "ANS"):
            v = sel(arm, lambda r, g=g: r["region"] == g)
            tot = sum(r["kld"] for r in t)
            R["by_region"][arm][g] = {**summ([r["kld"] for r in v]), "share_of_question_window_kld": (sum(r["kld"] for r in v) / tot) if g != "ANS" else None,
                                      "ref_top1_EOS_rows": sum(1 for r in v if r["A_top1"] == EOS), "ref_p_eos_mean": sum(r["A_p_eos"] for r in v) / len(v),
                                      "ref_abs_logprob_target_mean": sum(abs(r["A_nll"]) for r in v) / len(v), "top1_differs_rows": sum(1 for r in v if not r["top1_same"]),
                                      "eos_top1_flips": sum(1 for r in v if (r["A_top1"] == EOS) != (r["X_top1"] == EOS)),
                                      "kld_without_eos_id_mean": sum(r["kld_noeos"] for r in v) / len(v), "abs_dEOS_mass_mean": sum(abs(r["A_p_eos"] - r["X_p_eos"]) for r in v) / len(v)}
        # by rel
        br = {}
        for r in sel(arm):
            br.setdefault(r["rel"], []).append(r)
        R["by_rel"][arm] = {str(k): {"kld_mean": sum(x["kld"] for x in v) / len(v), "kld_median": st.median(x["kld"] for x in v),
                                    "A_p_eos_mean": sum(x["A_p_eos"] for x in v) / len(v), "A_nll_mean": sum(x["A_nll"] for x in v) / len(v),
                                    "top1_same_frac": sum(x["top1_same"] for x in v) / len(v), "shared_mean": sum(x["shared"] for x in v) / len(v)}
                            for k, v in sorted(br.items())}
        # shared coverage
        R["shared"][arm] = {
            "tail_shared_ids": summ([r["shared"] for r in t]),
            "tail_A_mass_on_shared": summ([r["A_mass_on_shared"] for r in t]),
            "tail_X_mass_on_shared": summ([r["X_mass_on_shared"] for r in t]),
            "tail_A_listed_mass(top256)": summ([r["A_listed_mass"] for r in t]),
            "tail_rows_with_shared_mass_lt_0.9_either": sum(1 for r in t if min(r["A_mass_on_shared"], r["X_mass_on_shared"]) < 0.9),
            "tail_kld_shared": summ([r["kld"] for r in t]),
            "tail_kld_bucket": summ([r["kld_bucket"] for r in t]),
            "corr_kld_vs_minus_covered_mass": None,
        }
        xs = [1 - min(r["A_mass_on_shared"], r["X_mass_on_shared"]) for r in t]; ys = [r["kld"] for r in t]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys)); sx = math.sqrt(sum((x - mx) ** 2 for x in xs)); sy = math.sqrt(sum((y - my) ** 2 for y in ys))
        R["shared"][arm]["corr_kld_vs_minus_covered_mass"] = sxy / (sx * sy) if sx * sy else None
        tot = sum(r["kld"] for r in t)
        cov = lambda r: min(r["A_mass_on_shared"], r["X_mass_on_shared"])
        R["shared"][arm]["coverage_split"] = {str(th): {"low_rows": sum(1 for r in t if cov(r) < th), "low_rows_kld_share": sum(r["kld"] for r in t if cov(r) < th) / tot,
                                                        "covered_rows_kld_mean": st.mean(r["kld"] for r in t if cov(r) >= th), "covered_rows_kld_p90": pct([r["kld"] for r in t if cov(r) >= th], 0.9)} for th in (0.5, 0.9)}
        R["regimes"][arm]["eos_involvement"] = {"rows_eos_top1_in_ref_or_arm": sum(1 for r in t if EOS in (r["A_top1"], r["X_top1"])),
                                                "kld_share": sum(r["kld"] for r in t if EOS in (r["A_top1"], r["X_top1"])) / tot,
                                                "rows_eos_p_gt_0.01_either": sum(1 for r in t if max(r["A_p_eos"], r["X_p_eos"]) > 0.01),
                                                "kld_share_eos_p_gt_0.01_either": sum(r["kld"] for r in t if max(r["A_p_eos"], r["X_p_eos"]) > 0.01) / tot}
        # outliers
        top = sorted(t, key=lambda r: -r["kld"])[:25]
        R["outliers"][arm] = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in
                               ("case", "pos", "rel", "target", "kld", "kld_bucket", "A_nll", "A_top1", "X_top1", "A_p_top1", "A_p_eos", "X_p_eos", "shared", "A_mass_on_shared", "X_mass_on_shared")} for r in top]
        # per context / depth
        for key, fn in (("ctx", lambda r: r["case"].split("-")[0]), ("depth", lambda r: r["case"].split("-")[1])):
            g = {}
            for r in t:
                g.setdefault(fn(r), []).append(r["kld"])
            R["by_depth"].setdefault(arm, {})[key] = {k: summ(v) for k, v in sorted(g.items())}
        # seed reproducibility: same ctx+depth, seeds 1..3 differ only in the six digits; per-rel KLD correlation between seeds
        groups_cd = {}
        for r in t:
            groups_cd.setdefault(r["case"].rsplit("-s", 1)[0], {}).setdefault(r["case"][-1], {})[r["rel"]] = r["kld"]
        cors = []
        for g, sd in groups_cd.items():
            ks = sorted(sd)
            for i in range(len(ks)):
                for j in range(i + 1, len(ks)):
                    rels = sorted(set(sd[ks[i]]) & set(sd[ks[j]]))
                    x = [sd[ks[i]][k] for k in rels]; y = [sd[ks[j]][k] for k in rels]
                    mx, my = sum(x) / len(x), sum(y) / len(y)
                    sxy = sum((a_ - mx) * (b_ - my) for a_, b_ in zip(x, y)); sx = math.sqrt(sum((a_ - mx) ** 2 for a_ in x)); sy = math.sqrt(sum((b_ - my) ** 2 for b_ in y))
                    cors.append(sxy / (sx * sy) if sx * sy else float("nan"))
        R["seed_repro"][arm] = {"pairs": len(cors), "pearson_per_rel_kld_between_seeds": summ([c for c in cors if c == c])}
        # B vs C at the same row
    bk = {(r["case"], r["rel"]): r["kld"] for r in sel("B")}
    ck = {(r["case"], r["rel"]): r["kld"] for r in sel("C")}
    ks = [k for k in bk if -63 <= k[1] <= -1]
    x = [bk[k] for k in ks]; y = [ck[k] for k in ks]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    R["B_vs_C_row_kld_pearson"] = sum((a_ - mx) * (b_ - my) for a_, b_ in zip(x, y)) / math.sqrt(sum((a_ - mx) ** 2 for a_ in x) * sum((b_ - my) ** 2 for b_ in y))
    bc = [v for c in checks for rel, v in c["kld_BC"] if -63 <= rel <= -1]
    R["B_vs_C_direct"] = {"question_window_rows": summ(bc), "note": "KL(B||C): same FP8 indexer and prefill width 2051, decode/verify width 2051 vs 4099"}
    R["watch_retrieval_run"] = watch_summary(str(res), cases, ptoks)
    json.dump(R, open(out / "audit.json", "w"), indent=1, default=str)

    # SHA-256 manifest of inputs read and outputs written
    m = []
    for pth in sorted(glob.glob(kdir + "/*/*.tsv")) + sorted(glob.glob(str(res / "nn1/*/watch/*/watch.json"))) + sorted(glob.glob(str(res / "nn1/A/retrieve/*/result.json"))) + [str(res / "nn1/manifest.json")]:
        m.append(f"{sha256(pth)}  {os.path.relpath(pth, res)}")
    for fn in ("positions.csv", "audit.json"):
        m.append(f"{sha256(out / fn)}  OUT/{fn}")
    (out / "manifest.sha256").write_text("\n".join(m) + "\n")
    print(json.dumps({"rows": len(rows), "cases": len(cases), "manifest_lines": len(m)}))


if __name__ == "__main__":
    main()
