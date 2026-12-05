#!/usr/bin/env python3
"""Yield MODEL of speculation depth (FEAT-004 step 2): committed tokens per GPU millisecond for MTP depths 3, 4, 6, 8 and a block width of 8,
from the width-latency points measured in Campaign O's O-02 and the accepted-per-round histograms of O-02 and Campaign R. CPU only.
EVIDENCE CLASS: MODEL. Every number in the output marked `model` is arithmetic on the measured inputs plus the named assumptions; none is a
measurement of depth 3, 4, 6, 8 or of a block drafter. The cells of results/wildfire/overdrive2/spec-cells.json are what measure them.
Inputs (measured, committed fixtures under tests/wildfire/fixtures; the raw files are in results/overdrive/raw/co-w1-r1, gitignored):
  window cost   window_ms medians of the O-02 server draft log (sp-s-on, 58 windows: width 2 n=51, width 4 n=4; sp-s-off, 110 windows of width 1)
  drafter cost  the `mtp` line of O-02 generate (lookup off): 0.584 ms/round drafting at --spec 2 (one draft step); the server draft log's
                post_ms at T=2 (median 0.57-0.58 ms) is of the same size, so the round overhead beyond the drafter is taken as 0
  acceptance    O-02 generate, lookup off, 8K coding: 134 drafter windows of T=2, 113 accepted (0.843); Campaign R cr-03 (lookup on): 118 T=2
                drafter windows with 99 accepted (0.839) and 11 lookup windows with 18 of 30 drafts accepted (0.600)
Model: a round with window width T costs  window_ms(T) + other_ms + draft_ms * steps  and commits  1 + sum_{k=1..T-1} prod_{j<=k} q_j  tokens,
where q_j is the probability that draft j is accepted given drafts 1..j-1 were. window_ms is the measured polyline through widths 1, 2, 4
(width 3 interpolated; widths 5..8 EXTRAPOLATED, two ways: the slope of the 2->4 segment (central) and of the 1->2 segment (steep)).
Only q_1 is measured. q_j = q_1 * rho^(j-1) is an ASSUMPTION with rho in {1.0, 0.9, 0.8} (rho 1.0 is the optimistic flat chain).
The drafter's steps: `per_step` = (T-1) sequential MTP steps at draft_ms each (assumed; the per-step structure of decode/mtp/draft.cpp was not
read for this model), `flat` = one drafter call whatever the width (a block drafter). Depths ignore the engine's cumulative draft rule, which
shortens windows and so can only lower both cost and committed tokens relative to a fixed width.
    python3 tools/wildfire/spectre_depth_model.py [--write]     (without --write: print; with it: results/wildfire/overdrive2/depth-model.json)
"""
from __future__ import annotations
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_counters as sc  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "overdrive2" / "depth-model.json"
FX = ROOT / "tests" / "wildfire" / "fixtures"
DEPTHS = (2, 3, 4, 6, 8)
RHOS = (1.0, 0.9, 0.8)
BLOCK_DRAFT_X = (1, 2, 4)           # block drafter cost tried, as multiples of one MTP step
SRC = {"width": "results/overdrive/raw/co-w1-r1/o-02-spectre-controls/sp-s-{on,off}.draft.log (fixtures o02_sp_s_on.draft.log, o02_sp_s_off.draft.log)",
       "generate_lookup_off": "o-02 sp-g-lookup-off.stdout (fixture o02_lookup_off_8K.stdout)", "campaign_r": "Campaign R cr-03 base 8K (fixture cr03_base_8K_a.stdout)"}
def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
def measured_inputs() -> dict:
    """Everything the model reads from the committed fixtures (parsed, not typed)."""
    on = [dict(zip(("T", "a", "lookup", "pre", "window", "post"), (int(p[1]), int(p[2]), p[3] == "1", float(p[4]), float(p[5]), float(p[6]))))
          for p in (l.split() for l in (FX / "o02_sp_s_on.draft.log").read_text().splitlines()) if p and p[0] == "W"]
    off = [float(p[5]) for p in (l.split() for l in (FX / "o02_sp_s_off.draft.log").read_text().splitlines()) if p and p[0] == "W"]
    pts = {1: _median(off)}
    for T in (2, 4):
        pts[T] = _median([w["window"] for w in on if w["T"] == T])
    drafter2 = [w for w in on if w["T"] == 2 and not w["lookup"]]
    post2 = _median([w["post"] for w in drafter2])
    gen = sc.parse_report((FX / "o02_lookup_off_8K.stdout").read_text())
    draft_ms = gen["draft_ms_per_round"]
    other = post2 - draft_ms
    r = sc.parse_report((FX / "cr03_base_8K_a.stdout").read_text())
    lk = (r["lookup_windows"], r["lookup_accepted"], r["lookup_offered"])
    t2 = r["window_hist"][2]
    drafter_acc_r = r["drafts_accepted"] - r["lookup_accepted"]
    return {"window_ms_points": pts, "window_ms_points_n": {1: len(off), 2: sum(1 for w in on if w["T"] == 2), 4: sum(1 for w in on if w["T"] == 4)},
            "width1_in_spec2_median_ms": _median([w["window"] for w in on if w["T"] == 1]),
            "drafter_ms_per_step": draft_ms, "drafter_ms_note": "`mtp` line of O-02 generate, lookup off (%d drafter calls); server draft log post_ms at T=2 drafter windows: median %.3f ms" % (gen["draft_rounds"], post2),
            "post_ms_t2_median": round(post2, 4), "other_ms_per_round": round(max(other, 0.0), 3),
            "other_ms_note": "post_ms median minus the drafter's step, floored at 0: the round overhead beyond drafting is below the resolution of the log", "server_t2_drafter_windows": len(drafter2),
            "q1_o02_generate": {"accepted": gen["drafts_accepted"], "offered": gen["drafts_offered"], "q1": gen["drafts_accepted"] / gen["drafts_offered"],
                                "window_hist": gen["window_hist"], "accepted_hist": gen["accepted_hist"]},
            "q1_campaign_r_drafter": {"accepted": drafter_acc_r, "offered": t2, "q1": drafter_acc_r / t2, "note": "T=2 windows of the drafter; the 11 lookup windows are separate"},
            "lookup_per_draft_campaign_r": {"windows": lk[0], "accepted": lk[1], "offered": lk[2], "q": lk[1] / lk[2]},
            "campaign_r_window_hist": r["window_hist"], "campaign_r_accepted_hist": r["accepted_hist"], "sources": SRC}
class WidthCost:
    """window_ms(T): measured at 1, 2, 4; interpolated at 3; extrapolated beyond 4 (`extrap`: central = 2->4 slope, steep = 1->2 slope)."""
    def __init__(self, pts: dict, extrap: str = "central"):
        self.p = {int(k): float(v) for k, v in pts.items()}
        self.slope = {"central": (self.p[4] - self.p[2]) / 2, "steep": self.p[2] - self.p[1]}[extrap]
        self.extrap = extrap
    def ms(self, T: int) -> float:
        if T in self.p:
            return self.p[T]
        if T == 3:
            return (self.p[2] + self.p[4]) / 2
        if T > 4:
            return self.p[4] + (T - 4) * self.slope
        raise ValueError(f"width {T} outside 1..8")
    def provenance(self, T: int) -> str:
        return "measured" if T in self.p else "interpolated" if T == 3 else "extrapolated"
def committed(T: int, q1: float, rho: float) -> float:
    """Expected tokens committed by a window of width T: 1 + sum over drafts of the probability that the chain is accepted that far."""
    out, chain = 1.0, 1.0
    for j in range(1, T):
        chain *= q1 * rho ** (j - 1)
        out += chain
    return out
def round_ms(T: int, wc: WidthCost, other: float, draft_ms: float, drafter: str) -> float:
    steps = {"per_step": T - 1, "flat": 1 if T > 1 else 0}[drafter]
    return wc.ms(T) + other + draft_ms * steps
def yield_row(T: int, q1: float, rho: float, wc: WidthCost, other: float, draft_ms: float, drafter: str) -> dict:
    c, ms = committed(T, q1, rho), round_ms(T, wc, other, draft_ms, drafter)
    return {"width": T, "committed_per_round": round(c, 4), "round_ms": round(ms, 4), "committed_per_ms": round(c / ms, 5)}
def model() -> dict:
    m = measured_inputs()
    pts, other, d_ms = m["window_ms_points"], m["other_ms_per_round"], m["drafter_ms_per_step"]
    q1s = {"o02_generate_lookup_off": m["q1_o02_generate"]["q1"], "campaign_r_drafter": m["q1_campaign_r_drafter"]["q1"]}
    out = {"label": "MODEL, not a measurement: arithmetic on measured inputs and the assumptions listed; the spec-cells.json cells measure it", "evidence_class": "model",
           "schema": 1, "inputs": m,
           "assumptions": ["acceptance beyond the first draft is unmeasured: q_j = q_1 * rho^(j-1) with rho in %s" % list(RHOS),
                           "window width 3 is interpolated and widths 5..8 are extrapolated from the measured 1, 2, 4 (two slopes reported)",
                           "per_step drafter: (T-1) sequential steps at %.3f ms; flat drafter: one call whatever the width (the block case)" % d_ms,
                           "fixed width per round; the engine's cumulative draft rule would shorten windows",
                           "no prompt lookup; the lookup windows of the measured runs are excluded from q_1",
                           "block drafters (width 8) have no measured drafter cost: three values are tried and the break-even is computed"],
           "width_cost_ms": {}, "depth_tables": [], "block8": [], "summary": []}
    for ex in ("central", "steep"):
        wc = WidthCost(pts, ex)
        out["width_cost_ms"][ex] = {str(T): {"ms": round(wc.ms(T), 4), "basis": wc.provenance(T)} for T in range(1, 9)}
    ref = {}
    for ex in ("central", "steep"):
        wc = WidthCost(pts, ex)
        for qn, q1 in q1s.items():
            for rho in RHOS:
                rows = [yield_row(T, q1, rho, wc, other, d_ms, "per_step") for T in DEPTHS]
                best = max(rows, key=lambda r: r["committed_per_ms"])
                base = rows[0]["committed_per_ms"]
                out["depth_tables"].append({"width_extrapolation": ex, "q1_source": qn, "q1": round(q1, 4), "rho": rho, "drafter": "per_step", "rows": rows,
                                            "best_depth": best["width"], "gain_over_depth2": {str(r["width"]): round(r["committed_per_ms"] / base - 1, 4) for r in rows}})
                ref[(ex, qn, rho)] = (rows, best)
                bl = []
                for x in BLOCK_DRAFT_X:
                    dm = round(d_ms * x, 4)
                    row = yield_row(8, q1, rho, wc, other, dm, "flat")
                    row["block_draft_ms"] = dm
                    row["block_draft_x_mtp_step"] = x
                    row["vs_best_per_step_depth"] = round(row["committed_per_ms"] / best["committed_per_ms"] - 1, 4)
                    bl.append(row)
                c8 = committed(8, q1, rho)
                target = best["committed_per_ms"]
                be = c8 / target - wc.ms(8) - other
                out["block8"].append({"width_extrapolation": ex, "q1_source": qn, "rho": rho, "rows": bl,
                                      "break_even_block_draft_ms": round(be, 4),
                                      "break_even_note": "largest block drafter cost at which width 8 matches the best per-step MTP depth of the same scenario (negative: it cannot)"})
    central = [t for t in out["depth_tables"] if t["width_extrapolation"] == "central" and t["q1_source"] == "o02_generate_lookup_off"]
    for t in central:
        out["summary"].append({"rho": t["rho"], "best_depth": t["best_depth"], "gain_over_depth2": t["gain_over_depth2"]})
    # reproduction of the measured width costs (the acceptance criterion) and of the measured depth-2 yield
    d2 = yield_row(2, q1s["o02_generate_lookup_off"], 1.0, WidthCost(pts), other, d_ms, "per_step")
    out["reproduction"] = {"width_cost_ms_measured": {str(T): pts[T] for T in (1, 2, 4)}, "width_cost_ms_model": {str(T): round(WidthCost(pts).ms(T), 4) for T in (1, 2, 4)},
                           "doc_values_ms": {"1": 4.396, "2": 5.203, "4": 6.53}, "doc": "docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 3",
                           "depth2_model_committed_per_ms": d2["committed_per_ms"],
                           "depth2_measured": {"server_spec2_with_lookup": 0.325, "generate_lookup_off": round(257 / (144 * 6.10), 4), "note": "the model uses the server's window cost; the generate loop and the lookup windows add terms the model leaves out, so the model is not expected to equal either"},
                           "spec0_server_committed_per_ms": 0.221}
    return out
def main(argv=None) -> int:
    text = json.dumps(model(), indent=1, sort_keys=True) + "\n"
    if "--write" in (argv if argv is not None else sys.argv[1:]):
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text)
    else:
        sys.stdout.write(text)
    return 0
if __name__ == "__main__":
    sys.exit(main())
