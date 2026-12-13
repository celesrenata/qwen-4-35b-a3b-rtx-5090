#!/usr/bin/env python3
"""CR-15 check D3 grader (rule of CR13_D_PROTOCOL.md D3): ctl vs new spec_probe_crown.py outputs of one eq job.
  cr15_eq_grade.py EQ_DIR CTL_ENGINE NEW_ENGINE [--json OUT]
EQ_DIR holds ctl/probe.json and new/probe.json. For every mode (spec0, dflash8), kind (text, code, reasoning, json, tool) and concurrency
(c1 = `equivalence[kind]`, a record with sha, head, finish_reason, tokens; c6 = `equivalence_conc[kind_c6]`, a list of shas, with
`equivalence_conc_meta[kind_c6]` holding each request's finish_reason and tokens): both requests must be complete (identity_guard.why
is empty) and non-empty. Equal sha -> "equal". Different sha -> "differs, valid" when the new request is complete; otherwise "fail".
The probe keeps only reply heads and caps requests at 256 tokens (finish_reason length), so JSON or tool-body validity of a capped
reply is not parsed; tool requests that end in finish_reason tool_calls are recorded as such. Engine identity: each probe's `engine`
and its server command must name the expected engine; dflash8 must show speculative windows (acc lines).
Verdict pass when no row is "fail" and both engines' identities hold."""
import argparse, json, sys
sys.path.insert(0, "/var/lib/foxfire/crown/up3/jobs")
import identity_guard as guard  # noqa: E402

MODES = ("spec0", "dflash8"); KINDS = ("text", "code", "reasoning", "json", "tool")


def complete(r):
    w = guard.why(r)
    if w: return False, f"incomplete: {w}"
    if (r.get("completion_tokens") or 0) <= 0 and not (r.get("head") or "").strip(): return False, "empty"
    return True, f"complete ({r.get('finish_reason')})"


def pairs_of(p, mode, kind):
    out = [("c1", dict(p["ctl"]["modes"][mode]["equivalence"][kind]), dict(p["new"]["modes"][mode]["equivalence"][kind]))]
    cx, cy = (p[n]["modes"][mode]["equivalence_conc"][f"{kind}_c6"] for n in ("ctl", "new"))
    mx, my = (p[n]["modes"][mode].get("equivalence_conc_meta", {}).get(f"{kind}_c6", []) for n in ("ctl", "new"))
    for i in range(max(len(cx), len(cy))):
        x = dict(mx[i]) if i < len(mx) and isinstance(mx[i], dict) else {}
        y = dict(my[i]) if i < len(my) and isinstance(my[i], dict) else {}
        if i < len(cx): x["sha"] = cx[i]
        if i < len(cy): y["sha"] = cy[i]
        out.append((f"c6[{i}]", x, y))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("eq"); ap.add_argument("ctl_engine"); ap.add_argument("new_engine"); ap.add_argument("--json")
    a = ap.parse_args()
    p = {n: json.load(open(f"{a.eq}/{n}/probe.json")) for n in ("ctl", "new")}
    bad, rows = [], []
    for n, eng in (("ctl", a.ctl_engine), ("new", a.new_engine)):
        if p[n]["engine"] != eng: bad.append(f"{n} engine {p[n]['engine']} != {eng}")
        for mode in MODES:
            m = p[n]["modes"].get(mode)
            if not m or not m.get("loaded"): bad.append(f"{n} {mode} not loaded"); continue
            if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode} cmd does not run {eng}")
        m = p[n]["modes"].get("dflash8") or {}
        if not (m.get("windows") or 0) > 0 or m.get("acc_pct") is None: bad.append(f"{n} dflash8 shows no speculative windows")
    for mode in MODES:
        for kind in KINDS:
            try:
                prs = pairs_of(p, mode, kind)
            except Exception as e:
                bad.append(f"{mode} {kind} missing ({e!r})"); continue
            for tag, x, y in prs:
                vx, wx = complete(x); vy, wy = complete(y)
                if not x.get("sha") or not y.get("sha") or not vx:
                    st, why = "fail", f"ctl {wx}"
                elif x["sha"] == y["sha"]:
                    st, why = "equal", ""
                elif vy:
                    st, why = "differs, valid", wy
                else:
                    st, why = "fail", f"new {wy}"
                rows.append({"mode": mode, "kind": kind, "conc": tag, "status": st, "why": why})
                if st == "fail": bad.append(f"{mode} {kind} {tag}: {why}")
    summ = {}
    for r in rows:
        s = summ.setdefault(f"{r['mode']}/{r['kind']}", {}); s[r["status"]] = s.get(r["status"], 0) + 1
    out = {"rows": rows, "summary": summ, "bad": bad, "verdict": "fail" if bad else "pass",
           "acc_pct": {n: (p[n]["modes"].get("dflash8") or {}).get("acc_pct") for n in ("ctl", "new")},
           "extra": {n: p[n].get("extra") for n in ("ctl", "new")}}
    if a.json: open(a.json, "w").write(json.dumps(out, indent=1))
    for k, v in summ.items(): print(f"{k:20s} {v}")
    for b in bad: print("grader:", b)
    print("acc_pct", out["acc_pct"], "extra", out["extra"]); print("VERDICT", out["verdict"])


if __name__ == "__main__":
    main()
