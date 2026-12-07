#!/usr/bin/env python3
"""Plan C (WILDFIRE II section 5): the smallest natural-proposal diagnostic rerun that closes the H-02 proposal-accounting gate. Data only: nothing here starts an engine or a server.
  gen_wildfire2_c.py [--check]      writes results/wildfire/wildfire2/plan-c-cells.json; --check exits 1 on a difference
Why H-02 failed (tools/wildfire/dflash2_reconcile.py docstring, docs/WILDFIRE2_PROPOSAL_ACCOUNTING.md): not a drafter defect and not a logging-only defect. The server ends a pass on the thinking budget, appends
its own wrap-up tokens to the prompt (16 for co-merge: delivered, prefilled, no window) and continues the reply in a second pass; the window that ends a pass keeps only the picks it sent, but the log
wrote every accepted pick, and the next pass derives the dropped pick again (co-wordfreq: logged twice). 1076 + 14 - 1 - 7 = 1082 is injected 16 - pass cut 3 - end cut 7 + committed 1076.
The rerun therefore needs the three cases and nothing else: co-fizz (one pass; its 84 prompt tokens bind the provenance stamp), co-merge (a pass ended by the budget WITH injected tokens) and
co-wordfreq (a pass ended without injection: the logged-twice pick). co-roman (one pass, no new case) is dropped. Two server cells on the new engine UPW2 (UPGL + patch 0019), same pack R0D, same
tasks, greedy:
  wf2c-ids-on   BASALT_QWEN4_PROPOSAL_IDS=1: identities recorded -> `dflash2_reconcile.py requests` must close every request exactly, every pass, with no skipped or overlapping record;
  wf2c-ids-off  the identity variable unset (UPGL's v1 log): `dflash2_reconcile.py compare` must show the proposals, target rows, accepted counts and committed tokens of every window equal token
                for token with the ids-on arm (instrumentation does not alter the drafter). Greedy decoding at batch 1 reproduces itself; a difference is a finding, not noise.
The R0D weight pack is not rebuilt: nothing here is evidence of a weight-pack defect (H-03: the independent NumPy replay agreed, 28/28 draft tokens, 47/47 stages)."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gcf  # noqa: E402
import gen_dflash2_cells_g as gdg  # noqa: E402
import gen_gridlock_cells_h as ggh  # noqa: E402
import o2_cells  # noqa: E402
import wildfire2_engine as w2e  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "plan-c-cells.json"
OUT_V2 = ROOT / "results" / "wildfire" / "wildfire2" / "plan-c-cells-v2.json"
REVISIONS = ("v1", "v2")
PLAN_ID = {"v1": "wf2-c-proposal-reconcile-v1", "v2": "wf2-c-proposal-reconcile-v2"}
RUNROOT = gcf.RUNROOT
TASKS = ["co-fizz", "co-merge", "co-wordfreq"]
PLAN = "WF2-C"
def budget_s(est_s: float, fixed: int = 600) -> int:
    return int(math.ceil((est_s * 1.5 + fixed) / 300.0) * 300)
def server_cell(arm: str) -> list[dict]:
    """[provenance, server, serve-check] of one arm on UPW2."""
    cid = f"wf2c-ids-{arm}-upw2"
    env = {"BASALT_QWEN4_PROPOSAL_IDS": "1"} if arm == "on" else {}
    acc = ["the engine logs `dflash2: weights requested=bf16 loaded=bf16` and the dispatch line (dflash2_repr_check.py serve-check)",
           "at least 3 natural dflash2 windows whose proposals the verifier consumed; no prompt-lookup window; no forced or corrupted proposal"]
    if arm == "on":
        acc.append("the proposal log holds `v:2` window lines and `pass_begin`/`pass_end` lines; every request closes exactly in `dflash2_reconcile.py requests` (the step wf2c-requests)")
    else:
        acc.append("the proposal log is UPGL's v1 log (no `v` field, no pass lines): the reference of the drafter-equality comparison (the step wf2c-compare)")
    asr = ["server healthy, SIGINT exit 0", "no --spec-oracle, --spec-corrupt, --no-capture or --no-pool in argv (preflight rule)", f"{len(TASKS)} coding tasks, greedy, sequential: {', '.join(TASKS)}",
           "BASALT_QWEN4_SCHED_* unset (no scheduler-event instrumentation); the only instrumentation variables are the proposal log, the reasons log and, in the ids-on arm, BASALT_QWEN4_PROPOSAL_IDS"]
    c = ggh._dflash2_server(cid, PLAN, 8192, [], env, TASKS, "loader-verification", acc, asr)
    c["gate"] = "proposal-accounting"
    cells = ggh._with_cpu_checks(c)
    out = w2e.to_upw2(cells)
    for x in out:
        x["feat"] = "FOXFIRE-WILDFIRE2-C"
        x["plan"] = PLAN
    return out
def requests_cell() -> dict:
    d = f"{RUNROOT}/wf2c-ids-on-upw2"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_reconcile.py", "requests", "--proposals", f"{d}/proposals.jsonl", "--report", f"{d}/report.json", "--stdout", f"{d}/server.stdout",
            "--reasons", f"{d}/reasons.jsonl", "--json", f"{RUNROOT}/wf2c-requests/requests.json"]
    c = gcf.cpu_cell("wf2c-requests", "FOXFIRE-WILDFIRE2-C", PLAN, argv,
                     ["exit 0 only when every request closes exactly: delivered (client usage, equal to the server's done line) = sum of the picks the windows sent + the tokens the server injected between passes; "
                      "every pass has pass_begin, one entry window first and pass_end; the pick cut at a pass end is derived again by the next pass; window ids are contiguous (no skipped record) and unique (no overlap)",
                      "the reasons log has one window_decision per window except the entry windows (a pass start is not a drafter decision); direct-decode fallback windows are counted, never merged into acceptance",
                      "mode is `v2`: a log without identities never passes (the legacy reading is a derivation)"],
                     ["tools/wildfire/dflash2_reconcile.py", "tools/wildfire/spec_counters.py"], [f"{RUNROOT}/wf2c-requests/requests.json"])
    c["engine_key"] = w2e.KEY
    return c
def compare_cell() -> dict:
    off, on = f"{RUNROOT}/wf2c-ids-off-upw2/proposals.jsonl", f"{RUNROOT}/wf2c-ids-on-upw2/proposals.jsonl"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_reconcile.py", "compare", "--off", off, "--on", on, "--json", f"{RUNROOT}/wf2c-compare/compare.json"]
    c = gcf.cpu_cell("wf2c-compare", "FOXFIRE-WILDFIRE2-C", PLAN, argv,
                     ["exit 0 only when the two arms wrote the same number of windows and every window's pos, T, source, anchor, proposals, target rows, accepted count and committed tokens are equal token for "
                      "token, and the off arm carries no identity field (the instrumentation is what differs)"],
                     ["tools/wildfire/dflash2_reconcile.py"], [f"{RUNROOT}/wf2c-compare/compare.json"])
    c["engine_key"] = w2e.KEY
    return c
def verdict_cell() -> dict:
    """v2: the plan's last step writes the Plan C verdict itself (wildfire2_gates.py write-c-verdict), so `PROCEED` is an output of this plan's executed steps and carries its plan id."""
    on, off = f"{RUNROOT}/wf2c-ids-on-upw2-repr/repr.json", f"{RUNROOT}/wf2c-ids-off-upw2-repr/repr.json"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/wildfire2_gates.py", "write-c-verdict", "--requests", f"{RUNROOT}/wf2c-requests/requests.json", "--compare", f"{RUNROOT}/wf2c-compare/compare.json",
            "--repr", on, off, "--plan", PLAN_ID["v2"], "--out", f"{RUNROOT}/wf2c-verdict/verdict.json"]
    c = gcf.cpu_cell("wf2c-verdict", "FOXFIRE-WILDFIRE2-C", PLAN, argv,
                     ["exit 0 once the verdict file is written; its `verdict` is `proceed` only when requests closed in v2 mode, the drafter is identical with identities off and on and both loader checks passed; "
                      "any other outcome is written as `stop` with the reasons, never as a pass", "the verdict names plan wf2-c-proposal-reconcile-v2 and the sha256 of its three evidence files"],
                     ["tools/wildfire/wildfire2_gates.py"], [f"{RUNROOT}/wf2c-verdict/verdict.json"])
    c["engine_key"] = w2e.KEY
    return c
def cells(revision: str = "v1") -> list[dict]:
    on, off = server_cell("on"), server_cell("off")
    return on + off + [requests_cell(), compare_cell()] + ([verdict_cell()] if revision != "v1" else [])
def validate(cs: list[dict]) -> list[str]:
    errs = [e for c in cs for e in o2_cells.validate_cell(c, set(gcf.IDENT["engines"])) if "mode 'cpu'" not in e]
    ids = [c["id"] for c in cs]
    if len(ids) != len(set(ids)):
        errs.append("duplicate cell ids")
    for c in cs:
        a = " ".join(c["argv"])
        if any(f in a for f in ("--spec-oracle", "--spec-corrupt", "--no-capture", "--no-pool")):
            errs.append(f"{c['id']}: forced or diagnostic flag in a natural-proposal cell")
        if c["mode"] == "serve" and c["engine_key"] != w2e.KEY:
            errs.append(f"{c['id']}: engine {c['engine_key']} is not UPW2")
    return errs
def doc(revision: str = "v1") -> dict:
    cs = cells(revision)
    est = sum(c["est_s"] for c in cs)
    extra = {} if revision == "v1" else {"revision": revision, "plan_id": PLAN_ID[revision],
                                         "rerun": "the smallest GPU rerun: the same two server cells and the same three tasks as v1; only wf2c-requests (reconciler v3, logical pass = prefill sub-pass + decode sub-pass) and the final "
                                                  "wf2c-verdict step differ; no engine rebuild, no added cell; R0D unchanged"}
    return {**extra, "schema": 1, "plan": PLAN, "campaign": "FOXFIRE WILDFIRE II section 5", "run": "never run by this tool; frozen by campaign.py after preflight, authorized separately. No GPU use on this host.",
            "engine": {"key": w2e.KEY, "store_path": w2e.IDENT["store_path"], "bin_sha256": w2e.IDENT["bin_sha256"], "series": w2e.IDENT["series"], "base_engine": "UPGL 19c488ac (unchanged)"},
            "pack": "R0D 7782d445 (not rebuilt: no evidence of a weight-pack defect)",
            "gate": {"closes": "H-02 proposal accounting (H-03 stays arithmetic PROCEED within its documented scope; DFlash2 performance stays unqualified)",
                     "proceed_iff": ["wf2c-ids-on-upw2-repr and wf2c-ids-off-upw2-repr exit 0 (natural windows, BF16 loaded and dispatched)", "wf2c-requests exit 0 (every request closes exactly, v2 mode)",
                                     "wf2c-compare exit 0 (the drafter is token-for-token identical with the identities off and on)"],
                     "otherwise": "any failure is a finding about the instrumentation or the engine, not a reason to rebuild R0D; Plans D1 and D2 stay unexecuted"},
            "cells": cs, "est_s": est, "budget_s": budget_s(est), "validation_errors": validate(cs)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--revision", choices=REVISIONS, default="v1", help="v1 (default) reproduces the frozen WILDFIRE II plan data; v2 is the FLIGHTCHECK corrected Plan C")
    a = ap.parse_args(argv)
    d = doc(a.revision)
    out = OUT if a.revision == "v1" else OUT_V2
    if d["validation_errors"]:
        for e in d["validation_errors"]:
            print("gen_wildfire2_c:", e)
        return 1
    text = json.dumps(d, indent=1, sort_keys=True) + "\n"
    if a.check:
        return 0 if out.exists() and out.read_text() == text else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(f"{len(d['cells'])} cells, est {d['est_s']} s, budget {d['budget_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())
