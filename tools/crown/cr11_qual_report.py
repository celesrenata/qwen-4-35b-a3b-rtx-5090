#!/usr/bin/env python3
"""CR11 qualification report: CR-06 criteria 1 to 10 (QUALIFICATION_PROTOCOL.md section 8) per candidate family.
  cr11_qual_report.py --evidence results/crown/CR11/evidence.json --out-prefix results/crown/CR11/qual_report
The evidence file maps a family name to the measured values; a missing key is reported as "unmeasured" and a family with any unmeasured or unmet item is never qualified.
Keys (all optional):
  corpus {n, of}                                  criterion 1 (>= 157/185)
  e3 {kld, dkld_hi, top1, ref_kld 0.084618, ref_top1 92.98}   criterion 2 (KLD below ref with CI upper bound < 0, top-1 above ref)
  e2 {kld, dnll, dnll_hi, top1_dis}               criterion 3 (means at or below the reference values 0.01128 / 0.00105 / 0.038, and the Gate v2 thresholds KLD 0.04, dNLL upper bound 0.01, top-1 10% met)
  e4 {ok, slots, p}                               criterion 4 (>= 705 of 720 and one-sided McNemar p >= 0.05)
  tool {raw_new_critical [ids], filtered_new_critical [ids], reproduced [ids]}   criterion 5 (0 genuine new critical, raw and filtered both reported)
  isolation {contamination, bad_rollback, corruption}   criteria 6, 7, 8 (each 0)
  held {tool_lower95_pp, coding_lower95_pp, tool_n, coding_n, new_critical [ids]}   criterion 9 (lower bounds >= -5 pp, n reached, 0 new critical)
  fv {scored, missing_rows, r0_self_kld, r0_self_flips}  criterion 10 (measured, 0 missing)"""
import argparse, json, pathlib
REF_E2 = dict(kld=0.01128, dnll=0.00105, top1=0.038)
NAMES = {1: "Corpus >= 157/185", 2: "BF16 fidelity (E3)", 3: "Gate v2 metrics (E2)", 4: "Reasoning retrieval (E4)", 5: "New genuine critical tool regressions = 0 (raw and filtered)",
         6: "Cross-session contamination = 0", 7: "Incorrect speculative rollback = 0", 8: "Silent context corruption = 0", 9: "Held-out set", 10: "Full-vocabulary scoring"}
def _zero(ev, key, label):
    v = (ev.get("isolation") or {}).get(key)
    if v is None: return "unmeasured", f"{label} not measured"
    return ("met", f"{label} = 0") if v == 0 else ("unmet", f"{label} = {v}")
def criteria(ev):
    """-> list of (number, status in met|unmet|unmeasured, detail)."""
    out = []
    c = ev.get("corpus")
    out.append((1, "unmeasured", "no corpus run") if not c else (1, "met" if c["n"] >= 157 else "unmet", f"{c['n']}/{c.get('of', 185)} (needs 157)"))
    e = ev.get("e3")
    if not e: out.append((2, "unmeasured", "E3 not run at this pack and KV"))
    else:
        ok = e["kld"] < e.get("ref_kld", 0.084618) and e["dkld_hi"] < 0 and e["top1"] > e.get("ref_top1", 92.98)
        out.append((2, "met" if ok else "unmet", f"KLD {e['kld']} (ref {e.get('ref_kld', 0.084618)}), dKLD upper {e['dkld_hi']}, top-1 {e['top1']}%"))
    e = ev.get("e2")
    if not e: out.append((3, "unmeasured", "E2 not run at this pack and KV"))
    else:
        ok = e["kld"] <= REF_E2["kld"] and e["dnll"] <= REF_E2["dnll"] and e["top1_dis"] <= REF_E2["top1"] and e["kld"] < 0.04 and e["dnll_hi"] <= 0.01 and e["top1_dis"] <= 0.10
        out.append((3, "met" if ok else "unmet", f"KLD {e['kld']} (ref {REF_E2['kld']}), dNLL {e['dnll']} upper {e['dnll_hi']} (ref {REF_E2['dnll']}), top-1 disagreement {e['top1_dis']} (ref {REF_E2['top1']})"))
    e = ev.get("e4")
    if not e: out.append((4, "unmeasured", "E4 not run"))
    else:
        ok = e["ok"] >= 705 and e["p"] >= 0.05
        out.append((4, "met" if ok else "unmet", f"{e['ok']}/{e.get('slots', 720)} (needs 705), McNemar p {e['p']} (needs >= 0.05)"))
    t = ev.get("tool")
    if not t or "raw_new_critical" not in t or "filtered_new_critical" not in t: out.append((5, "unmeasured", "tool grading not available"))
    else:
        bad = sorted(set(t["raw_new_critical"]) | set(t["filtered_new_critical"]))
        out.append((5, "met" if not bad else "unmet", f"raw {t['raw_new_critical'] or 0}, filtered {t['filtered_new_critical'] or 0}, reproduced on repeat {t.get('reproduced', [])}"))
    for n, k, l in ((6, "contamination", "contamination"), (7, "bad_rollback", "incorrect rollbacks"), (8, "corruption", "corruptions")): out.append((n, *_zero(ev, k, l)))
    h = ev.get("held")
    if not h: out.append((9, "unmeasured", "held-out not run"))
    else:
        short = h["tool_n"] < 176 or h["coding_n"] < 340
        ok = not short and h["tool_lower95_pp"] >= -5 and h["coding_lower95_pp"] >= -5 and not h.get("new_critical")
        d = f"tool lower95 {h['tool_lower95_pp']} pp (n {h['tool_n']}), coding lower95 {h['coding_lower95_pp']} pp (n {h['coding_n']}), new critical {h.get('new_critical') or 0}"
        out.append((9, "unmet" if (not ok and not short) else ("unmeasured" if short else "met"), d + (" (short of required n)" if short else "")))
    f = ev.get("fv")
    if not f: out.append((10, "unmeasured", "full-vocabulary scoring not run"))
    else:
        ok = f["missing_rows"] == 0 and f["scored"] > 0 and f.get("r0_self_kld") == 0 and f.get("r0_self_flips") == 0
        out.append((10, "met" if ok else "unmet", f"scored {f['scored']}, missing {f['missing_rows']}, R0 vs R0 KLD {f.get('r0_self_kld')} flips {f.get('r0_self_flips')}"))
    return out
def verdict(rows):
    if any(s == "unmet" for _, s, _ in rows): return "FAIL"
    if any(s == "unmeasured" for _, s, _ in rows): return "PROVISIONAL"
    return "PASS"
def render(evidence):
    L = []
    for fam, ev in evidence.items():
        rows = criteria(ev); v = verdict(rows)
        L += [f"### Family {fam}: {v}", "", "| # | criterion | status | detail |", "|---|---|---|---|"]
        L += [f"| {n} | {NAMES[n]} | {s} | {d} |" for n, s, d in rows]
        un = [n for n, s, _ in rows if s == "unmet"]; um = [n for n, s, _ in rows if s == "unmeasured"]
        L += ["", f"Unmet: {un or 'none'}. Unmeasured: {um or 'none'}.", ""]
    return "\n".join(L)
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--evidence", required=True); ap.add_argument("--out-prefix", required=True)
    a = ap.parse_args(argv); ev = json.loads(pathlib.Path(a.evidence).read_text())
    res = {f: dict(verdict=verdict(criteria(e)), criteria=[dict(n=n, status=s, detail=d) for n, s, d in criteria(e)]) for f, e in ev.items()}
    pathlib.Path(a.out_prefix + ".json").write_text(json.dumps(res, indent=1) + "\n"); md = render(ev); pathlib.Path(a.out_prefix + ".md").write_text(md + "\n"); print(md); return 0
if __name__ == "__main__":
    raise SystemExit(main())
