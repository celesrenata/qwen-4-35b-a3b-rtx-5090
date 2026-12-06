#!/usr/bin/env python3
"""Offline speculation-policy simulator (WILDFIRE II section 8). CPU only, pure Python, no engine, no server, no controller: it is a model that ranks policies; nothing here is deployed.
It extends spec_sim.py's world (the verification window, MAX_WIDTH, the accept-prefix rule) and spectre_depth_model.py's chain model to concurrency. It does NOT fork them.
  spec_policy_sim.py report [--write]      prints (or writes results/wildfire/wildfire2/spec-policy-report.json): calibration, residuals against corrected Campaign H, policy table by concurrency
Model, with every input named and sourced in results/wildfire/wildfire2/spec-policy-inputs.json:
  verification geometry   an iteration verifies R = sum of the sessions' window widths (rows) in one batched target pass and costs  a + b*R  ms (least squares on the corrected Campaign H scheduler
                          medians, host cells with >= 100 iterations: `iter_ms_median` against `packed_rows_mean`; non-speculative cells only, rows = sessions there; MTP2 iterations are checked, not fitted: rows inside one session share experts).
  drafting cost           MTP: draft_ms_step per sequential step, (max width - 1) steps per iteration, batched over sessions (0.584 ms, Campaign O O-02). Prompt lookup: 0. DFlash2: one block call,
                          block_draft_ms (UNMEASURED: an assumption with a stated default, reported in sensitivity).
  observed acceptance     first-draft acceptance q1 (H-06: 0.879 nvfp4, 0.853 fp16; O-02 0.843); draft j is accepted with q1*rho^(j-1) given the earlier ones (rho 0.9 default: only q1 is measured).
                          Committed tokens per session per iteration  1 + sum_k prod_j q_j  (spec_sim's window rule: the accepted prefix plus the verifier's token).
  queue pressure          waiting requests q: the score is  aggregate^(1-lam) * min_session_rate^lam  with lam = lam0 / (1 + q). An empty queue weighs the slowest session; a long queue weighs throughput.
  fairness, latency       Jain index of the sessions' token rates >= jain_min and every session >= floor_tok_s (plan parameters, not measurements). A width that breaks a constraint is infeasible; direct
                          decoding is the fallback and is reported as such.
  memory                  rows * verify_mib_per_row <= free_mib - reserve_mib (verify_mib_per_row is UNMEASURED, default 0: the memory constraint is inert until a cell measures it).
Objectives: committed tokens per GPU ms (aggregate), and validated tasks per GPU hour = 3600 / (prefill_s + tokens_per_task / aggregate_tok_s) * validity. validity is the task pass rate relative to direct
decoding (lossless speculation: 1.0); DFlash2 is `qualified: false` and is excluded from selection unless allow_unqualified is set, because WILDFIRE II does not classify DFlash2 as qualified.
Hysteresis (adaptive depth): a width change needs the predicted score gain to exceed `hysteresis` (relative) AND `dwell` iterations since the last change. The estimate of q1 is an EWMA of the observed
first-draft outcomes, so noise moves the estimate and the hysteresis is what keeps the policy from chattering. There is no rule on the number of sessions anywhere: a session count only enters through R.
Limits: a model of a model; the residuals against Campaign H are reported by `calibrate`/`residuals` and are the honest size of its error. Concurrency above 6 and widths above 4 are extrapolation."""
from __future__ import annotations
import argparse
import csv
import json
import math
import pathlib
import random
import sys
from dataclasses import dataclass, field, replace
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import spec_sim  # noqa: E402
INPUTS = ROOT / "results" / "wildfire" / "wildfire2" / "spec-policy-inputs.json"
REPORT = ROOT / "results" / "wildfire" / "wildfire2" / "spec-policy-report.json"
H_TABLE = ROOT / "results" / "campaign-h-ch-w1-r1" / "analysis" / "tables" / "scheduler_by_active_sessions.csv"
MAX_ADAPTIVE_WIDTH = 4
@dataclass(frozen=True)
class Params:
    a_ms: float = 2.57
    b_ms_per_row: float = 0.62
    draft_ms_step: float = 0.584
    q1: float = 0.879
    rho: float = 0.9
    lookup_q: float = 0.60
    lookup_hit: float = 0.0              # fraction of iterations with a lookup candidate: workload dependent (copy-heavy high), 0 for novel text
    lookup_width: int = 4
    dflash_q1: float = 0.893
    dflash_rho: float = 0.97
    dflash_width: int = 8
    dflash_block_ms: float = 1.5         # UNMEASURED
    dflash_qualified: bool = False
    dflash_validity: float = 1.0         # UNMEASURED task pass rate relative to direct
    floor_tok_s: float = 30.0
    jain_min: float = 0.8
    lam0: float = 0.5
    verify_mib_per_row: float = 0.0      # UNMEASURED
    free_mib: float = 9828.0             # minimum observed free VRAM, Campaign H
    reserve_mib: float = 1024.0
    tokens_per_task: float = 600.0
    prefill_s_per_task: float = 2.2      # H 8K TTFT
    allow_unqualified: bool = False
@dataclass(frozen=True)
class Session:
    q_scale: float = 1.0                 # multiplies q1 (a session whose text drafts worse or better)
    lookup_hit: float | None = None      # per-session override of Params.lookup_hit
def chain(q1: float, rho: float, width: int) -> float:
    """Expected committed tokens of a window of `width` rows: 1 + sum_k prod_{j<=k} q1*rho^(j-1) (spec_sim: accepted prefix plus the verifier's token)."""
    if not 1 <= width <= spec_sim.MAX_WIDTH:
        raise ValueError(f"width {width} outside 1..{spec_sim.MAX_WIDTH}")
    tot, prod = 1.0, 1.0
    for j in range(1, width):
        prod *= min(1.0, max(0.0, q1 * rho ** (j - 1)))
        tot += prod
    return tot
def policy_names(p: Params) -> list[str]:
    return ["direct", "mtp2", "mtp4", "lookup", "adaptive"] + (["dflash2"] if p.dflash_qualified or p.allow_unqualified else [])
def session_window(policy: str, s: Session, p: Params, width: int | None = None) -> tuple[float, float, int, float]:
    """(rows, committed tokens, drafter steps, draft block ms) of one session's window under `policy` (adaptive uses `width`)."""
    q1 = min(1.0, p.q1 * s.q_scale)
    if policy == "direct" or (policy == "adaptive" and (width or 1) == 1):
        return 1.0, 1.0, 0, 0.0
    if policy in ("mtp2", "mtp4", "adaptive"):
        w = {"mtp2": 2, "mtp4": 4}.get(policy, width)
        return float(w), chain(q1, p.rho, w), w - 1, 0.0
    if policy == "lookup":
        hit = p.lookup_hit if s.lookup_hit is None else s.lookup_hit
        return hit * p.lookup_width + (1 - hit), hit * chain(p.lookup_q, 1.0, p.lookup_width) + (1 - hit), 0, 0.0
    if policy == "dflash2":
        return float(p.dflash_width), chain(p.dflash_q1 * s.q_scale, p.dflash_rho, p.dflash_width), 0, p.dflash_block_ms
    raise ValueError(policy)
def evaluate(policy: str, sessions: list[Session], p: Params, queue: int = 0, width: int | None = None) -> dict:
    ws = [session_window(policy, s, p, width) for s in sessions]
    rows = sum(w[0] for w in ws)
    iter_ms = p.a_ms + p.b_ms_per_row * rows + p.draft_ms_step * max(w[2] for w in ws) + max(w[3] for w in ws)
    toks = [w[1] for w in ws]
    rates = [t / iter_ms * 1000 for t in toks]
    agg = sum(toks) / iter_ms * 1000
    jain = sum(rates) ** 2 / (len(rates) * sum(r * r for r in rates))
    lam = p.lam0 / (1 + queue)
    why = []
    if min(rates) < p.floor_tok_s:
        why.append(f"slowest session {min(rates):.1f} tok/s below the {p.floor_tok_s} floor")
    if jain < p.jain_min:
        why.append(f"Jain {jain:.3f} below {p.jain_min}")
    if rows * p.verify_mib_per_row > p.free_mib - p.reserve_mib:
        why.append("verify scratch does not fit")
    gpu_s = p.prefill_s_per_task + p.tokens_per_task / agg
    validity = p.dflash_validity if policy == "dflash2" else 1.0
    return {"policy": policy, "width": width, "rows": rows, "iter_ms": iter_ms, "tokens_per_iter": sum(toks), "agg_tok_s": agg, "tokens_per_gpu_ms": agg / 1000, "min_rate_tok_s": min(rates),
            "jain": jain, "score": agg ** (1 - lam) * min(rates) ** lam, "tasks_per_gpu_hour": 3600 / gpu_s * validity, "feasible": not why, "violations": why}
def best_adaptive_width(sessions: list[Session], p: Params, queue: int = 0) -> tuple[int, dict]:
    ev = {w: evaluate("adaptive", sessions, p, queue, w) for w in range(1, MAX_ADAPTIVE_WIDTH + 1)}
    feas = {w: e for w, e in ev.items() if e["feasible"]} or {1: ev[1]}
    w = max(feas, key=lambda k: feas[k]["score"])
    return w, ev
def select(sessions: list[Session], p: Params, queue: int = 0, objective: str = "tokens_per_gpu_ms") -> dict:
    """Best policy for a snapshot (stateless: no hysteresis here). Returns the ranked table; an infeasible policy never wins while a feasible one exists."""
    rows = []
    for name in policy_names(p):
        if name == "adaptive":
            w, _ = best_adaptive_width(sessions, p, queue)
            rows.append(evaluate("adaptive", sessions, p, queue, w))
        else:
            rows.append(evaluate(name, sessions, p, queue))
    key = "score" if objective == "score" else ("tasks_per_gpu_hour" if objective == "tasks_per_gpu_hour" else "tokens_per_gpu_ms")
    pool = [r for r in rows if r["feasible"] and (r["policy"] != "dflash2" or p.dflash_qualified or p.allow_unqualified)] or [r for r in rows if r["policy"] == "direct"]
    best = max(pool, key=lambda r: r[key])
    return {"best": best["policy"], "best_width": best["width"], "objective": key, "fallback_direct": not any(r["feasible"] for r in rows), "table": rows}
@dataclass
class Hysteresis:
    """State of the adaptive depth (simulation only). A change needs gain > `hysteresis` and `dwell` iterations since the last one."""
    hysteresis: float = 0.03
    dwell: int = 50
    width: int = 2
    since: int = 10 ** 9
    switches: int = 0
    def step(self, scores: dict[int, float]) -> int:
        self.since += 1
        cand = max(scores, key=scores.get)
        if cand != self.width and self.since >= self.dwell and scores[cand] > scores[self.width] * (1 + self.hysteresis):
            self.width, self.since, self.switches = cand, 0, self.switches + 1
        return self.width
def run(policy: tuple, occupancy: list[int], q_true: list[float], p: Params, seed: int = 0, ewma: float = 0.05, queue: int = 0) -> dict:
    """Iteration-level simulation. `occupancy[i]` sessions are active in iteration i, first-draft acceptance there is q_true[i]. policy: ("fixed", name) or ("adaptive", hysteresis, dwell).
    The adaptive policy sees only its own EWMA of observed first-draft outcomes, never q_true."""
    rng = random.Random(seed)
    est = p.q1
    hy = Hysteresis(policy[1], policy[2]) if policy[0] == "adaptive" else None
    toks = ms = slow = 0.0
    widths = []
    for n, qt in zip(occupancy, q_true):
        sess = [Session()] * n
        if hy:
            scores = {w: evaluate("adaptive", sess, replace(p, q1=min(1.0, max(0.01, est))), queue, w)["score"] for w in range(1, MAX_ADAPTIVE_WIDTH + 1)}
            width, name = hy.step(scores), "adaptive"
        else:
            width, name = None, policy[1]
        pt = replace(p, q1=qt)
        e = evaluate(name, sess, pt, queue, width)
        got, drafted = 0.0, 0
        for _ in range(n):                                    # realized tokens of the window: the accepted prefix plus the verifier's token
            w = int(round(session_window(name, Session(), pt, width)[0]))
            k = 0
            while k < w - 1 and rng.random() < min(1.0, qt * p.rho ** k):
                k += 1
            got += k + 1
            if w > 1:
                drafted += 1
                est += ewma * ((1.0 if k >= 1 else 0.0) - est)
        toks += got
        ms += e["iter_ms"]
        slow += e["min_rate_tok_s"] * e["iter_ms"]
        widths.append(width or 0)
    return {"policy": policy, "tokens": toks, "gpu_ms": ms, "tokens_per_gpu_ms": toks / ms, "mean_min_session_tok_s_expected": slow / ms, "switches": hy.switches if hy else 0, "iterations": len(occupancy)}
def scenario(seed: int = 1, blocks: int = 12, block_len: int = 200, levels: tuple = (1, 2, 4, 6), noise: float = 0.05) -> tuple[list[int], list[float]]:
    """Occupancy steps through `levels` (the Campaign H concurrency points) and first-draft acceptance with drops and recoveries plus noise; the same trace feeds every policy."""
    rng = random.Random(seed)
    occ, q = [], []
    for b in range(blocks):
        n = levels[rng.randrange(len(levels))]
        base = 0.88 if b % 3 != 1 else 0.55
        for _ in range(block_len):
            occ.append(n)
            q.append(min(0.99, max(0.05, base + rng.gauss(0, noise))))
    return occ, q
# ---------------------------------------------------------------- calibration against corrected Campaign H
def host_points(csv_path: pathlib.Path = H_TABLE, min_iters: int = 100) -> list[dict]:
    pts = []
    for r in csv.DictReader(open(csv_path)):
        if r["active"] == "ALL" or "-host-" not in r["cell"] or int(r["iterations"]) < min_iters:
            continue
        pts.append({"cell": r["cell"], "active": int(r["active"]), "rows": float(r["packed_rows_mean"]), "iter_ms": float(r["iter_ms_median"]), "mtp2": "mtp2" in r["cell"],
                    "iterations": int(r["iterations"])})
    return pts
def fit(points: list[dict], draft_ms_step: float = 0.584) -> tuple[float, float]:
    """Iteration-count weighted least squares of iter_ms on packed rows over the NON-speculative host cells (rows = sessions there, so the geometry is unconfounded). MTP2 iterations are
    not fitted: rows inside one session share experts (reuse fraction 0.20 to 0.39 in expert_stats_by_geometry.csv), so their cost per row is lower; `mtp2_iteration_check` reports how much."""
    pts = [pt for pt in points if not pt["mtp2"]]
    w = [pt["iterations"] for pt in pts]
    sw = sum(w)
    mx = sum(wi * pt["rows"] for wi, pt in zip(w, pts)) / sw
    my = sum(wi * pt["iter_ms"] for wi, pt in zip(w, pts)) / sw
    b = sum(wi * (pt["rows"] - mx) * (pt["iter_ms"] - my) for wi, pt in zip(w, pts)) / sum(wi * (pt["rows"] - mx) ** 2 for wi, pt in zip(w, pts))
    return my - b * mx, b
def mtp2_iteration_check(p: "Params", points: list[dict]) -> list[dict]:
    """Predicted iteration ms (a + b*rows + one drafter step) against the measured MTP2 host-cell medians: the sign and size of the within-session expert-reuse effect the rows-only model lacks."""
    return [{"cell": pt["cell"], "active": pt["active"], "rows": pt["rows"], "measured_ms": pt["iter_ms"], "predicted_ms": round(p.a_ms + p.b_ms_per_row * pt["rows"] + p.draft_ms_step, 3),
             "error": round((p.a_ms + p.b_ms_per_row * pt["rows"] + p.draft_ms_step) / pt["iter_ms"] - 1, 3)} for pt in points if pt["mtp2"]]
def residuals(p: Params, measured: dict) -> list[dict]:
    """Predicted aggregate against the corrected measured one, per arm and level: the honest error of the model (bursts carry ramp-up the iteration model has no term for)."""
    out = []
    for arm, policy in (("s0", "direct"), ("mtp2", "mtp2"), ("s0_steady", "direct")):
        for lv, m in sorted(measured.get(arm, {}).items(), key=lambda kv: int(kv[0])):
            e = evaluate(policy, [Session()] * int(lv), p)
            out.append({"arm": arm, "sessions": int(lv), "measured_tok_s": m, "predicted_tok_s": round(e["agg_tok_s"], 1), "error": round(e["agg_tok_s"] / m - 1, 3)})
    return out
def load_inputs(path: pathlib.Path = INPUTS) -> dict:
    return json.loads(path.read_text())
def params_from_inputs(inp: dict) -> Params:
    a, b = fit(host_points(), inp["draft_ms_step"]) if H_TABLE.exists() else (inp["a_ms"], inp["b_ms_per_row"])
    f = {k: v for k, v in inp["params"].items() if k in Params.__dataclass_fields__}
    return Params(a_ms=a, b_ms_per_row=b, draft_ms_step=inp["draft_ms_step"], **f)
def report(inp: dict | None = None) -> dict:
    inp = inp or load_inputs()
    p = params_from_inputs(inp)
    table = {}
    for n in range(1, 9):
        s = select([Session()] * n, p)
        table[str(n)] = {"best": s["best"], "width": s["best_width"], "fallback_direct": s["fallback_direct"],
                         "agg_tok_s": {r["policy"]: round(r["agg_tok_s"], 1) for r in s["table"]}, "feasible": {r["policy"]: r["feasible"] for r in s["table"]}}
    occ, q = scenario()
    sim = {"fixed_" + n: run(("fixed", n), occ, q, p) for n in ("direct", "mtp2", "mtp4")}
    for h, d in ((0.0, 1), (0.03, 50), (0.10, 100)):
        sim[f"adaptive_h{h}_dwell{d}"] = run(("adaptive", h, d), occ, q, p)
    sens = {}
    for name, alt in (("q1_0.6", replace(p, q1=0.6)), ("q1_0.95", replace(p, q1=0.95)), ("a_ms_x1.5", replace(p, a_ms=p.a_ms * 1.5)), ("b_x2", replace(p, b_ms_per_row=p.b_ms_per_row * 2)),
                      ("draft_x3", replace(p, draft_ms_step=p.draft_ms_step * 3))):
        sens[name] = {str(n): select([Session()] * n, alt)["best"] for n in (1, 2, 4, 6, 8)}
    return {"schema": "wildfire2-spec-policy-report-v1", "evidence_class": "MODEL (offline; no deployment)", "fit": {"a_ms": round(p.a_ms, 3), "b_ms_per_row": round(p.b_ms_per_row, 3),
            "points": len(host_points()) if H_TABLE.exists() else None}, "residuals": residuals(p, inp["measured_aggregate_tok_s"]), "mtp2_iteration_check": mtp2_iteration_check(p, host_points()) if H_TABLE.exists() else None, "by_sessions": table, "simulation": sim, "sensitivity_best_policy": sens,
            "dflash2": "excluded from selection: not qualified (WILDFIRE II keeps it unqualified); parameters are assumptions", "no_controller_deployed": True}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(report(), indent=1, sort_keys=True) + "\n"
    if a.write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(text)
    else:
        sys.stdout.write(text)
    return 0
if __name__ == "__main__":
    sys.exit(main())
