"""STARFIRE B11: the lazy GDN state commit ordering model (tools/starfire/gdn_commit.py).

Evidence class: MODEL, NOT MEASUREMENT. This checks a stream-ordering relation, nothing more. It cannot show a speedup, a numerical change
or a deadlock; it shows that the ordering rule the upstream claim rests on is consistent and that every reader is covered by a join.
Timings and bit-exactness are GPU questions and are BLOCKED pending authorization (see results/starfire/manifests/).

Provenance the tests below pin: upstream PR #2232 "GDN lazy-commit fork", commit 71995133d91a2f2a571c1702c711e4aece8cfb85, our copy
patches/crown/up2232-gdn-fork/0001-...patch at 001283827c93c20ede9a88de7acdd6c680c5007b; the default-off precedent is 554ddcc8.

Run:  pytest tests/starfire/test_starfire_b11_gdn_commit.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import gdn_commit as gc  # noqa: E402

LAZY = (1, 5, 9, 13)


def build(lazy=LAZY, layers=16, after=True):
    return gc.build(layers, lazy, fork_after_experts=after)


def test_the_model_records_the_events_the_upstream_patch_touches():
    w = build()
    # the window boundary, one pre per layer, one fork and one join per lazy layer past the first, and run()'s final join chain
    assert "window_begin" in w.events
    for l in range(16):
        assert f"pre[{l}]" in w.events and f"work[{l}]" in w.events
    # a fork exists for every layer after the first, whether or not that layer is lazy: post(l) forks for l+1
    assert "fork[1]" in w.events and "fork[15]" in w.events and "fork[0]" not in w.events
    for l in LAZY:
        assert f"join[{l}]" in w.events
    assert "head" in w.events and "drafter_taps" in w.events
    # run() joins after the last layer, before the head and the drafter taps: the taps come after the head
    assert "drafter_taps" in w.events["head"].depends_on or "head" in w.events["drafter_taps"].depends_on
    assert "head" in w.events["drafter_taps"].depends_on


def test_the_fork_of_a_lazy_layer_is_what_its_reader_waits_on():
    w = build()
    cov = gc.readers_covered(w)
    assert set(cov) == set(LAZY)                      # keyed by layer index and nothing else
    assert gc.coverage_summary(w) == {"all_covered": True, "n": len(LAZY), "uncovered": []}
    for l in LAZY:
        assert cov[l]["covered"], l
        assert cov[l]["waits_join"] and cov[l]["fork_exists"], l
        # pre(l) waits on join[l], and join[l] waits on fork[l]: that is the whole safety chain
        assert f"join[{l}]" in w.events[f"pre[{l}]"].depends_on
        assert f"fork[{l}]" in w.events[f"join[{l}]"].depends_on
        # and the read of the state happens under that pre
        assert f"pre[{l}]" in w.events[f"gdn_read[{l}]"].depends_on


def test_an_empty_lazy_set_is_a_valid_schedule():
    w = build(lazy=(), layers=8)
    assert gc.is_dag(w)
    # no lazy layer means no reader to cover, which is trivially covered rather than a failure
    assert gc.readers_covered(w) == {}
    assert gc.coverage_summary(w) == {"all_covered": True, "n": 0, "uncovered": []}
    # with no lazy layer nothing waits on a join, so no pre() depends on one: the extra fork/join events the model builds for every
    # layer (see build()'s modelling note) are unreferenced, and that is why the before and after graphs stay comparable
    for l in range(8):
        assert not any(d.startswith("join[") for d in w.events[f"pre[{l}]"].depends_on)
    # and the head waits on no join either
    assert not any(d.startswith("join[") for d in w.events["head"].depends_on)
    # layer 0 is never forked for, whatever the lazy set: post(-1) does not exist
    assert "fork[0]" not in w.events
    assert all(f"fork[{l}]" in w.events for l in range(1, 8))


def test_the_summary_names_an_uncovered_reader_rather_than_only_saying_false():
    # a reader that no join covers is the failure mode the whole candidate hinges on, so it has to be identifiable
    w = gc.build(8, (1, 5), fork_after_experts=True)
    # break the chain: pre[5] no longer waits on its join
    w.events["pre[5]"] = gc.Event("pre[5]", ("work[4]",))
    s = gc.coverage_summary(w)
    assert s["all_covered"] is False
    assert s["uncovered"] == [5]
    assert s["n"] == 2
    assert gc.readers_covered(w)[5]["waits_join"] is False
    # ... and layer 1 is still covered, so the summary is per reader and not all-or-nothing on one break
    assert gc.readers_covered(w)[1]["covered"] is True


def test_the_fork_later_change_adds_dependencies_and_loses_none():
    before, after = build(after=False), build(after=True)
    m = gc.fork_later_is_safe(before, after)
    assert m["safe"] and m["dag"]
    assert m["dependencies_lost"] == [] and m["join_points_moved"] == []
    # every changed event is a fork, and each gained exactly the dependency on the work of the layer that forks it
    assert m["changed_events"], "the candidate must change something"
    for c in m["changed_events"]:
        assert c["event"].startswith("fork["), c
        l = int(c["event"][len("fork["):-1])
        assert c["before"] == [] and c["after"] == [f"work[{l - 1}]"], c
    assert set(m["forks_that_gained_dependencies"]) == {c["event"] for c in m["changed_events"]}
    # and it is every fork but the first: post(l) forks for l+1, so l = 1 .. layers-1, i.e. layers-1 forks
    assert len(m["forks_that_gained_dependencies"]) == 16 - 1


def test_moving_a_fork_later_never_removes_a_dependency_it_depended_on():
    # the argument, checked rather than asserted: for every layer, the after-graph's fork dependency set is a superset
    before, after = build(after=False), build(after=True)
    for l in range(1, 16):
        b, a = set(before.events[f"fork[{l}]"].depends_on), set(after.events[f"fork[{l}]"].depends_on)
        assert b <= a, l
        assert a - b <= {f"work[{l - 1}]"}, l


def test_a_moved_join_is_detected_as_unsafe():
    # the model's own guard: if a join moved, the argument does not hold, and the predicate must say so
    before, after = build(after=False), build(after=True)
    broken = gc.build(16, LAZY, fork_after_experts=True)
    # re-point join[5] at a different fork, which is not what the patch does
    broken.events["join[5]"] = gc.Event("join[5]", ("fork[6]",))
    m = gc.fork_later_is_safe(before, broken)
    assert not m["safe"]
    assert "join[5]" in m["join_points_moved"]


def test_a_fork_that_loses_a_dependency_is_detected_as_unsafe():
    # in the after-graph fork[3] depends on work[2]; removing that dependency is the regression the predicate must catch
    before, after = build(after=False), build(after=True)
    assert set(after.events["fork[3]"].depends_on) == {"work[2]"}
    broken = gc.build(16, LAZY, fork_after_experts=True)
    broken.events["fork[3]"] = gc.Event("fork[3]", ())                 # the fork forgets what it depended on
    m = gc.fork_later_is_safe(after, broken)
    assert not m["safe"]
    assert "fork[3]" in m["dependencies_lost"]
    # and the same break seen from the before-graph is not a loss, because the before-graph never had the dependency:
    # the predicate is directional, so it is only meaningful against the graph the fork moved out of
    m2 = gc.fork_later_is_safe(before, broken)
    assert "fork[3]" not in m2["dependencies_lost"]


def test_an_event_present_in_only_one_graph_is_reported():
    before = gc.build(8, (1,), fork_after_experts=False)
    after = gc.build(12, (1,), fork_after_experts=True)                 # a different layer count
    m = gc.fork_later_is_safe(before, after)
    assert not m["safe"]
    assert any(c["reason"] == "present in one graph only" for c in m["changed_events"])


def test_the_schedule_is_a_dag_for_every_lazy_subset_the_engine_might_chose():
    # the real predicate is lazy_layer(l); the model takes any subset, so check a range of them at the model's layer count
    for layers in (2, 3, 8, 40):
        for stride in (2, 3, 4, 7):
            lazy = tuple(range(1, layers, stride))
            for after in (False, True):
                w = gc.build(layers, lazy, fork_after_experts=after)
                assert gc.is_dag(w), (layers, stride, after)
                assert gc.coverage_summary(w)["all_covered"], (layers, stride, after)
                assert all(v["covered"] for v in gc.readers_covered(w).values()), (layers, stride, after)
                if after:
                    assert gc.fork_later_is_safe(gc.build(layers, lazy, False), w)["safe"]


def test_a_cycle_is_detected_rather_than_hanging():
    # is_dag must return False, not recurse forever: a cycle in a stream graph is a deadlock, and the model has to report it
    w = gc.Window(frozenset(), True)
    w.add(gc.Event("a", ("b",)))
    w.add(gc.Event("b", ("a",)))
    assert gc.is_dag(w) is False
    # a self-loop is a cycle too
    w2 = gc.Window(frozenset(), True)
    w2.add(gc.Event("a", ("a",)))
    assert gc.is_dag(w2) is False
    # and a dependency on a name that does not exist is not a valid schedule
    w3 = gc.Window(frozenset(), True)
    w3.add(gc.Event("a", ("missing",)))
    assert gc.is_dag(w3) is False


def test_a_duplicate_event_name_is_rejected():
    w = gc.Window(frozenset(), True)
    w.add(gc.Event("a"))
    with pytest.raises(ValueError):
        w.add(gc.Event("a"))


def test_the_report_is_a_model_and_says_what_it_cannot_show():
    r = gc.report(layers=8)
    assert r["class"] == "model-not-measurement"
    assert r["timing"] is None
    assert "BLOCKED pending GPU authorization" in r["measured_scope_placeholder"]
    # the three things it cannot show are named, so nobody quotes it for one of them
    for word in ("Kernel durations", "bit-exactness", "SM contention"):
        assert word in r["measured_scope_placeholder"]
    assert r["dag_before"] and r["dag_after"]
    assert r["monotonicity"]["safe"]
    assert r["readers_covered"]["all_covered"] is True
    assert r["readers_covered"]["n"] == len(r["lazy_layers"]) > 0
    # the default lazy set is one layer in four, starting at 1
    assert gc.report(layers=40)["lazy_layers"] == list(range(1, 40, 4))
    assert gc.DEFAULT_LAYERS == 40


def test_the_provenance_and_the_precedent_are_in_the_module():
    doc = gc.__doc__
    # PR #2232 and its commit, our copy of the patch, and the upstream commit that gates the same feature off
    assert "#2232" in doc and "71995133d91a2f2a571c1702c711e4aece8cfb85" in doc
    assert "001283827c93c20ede9a88de7acdd6c680c5007b" in doc
    assert "patches/crown/up2232-gdn-fork/" in doc
    assert "554ddcc8" in doc and "#1339" in doc
    # the joins the argument rests on are named
    for name in ("lz_join_", "lz_s_", "lz_fork_"):
        assert name in doc
    # and the PR that does NOT apply is recorded as not carried
    assert "#2545" in doc and "gdn_fold" in doc and "NOT apply" in doc or "does NOT apply" in doc


# The two 0003 candidates this file audits. They are DIFFERENT BASES (engine 53ac6f1, split 62f605f) with different
# surrounding code, so both are checked and neither is assumed to be a copy of the other.
ENGINE_PATCH = ROOT / "patches" / "starfire" / "engine" / "0003-qwen4exp-STARFIRE-B11-lazy-gdn-commit-ordering-toggle.patch"
SPLIT_PATCH = ROOT / "patches" / "starfire" / "engine-split" / "0003-qwen4exp-STARFIRE-B11-lazy-gdn-commit-ordering-toggle.patch"
B11_PATCHES = (ENGINE_PATCH, SPLIT_PATCH)


def test_the_candidate_toggle_is_read_under_one_environment_variable_name():
    # B11-2, checked against the patch text itself (the engine tree work/starfire/basalt is outside this repo): the
    # gate must read exactly one name, and that name must carry the domain term GDN, not the misspelling GND.
    # This is the intended behaviour after the repair: the first 0003 read GND, and the check below is the one that
    # failed on it. Both repaired candidates must now pass it.
    for patch in B11_PATCHES:
        s = gc.toggle_spelling(patch)
        assert s["getenv_names"], f"{patch.name}: the patch must contain a getenv"
        assert len(s["getenv_names"]) == 1, (patch.name, s)
        assert s["getenv_names"][0] == "BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS", (patch.name, s)
        assert s["consistent"] is True, (patch.name, s)
        assert s["domain_term_gdn"] is True, (patch.name, s)
        # and the misspelling is gone from every line the patch APPLIES. The mail headers legitimately record that a
        # rename happened ("GND->GDN rename"), so the check is over the `+`/context lines a patch would write into the
        # engine tree, not over the commit message.
        applied = [ln for ln in patch.read_text().splitlines() if ln.startswith("+") or ln.startswith(" ")]
        bad = [ln for ln in applied if "GND" in ln]
        assert not bad, f"{patch.name} still spells GND in an applied line: {bad}"


def test_the_candidate_dispatch_wiring_gate_is_live_not_dead():
    # B11-1, from the patch text: every gate symbol must have a write inside the payload block that serves the reads
    # of it. The first 0003 assigned lz_after_experts AFTER the post-expert guard that read it, so the guard could
    # only ever see the initialiser and the gated path was dead code. The repair moves the assignment into the payload
    # block, so `dead` is False for all three symbols in both repaired candidates.
    for patch in B11_PATCHES:
        w = gc.dispatch_wiring(patch)
        assert set(w) == {"lz_after_experts", "lz_pf", "lz_payload_ready"}, (patch.name, sorted(w))
        for sym, info in w.items():
            assert info["declared"] is not None, (patch.name, sym, info)
            assert info["writes"], f"{patch.name}: {sym} is never assigned"
            assert info["write_in_payload_region"] is True, (patch.name, sym, info)
            assert info["dead"] is False, f"{patch.name}: {sym} is dead"
        # the gate is read by BOTH commit-site guards, which is what makes it a gate rather than a one-shot flag
        assert set(w["lz_after_experts"]["sites_read"]) == {"pre_expert_guard", "post_expert_guard"}, w
        # the payload flag is read by the post-expert guard only: the pre-expert site does not need it
        assert w["lz_payload_ready"]["sites_read"] == ["post_expert_guard"], w


def test_each_commit_site_is_reachable_in_exactly_one_gate_state():
    # the property the repair is for: one commit site per gate state, the two mutually exclusive, and the fork/commit/
    # join/lz_open sequence complete in both. Checked on both repaired candidates.
    for patch in B11_PATCHES:
        r = gc.site_reachability(patch)
        assert r["exclusive"] is True, (patch.name, r)
        assert r["total_when_payload_ready"] is True, (patch.name, r)
        assert r["decision_precedes_sites"] is True, (patch.name, r)
        for name, site in r["sites"].items():
            assert site["complete_triple"], (patch.name, name, site)
            # the site ran every statement of the triple, in the order the candidate writes them. SITE_STATEMENTS is
            # the marker set, not the run order: the candidate writes fork_record, commit, join_record, lz_open, and
            # the commit call spans several source lines, so the run order is read off the statements themselves.
            assert set(site["statements"]) == set(gc.SITE_STATEMENTS), (patch.name, name, site)
            assert site["statements"] == ["fork_record", "commit", "join_record", "lz_open"], (patch.name, name, site)
        # the two sites are at different positions in the file, which is what "the fork moved" means
        pre, post = r["sites"]["pre_expert"], r["sites"]["post_expert"]
        assert pre["line_range"] != post["line_range"], (patch.name, pre, post)
        assert pre["reachable_when_gate_off"] and not pre["reachable_when_gate_on"]
        assert post["reachable_when_gate_on"] and not post["reachable_when_gate_off"]


def test_enabling_the_gate_changes_the_schedule_and_moves_no_join_point():
    # the schedule claim, read off the patch text rather than asserted in prose: with the gate off the triple is
    # recorded at the pre-expert site, with it on at the post-expert site, the statement sequence is the same, and the
    # two events the fork/join pair names are the same in both states.
    for patch in B11_PATCHES:
        off, on = gc.event_schedule(patch, gate=False), gc.event_schedule(patch, gate=True)
        c = gc.schedule_change(off, on, patch)
        assert c["schedule_changed"] is True, (patch.name, c)
        assert c["same_statement_sequence"] is True, (patch.name, c)
        assert c["gate_off"]["site"] == "pre_expert" and c["gate_on"]["site"] == "post_expert", c
        triple = ["fork_record", "commit", "join_record", "lz_open"]
        assert c["gate_off"]["statements"] == triple, c
        assert c["gate_on"]["statements"] == triple, c
        assert set(gc.SITE_STATEMENTS) == set(triple), c
        # the join points did not move: the same two events, in the same order, recorded by both states
        assert c["join_points_unchanged"] is True, (patch.name, c)
        assert c["join_events_off"] == c["join_events_on"] == ["lz_fork_", "lz_join_"], c
        # both schedules are acyclic, so neither state can deadlock
        assert gc.is_dag(off) and gc.is_dag(on), patch.name


def _reintroduce_both_defects(patch):
    """A copy of `patch` with B11-1 and B11-2 put back, written to a scratch file and returned as a path.

    This is the counterexample half of the static check. It reverts exactly two things in the candidate's own applied
    lines and nothing else, so a REJECT verdict here is attributable to those two edits and not to unrelated damage:

      B11-2  every `GDN_LAZY_AFTER_EXPERTS` in an applied line becomes `GND_...`, which is the misspelling the first
             0003 carried. Mail-header prose that records the rename is left alone: it is not an applied line.
      B11-1  the gate's decision is lifted out of the payload block and re-inserted after the post-expert site that
             reads it, so the read is no longer served by any write inside that block. That is the shape the first
             0003 had -- the decision came after the block closed and after the guard that read it -- and it is what
             `dispatch_wiring` calls a dead gate.

    The decision line is relocated by hunk, not by file position, because the two candidates place the sites in
    opposite file order: the engine patch's post-expert site is in the last hunk, the split's is in an earlier one.
    Moving it to the end of the LAST hunk reproduces the defect in both without pretending they have the same layout.

    The path is under work/ (gitignored) and is rewritten on every call, so the test leaves no committed artefact
    behind and never reads one a previous run left.
    """
    out, decisions, moved = [], 0, False
    # the file header, verbatim: `patch_hunks` starts at the first `@@`, so without the `--- a/` / `+++ b/` pair every
    # reader would see zero lines of the rebuilt file instead of a defective patch
    for raw in patch.read_text().splitlines():
        if raw.startswith(("@@", "diff --git ")):
            break
        if raw.startswith(("--- ", "+++ ")):
            out.append(raw)
    for h in gc.patch_hunks(patch):
        out.append("@@ -%d,%d +%d,%d @@" % (h["base_start"], h["declared_old"], h["new_start"], h["declared_new"]))
        added = [t for _, k, t in h["lines"] if k == "add"]
        for _, kind, text in h["lines"]:
            if kind == "add":
                body = text
                if "GDN_LAZY_AFTER_EXPERTS" in body:
                    body = body.replace("GDN_LAZY_AFTER_EXPERTS", "GND_LAZY_AFTER_EXPERTS")
                elif gc.DECISION in body:
                    decisions += 1
                    continue                      # lifted; re-inserted after this hunk
                out.append("+" + body)
            elif kind == "del":
                out.append("-" + text)
            else:
                out.append(" " + text)
        # the end of the hunk that carried the decision: the decision goes after that hunk's last line, so it is no
        # longer inside the payload block the post-expert site reads it from
        if decisions and not moved and any(gc.DECISION in t for t in added):
            out.append("+" + "    lz_after_experts = lz_next && gdn_lazy_after_experts();\n")
            moved = True
    assert decisions == 1, (patch.name, decisions)
    assert moved, (patch.name, "no hunk carried the decision")
    broken = patch.with_name(patch.name + ".defective.tmp")
    broken.write_text("".join(x + "\n" for x in out))
    return broken


def test_the_static_finding_passes_on_the_repaired_candidate_and_rejects_the_defective_one():
    # Half one: the repaired candidates PASS. Half two: the same check REJECTS a candidate with both B11 defects put
    # back, which is what makes the PASS mean something -- a checker that agreed with whatever the patch said would
    # print PASS there too.
    #
    # The defective half is BUILT from the candidate's own applied lines by _reintroduce_both_defects, so it depends
    # on no scratch file. work/b11-fix/ is gitignored: the pre-repair 0003 copies kept there are not in any commit,
    # so a test that skipped when they were absent would assert nothing in a fresh checkout.
    for patch in B11_PATCHES:
        r = gc.static_findings(patch)
        assert r["verdict"] == "PASS", (patch.name, r["defects"])
        assert r["defects"] == [], (patch.name, r["defects"])
        assert r["spelling"]["consistent"] is True
        assert all(v["dead"] is False for v in r["wiring"].values())
        assert all(h["consistent"] for h in r["hunk_counts"]), r["hunk_counts"]
        assert r["engine_file"] == "src/models/qwen4exp/decode/verify/record_moe.cpp"
        # the streams the diff names, and the one it does not
        assert r["streams"]["fork_stream"] == "cs" and r["streams"]["join_stream"] == "lz_s_"
        assert r["streams"]["expert_launch_stream"] is None
        assert "NOT IN THE DIFF" in r["streams"]["expert_launch_stream_note"]

        broken = _reintroduce_both_defects(patch)
        try:
            b = gc.static_findings(broken)
            assert b["verdict"] == "REJECT", (patch.name, b["verdict"], b["defects"])
            # B11-2, the spelling: the gate reads a name that is not the domain term
            assert any("B11-2" in d for d in b["defects"]), (patch.name, b["defects"])
            assert b["spelling"]["getenv_names"] == ["BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS"], b["spelling"]
            assert b["spelling"]["consistent"] is False
            # B11-1, the dead gate: decided below its reader, so the gated path can never be taken
            assert any("B11-1" in d for d in b["defects"]), (patch.name, b["defects"])
            assert b["wiring"]["lz_after_experts"]["dead"] is True, b["wiring"]["lz_after_experts"]
            # What the rebuilt candidate does NOT share with the repaired one is the schedule claim, and the
            # reason is worth stating precisely rather than papering over with a boolean.
            #
            # `event_schedule` and `site_reachability` read the statements INSIDE each site's guards; they do not
            # evaluate the guards. So with the gate dead both sites still list the same five statements and the
            # schedule comparison still reports `same_statement_sequence` True and `schedule_changed` True -- the
            # latter because the site labels differ, which is a property of the labels and not of the runtime.
            # Asserting either of those False here would be asserting something about the labels, not about the
            # patch. The positive schedule claim (`schedule_changed`, `join_points_unchanged` on its merits, the
            # acyclic graphs) is made on the REPAIRED candidate, in
            # test_enabling_the_gate_changes_the_schedule_and_moves_no_join_point, where the guards really do
            # select one site per state.
            #
            # What distinguishes the rebuild is the one check that asks where the DECISION sits relative to the
            # block that serves it: `decision_precedes_sites` is False, because the relocated decision no longer
            # precedes `lz_payload_ready = true` inside the payload block. `static_findings` turns exactly that
            # into the B11-1 defect above. That is the discriminator, and it is asserted here.
            r = gc.site_reachability(broken)
            assert r["decision_precedes_sites"] is False, (patch.name, r)
            # the repaired candidates say True, and the two together are the whole of the B11-1 repair
            for good in B11_PATCHES:
                assert gc.site_reachability(good)["decision_precedes_sites"] is True, good.name
            # the statement bodies are untouched by the relocation, which is why the sequence comparison above
            # still reads the same in both states: the defect is the decision's POSITION, not its content
            c = gc.schedule_change(gc.event_schedule(broken, gate=False),
                                   gc.event_schedule(broken, gate=True), broken)
            assert c["same_statement_sequence"] is True, (patch.name, c)
            assert c["gate_off"]["site"] == "pre_expert" and c["gate_on"]["site"] == "post_expert", c
            assert c["gate_off"]["statements"] == c["gate_on"]["statements"], c
        finally:
            broken.unlink()


def test_the_hunk_arithmetic_of_both_candidates_is_self_consistent():
    # a hand-assembled patch whose `@@ -a,b +c,d @@` counts do not match its lines will not apply. Checked before any
    # statement is read out of the hunks, because every check above reads them.
    for patch in B11_PATCHES:
        counts = gc.hunk_counts_consistent(patch)
        assert counts, patch.name
        for h in counts:
            assert h["consistent"], (patch.name, h)
            assert h["declared_old"] == h["actual_old"] and h["declared_new"] == h["actual_new"], h


def test_the_split_and_engine_candidates_agree_on_behaviour_differ_on_layout():
    # the two 0003s are different bases, so their hunks place the two commit sites in opposite file order: the engine
    # patch puts the pre-expert site first, the split puts the post-expert site in an earlier hunk. The BEHAVIOUR must
    # be identical, and the layout check is what proves the schedule model does not depend on file order.
    eng, spl = gc.static_findings(ENGINE_PATCH), gc.static_findings(SPLIT_PATCH)
    assert eng["reachability"]["sites"]["pre_expert"]["guard_line"] < eng["reachability"]["sites"]["post_expert"]["guard_line"]
    assert spl["reachability"]["sites"]["post_expert"]["guard_line"] < spl["reachability"]["sites"]["pre_expert"]["guard_line"]
    # ... and yet both produce the same schedule and the same verdict
    assert eng["schedule"] == spl["schedule"]
    assert eng["verdict"] == spl["verdict"] == "PASS"
    assert eng["reachability"]["exclusive"] == spl["reachability"]["exclusive"] is True


def test_hunk_order_records_the_diff_layout_without_deciding_control_flow():
    # `hunk_order` is the diff's own file order. It is on the record so the split's odd layout is visible, and it is
    # deliberately NOT the basis of any verdict: the split's post-expert guard is in an earlier hunk than its decision.
    spl = gc.hunk_order(SPLIT_PATCH)
    added = {m["marker"]: m["line"] for h in spl for m in h["added"]}
    assert added["post_expert_guard"] < added["decision"], added
    # the engine patch has the opposite layout, and both are reported without comment
    eng = gc.hunk_order(ENGINE_PATCH)
    eadded = {m["marker"]: m["line"] for h in eng for m in h["added"]}
    assert eadded["decision"] < eadded["post_expert_guard"], eadded


def test_the_local_copy_of_the_upstream_patch_exists_and_is_the_one_the_doc_names():
    # the patch file the module cites must be the file in this worktree, and it must be the one CR04 records as applying clean
    p = ROOT / "patches" / "crown" / "up2232-gdn-fork"
    found = sorted(q.name for q in p.glob("0001-*.patch")) if p.is_dir() else []
    assert found, f"{p} does not exist"
    assert found[0].startswith("0001-qwen4exp-fork-gdn_commit_lazy-after-routed-experts-t.patch")
    text = (p / found[0]).read_text()
    # the patch's own header names the fork events the model moves
    assert "gdn_commit_lazy" in text
    assert "lz_fork_" in text and "lz_join_" in text
