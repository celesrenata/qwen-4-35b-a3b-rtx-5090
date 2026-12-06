"""spec_policy_sim.py (WILDFIRE II section 8): model arithmetic, constraints, hysteresis, no session-count rule, DFlash2 excluded. Offline, no GPU."""
import json
import pathlib
import re
import sys
from dataclasses import replace
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_policy_sim as sp  # noqa: E402
P = sp.Params()
def test_chain_matches_the_spec_sim_window_rule():
    assert sp.chain(0.9, 1.0, 1) == 1.0
    assert abs(sp.chain(0.9, 1.0, 2) - 1.9) < 1e-12                   # accepted prefix plus the verifier's token
    assert abs(sp.chain(0.5, 1.0, 4) - (1 + 0.5 + 0.25 + 0.125)) < 1e-12
    try:
        sp.chain(0.9, 1.0, sp.spec_sim.MAX_WIDTH + 1)
    except ValueError:
        pass
    else:
        raise AssertionError("width above spec_sim.MAX_WIDTH accepted")
def test_direct_decoding_is_the_nonspeculative_geometry():
    e = sp.evaluate("direct", [sp.Session()] * 2, P)
    assert e["rows"] == 2 and abs(e["iter_ms"] - (P.a_ms + 2 * P.b_ms_per_row)) < 1e-9
    assert abs(e["agg_tok_s"] - 2 / e["iter_ms"] * 1000) < 1e-9 and abs(e["jain"] - 1.0) < 1e-12
def test_the_fit_reproduces_the_committed_inputs_and_reports_residuals():
    inp = sp.load_inputs()
    rep = sp.report(inp)
    assert rep["no_controller_deployed"] is True and rep["evidence_class"].startswith("MODEL")
    s0 = [r for r in rep["residuals"] if r["arm"] == "s0_steady"]
    assert s0 and all(abs(r["error"]) < 0.15 for r in s0)           # steady-state non-speculative geometry: the one thing the model is fitted on
    assert all("error" in r for r in rep["residuals"])             # every residual is reported, including the large MTP2 ones
    assert rep["mtp2_iteration_check"] and all(c["error"] > 0 for c in rep["mtp2_iteration_check"])   # rows-only model over-costs MTP2: within-session expert reuse, stated
def test_mtp_beats_direct_at_one_session_and_the_gain_shrinks_with_load():
    gain = []
    for n in (1, 2, 4, 6):
        s = [sp.Session()] * n
        gain.append(sp.evaluate("mtp2", s, P)["agg_tok_s"] / sp.evaluate("direct", s, P)["agg_tok_s"] - 1)
    assert gain[0] > 0.3 and gain == sorted(gain, reverse=True)
def test_no_rule_on_session_count_the_switch_point_moves_with_the_inputs():
    def first_direct(p):
        for n in range(1, 13):
            if sp.select([sp.Session()] * n, p)["best"] == "direct":
                return n
        return None
    assert first_direct(P) is None                                    # measured inputs: speculation stays on through 12 sessions
    a, b = first_direct(replace(P, q1=0.6)), first_direct(replace(P, q1=0.5))
    assert a is not None and b is not None and b < a                  # poorer acceptance moves the switch point down: it is an output of the model, not a constant
    assert first_direct(replace(P, q1=0.6, b_ms_per_row=0.3)) != a    # and so does the verification cost per row
    src = (ROOT / "tools/wildfire/spec_policy_sim.py").read_text()
    assert not re.search(r"\b(n|sessions|len\(sessions\)|active)\s*(==|>=|<=|>|<)\s*[0-9]+\s*:", src.split("def report")[0].split("def select")[1].split("class Hysteresis")[0])
def test_constraints_make_a_policy_infeasible_and_direct_is_the_reported_fallback():
    tight = replace(P, floor_tok_s=1000.0)
    s = sp.select([sp.Session()] * 2, tight)
    assert s["fallback_direct"] is True and s["best"] == "direct"
    mem = replace(P, verify_mib_per_row=5000.0)                       # 3 rows would not fit in 8804 MiB
    e = sp.evaluate("mtp4", [sp.Session()] * 2, mem)
    assert not e["feasible"] and any("scratch" in v for v in e["violations"])
    assert sp.select([sp.Session()] * 2, mem)["best"] in ("direct", "mtp2", "adaptive", "lookup")
def test_a_slow_session_triggers_the_fairness_constraint():
    sess = [sp.Session(q_scale=1.0), sp.Session(q_scale=0.1)]
    e = sp.evaluate("mtp4", sess, replace(P, jain_min=0.99))
    assert e["jain"] < 0.99 and not e["feasible"] and any("Jain" in v for v in e["violations"])
def test_queue_pressure_moves_weight_from_the_slowest_session_to_throughput():
    s = [sp.Session()] * 3
    w0, _ = sp.best_adaptive_width(s, P, queue=0)
    w9, _ = sp.best_adaptive_width(s, replace(P, lam0=0.9), queue=0)
    wq, _ = sp.best_adaptive_width(s, replace(P, lam0=0.9), queue=50)
    assert w9 >= w0 >= 1 and wq <= w9
def test_prompt_lookup_helps_only_with_hits_and_costs_no_drafter():
    s = [sp.Session()] * 2
    none = sp.evaluate("lookup", s, P)
    copy = sp.evaluate("lookup", s, replace(P, lookup_hit=0.8))
    assert abs(none["agg_tok_s"] - sp.evaluate("direct", s, P)["agg_tok_s"]) < 1e-9
    assert copy["tokens_per_iter"] > none["tokens_per_iter"]
def test_dflash2_is_excluded_until_qualified_and_its_inputs_are_assumptions():
    s = [sp.Session()] * 2
    assert "dflash2" not in sp.policy_names(P) and sp.select(s, P)["best"] != "dflash2"
    assert "dflash2" in sp.policy_names(replace(P, allow_unqualified=True))
    inp = sp.load_inputs()
    assert "ASSUMPTIONS" in inp["sources"]["dflash"] and "not qualified" in inp["sources"]["dflash"]
def test_hysteresis_prevents_chattering_and_a_fixed_trace_is_reproducible():
    occ, q = sp.scenario()
    chatter = sp.run(("adaptive", 0.0, 1), occ, q, P)
    damped = sp.run(("adaptive", 0.03, 50), occ, q, P)
    slow = sp.run(("adaptive", 0.10, 100), occ, q, P)
    assert chatter["switches"] > 10 * damped["switches"] > 0 and slow["switches"] <= damped["switches"]
    assert sp.run(("adaptive", 0.03, 50), occ, q, P) == damped
    assert damped["gpu_ms"] > 0 and damped["tokens"] > 0
def test_hysteresis_state_requires_both_margin_and_dwell():
    h = sp.Hysteresis(hysteresis=0.05, dwell=3, width=2)
    assert h.step({1: 1.0, 2: 1.0, 3: 1.04}) == 2                     # below the margin
    assert h.step({1: 1.0, 2: 1.0, 3: 1.2}) == 3 and h.switches == 1  # margin met, dwell met (since started large)
    assert h.step({1: 1.0, 2: 2.0, 3: 1.0}) == 3                       # dwell not met
    assert h.step({1: 1.0, 2: 2.0, 3: 1.0}) == 3
    assert h.step({1: 1.0, 2: 2.0, 3: 1.0}) == 2 and h.switches == 2
def test_report_is_committed_deterministic_data():
    p = ROOT / "results/wildfire/wildfire2/spec-policy-report.json"
    assert json.loads(p.read_text()) == json.loads(json.dumps(sp.report()))
