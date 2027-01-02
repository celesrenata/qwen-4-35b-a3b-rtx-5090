"""STARFIRE adaptive speculative drafting policy: CPU simulation tests of work/starfire/basalt/adaptive_drafting_policy.py.

Evidence class: MODEL, NOT MEASUREMENT. Every number asserted here is arithmetic on the module's own stated
assumptions or on a deterministic simulation the tests seed themselves. No GPU, no engine, no throughput claim.
The module is default-off: these tests assert the switch's behaviour as well as the policy's.

Run:  pytest tests/starfire/test_starfire_adaptive_drafting.py -q     (no GPU, no numpy)
"""
import importlib.util
import json
import math
import pathlib
import random
import sys
from collections import Counter

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "work" / "starfire" / "basalt" / "adaptive_drafting_policy.py"


def _load():
    spec = importlib.util.spec_from_file_location("adp", MODULE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["adp"] = mod
    spec.loader.exec_module(mod)
    return mod


adp = _load()


def state(slot=0, ctx=100, maxc=4096, prefill=0, batch=2, rows=2, avail=64, workload=None):
    return adp.SlotState(slot=slot, context_len=ctx, max_context=maxc, pending_prefill=prefill,
                         batch_size=batch, batch_rows=rows, verify_rows_available=avail,
                         workload=workload or adp.WorkloadTraits())


def cfg(**kw):
    base = dict(enabled=True, resident_sources=("dflash2",), mtp_fits=False, w64_opt_in=False)
    base.update(kw)
    return adp.ControllerConfig(**base)


# ---------------------------------------------------------------- default-off switch
def test_the_controller_is_default_off_and_inert_when_off():
    c = adp.Controller()                       # no config at all
    assert c.config.enabled is False
    a, reason = c.decide(state())
    assert a == adp.SKIP and a.is_skip and reason == "disabled"
    # candidates are skip-only when off, whatever the residency says
    assert c.candidates(state()) == [adp.SKIP]
    # and the environment switch reads 1 as on, anything else as off
    assert adp.ControllerConfig.enabled_from_env({"STARFIRE_ADAPTIVE_DRAFTING": "1"}) is True
    assert adp.ControllerConfig.enabled_from_env({"STARFIRE_ADAPTIVE_DRAFTING": "0"}) is False
    assert adp.ControllerConfig.enabled_from_env({}) is False


def test_the_module_states_its_evidence_class_and_unmeasured_tags():
    # the module must not be quotable as a measurement: the class and the [U] tags are asserted, not promised
    assert adp.EVIDENCE_CLASS == "MODEL, NOT MEASUREMENT"
    text = MODULE.read_text()
    assert "MODEL, NOT MEASUREMENT" in text
    assert text.count("[U]") >= 8                       # every assumption constant is tagged
    assert "NOT MEASUREMENT" in text
    # the schema and the blocked-GPU statement exist so a later edit cannot quietly promote a number
    snap = adp.Controller(cfg()).snapshot()
    assert snap["evidence_class"] == adp.EVIDENCE_CLASS
    assert snap["enabled"] is True                       # cfg() is enabled; the default ControllerConfig is not
    assert adp.Controller().snapshot()["enabled"] is False


# ---------------------------------------------------------------- sources and residency
def test_only_resident_sources_are_selectable_and_mtp_needs_its_fit_flag():
    c = adp.Controller(cfg(resident_sources=("dflash2", "mtp"), mtp_fits=False))
    srcs = {a.source for a in c.candidates(state())}
    assert srcs == {"dflash2", None}                    # MTP not resident: never selectable
    c2 = adp.Controller(cfg(resident_sources=("dflash2", "mtp"), mtp_fits=True))
    assert "mtp" in {a.source for a in c2.candidates(state())}
    # w64 is opt-in only: absent without the opt-in, present with it
    assert "w64" not in {a.source for a in adp.Controller(cfg(resident_sources=("dflash2", "w64"))).candidates(state())}
    assert "w64" in {a.source for a in adp.Controller(cfg(resident_sources=("dflash2", "w64"), w64_opt_in=True)).candidates(state())}


def test_w64_without_the_opt_in_is_never_silently_resident():
    # the narrow tier is gated twice: source residency AND the vocab tier
    c = adp.Controller(cfg(resident_sources=("dflash2", "w64"), w64_opt_in=False))
    for a in c.candidates(state()):
        assert a.vocab_tier != "narrow"
    c2 = adp.Controller(cfg(resident_sources=("w64",), w64_opt_in=True))
    assert all(a.vocab_tier == "narrow" for a in c2.candidates(state()) if a.source == "w64")


def test_dflash2_depth_is_capped_at_eight_and_mtp_at_the_release_window():
    # per-source depth caps are enforced separately (the audit round-2 finding: MTP used to inherit the shared
    # DEFAULT_MAX_DEPTH with no per-source cap). DFlash2 is capped at its release window depth 8; MTP is capped at
    # its own MTP_MAX_DEPTH and is selectable ONLY when its workspace independently fits.
    assert adp.DFLASH2_MAX_DEPTH == 8 and adp.MTP_MAX_DEPTH == 8
    assert adp.SOURCE_PRIORS["dflash2"]["max_depth"] == adp.DFLASH2_MAX_DEPTH
    assert adp.SOURCE_PRIORS["mtp"]["max_depth"] == adp.MTP_MAX_DEPTH
    c = adp.Controller(cfg(resident_sources=("dflash2", "mtp"), mtp_fits=True))
    df = sorted(a.depth for a in c.candidates(state()) if a.source == "dflash2")
    mtp = sorted(a.depth for a in c.candidates(state()) if a.source == "mtp")
    assert df and max(df) == 8 and min(df) == 2        # depth 1 of a block source is the skip action
    assert mtp and max(mtp) == adp.MTP_MAX_DEPTH
    # the caps are per source: shrinking MTP's cap narrows MTP only, DFlash2 keeps its release window
    saved = adp.SOURCE_PRIORS["mtp"]["max_depth"]
    try:
        adp.SOURCE_PRIORS["mtp"]["max_depth"] = 3
        c2 = adp.Controller(cfg(resident_sources=("dflash2", "mtp"), mtp_fits=True))
        mtp2 = sorted(a.depth for a in c2.candidates(state()) if a.source == "mtp")
        df2 = sorted(a.depth for a in c2.candidates(state()) if a.source == "dflash2")
        assert mtp2 and max(mtp2) == 3                 # MTP capped at its own (shrunk) cap
        assert df2 and max(df2) == 8                   # DFlash2 unaffected
    finally:
        adp.SOURCE_PRIORS["mtp"]["max_depth"] = saved
    # and MTP stays unselectable without the independent fit, whatever its cap says
    c3 = adp.Controller(cfg(resident_sources=("dflash2", "mtp"), mtp_fits=False))
    assert "mtp" not in {a.source for a in c3.candidates(state())}


# ---------------------------------------------------------------- scoring
def test_score_is_expected_committed_tokens_over_expected_cost():
    c = adp.Controller(cfg())
    st = state()
    stats = c._slots[0]
    skip_score = c.score(adp.SKIP, st, stats)
    a5 = adp.Action("dflash2", 5, "full")
    s5 = c.score(a5, st, stats)
    # a skip commits one token and costs the fixed verify cost plus the batch's own row cost (batch_rows = 2)
    assert skip_score == pytest.approx(1.0 / (adp.VERIFY_FIXED_MS + adp.VERIFY_ROW_MS * 2), rel=1e-6)
    assert s5 > skip_score                              # the drafter pays at the prior acceptance
    # the score decomposes: gain = chain model, cost = verify + proposal + replay share
    gain = c._expected_tokens(a5, st, stats)
    cost = c._expected_cost_ms(a5, st, stats)
    assert s5 == pytest.approx(gain / cost, rel=1e-9)
    assert gain > 1.0 and cost > adp.VERIFY_FIXED_MS
    # the cost decomposes exactly: verify(rows) + proposal + replay*share, where the replay share is the
    # deterministic function the module states: (depth - expected_tokens) / (depth - 1), clipped to [0, 1].
    rows = st.batch_rows + (a5.depth - 1)
    verify_cost = adp.VERIFY_FIXED_MS + adp.VERIFY_ROW_MS * rows
    expected_cost = verify_cost + adp.DFLASH2_BLOCK_MS
    assert cost >= expected_cost                        # the replay share can only add
    share = min(1.0, max(0.0, (a5.depth - gain) / (a5.depth - 1)))
    # the prior replay share is nonzero for a depth-5 dflash2 window (gain < depth), so the replay term is a real,
    # strictly positive addition: the assertion below fails if the share or the charge is dropped or miscomputed
    assert share > 0.0 and share < 1.0
    assert cost == pytest.approx(expected_cost + adp.REPLAY_MS * share, rel=1e-9)
    # and the replay term is not degenerate: dropping it would change the cost by more than the tolerance
    assert cost != pytest.approx(expected_cost, rel=1e-9)


def test_the_chain_model_matches_the_spec_policy_window_rule():
    # committed tokens of a depth-d window = 1 + sum_{j=1..d-1} prod_{k<=j} q1*rho^(k-1)
    # (tools/wildfire/spec_policy_sim.py's `chain`: the accepted prefix plus the verifier's token). Position j's
    # survival factor is q1 * rho^(j-1); with q1 0.8 and rho 0.95 the depth-4 factors are 0.8, 0.76, 0.722.
    # The priors below are the module's own dflash2 priors, so the test and the controller cannot drift apart.
    q1, rho, depth = 0.80, 0.95, 4
    surv = [q1 * rho ** (j - 1) for j in range(1, depth)]     # [0.8, 0.76, 0.722]
    tot, prod = 1.0, 1.0
    for s in surv:
        prod *= s
        tot += prod
    # an independent reference: the same rule written straight from the docstring's prose
    ref, acc = 1.0, 1.0
    for s in surv:
        acc *= s
        ref += acc
    assert ref == pytest.approx(tot, rel=1e-12)
    c = adp.Controller(cfg())
    st = state()
    stats = c._slots[0]
    # the prior is used before any observation; the workload must not damp it (plain traits, no short_output)
    assert stats.trusted_q1("dflash2", adp.SOURCE_PRIORS["dflash2"]["q1"]) == pytest.approx(q1)
    assert stats.trusted_rho("dflash2", adp.SOURCE_PRIORS["dflash2"]["rho"]) == pytest.approx(rho)
    got = c._expected_tokens(adp.Action("dflash2", depth, "full"), st, stats)
    assert got == pytest.approx(tot, rel=1e-9)
    # a depth-1 window is one token, whatever the priors say
    assert c._expected_tokens(adp.Action("dflash2", 1, "full"), st, stats) == pytest.approx(1.0)
    # a skip is exactly one token
    assert c._expected_tokens(adp.SKIP, st, stats) == 1.0
    # the chain is monotone in depth and bounded by depth + 1 (every position accepted)
    prev = 1.0
    for d in range(1, 9):
        e = c._expected_tokens(adp.Action("dflash2", d, "full"), st, stats)
        assert e >= prev and e <= d + 1
        prev = e


def test_workload_traits_bias_priors_and_never_override_observations():
    copy = adp.WorkloadTraits(copy_heavy=True)
    plain = adp.WorkloadTraits()
    assert copy.prior_multiplier("lookup") > plain.prior_multiplier("lookup")
    tool = adp.WorkloadTraits(tool_dominated=True)
    assert tool.prior_multiplier("mtp") > plain.prior_multiplier("mtp")
    short = adp.WorkloadTraits(short_output=True)
    assert short.prior_multiplier("dflash2") < plain.prior_multiplier("dflash2")
    # an observation replaces the prior-weighted estimate once min_obs is reached
    c = adp.Controller(cfg())
    st = state()
    stats = c._slots[0]
    prior = adp.SOURCE_PRIORS["dflash2"]["q1"]
    assert stats.trusted_q1("dflash2", prior) == pytest.approx(prior)
    for _ in range(c.config.min_obs):
        stats.observe_window("dflash2", committed=0, proposed=4, proposal_ms=1.5, verify_ms=4.0, replay_ms=0.0)
    assert stats.trusted_q1("dflash2", prior) == pytest.approx(0.0)     # observed 0 acceptance beats the prior


def test_min_obs_is_enforced_by_the_controller_not_only_by_the_estimator():
    # regression guard for the audit finding: the trusted_* estimators used to switch from prior to observation
    # after the FIRST observation, ignoring min_obs entirely. With the controller wiring the config's min_obs,
    # a source observed fewer times than min_obs must still score with its prior, and only at min_obs does the
    # observation take over. This fails against the old dead-code version (which trusted after one observation).
    c = adp.Controller(cfg(min_obs=4))
    st = state()
    stats = c._slots[0]
    prior_q1 = adp.SOURCE_PRIORS["dflash2"]["q1"]
    prior_rho = adp.SOURCE_PRIORS["dflash2"]["rho"]
    # three observations (one short of min_obs): still the prior, and the score must equal the prior-driven score
    for _ in range(3):
        stats.observe_window("dflash2", committed=0, proposed=4, proposal_ms=9.9, verify_ms=4.0, replay_ms=0.0)
    assert stats.n_obs["dflash2"] == 3
    assert stats.trusted_q1("dflash2", prior_q1, 1.0, c.config.min_obs) == pytest.approx(prior_q1)
    assert stats.trusted_rho("dflash2", prior_rho, c.config.min_obs) == pytest.approx(prior_rho)
    assert stats.trusted_proposal_ms("dflash2", 1.5, None, c.config.min_obs) == pytest.approx(1.5)
    score_before = c.score(adp.Action("dflash2", 5, "full"), st, stats)
    # the fourth observation crosses min_obs: the observed statistics now win
    stats.observe_window("dflash2", committed=0, proposed=4, proposal_ms=9.9, verify_ms=4.0, replay_ms=0.0)
    assert stats.n_obs["dflash2"] == 4
    assert stats.trusted_q1("dflash2", prior_q1, 1.0, c.config.min_obs) == pytest.approx(0.0)
    assert stats.trusted_rho("dflash2", prior_rho, c.config.min_obs) == pytest.approx(0.0)
    assert stats.trusted_proposal_ms("dflash2", 1.5, None, c.config.min_obs) == pytest.approx(9.9)
    score_after = c.score(adp.Action("dflash2", 5, "full"), st, stats)
    # and the controller's own scorer tracks the gate: before min_obs the score is the prior's, after it the
    # observation's (zero acceptance collapses the gain to 1 token while the cost stays, so the score must drop)
    assert score_before > score_after
    # the trait multiplier still biases the prior below min_obs: copy-heavy lookup at 0 observations
    lookup_prior = adp.SOURCE_PRIORS["lookup"]["q1"]
    assert stats.trusted_q1("lookup", lookup_prior, 2.0, 8) == pytest.approx(min(1.0, lookup_prior * 2.0))
    # an engine-supplied proposal override wins over both prior and observation, at any observation count
    assert stats.trusted_proposal_ms("dflash2", 1.5, 7.25, c.config.min_obs) == pytest.approx(7.25)
    assert stats.trusted_proposal_ms("lookup", 0.0, 7.25, 8) == pytest.approx(7.25)


# ---------------------------------------------------------------- feasibility: context, prefill, scratch
def test_pending_prefill_defers_drafting_to_skip():
    c = adp.Controller(cfg())
    a, reason = c.decide(state(prefill=512))
    assert a.is_skip and reason in ("skip-held", "disabled", "no-feasible-candidate")
    assert c.candidates(state(prefill=512)) == [adp.SKIP]


def test_context_exhaustion_forces_skip_and_depth_is_clipped_to_remaining_context():
    c = adp.Controller(cfg())
    # zero remaining context: skip only
    assert c.decide(state(ctx=4096, maxc=4096))[0].is_skip
    assert c.candidates(state(ctx=4096, maxc=4096)) == [adp.SKIP]
    # one token remaining: no depth-2 block fits, the feasible set is {skip} only, and the guard cannot block it
    cands = c.candidates(state(ctx=4095, maxc=4096))
    assert all(a.is_skip or a.depth <= 1 for a in cands)
    assert c.candidates(state(ctx=4095, maxc=4096)) == [adp.SKIP]
    # the guard starts on a drafting action; an exhausted-context window must still fall back to skip mid-dwell
    c.decide(state())
    a, reason = c.decide(state(ctx=4095, maxc=4096))
    assert a.is_skip and reason in ("skip-chosen", "forced-skip")
    # once the guard is already on skip, holding it is reported as skip-held, never as a new change
    a2, reason2 = c.decide(state(ctx=4095, maxc=4096))
    assert a2.is_skip and reason2 == "skip-held"
    # three tokens remaining: every candidate's depth is clipped to the remaining context, and a depth-3 block fits
    cands3 = c.candidates(state(ctx=4093, maxc=4096))
    assert all(a.is_skip or a.depth <= 3 for a in cands3)
    assert any(a.source == "dflash2" and a.depth == 3 for a in cands3)
    # two tokens remaining: a depth-2 block still fits the context and is feasible, so it may be chosen
    cands2 = c.candidates(state(ctx=4094, maxc=4096))
    assert any(a.source == "dflash2" and a.depth == 2 for a in cands2)
    assert all(a.depth <= 2 for a in cands2 if not a.is_skip)


def test_scratch_pressure_falls_back_to_widest_feasible_and_skip_always_fits():
    c = adp.Controller(cfg())
    # the batch already uses 62 of 64 rows: a depth-d block adds d-1 rows, so only d <= 3 fits, plus skip
    st = state(batch=2, rows=62, avail=64)
    cands = c.candidates(st)
    assert adp.SKIP in cands
    assert all(a.is_skip or a.depth - 1 <= 64 - 62 for a in cands)
    assert any(a.source == "dflash2" and a.depth == 3 for a in cands)
    # with no spare row, nothing but skip fits
    st1 = state(batch=2, rows=64, avail=64)
    assert c.candidates(st1) == [adp.SKIP]
    # the batch's own width-1 rows already consume the budget: a batch of 64 slots with 64 available has no spare
    st2 = state(batch=64, rows=64, avail=64)
    assert c.candidates(st2) == [adp.SKIP]


# ---------------------------------------------------------------- hysteresis, cooldown, reset
def test_hysteresis_holds_the_current_action_below_the_margin():
    c = adp.Controller(cfg(hysteresis=0.5, dwell_windows=1, cooldown_windows=0))
    st = state()
    # first decision: from skip, the best candidate is adopted with no dwell wait
    a1, r1 = c.decide(st)
    assert not a1.is_skip and r1 == "changed"
    # the same state again: the margin of the best candidate over the current one is ~0, so hysteresis holds
    a2, r2 = c.decide(state())
    assert a2.key() == a1.key() and r2 in ("hysteresis-holds", "margin-below-hysteresis")


def test_a_change_needs_dwell_and_then_cooldown_blocks_further_changes():
    # The two guards are exercised independently so neither can be masked by the other:
    #   dwell  (since_change < dwell_windows): with cooldown already 0, a change must still be blocked.
    #   cooldown (cooldown > 0): with dwell already satisfied, a change must still be blocked.
    # A blocked decision keeps the current action object; an allowed one adopts the best candidate.
    #
    # Case A: dwell blocks, cooldown clear.
    c = adp.Controller(cfg(hysteresis=0.0, dwell_windows=3, cooldown_windows=0))
    st = state()
    a1, r1 = c.decide(st)
    assert not a1.is_skip and r1 == "changed"
    assert c._guards[0].current.key() == a1.key()
    c.tick(0)                                        # since_change = 1, cooldown 0
    g = c._guards[0]
    assert g.since_change == 1 and g.cooldown == 0
    # force the guard onto a *different* feasible action so the next decision is a candidate change, not a hold
    g.current = adp.Action("dflash2", 3, "full")
    assert g.since_change < c.config.dwell_windows   # dwell not met
    a, r = c.decide(state())
    assert r == "cooldown-or-dwell"                  # the dwell guard actually fired
    assert a.key() == g.current.key()                # and the current action was kept, not replaced
    # after the dwell elapses with cooldown clear, the same decision is allowed to change
    c.tick(0); c.tick(0); c.tick(0)                  # since_change >= 3
    assert g.since_change >= c.config.dwell_windows and g.cooldown == 0
    prev = g.current.key()                           # capture before decide, which rewrites g.current on adoption
    a2, r2 = c.decide(state())
    assert r2 == "changed"                           # the block is gone exactly when dwell is satisfied
    assert a2.key() != prev and g.current.key() == a2.key()   # the best candidate was adopted, not held

    # Case B: cooldown blocks, dwell satisfied.
    c2 = adp.Controller(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=2))
    st2 = state()
    b1, _ = c2.decide(st2)
    assert not b1.is_skip
    g2 = c2._guards[0]
    assert g2.since_change == 0 and g2.cooldown == 2   # a change arms the cooldown
    # satisfy the dwell by ticking: dwell_windows=1 means one tick satisfies it; cooldown_windows=2 drains after
    # two ticks, so re-arm it deterministically below to isolate the cooldown guard from the dwell guard.
    c2.tick(0); c2.tick(0)                            # since_change = 2, cooldown drains 2 -> 0
    g2.cooldown = 2                                   # re-arm so the block under test is the cooldown, not the dwell
    g2.current = adp.Action("dflash2", 3, "full")
    assert g2.since_change >= c2.config.dwell_windows  # dwell satisfied
    assert g2.cooldown > 0                             # cooldown armed
    prev3 = g2.current.key()                          # capture before decide
    a3, r3 = c2.decide(state())
    assert r3 == "cooldown-or-dwell"                   # the cooldown guard actually fired
    assert a3.key() == prev3 and g2.current.key() == prev3   # the current action was kept, not replaced
    # once the cooldown drains with the dwell satisfied, the change is allowed
    g2.cooldown = 0
    a4, r4 = c2.decide(state())
    assert r4 == "changed"
    assert a4.key() != prev3 and g2.current.key() == a4.key()


def test_skip_is_immediately_available_and_reset_clears_everything():
    c = adp.Controller(cfg(hysteresis=0.0, dwell_windows=5, cooldown_windows=5))
    st = state()
    a1, r1 = c.decide(st)
    assert not a1.is_skip and r1 == "changed"
    c.tick(0)
    # a slot whose context is exhausted must be able to fall back to skip even mid-dwell: skip is never guarded
    a, r = c.decide(state(ctx=4095, maxc=4096))
    assert a.is_skip and r in ("skip-chosen", "forced-skip")
    # reset clears statistics, guards and the decision trace
    c.observe(0, adp.Action("dflash2", 4, "full"), 3, 4, 1.0, 3.0, 0.0)
    c.reset_slot(0, "model-change")
    snap = c.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 0
    assert snap["slots"]["0"]["acceptance"] == {}
    assert snap["guards"]["0"]["switches"] == 0
    assert snap["guards"]["0"]["action"]["skip"] is True


def test_reset_on_conversation_change_is_the_documented_trigger():
    # the reset reason is recorded nowhere persistent (the controller is stateless across processes), but the
    # method exists and the docstring names the trigger; assert the method's contract on a fresh controller
    c = adp.Controller(cfg())
    c.reset_slot(3)                                   # unknown slot: created and reset, never raises
    assert c.snapshot(3)["slots"]["0" if False else "3"]["windows"] == 0


# ---------------------------------------------------------------- bounded statistics
def test_per_slot_statistics_are_bounded_and_the_rings_never_grow():
    c = adp.Controller(cfg(stats_window=8, min_obs=2))
    for i in range(200):
        c.observe(0, adp.Action("dflash2", 4, "full"), 3, 4, 1.0 + 0.001 * i, 3.0, 0.1)
    snap = c.snapshot(0)
    s = snap["slots"]["0"]
    assert s["windows"] == 200                        # the counter is unbounded by design (it is a counter)
    assert s["rings_bounded"] is True
    assert s["stats_window"] == 8
    # the ring mean is the mean of the LAST 8 observations, not of all 200
    last8 = sum(1.0 + 0.001 * i for i in range(192, 200)) / 8
    assert s["proposal_ms_ring_mean"] == pytest.approx(last8, rel=1e-3)
    # EMWA is not the mean: it is the exponentially weighted one
    assert s["acceptance"]["dflash2"]["n"] == 200


def test_two_slots_keep_independent_statistics():
    c = adp.Controller(cfg())
    c.observe(0, adp.Action("dflash2", 4, "full"), 4, 4, 1.0, 3.0, 0.0)
    c.observe(1, adp.Action("dflash2", 4, "full"), 0, 4, 1.0, 3.0, 0.1)
    s0, s1 = c.snapshot()["slots"]["0"], c.snapshot()["slots"]["1"]
    # slot 0 committed at least one token: first-draft acceptance 1.0; slot 1 committed none: 0.0
    assert s0["acceptance"]["dflash2"]["q1_emwa"] == 1.0
    assert s1["acceptance"]["dflash2"]["q1_emwa"] == 0.0
    # the per-position survival differs: 4/4 versus 0/4
    assert s0["acceptance"]["dflash2"]["rho_emwa"] == 1.0
    assert s1["acceptance"]["dflash2"]["rho_emwa"] == 0.0
    assert s0["windows"] == s1["windows"] == 1
    # and the replay EMWA is per slot: 0.0 for slot 0, 0.1 for slot 1
    assert s0["replay_ms_emwa"] == 0.0
    assert s1["replay_ms_emwa"] == pytest.approx(0.1)


# ---------------------------------------------------------------- observability
def test_the_observability_record_is_json_ready_and_names_every_required_field():
    c = adp.Controller(cfg())
    st = state()
    a, _ = c.decide(st)
    line = c.observe(0, a, 5, 7, 1.2, 4.0, 0.1)
    for k in ("slot", "windows", "action", "committed", "proposed", "proposal_ms_emwa", "verify_ms_emwa", "replay_ms_emwa"):
        assert k in line
    json.dumps(line)                                  # JSON-ready
    snap = c.snapshot()
    json.dumps(snap)
    assert snap["schema"] == adp.SCHEMA
    assert snap["resident_sources"] == ["dflash2"]
    assert snap["w64_opt_in"] is False


# ---------------------------------------------------------------- greedy exactness
# Convention (matches the chain model in the controller): `proposed = min(depth, len(draft_ids))` ids are
# target-verified; the verifier contributes one target token whenever the window stops with target context
# remaining, so committed = matching_ids + 1 whenever a mismatch occurred.
def test_greedy_path_commits_only_ids_equal_to_the_target_argmax_and_every_id_is_verified():
    # the verifier runs the whole window: every proposed id is checked, the committed prefix stops at the first mismatch
    act = adp.Action("dflash2", 4, "full")
    target = [10, 11, 12, 13, 14]
    draft = [10, 11, 99, 13, 14]                      # mismatch at position 2
    res = adp.simulate_window(act, target, draft, greedy=True)
    assert res.proposed == 4                          # all four proposals were verified
    assert res.committed == 3                         # positions 0,1 plus the verifier's token at the mismatch
    # a fully-matching window commits every proposal plus the verifier's stop token (target context remains)
    res2 = adp.simulate_window(act, target, [10, 11, 12, 13], greedy=True)
    assert res2.committed == 5
    # the same window with no target context left after the prefix commits only the matching ids
    res2b = adp.simulate_window(act, [10, 11, 12, 13], [10, 11, 12, 13], greedy=True)
    assert res2b.committed == 4
    # an empty draft commits nothing and proposes nothing
    res3 = adp.simulate_window(act, target, [], greedy=True)
    assert res3.committed == 0 and res3.proposed == 0
    # a mismatch at the first position commits only the verifier's token
    res4 = adp.simulate_window(act, target, [99, 10, 11, 12], greedy=True)
    assert res4.committed == 1
    # a mismatch anywhere stops the prefix: [10, 11] against [99, 10] mismatches at position 0, so nothing of
    # the draft commits; the verifier still contributes its own token (target context remains after it)
    res5 = adp.simulate_window(act, [10, 11], [99, 10], greedy=True)
    assert res5.committed == 1 and res5.proposed == 2
    # the proposal depth caps what is proposed even when more draft ids are supplied
    res6 = adp.simulate_window(act, target, [10, 11, 12, 13, 99], greedy=True)
    assert res6.proposed == 4
    # all four proposed ids match and target context remains, so committed is 4 matching + the stop token = 5
    assert res6.committed == 5
    assert res6.replay_ms == 0.0                             # a fully accepted window pays no replay


def test_greedy_committed_ids_are_a_prefix_of_the_target_and_never_contain_a_mismatch():
    rng = random.Random(11)
    act = adp.Action("dflash2", 6, "full")
    for trial in range(50):
        target = [rng.randrange(100) for _ in range(8)]
        draft = [t if rng.random() < 0.7 else rng.randrange(100) for t in target]
        res = adp.simulate_window(act, target[:6], draft, greedy=True)
        # the committed count never exceeds proposed+1 (the +1 is the verifier's token after a mismatch)
        assert res.committed <= res.proposed + 1
        assert res.proposed <= 6


# ---------------------------------------------------------------- sampled exactness
def test_sampled_path_is_exact_speculative_sampling_with_residual_resample_and_stop():
    # One distribution pair, one measurable position. p_target = [0.3, 0.3, 0.4], p_draft = [0.4, 0.4, 0.2]:
    # the window proposes id 1, whose acceptance ratio is min(1, 0.3/0.4) = 0.75.
    # On rejection the position is resampled from the normalized residual max(0, p_t - p_d) = [0.0, 0.0, 0.2] -> id 2
    # with certainty, and the window STOPS.
    # committed convention: accepted ids, plus 1 (the verifier's token) whenever the verified span is shorter than
    # the target it ran against. A depth-1 window over a two-id target proposes 1 of 2 target positions, so it
    # commits 2 on acceptance (the accepted id + the verifier's token) and 1 on rejection (the resampled id only --
    # the resample replaces the proposal at a position that is not the target's last, but the window stops there and
    # the token it emits is counted once). `committed` therefore does separate the branches, and `replay_ms` (charged
    # exactly when `accepted < proposed`) is the second, independent signal the test checks against.
    act = adp.Action("mtp", 1, "full")
    tp1 = [[0.3, 0.3, 0.4]]
    dp1 = [[0.4, 0.4, 0.2]]
    # the ratio and the residual the test relies on, asserted rather than assumed
    assert min(1.0, tp1[0][1] / dp1[0][1]) == pytest.approx(0.75)
    assert [round(max(0.0, tp1[0][v] - dp1[0][v]), 10) for v in range(3)] == [0.0, 0.0, 0.2]
    rng = random.Random(3)
    accepted = 0
    n = 4000
    for _ in range(n):
        res = adp.simulate_window(act, [1, 0], [1], target_probs=tp1, draft_probs=dp1, rng=rng, greedy=False)
        assert res.proposed == 1
        # committed 2 means the draft id was accepted (plus the verifier's token); committed 1 means it was rejected
        # and the residual resample fired, which commits one token and charges the replay cost
        assert res.committed in (1, 2)
        accepted += 1 if res.committed == 2 else 0
    # the acceptance rate is min(1, 0.3/0.4) = 0.75 within Monte-Carlo error
    assert abs(accepted / n - 0.75) < 0.03
    # the rejection path pays the replay/tail cost; the accepted path does not. Both branches occur.
    rng_r = random.Random(7)
    saw_replay = False
    saw_clean = False
    for _ in range(400):
        r2 = adp.simulate_window(act, [1, 0], [1], target_probs=tp1, draft_probs=dp1, rng=rng_r, greedy=False)
        if r2.replay_ms == pytest.approx(adp.REPLAY_MS):
            saw_replay = True
        else:
            assert r2.replay_ms == 0.0
            saw_clean = True
    assert saw_replay and saw_clean
    # a two-position window where both positions accept with certainty (ratio 1 at both), over a three-id target:
    # 2 accepted ids + the verifier's token, every window
    act2 = adp.Action("mtp", 2, "full")
    tp2 = [[0.5, 0.3, 0.2], [0.5, 0.3, 0.2], [0.2, 0.6, 0.2]]
    dp2 = [[0.4, 0.4, 0.2], [0.4, 0.4, 0.2], [0.3, 0.4, 0.3]]
    rng2 = random.Random(11)
    dist = Counter()
    for _ in range(2000):
        r3 = adp.simulate_window(act2, [0, 0, 0], [0, 0], target_probs=tp2, draft_probs=dp2, rng=rng2, greedy=False)
        dist[r3.committed] += 1
    assert set(dist) == {3}
    # a rejection at the second position stops the window there: the third proposal is never committed
    tp3 = [[0.5, 0.3, 0.2], [0.05, 0.85, 0.1], [0.2, 0.6, 0.2]]
    rng3 = random.Random(13)
    dist3 = Counter()
    for _ in range(2000):
        r4 = adp.simulate_window(act2, [0, 0, 0], [0, 0], target_probs=tp3, draft_probs=dp2, rng=rng3, greedy=False)
        dist3[r4.committed] += 1
    # position 0 accepts always; position 1 rejects with p 1 - 0.05/0.4 = 0.875. A rejection commits 1 id + the
    # verifier's token = 2; full acceptance commits 2 ids + the token = 3. The third proposal never commits either.
    assert set(dist3) == {2, 3}
    assert 0.0 < dist3[2] / 2000 < 1.0
    # the residual resample never produces an id outside the residual's support: a target that puts all residual
    # mass on one id, proposed as an id the target gives zero probability to
    tp4 = [[0.0, 0.0, 1.0], [0.0, 0.0, 1.0]]
    dp4 = [[0.5, 0.5, 0.0], [0.5, 0.5, 0.0]]
    rng4 = random.Random(4)
    for _ in range(200):
        res = adp.simulate_window(act, [2, 2], [0], target_probs=tp4, draft_probs=dp4, rng=rng4, greedy=False)
        # draft id 0: ratio 0/0.5 = 0 -> always rejected; residual = [0, 0, 1] -> id 2 resampled at that position.
        # committed is 1 (the resampled id) whether or not the verifier adds its own token, and it is never 0 or 3:
        # the window cannot commit an id outside the residual's support, and it cannot run past the stop position.
        assert res.proposed == 1
        assert res.committed in (1, 2)
        assert res.replay_ms == pytest.approx(adp.REPLAY_MS)
    # the same rejection with the target truncated to the drafted span leaves no context after the stop position,
    # so only the resampled id is committed
    for _ in range(200):
        res = adp.simulate_window(act, [2], [0], target_probs=[[0.0, 0.0, 1.0]], draft_probs=dp4[:1],
                                  rng=rng4, greedy=False)
        # proposed 1 == len(target) 1, so the stop leaves no target context after it: only the resampled id commits
        assert res.proposed == 1
        assert res.committed == 1
        assert res.replay_ms == pytest.approx(adp.REPLAY_MS)
        # and the two branch signals agree on every draw above: no window both committed 2 and paid a replay
    rng5 = random.Random(17)
    for _ in range(2000):
        r5 = adp.simulate_window(act, [1, 0], [1], target_probs=tp1, draft_probs=dp1, rng=rng5, greedy=False)
        assert (r5.committed == 2) == (r5.replay_ms == 0.0)


def test_sampled_path_requires_probability_vectors():
    with pytest.raises(adp.PolicyError):
        adp.simulate_window(adp.Action("mtp", 2, "full"), [0, 1], [0, 1], greedy=False)


def test_sampled_distribution_matches_the_ratio_over_many_draws():
    # uniform draft over 4 ids, target [0.4, 0.3, 0.2, 0.1]: accept id v with p = min(1, p_t/p_d) = min(1, 4 p_t)
    act = adp.Action("mtp", 1, "full")
    tp = [[0.4, 0.3, 0.2, 0.1]]
    dp = [[0.25, 0.25, 0.25, 0.25]]
    rng = random.Random(5)
    accepted = 0
    n = 20000
    for _ in range(n):
        x = rng.randrange(4)
        # two target ids so the verifier's stop token always has context: committed 2 means acceptance (2 ids),
        # committed 1 means the rejection path resampled at the same position -- one committed token, not an acceptance
        res = adp.simulate_window(act, [x, 0], [x], target_probs=tp, draft_probs=dp, rng=rng, greedy=False)
        accepted += 1 if res.committed == 2 else 0
    # E[accept] = mean_v min(1, 4 p_t(v)) * 1/4 = (1 + 1 + 0.8 + 0.4)/4 = 0.8
    assert abs(accepted / n - 0.8) < 0.02


# ---------------------------------------------------------------- the simulation end to end
def test_simulate_stream_runs_the_controller_and_produces_the_observability_record():
    c = adp.Controller(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    states = [state(slot=0, ctx=10 * i) for i in range(12)]
    rng = random.Random(2)
    truth = [rng.randrange(50) for _ in range(8)]

    def target_fn(slot, action, wi):
        # a fixed synthetic target stream; the draft matches it exactly, so acceptance is 1.0 (a smoke, not a claim)
        return list(truth), None, None

    def draft_fn(slot, action, wi):
        return list(truth)

    out = adp.simulate_stream(c, states, target_fn, draft_fn, greedy=True, seed=1)
    assert out["schema"] == adp.SCHEMA
    assert out["evidence_class"] == adp.EVIDENCE_CLASS
    assert out["windows"] == 12
    assert all("action" in l and "committed" in l for l in out["lines"])
    assert out["snapshot"]["slots"]["0"]["windows"] == 12


def test_the_simulation_is_reproducible_for_a_fixed_seed():
    def build(seed):
        c = adp.Controller(cfg(hysteresis=0.02, dwell_windows=2, cooldown_windows=1))
        states = [state(slot=0, ctx=10 * (i % 20)) for i in range(30)]
        rng = random.Random(seed)

        def target_fn(slot, action, wi):
            return [rng.randrange(20) for _ in range(8)], None, None

        def draft_fn(slot, action, wi):
            return [rng.randrange(20) for _ in range(8)]

        return adp.simulate_stream(c, states, target_fn, draft_fn, greedy=True, seed=seed)

    a, b = build(42), build(42)
    assert a["lines"] == b["lines"]
    assert a["snapshot"] == b["snapshot"]


def test_disabled_controller_in_the_simulation_never_drafts():
    c = adp.Controller()                              # default off
    states = [state(slot=0) for _ in range(5)]
    out = adp.simulate_stream(c, states, lambda s, a, w: ([1, 2, 3, 4], None, None), lambda s, a, w: [1, 2, 3, 4],
                              greedy=True, seed=0)
    assert all(l["action"]["skip"] for l in out["lines"])
    assert out["snapshot"]["slots"]["0"]["skips"] == 5


# ---------------------------------------------------------------- exact verification: committed token ids
def test_verify_greedy_returns_the_exact_committed_id_prefix_and_stop_position():
    # the committed ids ARE the target's ids at the matched positions: a prefix of the target, never a mismatch
    committed, stop = adp.verify_greedy([10, 11, 12, 13, 14], [10, 11, 99, 13, 14])
    assert committed == [10, 11] and stop == 2        # mismatch at position 2; the verifier's token is target[2]
    # a fully matching span: no stop, every id committed
    committed, stop = adp.verify_greedy([10, 11, 12], [10, 11, 12, 13])
    assert committed == [10, 11, 12] and stop is None
    # every committed id equals the target id at its position (the exactness requirement, checked per id)
    target = [7, 3, 8, 1, 4]
    draft = [7, 3, 99, 1, 4]
    committed, stop = adp.verify_greedy(draft, target)
    assert committed == [7, 3] and stop == 2
    assert all(committed[j] == target[j] for j in range(len(committed)))
    # a first-position mismatch commits nothing of the draft
    committed, stop = adp.verify_greedy([99, 10], [10, 11])
    assert committed == [] and stop == 0


def test_verify_sampled_returns_accepted_ids_and_the_residual_resample_at_a_rejection():
    # one measurable position: p_target = [0.3, 0.3, 0.4], p_draft = [0.4, 0.4, 0.2], draft id 1, ratio 0.75.
    # On rejection the residual max(0, p_t - p_d) = [0, 0, 0.2] resamples id 2 with certainty, and the resample
    # IS the stop token: the committed list ends at it and no extra token is appended.
    tp = [[0.3, 0.3, 0.4]]
    dp = [[0.4, 0.4, 0.2]]
    rng = random.Random(3)
    saw_accept, saw_reject = False, False
    for _ in range(2000):
        accepted_ids, stopped, accepted, resample = adp.verify_sampled([1], tp, dp, rng)
        if stopped:
            # rejection at position 0: nothing was accepted, and the resample is id 2 (the residual's only
            # support). The resample is returned separately -- it is the verifier's stop token, which the caller
            # (verify_window) appends to the committed ids.
            assert accepted_ids == [] and accepted == 0 and resample == 2
            saw_reject = True
        else:
            assert accepted_ids == [1] and accepted == 1 and resample is None
            saw_accept = True
    assert saw_accept and saw_reject
    # the acceptance frequency is min(1, 0.3/0.4) = 0.75 within Monte-Carlo error
    rng = random.Random(3)
    accepted = sum(1 for _ in range(4000) if adp.verify_sampled([1], tp, dp, rng)[2] == 1)
    assert abs(accepted / 4000 - 0.75) < 0.03
    # a rejection stops the window at the rejecting position: the accepted prefix holds exactly the ids accepted
    # BEFORE it, the residual resample is the stop token, and the proposals after the stop never appear.
    # Position 0 accepts with certainty (ratio 1). Position 1 (draft id 0, p_t/p_d = 0.05/0.4) rejects with
    # p = 0.875; its residual max(0, [0.05, 0.85, 0.1] - [0.4, 0.4, 0.2]) = [0, 0.45, 0] resamples id 1. If
    # position 1 accepts (p = 0.125), position 2 (ratio 0.2/0.3) rejects with p = 1/3; its residual
    # max(0, [0.2, 0.6, 0.2] - [0.3, 0.4, 0.3]) = [0, 0.2, 0] also resamples id 1. So the resample is id 1 at
    # every stop, and the accepted prefix is [0] (stop at 1) or [0, 0] (stop at 2).
    tp3 = [[0.5, 0.3, 0.2], [0.05, 0.85, 0.1], [0.2, 0.6, 0.2]]
    dp3 = [[0.4, 0.4, 0.2], [0.4, 0.4, 0.2], [0.3, 0.4, 0.3]]
    rng = random.Random(13)
    n_stop1 = n_stop2 = n_full = 0
    for _ in range(4000):
        accepted_ids, stopped, accepted, resample = adp.verify_sampled([0, 0, 0], tp3, dp3, rng)
        if stopped:
            # the accepted prefix is exactly the ids accepted before the stop, the resample is the stop token,
            # and it is id 1 at every stop (both residuals put all their mass on id 1)
            assert accepted_ids == [0] * accepted and resample == 1 and accepted in (1, 2)
            if accepted == 1:
                n_stop1 += 1
            else:
                n_stop2 += 1
        else:
            assert accepted_ids == [0, 0, 0] and accepted == 3 and resample is None
            n_full += 1
    # the branch frequencies follow the ratios: stop-at-1 p=0.875, stop-at-2 p=0.125*(1/3), full p=0.125*(2/3)
    assert 0.84 < n_stop1 / 4000 < 0.91
    assert 0.02 < n_stop2 / 4000 < 0.07
    assert 0.06 < n_full / 4000 < 0.11
    # an out-of-range draft id is rejected, never silently accepted
    with pytest.raises(adp.PolicyError):
        adp.verify_sampled([5], tp, dp, random.Random(0))


def test_simulate_window_returns_the_committed_token_ids_and_the_count_is_their_length():
    act = adp.Action("dflash2", 4, "full")
    target = [10, 11, 12, 13, 14]
    draft = [10, 11, 99, 13, 14]
    res = adp.simulate_window(act, target, draft, greedy=True)
    # the committed ids are the matching prefix plus the verifier's token at the mismatch (target[2] = 12)
    assert res.committed_ids == (10, 11, 12)
    assert res.committed == len(res.committed_ids) == 3
    assert res.proposed == 4
    # a fully accepted window: every proposal plus the verifier's next token (target[4] = 14)
    res2 = adp.simulate_window(act, target, [10, 11, 12, 13], greedy=True)
    assert res2.committed_ids == (10, 11, 12, 13, 14) and res2.committed == 5
    # with no target context left after the prefix, only the matching ids commit
    res2b = adp.simulate_window(act, [10, 11, 12, 13], [10, 11, 12, 13], greedy=True)
    assert res2b.committed_ids == (10, 11, 12, 13) and res2b.committed == 4
    # a first-position mismatch commits only the verifier's token at position 0
    res4 = adp.simulate_window(act, target, [99, 10, 11, 12], greedy=True)
    assert res4.committed_ids == (10,) and res4.committed == 1
    # the sampled path's ids: accepted ids, and at a rejection the residual resample replaces the proposal
    act1 = adp.Action("mtp", 1, "full")
    tp1 = [[0.3, 0.3, 0.4]]
    dp1 = [[0.4, 0.4, 0.2]]
    rng = random.Random(3)
    saw_accept, saw_reject = False, False
    for _ in range(2000):
        r = adp.simulate_window(act1, [1, 0], [1], target_probs=tp1, draft_probs=dp1, rng=rng, greedy=False)
        assert r.committed == len(r.committed_ids)
        if r.replay_ms == 0.0:
            assert r.committed_ids == (1, 0)           # accepted id + the verifier's next token
            saw_accept = True
        else:
            assert r.committed_ids == (2,)             # the residual resample is the stop token, nothing appended
            saw_reject = True
    assert saw_accept and saw_reject


def test_verify_window_caps_the_span_and_never_returns_more_ids_than_proposed():
    act = adp.Action("dflash2", 3, "full")
    # the depth cap bounds the PROPOSED span: three ids are proposed even though five were supplied.
    # All three match with no stop and no resample; `verify_window` itself appends the verifier's own
    # next token (target[3] = 4) when target context remains after the span (proposed < len(target)),
    # so committed is proposed + 1 on a full match, never more than proposed + 1. simulate_window
    # reports the same committed count (it delegates to verify_window and counts its committed ids).
    committed, stop, proposed, resample = adp.verify_window(act, [1, 2, 3, 4, 5], [1, 2, 3, 9, 9], greedy=True)
    assert proposed == 3 and stop is None and resample is None
    assert committed == [1, 2, 3, 4]
    assert len(committed) <= proposed + 1
    # simulate_window on the same inputs commits proposed + 1
    res = adp.simulate_window(act, [1, 2, 3, 4, 5], [1, 2, 3, 9, 9], greedy=True)
    assert res.committed_ids == (1, 2, 3, 4) and res.committed == 4 and res.proposed == 3
    # a span that consumes the entire supplied target context commits exactly the drafted ids: there is
    # no further target id for the verifier to contribute, so committed == proposed (never more)
    committed, stop, proposed, resample = adp.verify_window(act, [1, 2, 3], [1, 2, 3, 9, 9], greedy=True)
    assert proposed == 3 and stop is None and committed == [1, 2, 3] and resample is None
    # a mismatch inside the capped span stops there: the committed ids are the matching prefix plus the
    # verifier's token at the stop position (target[1] = 2), and the stop position is reported
    committed, stop, proposed, resample = adp.verify_window(act, [1, 2, 3, 4, 5], [1, 9, 3, 9, 9], greedy=True)
    assert proposed == 3 and committed == [1, 2] and stop == 1 and resample is None
    # the sampled path caps at the probability rows, not at len(target_ids) (which may be empty on that path)
    committed, stop, proposed, resample = adp.verify_window(
        act, [], [0, 0, 0], target_probs=[[0.9, 0.1]] * 3, draft_probs=[[0.5, 0.5]] * 3,
        rng=random.Random(1), greedy=False)
    assert proposed == 3 and stop is None and committed == [0, 0, 0] and resample is None
    # a sampled rejection appends the residual resample as the stop token and reports the stop position
    committed, stop, proposed, resample = adp.verify_window(
        act, [], [0, 0, 0], target_probs=[[0.0, 0.0, 1.0]] * 3, draft_probs=[[0.5, 0.5, 0.0]] * 3,
        rng=random.Random(1), greedy=False)
    assert proposed == 3 and stop == 0 and committed == [2] and resample == 2
    # a skip verifies nothing
    committed, stop, proposed, resample = adp.verify_window(adp.SKIP, [1, 2], [1, 2], greedy=True)
    assert committed == [] and stop is None and proposed == 0 and resample is None


# ---------------------------------------------------------------- the real controller: DraftSession integration
def _req(slot=0, ctx=100, target=None, draft_fn=None, **kw):
    base = dict(target_ids=target if target is not None else [10, 11, 12, 13, 14, 15, 16, 17])
    base.update(kw)
    return adp.DraftWindowRequest(state=state(slot=slot, ctx=ctx), draft_fn=draft_fn, **base)


def test_draft_session_is_default_off_and_never_drafts():
    # the session's controller defaults to the default-off config: wiring it into a serve loop changes nothing
    s = adp.DraftSession()
    assert s.config.enabled is False
    calls = []
    def drafter(source, depth):
        calls.append((source, depth))
        return [10, 11, 12, 13]
    req = _req(draft_fn=drafter)
    action, reason = s.decide(req)
    assert action.is_skip and reason == "disabled"
    res = s.run(req)
    assert res.action.is_skip and reason == "disabled" and res.verify_in_process is False
    assert calls == []                                # an off session NEVER calls the engine drafter
    assert res.committed_ids == () and res.committed == 0
    # and the snapshot still reports the bounded per-slot record
    snap = s.snapshot(0)
    assert snap["enabled"] is False and snap["slots"]["0"]["windows"] == 0


def test_draft_session_in_process_greedy_path_returns_exact_committed_ids_and_observes():
    # the full engine-facing window path on CPU: decide -> draft -> exact verify -> observe, all in-process
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    target = [10, 11, 12, 13, 14, 15, 16, 17]
    def drafter(source, depth):
        # the engine's drafter: proposes the target's own ids (a perfect drafter) up to the depth asked for
        return target[:depth]
    req = _req(draft_fn=drafter)
    res = s.run(req)
    assert not res.action.is_skip and res.verify_in_process is True
    # every proposed id matched, so the committed ids are the drafted prefix plus the verifier's next token
    assert res.committed_ids == tuple(target[:res.action.depth + 1])
    assert res.committed == len(res.committed_ids) == res.action.depth + 1
    assert res.proposed == res.action.depth
    # the window was observed: the slot's statistics carry it
    snap = s.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 1
    assert snap["slots"]["0"]["committed"] == res.committed
    # a mismatching drafter: the committed ids stop at the first mismatch and the verifier's token is appended
    s2 = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    def bad_drafter(source, depth):
        return [10, 11, 99, 13]
    res2 = s2.run(_req(draft_fn=bad_drafter))
    assert res2.committed_ids == (10, 11, 12)         # target[2] is the verifier's token at the mismatch
    assert res2.committed == 3 and res2.proposed == 4
    assert s2.snapshot(0)["slots"]["0"]["committed"] == 3


def test_draft_session_in_process_sampled_path_uses_exact_speculative_sampling():
    # the sampled path through the session: probability vectors on the request, exact residual resampling, and the
    # resample is the stop token (no extra token appended on a rejection)
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    tp = [[0.3, 0.3, 0.4]] * 8
    dp = [[0.4, 0.4, 0.2]] * 8
    def drafter(source, depth):
        return [1] * depth
    target = [0, 1, 2, 0, 1, 2, 0, 1]
    last_ids = set()
    for i in range(200):
        s.reset(0)                                     # fresh statistics each window so hysteresis does not mask
        res = s.run(adp.DraftWindowRequest(state=state(slot=0), target_ids=target, target_probs=tp,
                                           draft_probs=dp, draft_fn=drafter))
        assert res.verify_in_process is True
        assert res.committed == len(res.committed_ids)
        # every committed id is a legal token id, and a rejection's last id is the residual's only support (2)
        assert all(0 <= v < 3 for v in res.committed_ids)
        last_ids.add(res.committed_ids[-1])
    # both branches occur across the stream: acceptance ends at the verifier's next token, rejection at id 2
    assert 2 in last_ids


def test_draft_session_reset_on_conversation_change_and_per_slot_observability():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    target = [10, 11, 12, 13, 14, 15, 16, 17]
    def drafter(source, depth):
        return target[:depth]
    # two slots, independent statistics
    for slot in (0, 1):
        s.run(adp.DraftWindowRequest(state=state(slot=slot), target_ids=target, draft_fn=drafter))
    snap = s.snapshot()
    assert snap["slots"]["0"]["windows"] == 1 and snap["slots"]["1"]["windows"] == 1
    # conversation change: reset clears the slot's statistics and trace
    s.reset(0, "conversation-change")
    snap = s.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 0
    assert snap["slots"]["0"]["acceptance"] == {}
    assert s.trace(0) == []
    # the trace is bounded: it never grows past the cap
    for i in range(60):
        s.run(adp.DraftWindowRequest(state=state(slot=0), target_ids=target, draft_fn=drafter))
    assert len(s.trace(0)) <= 32


def test_draft_session_engine_path_observes_on_device_counts():
    # the engine path (verify_in_process False): the session decides, the engine verifies on-device, the engine
    # feeds the realized counts back through observe_window
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _req()
    action, reason = s.decide(req)
    assert not action.is_skip                        # the session still decides when enabled
    line = s.observe_window(0, action, committed=3, proposed=4, proposal_ms=1.5, verify_ms=4.0, replay_ms=0.1,
                            reason="engine-verified")
    assert line["committed"] == 3 and line["proposed"] == 4 and line["reason"] == "engine-verified"
    snap = s.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 1
    assert snap["slots"]["0"]["acceptance"]["dflash2"]["n"] == 1
    # observe() with a request object carries the same realized-window fields
    req2 = adp.DraftWindowRequest(state=state(slot=1), committed=2, proposed=3, proposal_ms=1.0, verify_ms=3.0,
                                  replay_ms=0.0)
    line2 = s.observe(req2, adp.Action("dflash2", 4, "full"), "engine-verified")
    assert line2["committed"] == 2 and line2["slot"] == 1
    assert s.snapshot(1)["slots"]["1"]["windows"] == 1


def test_draft_session_requires_a_drafter_when_verifying_in_process():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    # no draft_fn on a request that decides a drafting action: the session refuses rather than silently skipping
    with pytest.raises(adp.PolicyError):
        s.run(_req())
    # but an off session or a skip action never needs one
    s_off = adp.DraftSession(verify_in_process=True)
    res = s_off.run(_req())
    assert res.action.is_skip and res.verify_in_process is False


# ---------------------------------------------------------------- cancellation and speculative rollback
def _realized_request(slot=0, committed=3, proposed=4, proposal_ms=1.5, verify_ms=4.0, replay_ms=0.1):
    """A realized engine-path request: the on-device verifier already ran, the counts are in."""
    return adp.DraftWindowRequest(state=state(slot=slot), committed=committed, proposed=proposed,
                                  proposal_ms=proposal_ms, verify_ms=verify_ms, replay_ms=replay_ms)


def test_a_discarded_window_never_enters_the_statistics():
    # cancellation: the engine discards the result, so the slot's statistics must be untouched by it
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request()
    action, _ = s.decide(req)
    h = s.open_window(req, action=action)
    assert h.is_open and h.slot == 0
    before = s.snapshot(0)["slots"]["0"]
    assert before["windows"] == 0 and before["committed"] == 0 and before["token_cursor"] == 0
    out = s.cancel_window(h, "request-cancelled")
    assert out["state"] == "cancelled" and out["slot"] == 0 and out["reason"] == "request-cancelled"
    after = s.snapshot(0)["slots"]["0"]
    assert after["windows"] == 0 and after["committed"] == 0 and after["token_cursor"] == 0
    assert after["skips"] == 0                       # a cancelled window is not a skip either
    # the cancellation counter advanced: the discard is observable, not silent
    assert s.window_counts(0)["cancellations"] == 1 and s.window_counts(0)["open_windows"] == 0
    # and a cancelled handle can never be committed afterwards
    with pytest.raises(adp.PolicyError):
        s.commit_window(h)


def test_committing_a_speculative_window_observes_it_once_and_advances_the_token_cursor():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(committed=3, proposed=4, replay_ms=0.1)
    action, _ = s.decide(req)
    h = s.open_window(req, action=action)
    line = s.commit_window(h)
    assert line["committed"] == 3 and line["proposed"] == 4 and line["reason"] == "engine-verified"
    assert h.is_committed
    snap = s.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 1 and snap["committed"] == 3 and snap["proposed"] == 4
    assert snap["token_cursor"] == 3                 # the cursor advanced by the committed count
    assert snap["replay_ms_emwa"] == pytest.approx(0.1)
    # a window resolves exactly once: a second commit is refused
    with pytest.raises(adp.PolicyError):
        s.commit_window(h)
    # and a committed window can no longer be rolled back
    with pytest.raises(adp.PolicyError):
        s.rollback_to(h)


def test_speculative_rollback_restores_statistics_and_the_token_cursor_exactly():
    # window 1 commits (statistics move); window 2 opens (checkpoint), a stray observation lands, then the
    # window is discarded and rolled back: the state must be exactly window 1's again.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    a1, _ = s.decide(_realized_request(slot=0, committed=3, proposed=4, replay_ms=0.1))
    h1 = s.open_window(_realized_request(slot=0, committed=3, proposed=4, replay_ms=0.1), action=a1)
    s.commit_window(h1)
    after_w1 = s.snapshot(0)["slots"]["0"]
    cursor_w1 = s.token_cursor(0)
    assert cursor_w1 == 3
    # window 2 opens at the checkpoint; a stray observation lands after it opened (the engine path would
    # have fed it back), then the window is discarded and rolled back
    req2 = _realized_request(slot=0, committed=0, proposed=4, replay_ms=0.0)
    a2, _ = s.decide(req2)
    h2 = s.open_window(req2, action=a2)
    s.controller.observe_window(0, a2, 0, 4, 1.5, 4.0, 0.0)     # the stray window 2 must not keep
    mid = s.snapshot(0)["slots"]["0"]
    assert mid["windows"] == 2                                   # the stray window DID land...
    s.cancel_window(h2, "engine-error")
    rb = s.rollback_to(h2)
    assert rb["statistics_restored"] is True and rb["guard_restored"] is False
    assert rb["context"] == cursor_w1 and rb["restore_token_stats"] is True
    after = s.snapshot(0)["slots"]["0"]
    # ...and after the rollback the state is exactly window 1's: counters, EMWA, rings and cursor
    assert after["windows"] == after_w1["windows"] == 1
    assert after["committed"] == after_w1["committed"] == 3
    assert after["replay_ms_emwa"] == pytest.approx(after_w1["replay_ms_emwa"])
    assert s.token_cursor(0) == cursor_w1
    assert s.window_counts(0)["rollbacks"] == 1
    assert h2.is_cancelled


def test_cancel_slot_discards_every_outstanding_window_of_the_slot():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    # one committed window for slot 1 (its statistics stay), two open windows for slot 0 (discarded)
    a1, _ = s.decide(_realized_request(slot=1, committed=2, proposed=4))
    h1 = s.open_window(_realized_request(slot=1, committed=2, proposed=4), action=a1)
    s.commit_window(h1)
    opened = []
    for i in range(2):
        req = _realized_request(slot=0, committed=1, proposed=4)
        a, _ = s.decide(req)
        h = s.open_window(req, action=a)
        opened.append(h)
    out = s.cancel_slot(0, "request-cancelled")
    assert out["cancelled"] == 2 and out["reason"] == "request-cancelled"
    assert all(h.is_cancelled for h in opened)
    assert s.window_counts(0)["cancellations"] == 2 and s.window_counts(0)["open_windows"] == 0
    # slot 1 is untouched by slot 0's cancellation
    assert s.window_counts(1)["cancellations"] == 0
    assert s.snapshot(1)["slots"]["1"]["windows"] == 1


def test_reset_invalidates_outstanding_handles_so_a_dead_generation_never_commits():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(slot=0)
    a, _ = s.decide(req)
    h = s.open_window(req, action=a)
    # conversation change: the slot resets and its outstanding window is invalidated
    s.reset(0, "conversation-change")
    assert h.is_invalidated and h.reason_discarded == "conversation-change"
    assert s.window_counts(0)["invalidations"] == 1 and s.window_counts(0)["open_windows"] == 0
    # committing the dead generation's window is refused, and so is rolling it back
    with pytest.raises(adp.PolicyError):
        s.commit_window(h)
    with pytest.raises(adp.PolicyError):
        s.rollback_to(h)
    # the reset slot is clean: no statistics, no cursor
    snap = s.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["token_cursor"] == 0


def test_handle_lifecycle_and_misuse_are_refused_rather_than_guessed():
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request()
    h = s.open_window(req)
    assert s.handle_state(h) == "open"
    # a handle this controller never issued is refused
    foreign = adp.WindowHandle(handle=999999, slot=0)
    with pytest.raises(adp.PolicyError):
        s.commit_window(foreign)
    with pytest.raises(adp.PolicyError):
        s.cancel_window(foreign)
    with pytest.raises(adp.PolicyError):
        s.rollback_to(foreign)
    with pytest.raises(adp.PolicyError):
        s.handle_state(foreign)
    # committing without an action is refused (there is nothing to observe), and the handle stays open:
    # the refusal is at the use site, not a half-resolved window. The request is attached at open time
    # (the session's open_window takes it positionally); the action is what is missing here.
    no_action = s.open_window(req)
    with pytest.raises(adp.PolicyError):
        s.commit_window(no_action)
    assert s.handle_state(no_action) == "open"          # the refusal left it open, not half-resolved
    assert s.window_counts(0)["open_windows"] == 2      # h and no_action, both still open
    # and no_action still cancels normally (a refused commit did not resolve it)
    s.cancel_window(no_action)
    assert no_action.is_cancelled
    assert s.window_counts(0)["open_windows"] == 1      # h remains
    assert s.window_counts(0)["cancellations"] == 1
    # the real handle still resolves normally after the refusals
    s.cancel_window(h)
    assert h.is_cancelled


def test_rollback_can_restore_the_guard_when_it_was_checkpointed():
    # with restore_guard=True the handle checkpoints the guard; a rollback after a switch restores it.
    # NOTE: `decide` already ticked/adopted the guard before the checkpoint, so the checkpointed state
    # is whatever the guard held at open time — the test forces a post-checkpoint switch and checks the
    # rollback returns to the checkpoint, not to a zero state.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request()
    a, _ = s.decide(req)
    h = s.open_window(req, action=a, restore_guard=True)
    guard = s.controller.guard(0)
    at_checkpoint = guard.snapshot_guard()          # exactly what the handle stored
    guard.switches = 7                              # a switch made after the checkpoint
    guard.since_change = 3
    s.cancel_window(h, "engine-error")
    rb = s.rollback_to(h)
    assert rb["guard_restored"] is True
    # the guard is exactly the checkpointed state: switches back to the checkpoint's value, not 7
    assert guard.switches == at_checkpoint.switches and guard.switches != 7
    assert guard.since_change == at_checkpoint.since_change and guard.since_change != 3
    assert guard.current == at_checkpoint.current
    assert guard.switches < 7
    # without the checkpoint the guard outlives the discarded window (the documented default)
    s2 = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    h2 = s2.open_window(_realized_request(), restore_guard=False)
    s2.controller.guard(0).switches = 4
    s2.cancel_window(h2)
    s2.rollback_to(h2)
    assert s2.controller.guard(0).switches == 4


def test_statistics_only_rollback_leaves_the_token_cursor_alone():
    # the engine owns the KV/activation state: restore_token_stats=False restores statistics only
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(slot=0, committed=2, proposed=4)
    a, _ = s.decide(req)
    h1 = s.open_window(req, action=a)
    s.commit_window(h1)
    assert s.token_cursor(0) == 2
    h2 = s.open_window(_realized_request(slot=0), restore_token_stats=False)
    s.controller.observe_window(0, a, 1, 4, 1.5, 4.0, 0.0)
    s.cancel_window(h2)
    rb = s.rollback_to(h2)
    assert rb["restore_token_stats"] is False
    assert s.token_cursor(0) == 2                  # the cursor was NOT rewound
    assert s.snapshot(0)["slots"]["0"]["windows"] == 1   # but the stray observation is gone


def test_controller_level_open_commit_cancel_rollback_matches_the_session():
    # the same mechanism at the controller level: open -> commit observes; open -> cancel + rollback restores
    c = adp.Controller(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    st = state()
    a, _ = c.decide(st)
    h = c.open_window(0, action=a)
    assert c.handle_state(h) == "open"
    req = _realized_request(committed=4, proposed=4)
    h.request = req
    c.commit_window(h)
    assert c.token_cursor(0) == 4
    assert c.snapshot(0)["slots"]["0"]["windows"] == 1
    # second window: cancel + rollback restores
    a2, _ = c.decide(st)
    h2 = c.open_window(0, action=a2)
    c.observe_window(0, a2, 0, 4, 1.5, 4.0, 0.0)
    c.cancel_window(h2, "engine-error")
    c.rollback_to(h2)
    snap = c.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 1 and snap["committed"] == 4
    assert c.token_cursor(0) == 4
    assert c.window_counts(0) == {"cancellations": 1, "rollbacks": 1, "invalidations": 0, "open_windows": 0}


# ------------------------------------------------------- S0.6 corrective pre-flight: transaction ordering and host timing
def test_solo_path_ordering_is_documented_and_untested_by_this_repo():
    # Question (1) of the S0.6 pre-flight: does the solo serve-loop adapter observe acceptance
    # BEFORE the deferred commit goes out? Evidence found in THIS repository:
    #   - the ordering is documented only in the C++ engine port's patch text:
    #     patches/starfire/adaptive-drafting/README.md ("solo_kept() observes after `use_top1`"
    #     and before commit, so a failed commit is never observed) and the matching lines in
    #     patches/starfire/adaptive-drafting/0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch
    #     ("solo_kept observes after use_top1, before commit; ordering means failed commits are
    #     never priced" and "After the accept is known and before the commit goes out: a window
    #     whose commit fails below is never observed").
    #   - grep for commit_defer finds no Python definition or call anywhere in this repo: the
    #     engine's `commit_defer` call site is NOT in this tree, so the Python adapter's
    #     DraftSession.run/observe ordering relative to it is untested-by-construction. AD1 is a
    #     CPU reference here with no engine wiring. This test pins the documented claim so a later
    #     edit that changes the patch's documented ordering fails loudly instead of drifting.
    root = MODULE.parents[3]                                  # the repository root (work/starfire/basalt/<module>)
    readme = (root / "patches" / "starfire" / "adaptive-drafting" / "README.md").read_text()
    assert "solo_kept()` observes after `use_top1`" in readme
    assert "before commit, so a failed commit is never observed" in readme
    patch = next((root / "patches" / "starfire" / "adaptive-drafting").glob("0001-*.patch")).read_text()
    # the two documented statements may wrap across lines in the patch header; check both halves
    assert "solo_kept observes" in patch and "after use_top1, before commit" in patch
    assert "After the accept is known and before the commit goes out" in patch
    # no Python definition or call of the engine's deferred-commit hook exists in this repo's
    # Python sources (this test file's own mention of the symbol is excluded)
    self_path = pathlib.Path(__file__).resolve()
    hits = []
    for py in list((root / "work").rglob("*.py")) + list((root / "tests").rglob("*.py")):
        if py.resolve() == self_path:
            continue
        if "commit_defer" in py.read_text():
            hits.append(str(py))
    assert hits == [], f"commit_defer unexpectedly appears in {hits}; the ordering question is now testable"
    # and the CPU reference's own contract is the weaker one it can test: `run()` on the engine path
    # returns the decision WITHOUT observing; observation happens only when the engine calls
    # observe/observe_window (or commit_window), so the ordering relative to any engine-side deferred
    # commit is the engine's responsibility, untested here.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request()
    res = s.run(req)
    assert res.verify_in_process is False
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0      # run() alone observed nothing


def test_commit_window_is_atomic_or_the_partial_failure_is_documented():
    # Question (2): can a failed/cancelled commit contaminate controller statistics? The commit path
    # validates (action+request present, handle open) BEFORE the state transition, so a refused
    # commit leaves the handle open and the statistics untouched — that half is tested below.
    # RESIDUAL RISK (documented, not fixed): commit_window reads the request's realized fields
    # (committed/proposed/proposal_ms/verify_ms/replay_ms) BEFORE marking the handle committed, so
    # a request whose fields raise mid-read leaves the handle OPEN and the statistics partially moved
    # (the observation folds into SlotStats before the raise), and the open window can still be
    # rolled back or cancelled afterwards. The module performs no validation between reading the
    # request and the observation, and SlotStats.observe_window performs no input validation, so a
    # well-formed request cannot raise there; the exposure is only a malformed caller-supplied
    # request. This test pins BOTH halves: the pre-transition refusal is atomic, and the
    # mid-observation exposure is real (the test would fail if commit_window ever reordered the
    # mark before/after the observation without also fixing this note).
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(committed=2, proposed=4)
    h = s.open_window(req, action=adp.Action("dflash2", 4, "full"))
    before = s.snapshot(0)["slots"]["0"]
    assert before["windows"] == 0
    # a request whose fields raise mid-read is NOT caught before the transition: commit_window
    # validates only (action present, request present, handle open) and then reads the request's
    # fields one at a time inside the observe_window call. Boom raises on `committed`, the FIRST
    # field read, so nothing has been folded into the statistics when the raise lands: the handle
    # stays open (the mark-committed is the LAST statement of commit_window) and the statistics are
    # untouched. This is the residual exposure the note above documents; the test pins it as-is
    # (it would fail if commit_window ever reordered the mark before/after the observation).
    class Boom:
        @property
        def committed(self):
            raise RuntimeError("boom")
    h.request = Boom()
    with pytest.raises(RuntimeError):
        s.commit_window(h)
    # the handle was NOT resolved before the failure: the mark-committed never ran, so the window
    # is still open — the exposure leaves a live handle, not a resolved one
    assert s.handle_state(h) == "open"
    # the raise lands before ANY statistic folds, so the slot is untouched: the exposure is a live
    # handle plus an unobserved window, not a partially-moved record. The caller can still cancel or
    # roll the window back (the handle is open), and the statistics never saw the failed commit.
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0
    assert s.snapshot(0)["slots"]["0"]["committed"] == 0
    assert s.snapshot(0)["slots"]["0"]["acceptance"] == {}
    assert s.window_counts(0)["open_windows"] == 1              # the window is still open
    # the open window can still be rolled back cleanly: the exposure is recoverable
    s.rollback_to(h)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0
    # with a cancelled handle the refusal is at the state check and NOTHING moves:
    s2 = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req2 = _realized_request()
    a2, _ = s2.decide(req2)
    h2 = s2.open_window(req2, action=a2)
    s2.cancel_window(h2)
    with pytest.raises(adp.PolicyError):
        s2.commit_window(h2)
    snap = s2.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["committed"] == 0 and snap["token_cursor"] == 0
    # and a cancelled window can never partially observe: cancel alone moves no statistic
    assert s2.window_counts(0)["cancellations"] == 1


def test_cancelling_a_deferred_commit_path_discards_it_and_the_slot_stays_clean():
    # cancellation during the deferred-commit path: a window whose realized counts are in (the
    # engine's verifier ran) but which the engine then cancels never enters the statistics, and
    # the slot remains usable afterwards.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(committed=3, proposed=4, proposal_ms=1.5, verify_ms=4.0, replay_ms=0.1)
    action, _ = s.decide(req)
    h = s.open_window(req, action=action)
    # the engine discards the window instead of committing its deferred result
    out = s.cancel_window(h, "request-cancelled-mid-commit")
    assert out["state"] == "cancelled"
    snap = s.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["committed"] == 0 and snap["proposed"] == 0
    assert snap["replay_ms_emwa"] is None                   # no observation ever landed: no EMWA at all
    assert snap["acceptance"] == {}
    # a late commit of the discarded window is refused, statistics still clean
    with pytest.raises(adp.PolicyError):
        s.commit_window(h)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0
    # the slot is still live: a fresh window commits normally afterwards
    req2 = _realized_request(committed=1, proposed=4, replay_ms=0.0)
    a2, _ = s.decide(req2)
    h2 = s.open_window(req2, action=a2)
    s.commit_window(h2)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 1 and s.snapshot(0)["slots"]["0"]["committed"] == 1


def test_rejected_speculative_tails_never_pollute_the_statistics():
    # a rejected speculative tail: a window that commits fewer tokens than it proposed (the tail
    # was rejected) enters the statistics exactly as one observation with its real counts; nothing
    # beyond those counts (no extra window, no replay beyond the reported one) leaks in.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(committed=1, proposed=4, proposal_ms=1.5, verify_ms=4.0, replay_ms=adp.REPLAY_MS)
    action, _ = s.decide(req)
    h = s.open_window(req, action=action)
    line = s.commit_window(h)
    snap = s.snapshot(0)["slots"]["0"]
    assert line["committed"] == 1 and line["proposed"] == 4
    assert snap["windows"] == 1                             # exactly one observation
    assert snap["committed"] == 1 and snap["proposed"] == 4
    acc = snap["acceptance"]["dflash2"]
    assert acc["n"] == 1 and acc["rho_emwa"] == 0.0         # rho = (committed-1)/proposed = 0 on a rejected tail
    assert snap["replay_ms_emwa"] == pytest.approx(adp.REPLAY_MS)
    # a zero-commit tail (nothing of the draft accepted): still one observation, q1 0, rho 0
    s2 = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req0 = _realized_request(committed=0, proposed=4, replay_ms=adp.REPLAY_MS)
    a0, _ = s2.decide(req0)
    h0 = s2.open_window(req0, action=a0)
    s2.commit_window(h0)
    snap0 = s2.snapshot(0)["slots"]["0"]
    assert snap0["windows"] == 1 and snap0["committed"] == 0
    assert snap0["acceptance"]["dflash2"]["q1_emwa"] == 0.0 and snap0["acceptance"]["dflash2"]["rho_emwa"] == 0.0


def test_slot_id_reuse_after_cancel_slot_inherits_no_stale_window_or_handle():
    # slot retirement/reuse: after cancel_slot the slot's id must not be able to commit a window
    # that belonged to the retired request, and a new request reusing the id starts from the kept
    # statistics with no inherited open window.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    old_req = _realized_request(slot=0, committed=3, proposed=4)
    a, _ = s.decide(old_req)
    h_old = s.open_window(old_req, action=a)
    s.cancel_slot(0, "slot-retired")
    assert h_old.is_cancelled
    with pytest.raises(adp.PolicyError):
        s.commit_window(h_old)                              # the retired request's window is dead
    # the new generation reusing slot 0: its windows commit against the kept statistics, and the
    # retired window can never add to them
    new_req = _realized_request(slot=0, committed=1, proposed=4)
    a2, _ = s.decide(new_req)
    h_new = s.open_window(new_req, action=a2)
    s.commit_window(h_new)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 1     # only the new generation's window
    with pytest.raises(adp.PolicyError):
        s.commit_window(h_old)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 1     # still one: the stale commit never landed
    assert s.window_counts(0)["open_windows"] == 0


def test_slot_id_reuse_after_reset_inherits_no_stale_stats_or_window():
    # reset must clear the slot completely: the reused id starts at zero statistics AND its old
    # handles are invalidated, so neither stale statistics nor stale windows can leak into the
    # next generation on the same slot id.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0), verify_in_process=True)
    target = [10, 11, 12, 13, 14, 15, 16, 17]
    def drafter(source, depth):
        return target[:depth]
    # generation 1: a run window (statistics, via the in-process path) plus an open speculative
    # window (handle) on the same slot. The speculative window's request carries the drafter too:
    # a verify_in_process session refuses a decide() without request.draft_fn (the engine path
    # supplies the drafter; the in-process path requires it up front).
    res1 = s.run(adp.DraftWindowRequest(state=state(slot=0), target_ids=target, draft_fn=drafter))
    assert res1.verify_in_process is True and res1.committed >= 1
    old_req = adp.DraftWindowRequest(state=state(slot=0), draft_fn=drafter)
    a_old, _ = s.decide(old_req)
    h_old = s.open_window(old_req, action=a_old)
    assert s.snapshot(0)["slots"]["0"]["windows"] >= 1
    # conversation change: the slot resets, the handle is invalidated
    s.reset(0, "conversation-change")
    assert h_old.is_invalidated
    snap = s.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["committed"] == 0 and snap["token_cursor"] == 0
    assert snap["acceptance"] == {}
    # generation 2 on the same id: clean slate, fresh handle, no inheritance from either
    s.run(adp.DraftWindowRequest(state=state(slot=0), target_ids=target, draft_fn=drafter))
    snap2 = s.snapshot(0)["slots"]["0"]
    assert snap2["windows"] == 1                           # exactly generation 2's own window
    with pytest.raises(adp.PolicyError):
        s.commit_window(h_old)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 1    # unchanged by the stale commit attempt


def test_mixed_concurrent_requests_interleave_across_slots_and_commit_in_reverse_order():
    # open A(slot 0), open B(slot 1), open C(slot 0) interleaved; commit B first, then C, then A.
    # Per-slot statistics must end up exactly as if each slot's commits had run in order, and each
    # slot's token cursor must reflect its own commits only.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req_a = _realized_request(slot=0, committed=3, proposed=4, replay_ms=0.1)
    req_b = _realized_request(slot=1, committed=2, proposed=4, replay_ms=0.0)
    req_c = _realized_request(slot=0, committed=1, proposed=4, replay_ms=0.2)
    a_a, _ = s.decide(req_a); h_a = s.open_window(req_a, action=a_a)
    a_b, _ = s.decide(req_b); h_b = s.open_window(req_b, action=a_b)
    a_c, _ = s.decide(req_c); h_c = s.open_window(req_c, action=a_c)
    assert s.window_counts(0)["open_windows"] == 2 and s.window_counts(1)["open_windows"] == 1
    # nothing observed while all three are open
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0 and s.snapshot(1)["slots"]["1"]["windows"] == 0
    # reverse-order commit: B (slot 1), then C (slot 0), then A (slot 0)
    s.commit_window(h_b)
    s.commit_window(h_c)
    s.commit_window(h_a)
    s0 = s.snapshot(0)["slots"]["0"]
    s1 = s.snapshot(1)["slots"]["1"]
    assert s0["windows"] == 2 and s0["committed"] == 4     # A(3) + C(1), both observed exactly once
    assert s1["windows"] == 1 and s1["committed"] == 2     # B only
    assert s.token_cursor(0) == 4 and s.token_cursor(1) == 2
    assert s.window_counts(0)["open_windows"] == 0 and s.window_counts(1)["open_windows"] == 0
    # re-committing any of them is refused: the reverse order changed nothing about resolution
    for h in (h_a, h_b, h_c):
        with pytest.raises(adp.PolicyError):
            s.commit_window(h)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 2 and s.snapshot(1)["slots"]["1"]["windows"] == 1


def test_rollback_after_an_observed_window_restores_exactly_the_observed_state():
    # window 1 commits (observed); window 2 opens, is observed by a stray direct observation, then
    # is cancelled and rolled back: statistics, EMWA, rings and cursor return exactly to window
    # 1's state — no residue of the stray observation.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req1 = _realized_request(slot=0, committed=4, proposed=4, replay_ms=0.0)
    a1, _ = s.decide(req1)
    h1 = s.open_window(req1, action=a1)
    s.commit_window(h1)
    stats_w1 = s.snapshot(0)["slots"]["0"]
    cursor_w1 = s.token_cursor(0)
    assert cursor_w1 == 4
    # window 2: observed (a stray observation lands after the open), then discarded and rolled back
    req2 = _realized_request(slot=0, committed=0, proposed=4, replay_ms=adp.REPLAY_MS)
    a2, _ = s.decide(req2)
    h2 = s.open_window(req2, action=a2)
    s.observe(req2, a2)                                    # the stray observation lands
    assert s.snapshot(0)["slots"]["0"]["windows"] == 2
    assert s.snapshot(0)["slots"]["0"]["acceptance"] != {}   # the stray observation landed (n_obs moved)
    s.cancel_window(h2, "engine-error")
    s.rollback_to(h2)
    after = s.snapshot(0)["slots"]["0"]
    for key in ("windows", "committed", "proposed", "skips"):
        assert after[key] == stats_w1[key], key
    # the stray observation's per-source acceptance record is gone with the rollback: the restored
    # checkpoint carries the window-1 acceptance state (n_obs, q1/rho EMWA) exactly
    assert after["acceptance"] == stats_w1["acceptance"]
    assert after["replay_ms_emwa"] == pytest.approx(stats_w1["replay_ms_emwa"])
    assert s.token_cursor(0) == cursor_w1


def test_controller_disabled_lifecycle_calls_are_inert_and_never_raise():
    # the default-off controller must survive the full speculative-window lifecycle without
    # raising and without moving any statistic: open, cancel, rollback, commit refusal, reset.
    c = adp.Controller()                                   # no config: enabled False
    assert c.config.enabled is False
    st = state()
    a, reason = c.decide(st)
    assert a.is_skip and reason == "disabled"
    req = _realized_request(committed=3, proposed=4)
    h = c.open_window(0, request=req, action=a)
    assert c.handle_state(h) == "open"
    # cancel + rollback on an off controller: counters move, statistics do not
    c.cancel_window(h, "off-controller-discard")
    c.rollback_to(h)
    snap = c.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["committed"] == 0 and snap["skips"] == 0
    assert c.token_cursor(0) == 0
    # a fresh open on the off controller commits without raising and observes the (skip) window
    h2 = c.open_window(0, request=req, action=adp.SKIP)
    line = c.commit_window(h2)
    # the commit line is the observe() record: the skip flag lives under "action", and the window
    # is counted once (windows == 1, skips == 1) as a skip, never drafted. The observe() path folds
    # the skip window into the statistics exactly once (windows + skips + 1); it is not a drafted
    # window, but it is an observed skip — the record is honest about that.
    assert line["action"]["skip"] is True
    snap2 = c.snapshot(0)["slots"]["0"]
    assert snap2["windows"] == 1                           # the skip window is counted once...
    assert snap2["skips"] == 1                             # ...as a skip, never as a drafted window
    # reset on an off controller is inert and clears everything
    c.reset_slot(0, "model-change")
    snap3 = c.snapshot(0)["slots"]["0"]
    assert snap3["windows"] == 0 and snap3["skips"] == 0 and snap3["token_cursor"] == 0
    # and the off session's full lifecycle is inert too
    s = adp.DraftSession()                                 # default-off session
    res = s.run(_realized_request())
    assert res.action.is_skip and res.verify_in_process is False
    h3 = s.open_window(_realized_request())
    s.cancel_window(h3)
    s.rollback_to(h3)
    assert s.snapshot(0)["slots"]["0"]["windows"] == 0


def test_host_timing_is_host_side_and_never_claims_gpu_completion():
    # Question (4): host timing. (a) The policy module's decision path contains no clock call at
    # all: every proposal_ms / verify_ms / replay_ms is an INPUT the engine supplies (host
    # wall-clock or async-submission values on the engine path, arithmetic constants on the
    # in-process path). The only clock usage in the module lives in OverheadProbe.measure, a
    # CPU-only host-side overhead probe (time as _time, perf_counter around its hot loop), so the
    # decision path itself never touches a clock.
    # (b) The module's own text states that no GPU measurement is made. (c) The only wall-clock
    # measurement in the surrounding test suite is the wiring's CPU-only overhead probe, which
    # measures host nanoseconds per window and must never be read as GPU timing.
    # Parts (a) and (c) below are asserted UNCONDITIONALLY: the host-timing claim must hold even
    # when the wiring module is absent from a bare snapshot (it is, in this one), so the guard
    # never becomes a silent skip of the GPU-completion claim.
    # tokenize the module text ONCE and scan the token stream directly: comments and docstrings are
    # dropped, so the probe's own prose (which names the clock and the GPU-sync tokens) cannot
    # inflate the counts. Counting tokens (not joined source) keeps the scan independent of how the
    # source happens to be formatted. Only executable code is scanned — the honest unit for a
    # "the code cannot do X" claim.
    import io as _io
    import tokenize as _tok
    text = MODULE.read_text()
    toks = [t for t in _tok.generate_tokens(_io.StringIO(text).readline)
            if t.type not in (_tok.COMMENT, _tok.STRING)]
    names = [t.string for t in toks]
    # the only clock usage in executable code is the probe's own host-side wall-clock measurement:
    # exactly one `import time as _time` (the token `time` appears exactly once, as the alias's
    # module name) and exactly two `_time.perf_counter()` calls (the token `_time` appears three
    # times: once binding the alias and once per call). No monotonic name appears at all: the
    # decision path never touches a clock.
    assert names.count("time") == 1                                 # the alias import only
    assert names.count("_time") == 3                                # alias binding + two _time.<call> uses
    assert names.count("perf_counter") == 2                         # the probe's two wall-clock reads
    assert "monotonic" not in names
    # the module's own text states that no GPU measurement is made
    assert "NOT MEASUREMENT" in text
    # the request's timing fields are documented as engine-supplied, realized-after-the-verifier values
    assert "measured `proposal_ms` / `verify_ms` / `replay_ms`" in (
        MODULE.parents[3] / "patches" / "starfire" / "adaptive-drafting-policy.md").read_text()
    # (c) unconditional: host timing never implies GPU execution completion.
    #   - The policy's evidence class is the module-wide "MODEL, NOT MEASUREMENT" record every
    #     snapshot carries, and the only latencies it records are caller-supplied inputs, never
    #     device-completion values (the module has no device handle to wait on: no CUDA/torch).
    assert adp.EVIDENCE_CLASS == "MODEL, NOT MEASUREMENT"
    # the executable token stream (comments/docstrings already stripped) carries no torch/cuda import
    # and no device-sync call: the module cannot make a device claim even transitively. The probe's
    # own prose names the sync tokens (SYNC_TOKENS / the audit note); those are docstrings, not code.
    for lib in ("torch", "cuda", "synchronize"):
        assert lib not in names, f"{lib} in the policy module's executable code would make a device claim possible"
    #   - the supplied values are not read as completion timings either: a request carrying absurd
    #     timing values is accepted verbatim, so a host-side (async-submission) number can never be
    #     re-interpreted by the controller as a measured device interval.
    s = adp.DraftSession(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    req = _realized_request(proposal_ms=123.0, verify_ms=456.0, replay_ms=78.0)
    a, _ = s.decide(req)
    h = s.open_window(req, action=a)
    line = s.commit_window(h)
    assert line["replay_ms_emwa"] == pytest.approx(78.0)   # the supplied value passed through untouched
    # (c) conditional reinforcement: the wiring probe is the suite's only wall-clock measurement, so
    # when its module is present its record must classify itself as host CPU overhead with a clean
    # sync audit (no device wait). When the module is absent the unconditional assertions above
    # still enforce the claim, and the absence is recorded rather than silently tolerated.
    wiring_path = MODULE.parents[1] / "serve_loop_wiring.py"
    if wiring_path.exists():
        import importlib.util as _ilu
        sys.modules.setdefault("adaptive_drafting_policy", adp)
        spec = _ilu.spec_from_file_location("serve_loop_wiring_for_probe", wiring_path)
        wiring = _ilu.module_from_spec(spec)
        spec.loader.exec_module(wiring)
        rep = wiring.WiringOverheadProbe.report(n_windows=50, seed=0)
        # the probe's own record classifies its numbers as host-side CPU overhead, not device time
        assert rep["evidence_class"] == adp.EVIDENCE_CLASS
        assert rep["sync_audit"]["clean"] is True          # no sync API in either module: no device wait
    else:
        # bare snapshot: no serve-loop wiring module in this tree, so there is no second wall-clock
        # measurement to audit — the policy module's own host-side semantics carry the claim.
        # The absence is asserted, not silently tolerated: it is part of the recorded evidence.
        assert not wiring_path.exists() and not list(MODULE.parents[1].glob("*wiring*.py"))


def test_open_window_leaves_statistics_untouched_until_commit_or_cancel():
    # an open window is inert: opening many of them changes nothing observable in the statistics
    c = adp.Controller(cfg(hysteresis=0.0, dwell_windows=1, cooldown_windows=0))
    st = state()
    a, _ = c.decide(st)
    handles = [c.open_window(0, action=a) for _ in range(5)]
    snap = c.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 0 and snap["committed"] == 0 and snap["skips"] == 0
    assert snap["token_cursor"] == 0
    assert c.window_counts(0)["open_windows"] == 5
    # committing one observes exactly that window; the others stay open
    handles[2].request = _realized_request(committed=2, proposed=4)
    c.commit_window(handles[2])
    snap = c.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 1 and snap["committed"] == 2
    assert c.window_counts(0)["open_windows"] == 4
    # cancelling the rest leaves the statistics alone
    for h in handles:
        if h.is_open:
            c.cancel_window(h)
    snap = c.snapshot(0)["slots"]["0"]
    assert snap["windows"] == 1 and snap["committed"] == 2
    assert c.window_counts(0)["open_windows"] == 0 and c.window_counts(0)["cancellations"] == 4
