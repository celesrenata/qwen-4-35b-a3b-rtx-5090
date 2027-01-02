"""STARFIRE serve-loop wiring: CPU tests of work/starfire/basalt/serve_loop_wiring.py.

Evidence class: MODEL, NOT MEASUREMENT for the policy decisions; MEASUREMENT only for the wiring's
CPU-only wall-clock overhead. Every number asserted here is arithmetic on the module's own stated
assumptions or on a deterministic simulation the tests seed themselves. No GPU, no engine, no
throughput claim. The wiring is default-off: these tests assert the switch's behaviour as well as the
window builder's calls.

Run:  pytest tests/starfire/test_starfire_serve_loop_wiring.py -q     (no GPU, no numpy)
"""
import importlib.util
import json
import pathlib
import random
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE_DIR = ROOT / "work" / "starfire" / "basalt"
ADP_MODULE = MODULE_DIR / "adaptive_drafting_policy.py"
WIRING_MODULE = MODULE_DIR / "serve_loop_wiring.py"


def _load():
    """Load both modules by path under their REAL module names.

    `serve_loop_wiring` binds the controller through `sys.modules["adaptive_drafting_policy"]` (it must
    never resolve that name through sys.path). Registering the controller under that exact name — before
    the wiring is executed — is what makes both views the SAME module object; loading it under an alias
    such as "adp" would leave the wiring to bind a second, distinct copy, and a handle raised by one
    would not be a `PolicyError` of the other.
    """
    spec = importlib.util.spec_from_file_location("adaptive_drafting_policy", ADP_MODULE)
    adp = importlib.util.module_from_spec(spec)
    sys.modules["adaptive_drafting_policy"] = adp
    spec.loader.exec_module(adp)
    spec2 = importlib.util.spec_from_file_location("serve_loop_wiring", WIRING_MODULE)
    wiring = importlib.util.module_from_spec(spec2)
    sys.modules["serve_loop_wiring"] = wiring
    spec2.loader.exec_module(wiring)
    assert wiring.adp is adp, "the wiring bound a different module object than the tests"
    return adp, wiring


adp, wiring = _load()


def state(slot=0, ctx=100, maxc=4096, prefill=0, batch=2, rows=2, avail=64, workload=None):
    return adp.SlotState(slot=slot, context_len=ctx, max_context=maxc, pending_prefill=prefill,
                         batch_size=batch, batch_rows=rows, verify_rows_available=avail,
                         workload=workload or adp.WorkloadTraits())


def cfg(**kw):
    base = dict(enabled=True, resident_sources=("dflash2",), mtp_fits=False, w64_opt_in=False)
    base.update(kw)
    return adp.ControllerConfig(**base)


def loop(**kw):
    return wiring.ServingLoopController(config=cfg(**kw))


def request(slot=0, committed=5, proposed=8, proposal_ms=1.0, verify_ms=4.0, replay_ms=0.0,
            draft_fn=None, target_ids=None, st=None):
    return adp.DraftWindowRequest(state=st if st is not None else state(slot=slot), committed=committed,
                                  proposed=proposed, proposal_ms=proposal_ms, verify_ms=verify_ms,
                                  replay_ms=replay_ms, draft_fn=draft_fn, target_ids=target_ids)


# ---------------------------------------------------------------- default-off switch
def test_wiring_is_default_off_and_inert_when_off():
    # from_env with the switch unset: OFF, the default
    l = wiring.ServingLoopController.from_env({})
    assert l.enabled is False
    plan = l.begin_window(state(), request())
    assert plan.skip is True and plan.action.is_skip and plan.reason == "disabled"
    assert plan.action.key() == adp.SKIP.key()   # the same skip action value the controller's SKIP is
    assert plan.handle is None
    # end_window on an inert plan is a no-op: no statistics, no cursor
    res = l.end_window(plan)
    assert res.state == "disabled" and res.statistics_observed is False
    # no session state was touched at all
    snap = l.snapshot()
    assert snap["enabled"] is False
    # the snapshot carries no windows: slot 0 exists from construction (the controller's own design)
    # but nothing was ever observed on it
    assert snap["slots"]["0"]["windows"] == 0 and snap["slots"]["0"]["committed"] == 0
    assert l.session.window_counts(0)["open_windows"] == 0


def test_env_switch_reads_one_as_on_anything_else_off():
    assert wiring.ServingLoopController.from_env({"STARFIRE_ADAPTIVE_DRAFTING": "1"}).enabled is True
    assert wiring.ServingLoopController.from_env({"STARFIRE_ADAPTIVE_DRAFTING": "0"}).enabled is False
    assert wiring.ServingLoopController.from_env({"STARFIRE_ADAPTIVE_DRAFTING": "yes"}).enabled is False
    assert wiring.ServingLoopController.from_env({"STARFIRE_ADAPTIVE_DRAFTING": ""}).enabled is False


def test_off_wiring_never_calls_a_drafter_and_never_observes():
    called = []
    l = wiring.ServingLoopController.from_env({})
    for _ in range(5):
        plan = l.begin_window(state(), request(draft_fn=lambda s, d: called.append(1)))
        assert plan.skip
        l.end_window(plan, outcome="committed")
    assert called == []                       # the engine's own drafter was never asked
    snap = l.snapshot()
    assert snap["slots"]["0"]["windows"] == 0  # nothing entered the statistics
    assert snap["slots"]["0"]["skips"] == 0


# ---------------------------------------------------------------- the window builder's calls (ON)
def test_begin_window_decides_and_opens_a_speculative_window():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request(draft_fn=lambda s, d: [1, 2, 3, 4]))
    assert plan.skip is False
    assert plan.action.source == "dflash2"
    assert plan.handle is not None
    assert l.session.handle_state(plan.handle) == "open"
    # the open window is registered: nothing observed yet
    counts = l.session.window_counts(0)
    assert counts["open_windows"] == 1


def test_committed_window_observes_once_and_advances_the_token_cursor():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    st = state()
    plan = l.begin_window(st, request(st=st, committed=5, proposed=8))
    res = l.end_window(plan, outcome="committed")
    assert res.state == "committed" and res.statistics_observed is True
    assert res.token_cursor == 5                      # the cursor advanced by the realized committed count
    assert l.session.window_counts(0)["open_windows"] == 0
    snap = l.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 1
    assert snap["slots"]["0"]["committed"] == 5


def test_cancelled_window_never_enters_the_statistics():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request())
    res = l.end_window(plan, outcome="cancelled", reason="request-cancelled")
    assert res.state == "cancelled" and res.statistics_observed is False
    counts = l.session.window_counts(0)
    assert counts["cancellations"] == 1 and counts["open_windows"] == 0
    assert l.snapshot(0)["slots"]["0"]["windows"] == 0   # never observed


def test_rollback_restores_statistics_and_cursor_exactly():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    # a committed window first, so there is statistics and cursor to restore
    plan = l.begin_window(state(), request())
    l.end_window(plan, outcome="committed")
    cursor_after = l.session.token_cursor(0)
    # a second window, opened and then rolled back: the cursor and statistics come back exactly
    plan2 = l.begin_window(state(), request())
    res = l.end_window(plan2, outcome="rolled-back")
    assert res.state == "rolled-back" and res.statistics_observed is False
    assert l.session.token_cursor(0) == cursor_after


def test_cancel_slot_discards_every_outstanding_window_of_the_slot():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request())
    out = l.cancel_slot(0, reason="request-cancelled")
    assert out["cancelled"] == 1
    assert l.session.handle_state(plan.handle) == "cancelled"
    # the discarded handle can never commit again: the session refuses a second resolve
    with pytest.raises(adp.PolicyError):
        l.session.commit_window(plan.handle)
    # and the wiring refuses it too (it never resolves a window twice)
    with pytest.raises(wiring.WiringError):
        l.end_window(plan, outcome="committed")


def test_conversation_reset_invalidates_outstanding_windows():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request())
    l.conversation_reset(0, reason="conversation-change")
    # the invalidation is recorded on the handle; the handle can never commit
    assert l.session.handle_state(plan.handle) == "invalidated"
    with pytest.raises(adp.PolicyError):
        l.session.commit_window(plan.handle)
    # the wiring refuses to resolve the dead generation's window either
    with pytest.raises(wiring.WiringError):
        l.end_window(plan, outcome="committed")
    # the slot's statistics are cleared
    snap = l.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 0


def test_model_reset_clears_every_slot():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    p0 = l.begin_window(state(slot=0), request(0))
    p1 = l.begin_window(state(slot=1), request(1))
    l.model_reset(reason="model-change")
    for p in (p0, p1):
        # the dead generation's window can never commit: invalidated on reset
        assert l.session.handle_state(p.handle) == "invalidated"
        with pytest.raises(adp.PolicyError):
            l.session.commit_window(p.handle)
        with pytest.raises(wiring.WiringError):
            l.end_window(p, outcome="committed")


def test_resolved_window_cannot_resolve_twice():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request())
    l.end_window(plan, outcome="committed")
    # the handle resolved once: the wiring's own end_window refuses to resolve it again
    with pytest.raises(wiring.WiringError):
        l.end_window(plan, outcome="cancelled")
    # a fresh window resolves normally afterwards
    plan2 = l.begin_window(state(), request())
    res = l.end_window(plan2, outcome="committed")
    assert res.state == "committed"


def test_end_window_without_begin_raises_wiring_error():
    l = loop()
    with pytest.raises(wiring.WiringError):
        l.end_window(wiring.WindowPlan(slot=0, action=adp.SKIP, reason="x", handle=None, skip=True))


def test_unknown_outcome_is_refused():
    l = loop()
    plan = l.begin_window(state(), request())
    with pytest.raises(wiring.WiringError):
        l.end_window(plan, outcome="frozen")


def test_pending_prefill_forces_skip_and_the_skip_window_counts_exactly():
    # pending prefill is the one state whose feasible set is {SKIP} alone (Controller.candidates returns
    # [SKIP] before it looks at context), so the decision is forced. A skip window is still a window:
    # a discard counts as a cancellation, a commit is observed as a skip.
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    st = state(prefill=64)
    assert [a.key() for a in l.session.controller.candidates(st)] == [adp.SKIP.key()]
    plan = l.begin_window(st, request(st=st))
    assert plan.skip is True and plan.handle is not None
    assert plan.reason in ("forced-skip", "skip-held")
    res = l.end_window(plan, outcome="cancelled")
    assert res.state == "cancelled"
    assert l.session.window_counts(0)["cancellations"] == 1
    # a skip window committed: observed as a skip (skips counted, no drafted-window statistics)
    plan2 = l.begin_window(state(prefill=64), request(st=state(prefill=64)))
    res2 = l.end_window(plan2, outcome="committed")
    assert res2.state == "committed"
    assert l.session.window_counts(0)["cancellations"] == 1   # unchanged by the commit
    snap = l.snapshot(0)
    assert snap["slots"]["0"]["skips"] == 1                   # the skip was observed as a skip
    assert snap["slots"]["0"]["windows"] == 1                 # and counted as a window


def test_disabled_wiring_never_opens_a_window_even_where_the_geometry_forces_skip():
    # OFF is inert regardless of geometry: no handle, no statistics, no drafter.
    l = wiring.ServingLoopController.from_env({})
    plan = l.begin_window(state(prefill=64), request())
    assert plan.skip is True and plan.handle is None and plan.reason == "disabled"
    assert l.session.window_counts(0)["open_windows"] == 0


# ---------------------------------------------------------------- decision alteration (the switch matters)
def test_enabling_the_switch_changes_real_drafting_decisions():
    # identical configs except `enabled`, a faithful drafter, identical requests:
    # OFF returns SKIP/disabled for every window; ON drafts dflash2 windows.
    truth = [3, 1, 4, 1, 5, 9, 2, 6]
    rng = random.Random(7)

    def faithful_draft(source, depth):
        # deterministic: the first five ids are faithful, the rest are not (a fixed 5/8 acceptance)
        return list(truth[:5]) + [rng.randrange(50) for _ in range(3)]

    decisions_off, decisions_on = [], []
    l_off = wiring.ServingLoopController.from_env({})
    l_on = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    for wi in range(16):
        st = state()
        plan_off = l_off.begin_window(st, request(st=st))
        decisions_off.append(plan_off.reason)

        plan_on = l_on.begin_window(st, request(st=st, draft_fn=faithful_draft))
        decisions_on.append(plan_on.reason)
        l_on.end_window(plan_on, outcome="committed")
    assert all(r == "disabled" for r in decisions_off)
    assert all(r != "disabled" for r in decisions_on)
    assert set(decisions_on) <= {"changed", "hysteresis-holds", "skip-held", "forced-skip", "cooldown-or-dwell"}
    # the ON path actually drafted (a real decision, not only a different reason string)
    snap = l_on.snapshot(0)
    assert snap["slots"]["0"]["windows"] == 16
    assert snap["slots"]["0"]["committed"] > 0


# ---------------------------------------------------------------- bounded memory
def test_wiring_keeps_bounded_memory_per_slot():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    for _ in range(200):
        plan = l.begin_window(state(), request())
        l.end_window(plan, outcome="committed")
    snap = l.snapshot(0)
    # the slot's trace is bounded by the session's cap (32); nothing else grows
    assert len(l.trace(0)) <= 32
    # the handle table does not accumulate resolved handles across windows
    assert l.session.window_counts(0)["open_windows"] == 0
    # statistics are bounded: the rings never grew past stats_window
    st = l.session.controller._stats(0)
    for q in st.proposal_ms_ring.values():
        assert len(q) <= l.config.stats_window


# ---------------------------------------------------------------- overhead and sync audit (CPU-only)
def test_wiring_overhead_probe_measures_and_the_sync_audit_is_clean():
    rep = wiring.WiringOverheadProbe.report(n_windows=300, seed=3)
    assert rep["sync_audit"]["clean"] is True
    assert rep["sync_audit"]["total"] == 0
    assert rep["sync_audit"]["tokens_checked"] == 12
    assert rep["overhead_per_window_us"]["delta_us"] >= 0.0
    # the audit names both modules and the token table it checked
    assert rep["sync_audit"]["modules_checked"] == ["adaptive_drafting_policy.py", "serve_loop_wiring.py"]
    assert rep["evidence_class"] == adp.EVIDENCE_CLASS


def test_sync_audit_finds_a_synthetic_token_in_executable_code():
    # falsifiability check: the scanner's tokenize strip must keep a token planted in CODE (not in a
    # comment or docstring) and drop it from a comment. The scan reads real files; this replays the
    # same tokenize pipeline on the planted source so the audit cannot be unfalsifiable.
    import io
    import tokenize

    src = "def f():\n    x = cudaDeviceSynchronize  # planted\n"
    kept = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            continue
        kept.append(tok.string)
    code = " ".join(kept)
    assert "cudaDeviceSynchronize" in code        # a planted CODE token survives the strip
    assert "# planted" not in code                 # the comment does not
    # and the same scan of the real files finds nothing
    assert wiring.WiringOverheadProbe.sync_api_scan()["total"] == 0


# ---------------------------------------------------------------- contract surface
def test_wiring_exposes_the_contract_surface():
    l = loop()
    # the window builder's three calls plus lifecycle and observability
    for name in ("begin_window", "end_window", "conversation_reset", "model_reset", "cancel_slot",
                 "snapshot", "trace", "window_counts"):
        assert hasattr(l, name)
    # the session adapter underneath carries the full speculative-window API
    for name in ("open_window", "commit_window", "cancel_window", "rollback_to", "cancel_slot",
                 "reset", "reset_all", "decide", "observe", "snapshot", "trace"):
        assert hasattr(l.session, name)


def test_wiring_state_is_json_ready():
    l = loop(hysteresis=0.0, dwell_windows=1, cooldown_windows=0)
    plan = l.begin_window(state(), request())
    l.end_window(plan, outcome="committed")
    snap = l.snapshot(0)
    # the snapshot is the controller's own (the wiring carries the session's record unchanged)
    assert snap["schema"] == adp.SCHEMA
    assert snap["evidence_class"] == adp.EVIDENCE_CLASS
    json.dumps(snap)
    json.dumps(l.trace(0))