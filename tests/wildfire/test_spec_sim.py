"""FEAT-004: property tests of the speculative-verification simulator against the SPECTRE identities (docs/SPECTRE_COUNTERS.md), and its text
fed through spectre_reconcile.reconcile and the spec_counters report, draft-log, DONE-line and /metrics parsers. The simulator is a model of
decode.cpp + patch 0004: these tests show the counter arithmetic is self-consistent, they measure nothing on an engine."""
import pathlib
import sys
from hypothesis import given, settings, strategies as st
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_counters as sc  # noqa: E402
import spec_sim as ss  # noqa: E402
import spectre_reconcile as sr  # noqa: E402
EOS = ss.EOS_IDS
def plain(n):
    """A target of n ordinary tokens (never an EOS id)."""
    return list(range(100, 100 + n))
def with_eos(n, at, eos=EOS[0]):
    t = plain(n)
    t[at] = eos
    return t
row = st.tuples(st.integers(1, 8), st.integers(0, 8), st.booleans())
@st.composite
def scenarios(draw):
    width = draw(st.integers(1, 8))
    n = draw(st.integers(1, 60))
    max_new = draw(st.integers(1, 50))
    eos_at = draw(st.one_of(st.none(), st.integers(0, 70)))
    eos = draw(st.sampled_from(EOS))
    target = plain(80)
    if eos_at is not None:
        target[eos_at] = eos
    sched = draw(st.lists(row, max_size=n))
    return target, sched, max_new, width, draw(st.booleans())
def run(sc_):
    target, sched, max_new, width, stop = sc_
    return ss.simulate(target, sched, max_new=max_new, spec_width=width, stop_eos=stop)
# ---------------------------------------------------------------- identities (properties over depths up to 8 and EOS positions)
@settings(max_examples=300, deadline=None)
@given(scenarios())
def test_committed_delivered_cut_identities(sc_):
    r = run(sc_)
    assert r.committed == r.rounds + r.drafts_accepted == sum(len(w.committed) for w in r.windows)
    assert r.delivered == r.committed - r.cut == sum(w.pushed for w in r.windows)
    assert r.cut == r.eos_cut + r.len_cut >= 0
    assert 1 <= r.delivered <= r.max_new
    assert all(w.T <= max(1, sc_[3]) and 0 <= w.accepted <= w.T - 1 for w in r.windows)
    assert sum(w.T - 1 for w in r.windows) == r.drafts_offered >= r.drafts_accepted
    assert r.windows[0].T == 1                                        # the first window is the width-1 window
    assert sum(r.window_hist().values()) == r.rounds and sum(r.accepted_hist().values()) == r.rounds
@settings(max_examples=300, deadline=None)
@given(scenarios())
def test_eos_is_delivered_once_and_last_and_nothing_follows_it(sc_):
    r = run(sc_)
    stop = sc_[4]
    ids = [i for i, t in enumerate(r.output) if t in EOS]
    if stop:
        assert len(ids) <= 1 and (not ids or ids[0] == len(r.output) - 1)
        assert (r.stop_cause == "eos") == bool(ids)
    else:
        assert r.eos_windows == 0 and r.eos_cut == 0              # fixed-length runs never stop on an EOS id
    assert r.output == sc_[0][: r.delivered]                        # the delivered tokens are the target's prefix, speculation or not
@settings(max_examples=300, deadline=None)
@given(scenarios())
def test_reconcile_agrees_with_the_simulator(sc_):
    r = run(sc_)
    stop = sc_[4]
    o = sr.reconcile(ss.render_report(r), max_new=r.max_new, stop_eos=stop, eos_ids=EOS)
    assert o["violations"] == []
    i = o["identity"]
    assert (i["committed"], i["rounds"], i["accepted"], i["delivered"], i["truncated"]) == (r.committed, r.rounds, r.drafts_accepted, r.delivered, r.cut)
    tc = o["truncation_cause"]
    assert (tc["eos_tokens_cut"], tc["maxnew_tokens_cut"], tc["eos_windows"]) == (r.eos_cut, r.len_cut, r.eos_windows)
    # without patch 0004's line the cause is inferred from --max-new and the last delivered id and must agree with the counters
    inf = sr.reconcile(ss.render_report(r, counters=False), max_new=r.max_new, stop_eos=stop, eos_ids=EOS)
    assert inf["violations"] == []
    assert inf["truncation_cause"]["cause"] == ("none" if r.cut == 0 else "eos" if r.eos_cut else "max-new")
@settings(max_examples=200, deadline=None)
@given(scenarios())
def test_report_counters_split_by_source(sc_):
    r = run(sc_)
    p = sc.parse_report(ss.render_report(r))
    c = sc.derive(p)
    assert c["violations"] == []
    lw, la, lo = r.lookup_stats()
    mw, ma, mo = r.drafter_stats()
    assert (p["spectre"]["lookup_windows"], p["spectre"]["lookup_accepted"], p["spectre"]["lookup_offered"]) == (lw, la, lo)
    assert (p["spectre"]["nonlookup_windows"], p["spectre"]["nonlookup_accepted"], p["spectre"]["nonlookup_offered"]) == (mw, ma, mo)
    assert c["proposals_drafter"] == r.drafts_offered - lo and c["accepted_drafter"] == r.drafts_accepted - la
    assert c["bonus_tokens"] == r.rounds and c["committed_engine"] == r.committed and c["delivered"] == r.delivered
    assert c["rejected"] == r.drafts_offered - r.drafts_accepted
    assert p["window_hist"] == r.window_hist() and sum(p["accepted_hist"].values()) == r.rounds
@settings(max_examples=200, deadline=None)
@given(st.lists(scenarios(), min_size=1, max_size=4))
def test_server_text_reconciles(runs):
    rs = [run(s) for s in runs]
    done = sc.parse_done_lines("".join(ss.render_done(r) for r in rs))
    d = sc.derive_done(done, verify_width_cap=8)
    assert d["violations"] == [] and d["unreconciled"] == []
    for row_, r in zip(d["per_request"], rs):
        assert (row_["generated"], row_["committed"], row_["undelivered"], row_["windows"]) == (r.delivered, r.committed, r.cut, r.rounds)
        assert row_["finish"] == ("stop" if r.stop_cause == "eos" else "length")
    log = sc.parse_draft_log("".join(ss.render_draft_log(r) for r in rs))
    assert log["windows"] == sum(r.rounds for r in rs) == d["totals"]["windows"]
    assert log["lookup"]["drafts_accepted"] + log["drafter"]["drafts_accepted"] == d["totals"]["accepted"]
    assert log["lookup"]["drafts_offered"] + log["drafter"]["drafts_offered"] == d["totals"]["offered"]
    m = sc.derive_metrics(sc.parse_metrics(ss.render_metrics(rs)))
    assert m["violations"] == [] and m["drafts_offered"] == d["totals"]["offered"] and m["drafts_accepted"] == d["totals"]["accepted"]
    assert m["generation_tokens"] == d["totals"]["generated"]
# ---------------------------------------------------------------- the named edge cases, exact numbers
def test_eos_as_the_bonus_token_cuts_nothing():
    t = with_eos(30, 3)                       # window 2 (T=3 at p=1) accepts 2 drafts and its bonus token t[3] is the EOS
    r = ss.simulate(t, [(3, 2, False)], max_new=20, spec_width=4)
    w = r.windows[1]
    assert (w.T, w.accepted, len(w.committed), w.pushed, w.ended) == (3, 2, 3, 3, "eos")
    assert r.output == t[:4] and r.cut == 0 and r.eos_windows == 0 and r.stop_cause == "eos"
    assert r.committed == r.delivered == 4 and r.committed == r.rounds + r.drafts_accepted
def test_eos_as_an_accepted_draft_mid_window_cuts_the_rest():
    t = with_eos(30, 2, EOS[1])               # window 2 (T=4 at p=1) accepts 3 drafts, the first of which (t[2]) is the EOS
    r = ss.simulate(t, [(4, 3, False)], max_new=20, spec_width=4)
    w = r.windows[1]
    assert (w.T, w.accepted, len(w.committed), w.pushed) == (4, 3, 4, 2)
    assert r.output == t[:3] and r.cut == 2 and r.eos_cut == 2 and r.eos_windows == 1 and r.len_cut == 0
    assert r.committed == 5 and r.delivered == 3
    o = sr.reconcile(ss.render_report(r), max_new=20, stop_eos=True, eos_ids=EOS)
    assert o["violations"] == [] and o["truncation_cause"]["eos_tokens_cut"] == 2 and o["identity"]["text"] == "3 delivered = 2 rounds + 3 accepted - 2 truncated"
def test_eos_in_a_lookup_window():
    t = with_eos(30, 3)
    r = ss.simulate(t, [(4, 3, True)], max_new=20, spec_width=8)
    w = r.windows[1]
    assert w.lookup and (w.T, w.accepted, w.pushed) == (4, 3, 3) and r.eos_windows == 1 and r.eos_cut == 1
    p = sc.parse_report(ss.render_report(r))
    assert (p["spectre"]["lookup_windows"], p["spectre"]["lookup_accepted"], p["spectre"]["lookup_offered"], p["spectre"]["nonlookup_windows"]) == (1, 3, 3, 0)
    assert p["spectre"]["eos_windows"] == 1 and p["spectre"]["eos_tokens_cut"] == 1
    assert sr.reconcile(ss.render_report(r), max_new=20, stop_eos=True, eos_ids=EOS)["per_source"]["lookup"] == {"windows": 1, "offered": 3, "accepted": 3}
def test_eos_exactly_at_the_max_new_boundary_is_an_eos_not_a_length_cut():
    t = with_eos(30, 4)                       # the fifth token is the EOS and max_new is 5
    r = ss.simulate(t, [(4, 3, False)], max_new=5, spec_width=4)          # window 2 covers tokens 2..5 (the EOS is its bonus)
    assert r.delivered == 5 and r.cut == 0 and r.stop_cause == "eos"
    r2 = ss.simulate(t, [(5, 4, False)], max_new=5, spec_width=8)         # window 2 covers tokens 2..6: the EOS is mid-window and cuts one token
    assert r2.delivered == 5 and r2.output == t[:5] and r2.stop_cause == "eos"
    assert r2.cut == 1 and r2.eos_cut == 1 and r2.eos_windows == 1 and r2.len_cut == 0
def test_eos_one_past_the_max_new_boundary_never_stops_the_run():
    t = with_eos(30, 5)                       # the sixth token is the EOS, max_new 5: --max-new wins and the EOS is never delivered
    r = ss.simulate(t, [(5, 4, False)], max_new=5, spec_width=8)
    assert r.output == t[:5] and r.stop_cause == "max-new" and r.eos_windows == 0
    assert r.committed == 6 and r.cut == 1 and r.len_cut == 1 and r.eos_cut == 0
    o = sr.reconcile(ss.render_report(r), max_new=5, stop_eos=True, eos_ids=EOS)
    assert o["violations"] == [] and o["truncation_cause"]["maxnew_tokens_cut"] == 1
def test_empty_accept_commits_only_the_bonus_token():
    r = ss.simulate(plain(30), [(4, 0, False), (4, 0, False)], max_new=4, spec_width=4)
    assert [(w.T, w.accepted, len(w.committed)) for w in r.windows] == [(1, 0, 1), (4, 0, 1), (4, 0, 1), (1, 0, 1)]
    assert r.drafts_accepted == 0 and r.committed == r.rounds == 4 and r.accepted_hist()[0] == 4
def test_accept_longest_prefix_only_a_later_correct_draft_does_not_count():
    r = ss.simulate(plain(30), [(5, 1, False)], max_new=20, spec_width=8)
    w = r.windows[1]
    assert w.accepted == 1 and w.drafts[2:] == tuple(plain(30)[3:5]) and len(w.committed) == 2
def test_fixed_length_run_ignores_eos_ids():
    t = with_eos(30, 2)
    r = ss.simulate(t, [(4, 3, False)], max_new=10, spec_width=4, stop_eos=False)
    assert r.delivered == 10 and r.eos_windows == 0 and EOS[0] in r.output and r.stop_cause == "max-new"
def test_both_eos_ids_stop():
    for e in EOS:
        r = ss.simulate(with_eos(30, 6, e), [], max_new=20, spec_width=2)
        assert r.output[-1] == e and r.delivered == 7
def test_width_one_is_plain_decode():
    r = ss.simulate(plain(30), [(8, 7, False)], max_new=6, spec_width=1)
    assert r.rounds == 6 and r.drafts_offered == 0 and r.committed == r.delivered == 6 and r.window_hist() == {1: 6}
def test_depths_up_to_eight_reach_their_widths():
    for d in (2, 3, 4, 6, 8):
        r = ss.simulate(plain(80), [(d, d - 1, False)] * 20, max_new=60, spec_width=d)
        assert r.window_hist().get(d, 0) >= 1 and max(r.window_hist()) == d
        assert r.committed == r.rounds + r.drafts_accepted and r.cut >= 0
        assert all(w.accepted == w.T - 1 for w in r.windows)           # every scripted draft chain was correct
def test_the_simulator_rejects_bad_arguments():
    for kw in ({"max_new": 0}, {"max_new": 1, "spec_width": 0}, {"max_new": 1, "spec_width": 9}):
        try:
            ss.simulate(plain(5), **kw)
        except ValueError:
            continue
        raise AssertionError(kw)
