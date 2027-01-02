"""STARFIRE S0.7: per-candidate memory admission (tools/starfire/candidate_memory_admission.py).

EVIDENCE CLASS: DERIVED, NOT MEASURED -- the same class the module under test carries. Every figure asserted below
is integer arithmetic on a constant the repository already records, or is asserted to be an explicit unknown.
Nothing in this file ran on a GPU, nothing here is a memory measurement, and no assertion below may be read as one.

What these tests pin, and why each one exists:

  * every in-scope candidate has a record, and B01 has one too (its record is an EXCLUSION, not an absence);
  * every verdict is one of the four allowed strings -- the vocabulary cannot drift;
  * B01 is EXCLUDED, its companion gate reads back `allowed=false` unchanged, and the screening configuration
    rule ("must NOT carry the companion") is stated in the record rather than only in prose;
  * THE ANTI-CIRCULARITY PROPERTY: no candidate is refused merely because a production GPU measurement is
    missing. No non-excluded candidate is BLOCKED, and no reason string contains one of the phrases a circular
    refusal would take. This is the property the whole task turns on, so it is asserted, not described;
  * every bound is a finite, non-negative integer, and every bound carries a source citation naming the module
    or file the constant came from -- a bound with no provenance is a bug, not a result;
  * unknowns are listed, never hidden: each one carries `bytes: None`, a `why_unknown` and a `bounded_step`;
  * the module never claims a measurement (`claims_a_measurement is False`, `measured is None`, and the
    docstring states the evidence class);
  * S4's six-case arithmetic is checked against the recorded constants, including the two grant-check sizes;
    the largest over-cap modelled request and the largest gate-accepted request are both reported. AD1's analytic
    per-slot field sum stays inside the patch's stated ceiling, without claiming a target-ABI size measurement.

Run:  pytest tests/starfire/test_starfire_candidate_memory_admission.py -q     (no GPU, no numpy)
"""
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import candidate_memory_admission as cma  # noqa: E402
import companion_memory_budget as cmb  # noqa: E402
import pair_ring as pr  # noqa: E402,F401  (the cap S4's bound is checked against)

RECS = cma.build_records()
REPORT = cma.report()

DIMENSIONS = list(cma.DIMENSIONS)
NUMERIC = ("persistent_allocation_delta", "temporary_peak_allocation_delta", "host_memory_delta")
CITED = {
    "persistent_allocation_delta": "persistent_allocation_delta_source",
    "temporary_peak_allocation_delta": "temporary_peak_allocation_delta_source",
    "host_memory_delta": "host_memory_delta_source",
}


# ------------------------------------------------------------------------------------------- coverage

def test_every_candidate_has_exactly_one_record_and_the_ids_are_the_ones_the_task_names():
    assert set(RECS) == set(cma.CANDIDATES)
    assert set(RECS) == {"S1", "S2", "S3", "S4", "B07", "B10", "AD1", "B01"}
    assert list(cma.IN_SCOPE) == ["S1", "S2", "S3", "S4", "B07", "B10", "AD1"]
    assert list(cma.EXCLUDED) == ["B01"]
    for cid, rec in RECS.items():
        assert rec["candidate"] == cid
        assert isinstance(rec["label"], str) and rec["label"]
        # all eight dimensions are present on every record, excluded or not
        for dim in DIMENSIONS:
            assert dim in rec, f"{cid} is missing the dimension {dim}"


def test_the_eight_dimensions_are_exactly_the_eight_the_task_names():
    assert DIMENSIONS == [
        "persistent_allocation_delta",
        "temporary_peak_allocation_delta",
        "host_memory_delta",
        "cuda_graph_allocation_implications",
        "per_slot_scaling",
        "concurrency_and_context_constraints",
        "required_baseline_headroom",
        "unknown_or_unverified_allocations",
    ]
    assert REPORT["dimensions"] == DIMENSIONS


def test_the_verdict_vocabulary_is_closed_to_the_four_allowed_strings():
    assert cma.VERDICTS == (
        "ELIGIBLE_FOR_BOUNDED_SCREENING",
        "REQUIRES_MEASUREMENT",
        "BLOCKED",
        "EXCLUDED",
    )
    assert set(REPORT["verdicts_allowed"]) == set(cma.VERDICTS)
    for cid, rec in RECS.items():
        assert rec["verdict"] in cma.VERDICTS, f"{cid}: {rec['verdict']!r} is outside the vocabulary"


def test_the_verdicts_the_module_reaches_are_the_ones_the_receipt_records():
    # Pinned so a future edit to a bound cannot silently flip a verdict without the receipt being updated too.
    assert {cid: rec["verdict"] for cid, rec in RECS.items()} == {
        "S1": "ELIGIBLE_FOR_BOUNDED_SCREENING",
        "S2": "REQUIRES_MEASUREMENT",
        "S3": "ELIGIBLE_FOR_BOUNDED_SCREENING",
        "S4": "REQUIRES_MEASUREMENT",
        "B07": "ELIGIBLE_FOR_BOUNDED_SCREENING",
        "B10": "ELIGIBLE_FOR_BOUNDED_SCREENING",
        "AD1": "REQUIRES_MEASUREMENT",
        "B01": "EXCLUDED",
    }


# ------------------------------------------------------------------------------------------- B01

def test_b01_is_excluded_and_its_companion_verdict_is_carried_through_unchanged():
    b01 = RECS["B01"]
    assert b01["verdict"] == cma.VERDICT_EXCLUDED
    # the gate is READ, not recomputed: the live gate agrees with the record
    gate = cmb.gate_before_gpu_allocation()
    assert gate["allowed"] is False
    assert b01["gate_allowed"] is gate["allowed"]
    assert b01["gate_class"] == gate["class"] == "derived-not-measured"
    assert REPORT["b01_companion_verdict_unchanged"]["allowed"] is False
    assert "UNCHANGED" in REPORT["b01_companion_verdict_unchanged"]["statement"]
    # the six companion ledger lines stay open; B01's record lists all six and closes none
    assert list(cmb.UNMEASURED_KEYS) == b01["unmeasured_keys"]
    assert b01["unknown_count"] == len(cmb.UNMEASURED_KEYS)
    assert set(b01["unknown_or_unverified_allocations"]) == set(cmb.UNMEASURED_KEYS)
    for entry in b01["unknown_or_unverified_allocations"].values():
        assert entry["status"] == "UNMEASURED" and entry["bytes"] is None


def test_the_companion_gate_reads_allowed_false_with_12_of_12_probes_and_3_refusals():
    # The companion's own recorded verdict, read from results/starfire/companion/admission.json through the model.
    # These are the REAL numbers in that file; none is invented here, and none is recomputed by this module.
    import json
    live = json.loads((ROOT / "results" / "starfire" / "companion" / "admission.json").read_text())
    assert live["allowed"] is False
    assert live["probes_total"] == 12
    assert live["probes_held"] == 12
    assert live["all_probes_hold"] is True
    assert live["failed_probes"] == []
    assert len(live["probes"]) == 12
    assert len(live["refusals"]) == 3
    assert live["class"] == "derived-not-measured"
    assert live["gpu_authorized"] is False
    # The gate the module reads must agree with the recorded file on every one of those fields.
    gate = cmb.gate_before_gpu_allocation()
    assert gate["allowed"] is live["allowed"] is False
    assert gate["class"] == live["class"]
    assert len(gate["refusals"]) == len(live["refusals"]) == 3
    assert gate["refusals"] == list(live["refusals"])
    # B01's record carries the same verdict, and the companion allocation stays OUT of the screening config.
    b01 = RECS["B01"]
    assert b01["gate_allowed"] is False
    assert len(b01["gate_refusals"]) == 3
    rule = b01["screening_config_rule"].lower()
    assert "must not carry the companion" in rule
    assert "no companion table allocation" in rule
    assert "no --indexer-repr i8g8" in rule
    # and the record publishes no companion bytes as an admitted allocation
    for dim in NUMERIC:
        assert b01[dim] is None, f"B01 must not state a {dim}"


def test_b01_states_that_the_screening_configuration_must_not_carry_the_companion():
    rule = RECS["B01"]["screening_config_rule"]
    low = rule.lower()
    assert "must not carry the companion" in low
    assert "no --indexer-repr i8g8" in low
    assert "no companion table allocation" in low
    # and the same rule is in the record's own reasons, so it cannot be dropped with the extra field
    assert any("must not carry the companion" in r.lower() for r in RECS["B01"]["reasons"])
    # the companion's row size is quoted from the model, not invented
    import indexer_i8g8 as i8
    assert RECS["B01"]["companion_row"]["bytes"] == i8.ROW_BYTES == 160
    assert str(i8.ROW_BYTES) in " ".join(RECS["B01"]["reasons"])


def test_b01_carries_no_bound_it_does_not_have():
    b01 = RECS["B01"]
    for dim in NUMERIC:
        assert b01[dim] is None, f"B01 must not state a {dim} it did not derive"
    assert b01["required_baseline_headroom"] is None
    assert b01["unbounded_allocation_present"] is False


# ------------------------------------------------------------------------------------------- the anti-circularity property

def test_no_candidate_is_blocked_at_all_so_none_is_blocked_for_a_missing_measurement():
    blocked = [cid for cid, rec in RECS.items() if rec["verdict"] == cma.VERDICT_BLOCKED]
    assert blocked == [], (
        f"BLOCKED is for structural impossibility only, never for 'not measured yet'; offenders: {blocked}")


def test_no_reason_string_takes_a_phrase_a_circular_refusal_would_take():
    report = cma.anti_circularity_report()
    assert report["clean"] is True
    assert report["offenders"] == {}
    for cid, rec in RECS.items():
        if rec["verdict"] == cma.VERDICT_EXCLUDED:
            continue
        assert rec["reasons"], f"{cid} has no reasons at all"
        for reason in rec["reasons"]:
            low = reason.lower()
            for phrase in cma.FORBIDDEN_AS_A_REASON:
                assert phrase not in low, f"{cid}: reason takes {phrase!r}: {reason}"


def test_forbidden_phrases_in_emitted_decision_strings_are_exact_matches_not_source_text_counts():
    # Deliberately synthetic strings, not additional candidate records or verdicts. The first uses two listed
    # phrases; the second contains the case-insensitive phrase inside a different capitalisation; the third is
    # a harmless near-synonym. Set membership proves detection without making the module's diagnostic tuple
    # order part of the semantic contract.
    phrases = frozenset((
        "no measured", "not measured, therefore", "refuses because unmeasured",
        "refused because unmeasured", "production measurement is missing", "no GPU measurement",
        "cannot be admitted because it is unmeasured",
    ))
    examples = [
        ("refusal", "no measured peak; production measurement is missing",
         {"no measured", "production measurement is missing"}),
        ("boundary", "no GPU measurement means no GPU measurement evidence", {"no GPU measurement"}),
        ("bounded-gap", "the gap is not measured yet; bounded screening will resolve it", set()),
    ]
    for _, emitted, expected in examples:
        # The module's detector is intentionally case-sensitive and exact; preserve that behaviour rather
        # than silently broadening it here.
        assert {p for p in cma.FORBIDDEN_AS_A_REASON if p in emitted} == expected
    # The source's definition/docstrings may discuss these phrases. A bounded source-text count would not
    # distinguish that from an emitted refusal, and would also miss a one-use refusal. The exact per-string
    # check above is the assertion; the emitted decision strings are checked without a phrase-count threshold.
    source = (ROOT / "tools" / "starfire" / "candidate_memory_admission.py").read_text()
    assert "FORBIDDEN_AS_A_REASON" in source
    assert "hit = [f for f in FORBIDDEN_AS_A_REASON if f in low]" in source
    # The vocabulary is exactly these phrases; none may be added or dropped silently.
    assert set(cma.FORBIDDEN_AS_A_REASON) == phrases
    assert len(cma.FORBIDDEN_AS_A_REASON) == len(set(cma.FORBIDDEN_AS_A_REASON))


def test_every_candidate_that_needs_measurement_names_the_gap_and_the_step_that_closes_it():
    for cid, rec in RECS.items():
        if rec["verdict"] != cma.VERDICT_MEASURE:
            continue
        gaps = rec["unknown_or_unverified_allocations"]
        assert gaps, f"{cid} is REQUIRES_MEASUREMENT but names no gap"
        for name, entry in gaps.items():
            assert entry["bytes"] is None, f"{cid}/{name}: an unknown must not carry a byte figure"
            assert entry["why_unknown"].strip(), f"{cid}/{name}: no reason for the unknown"
            assert entry["bounded_step"].strip(), f"{cid}/{name}: no bounded step closes the gap"
        assert rec["reasons"], f"{cid}: a REQUIRES_MEASUREMENT verdict needs its reasoning recorded"


def test_a_missing_production_measurement_is_not_hidden_by_being_left_out_of_the_unknowns():
    # The rule cuts both ways: an unknown may not be dropped from the record to make a candidate look eligible.
    for cid in cma.IN_SCOPE:
        rec = RECS[cid]
        assert rec["unknown_count"] == len(rec["unknown_or_unverified_allocations"])
        assert isinstance(rec["unbounded_allocation_present"], bool)
        assert rec["unbounded_allocation_present"] is False, (
            f"{cid}: an unbounded allocation would be a structural blocker, not a measurement gap")


def test_the_two_zero_bound_candidates_are_eligible_because_their_bounds_are_zero_not_because_nothing_was_checked():
    # S1 and S3 are the candidates whose whole delta is zero; the eligibility claim has to be earned by the
    # derivation, so the derivation itself is asserted, not just the verdict.
    import gdn_rec_narrow as s1
    assert s1.report()["rec_rows_identical_under_both"] is True
    assert RECS["S1"]["rec_rows_identical_under_both"] is True
    assert RECS["S1"]["persistent_allocation_delta"] == 0
    assert RECS["S1"]["temporary_peak_allocation_delta"] == 0
    import gu_lowm40 as s3
    assert s3.GU_LOWM40_BOUND < s3.GU_ROWS2_BOUND
    assert RECS["S3"]["temporary_peak_allocation_delta"] == 0
    assert RECS["S3"]["unknown_count"] == 0


# ------------------------------------------------------------------------------------------- bounds are finite and cited

def test_every_bound_is_a_finite_non_negative_integer():
    for cid, rec in RECS.items():
        if cid == "B01":
            continue
        assert cma._bounds_finite(rec), f"{cid}: a bound is not finite, is negative, or is not an integer"
        for dim in NUMERIC:
            v = rec[dim]
            assert isinstance(v, int) and not isinstance(v, bool), f"{cid}/{dim}: {v!r} is not an int"
            assert math.isfinite(v) and v >= 0, f"{cid}/{dim}: {v} is not a finite non-negative bound"


# The model modules a citation may name. Matched on the dotted module name, so `gdn_rec_narrow.rec_rows(...)`
# and `tools/starfire/gdn_rec_narrow.py` both count; a citation that names none of these names nothing.
MODEL_MODULES = ("gdn_rec_narrow", "gu_lowm40", "hc_rows", "pair_ring", "qsa_verify_stage",
                 "scratch_accounting", "companion_memory_budget", "indexer_i8g8")
# A generic docs/ token is not a citation to the recorded plan: require the actual ladder file path.
PATH_TOKENS = ("tools/starfire/", "patches/", "deploy/", "results/", "docs/starfire/GPU_QUALIFICATION_LADDER.md",
               "qsa_dec_attn_body.inc", "dense_tc.cu", "iq_kernels.cu")


def test_every_bound_carries_a_source_that_names_the_module_or_file_the_constant_came_from():
    for cid, rec in RECS.items():
        if cid == "B01":
            continue
        for dim, key in CITED.items():
            source = rec[key]
            assert isinstance(source, str) and source.strip(), f"{cid}/{dim}: no source citation"
            assert any(tok in source for tok in MODEL_MODULES + PATH_TOKENS), (
                f"{cid}/{dim}: the citation names no module, file or patch: {source!r}")


def test_the_headroom_is_the_recorded_one_and_is_not_re_chosen_here():
    head = REPORT["headroom"]
    assert head["vram_reserve_mib"] == 128
    assert head["vram_reserve_bytes"] if "vram_reserve_bytes" in head else True
    assert head["batch_window_graph_mib"] == 244.0
    assert head["batch_window_graph_bytes"] == 255852544
    assert "foxfire.nix" in head["vram_reserve_source"]
    assert "--vram-reserve-mib" in head["vram_reserve_source"]
    assert "scratch_accounting" in head["batch_window_graph_source"]
    assert "AS04_MEMORY" in head["batch_window_graph_source"]
    # the recorded figures come from the models, they are not restated literals
    import scratch_accounting as sa
    assert cma.GRAPH_HEADROOM_BYTES == int(sa.SPANS[2][1]) == 255852544
    assert cma.VRAM_RESERVE_BYTES == 128 * 1024 * 1024


def test_every_record_states_the_headroom_it_was_bounded_against_and_fits_it():
    for cid in cma.IN_SCOPE:
        rec = RECS[cid]
        head = rec["required_baseline_headroom"]
        assert head["vram_reserve_mib"] == cma.VRAM_RESERVE_MIB
        assert head["batch_window_graph_mib"] == 244.0
        assert head["device_bound_bytes"] == rec["temporary_peak_allocation_delta"]
        assert head["fits_recorded_headroom"] is True
        assert cma._fits_headroom(rec["temporary_peak_allocation_delta"])
        # the headroom test is against the RECORDED reserve, and it is stated as such rather than asserted loosely
        assert head["vram_reserve_mib"] * 1024 * 1024 == cma.VRAM_RESERVE_BYTES
        if rec["temporary_peak_allocation_delta"] > 0:
            assert rec["temporary_peak_allocation_delta"] <= cma.VRAM_RESERVE_BYTES
            # and against the graph figure too: no candidate's device bound eats the captured-graph pool
            assert rec["temporary_peak_allocation_delta"] <= head["batch_window_graph_mib"] * 1024 * 1024


def test_s4_six_case_arithmetic_matches_the_record_and_the_ladder_citation():
    # Derive every case from the imported model's constants. Do not reuse the module's maximum as the answer.
    s4 = RECS["S4"]
    base = 128 + pr.RED_BYTES_PER_BUF + pr.GRID_BYTES
    # The named base the module cites must be the same sum the model computes, not a restated literal.
    assert pr.SMEM_BASE_BYTES == base == 6272
    assert base == 128 + 4096 + 2048
    expected = {}
    for name, shape in pr.SHAPES.items():
        n_in = pr.shape_widths(name)["n_embd"]
        for fmt, sb in ((12, pr.sb_bytes(12)), (pr.K_NATIVE_I8_ROW, pr.sb_bytes_lq(pr.K_NATIVE_I8_ROW))):
            assert pr.is_lq(fmt, fmt) is (fmt == pr.K_NATIVE_I8_ROW)
            slot = 16 * (n_in // 256) * sb
            figures = {"smem_ring2": base + pr.RING_DEFAULT * slot,
                       "smem_ring3": base + pr.RING_DEEP * slot}
            expected[name, fmt] = {"shape": name, "type": fmt, "n_in": n_in, "slot_bytes": slot, **figures,
                                   "over_cap_at_deep": figures["smem_ring3"] > pr.SMEM_CAP,
                                   "supported_at_deep": figures["smem_ring3"] <= pr.SMEM_CAP}
    assert {(c["shape"], c["type"]): c for c in s4["cases"]} == expected
    # THE TWO BOUNDS ARE DIFFERENT QUANTITIES AND BOTH ARE ASSERTED SEPARATELY.
    source_derived = max(c["smem_ring3"] for c in s4["cases"])
    gate_accepted = max(c["smem_ring3"] for c in s4["cases"] if c["supported_at_deep"])
    assert s4["source_derived_maximum_bytes"] == source_derived == 129152
    assert s4["gate_accepted_maximum_bytes"] == gate_accepted == 75392
    # The published device bound is the GATE-ACCEPTED one, and it is distinct from the source-derived maximum.
    assert s4["temporary_peak_allocation_delta"] == gate_accepted == 75392
    assert s4["temporary_peak_allocation_delta"] != s4["source_derived_maximum_bytes"]
    assert s4["over_cap_at_deep_bytes"] == source_derived - pr.SMEM_CAP == 27776
    assert source_derived > pr.SMEM_CAP
    assert gate_accepted <= pr.SMEM_CAP
    assert s4["cap_headroom_bytes"] == pr.SMEM_CAP - gate_accepted
    # Every bound must carry a real source file and line, not just a module name.
    for key in ("temporary_peak_allocation_delta_source", "source_derived_maximum_source",
                "bound_of_shapes_the_gate_takes_source"):
        src = s4[key]
        assert "pair_ring.py:" in src, f"{key} cites no line: {src!r}"
    # Record each case's request so the ladder comparison is explicit rather than an inferred maximum.
    grant_requests = {
        "kFlash_q4k": expected["kFlash", 12]["smem_ring3"],
        "kFlash_int8_row": expected["kFlash", pr.K_NATIVE_I8_ROW]["smem_ring3"],
        "kMoe_q4k": expected["kMoe", 12]["smem_ring3"],
        "kMoe_int8_row": expected["kMoe", pr.K_NATIVE_I8_ROW]["smem_ring3"],
        "kA3b_q4k": expected["kA3b", 12]["smem_ring3"],
        "kA3b_int8_row": expected["kA3b", pr.K_NATIVE_I8_ROW]["smem_ring3"],
    }
    assert s4["grant_check_request_bytes"] == grant_requests
    assert s4["grant_check_request_bytes"]["kFlash_q4k"] == 75392
    # The source-provenance requirement applies to every modelled request. The module does not claim that the
    # qualification plan originally enumerated this six-key mapping; it only shows how the keys are derived.
    assert s4["grant_check_request_bytes_source"] == (
        "The six values are direct lookups into the six-case arithmetic produced from pair_ring.slot_bytes "
        "(pair_ring.py:246-259) and pair_ring.smem_bytes (pair_ring.py:262-273); no value is independently "
        "typed or imported from the qualification plan.")
    assert "not claim that the qualification plan originally enumerated" in (
        s4["grant_check_request_bytes_provenance_note"])
    ladder = (ROOT / "docs/starfire/GPU_QUALIFICATION_LADDER.md").read_text()
    assert "S4: `cudaFuncSetAttribute` grant checks (75,392 B / 61,568 B)" in ladder
    assert cma.QUALIFICATION_LADDER == "docs/starfire/GPU_QUALIFICATION_LADDER.md"
    assert cma.S4_GRANT_CHECK_CITATION in s4["bound_of_shapes_the_gate_takes_source"]
    assert "75,392 B" in s4["grant_check_figure_note"]
    assert "NOT evidence of a runtime launch or device grant" in s4["bound_of_shapes_the_gate_takes_source"]
    # 61,568 B is the ladder's narrower figure. It IS one of the six modelled requests -- the kMoe and kA3b Q4_K
    # cases at n_in 2048 -- and it is NOT a kFlash request. Assert that identity rather than relabelling it.
    narrow = pr.smem_bytes(12, 12, 2048, pr.RING_DEEP)
    assert narrow == 61568
    assert s4["non_matching_ladder_figure"]["bytes"] == narrow == 61568
    assert s4["non_matching_ladder_figure"]["matches"] == ["kA3b/t12", "kMoe/t12"]
    assert not any(c["smem_ring3"] == narrow for c in s4["cases"] if c["shape"] == "kFlash")
    assert all(c["smem_ring2"] != 61568 for c in expected.values())
    # The escalation's `6,272 + 3 * 38,400` = 121,472 B figure has NO source in this repository and is asserted
    # REJECTED, not adopted. A 38,400 B slot needs pair_sb = 240 B; no recorded width is 240 B.
    esc = s4["escalation_figure_checked_and_rejected"]
    assert esc["figure_bytes"] == 6272 + 3 * 38400 == 121472
    assert esc["status"].startswith("REJECTED")
    assert esc["escalation_slot_is_modelled"] is False
    assert esc["escalation_sum_is_modelled"] is False
    assert esc["slot_width_needed_for_the_escalation_figure_bytes"] == 240
    assert 240 not in esc["recorded_slot_widths_bytes"]
    assert esc["widest_modelled_slot_bytes"] == 40960
    assert esc["widest_modelled_slot_case"] == "kFlash/t1001"
    assert esc["widest_modelled_slot_case_ring3_bytes"] == 129152
    # 121,472 B must not be published as any bound.
    assert 121472 not in (s4["temporary_peak_allocation_delta"], s4["source_derived_maximum_bytes"],
                          s4["gate_accepted_maximum_bytes"], s4["bound_of_shapes_the_gate_takes"])
    taken = [c for c in s4["cases"] if c["supported_at_deep"]]
    assert s4["bound_of_shapes_the_gate_takes"] == gate_accepted == 75392
    assert all(not c["supported_at_deep"] for c in s4["cases"] if c["over_cap_at_deep"])
    narrowed = pr.shapes_narrowed(1001, 1001, 2560)
    assert narrowed[-1]["narrowed"] is True
    assert narrowed[-1]["over_cap_at_deep_by_bytes"] == s4["over_cap_at_deep_bytes"]
    assert "never been ENGINE-BUILT" in " ".join(s4["reasons"])
    receipt = ROOT.joinpath("results/starfire/S0.7-candidate-memory-admission-receipt.md").read_text()
    assert "121,472" in receipt and "does not follow from the source" in receipt
    assert "61,568 B does not match any kFlash case" in receipt
    assert "61,568 B matches kMoe/t12 and kA3b/t12" in receipt


def test_s2_request_and_ad1_table_bound_keep_their_recorded_constants_and_unknowns():
    s2 = RECS["S2"]
    assert s2["temporary_peak_allocation_delta"] == 84992
    assert s2["opt_in_floor_bytes"] == 49152
    assert s2["temporary_peak_allocation_delta"] > s2["opt_in_floor_bytes"]
    assert s2["wide_arm_with_flag"]["opt_in_requested"] is True
    assert s2["wide_arm_with_flag"]["vsmem_bytes"] == s2["temporary_peak_allocation_delta"]
    assert cma.S2_GRANT_CHECK_CITATION in (
        s2["unknown_or_unverified_allocations"]["grant_of_the_larger_dynamic_smem_request"]["bounded_step"])
    ladder = (ROOT / "docs/starfire/GPU_QUALIFICATION_LADDER.md").read_text()
    # Assert the ladder's actual wording. Its S2/S4 timebox row combines the request sizes; the per-candidate
    # obligation list then gives the exact S2 grant-check request. Do not invent an "S2 obligation:" label.
    assert "S2: `cudaFuncSetAttribute` grant check for the 84,992 B request" in ladder
    assert "S2/S4 `cudaFuncSetAttribute` grant checks (84,992 B; 75,392 B / 61,568 B)" in ladder
    # AD1's conservative ceiling is distinct from its source-level field composition; no ABI size is measured.
    comp = RECS["AD1"]["host_bound_composition"]
    assert comp["per_slot_field_sum_bytes"] == 1483 < comp["per_slot_upper_bytes"] == 4096
    # 262,145 B is 64 slots x the patch's stated < 4096 ceiling, plus one bool. It is an UNVERIFIED UPPER BOUND,
    # not a measurement, and the record must say so rather than let the figure stand alone.
    assert RECS["AD1"]["host_memory_delta"] == 64 * 4096 + 1 == 262145
    assert comp["table_bound_bytes"] == RECS["AD1"]["host_memory_delta"]
    assert comp["surv_bytes"] + comp["emwa_bytes"] + comp["warm_bytes"] + comp["scalar_bytes"] == (
        comp["per_slot_field_sum_bytes"])
    assert "UNVERIFIED UPPER BOUND" in RECS["AD1"]["host_memory_delta_source"]
    assert "not a measurement" in RECS["AD1"]["host_memory_delta_source"]
    # AD1's verdict is REQUIRES_MEASUREMENT and it carries TWO NAMED INTEGRATION BLOCKERS, both of which a
    # screening run cannot close. Assert their names, their absence of any byte figure, and their wording.
    assert RECS["AD1"]["verdict"] == cma.VERDICT_MEASURE
    gaps = RECS["AD1"]["unknown_or_unverified_allocations"]
    assert "python_policy_growth_unverified" in gaps
    assert "host_struct_abi_padding_unverified" in gaps
    for name in ("python_policy_growth_unverified", "host_struct_abi_padding_unverified"):
        entry = gaps[name]
        assert entry["bytes"] is None, f"AD1/{name} must not carry a byte figure"
        assert entry["verification_status"].startswith("INTEGRATION_BLOCKER"), entry["verification_status"]
        assert "INTEGRATION BLOCKER" in entry["bounded_step"]
    # Check current source availability separately from runtime allocation evidence.
    assert "work/starfire/basalt/adaptive_drafting_policy.py" in gaps["python_policy_growth_unverified"]["why_unknown"]
    assert gaps["python_policy_growth_unverified"]["source_present"] == (ROOT / "work" / "starfire" / "basalt" / "adaptive_drafting_policy.py").is_file()
    assert "sizeof(AdaptiveDraft)" in gaps["host_struct_abi_padding_unverified"]["why_unknown"]
    # The record's own blocker list names both, and the 262,145 B figure is labelled unverified in the reasons.
    assert len(RECS["AD1"]["integration_blockers"]) == 2
    assert any("adaptive_drafting_policy.py" in b for b in RECS["AD1"]["integration_blockers"])
    assert any("sizeof(AdaptiveDraft)" in b for b in RECS["AD1"]["integration_blockers"])
    assert any("unverified upper" in r and "not a" in r for r in RECS["AD1"]["reasons"])
    assert "UNVERIFIED UPPER BOUND" in RECS["AD1"]["source_verification_note"]
    # 262,145 B must never be claimed as a measured struct/table size. The emitted strings explicitly negate
    # that claim, so check the exact negation rather than treating the negated substring as an affirmative claim.
    host_source = RECS["AD1"]["host_memory_delta_source"]
    source_note = RECS["AD1"]["source_verification_note"]
    assert "THIS IS AN UNVERIFIED UPPER BOUND, NOT A MEASUREMENT" in host_source
    assert "not the measured sizeof(AdaptiveDraftTable)" in source_note
    assert "not a measurement" in host_source.lower()
    assert "not a measurement of the target abi" in host_source.lower()


def test_b10_states_the_drop_arm_bound_as_a_formula_because_the_row_count_is_not_a_recorded_constant():
    b10 = RECS["B10"]
    import hc_rows as hr
    assert b10["drop_arm_bound_bytes"] == hr.HC_BF16_ROW_BYTES * hr.HC8_ENTRIES
    assert "not a recorded constant" in b10["drop_arm_bound_formula"]
    assert "upper bound" in b10["drop_arm_bound_formula"]
    # the report arm -- the arm this investigation screens -- is zero on every device dimension
    assert b10["temporary_peak_allocation_delta"] == 0
    assert b10["persistent_allocation_delta"] == 0
    assert b10["host_memory_delta"] == 0


def test_b07_bounds_only_the_reporting_overhead_and_reports_the_incumbent_spans():
    b07 = RECS["B07"]
    import scratch_accounting as sa
    entries = len(sa.HC_READ_WRITES) + len(sa.HC_READ_READS)
    assert entries == 7
    assert b07["host_memory_delta"] == entries * 128 == 896
    assert b07["temporary_peak_allocation_delta"] == 0
    assert set(b07["spans_reported"]) == {s[0] for s in sa.SPANS}
    assert b07["spans_reported"]["batch_window_graphs"] == 255852544
    # the spans reported are the incumbent's, so the persistent delta is zero by construction
    assert b07["persistent_allocation_delta"] == 0


# ------------------------------------------------------------------------------------------- no measurement is claimed

def test_the_module_never_claims_a_measurement_and_says_its_own_evidence_class():
    assert cma.CLASS == "derived-not-measured"
    assert REPORT["claims_a_measurement"] is False
    assert REPORT["measured"] is None
    assert REPORT["gpu_used"] is False and REPORT["cpu_only"] is True
    for cid, rec in RECS.items():
        assert rec["evidence_class"] == cma.CLASS
        assert rec["claims_a_measurement"] is False
    source = (ROOT / "tools" / "starfire" / "candidate_memory_admission.py").read_text()
    doc = source.split('"""')[1]
    assert "DERIVED, NOT MEASURED" in doc
    assert "ANTI-CIRCULARITY" in doc
    assert "WHAT IS *NOT* CLAIMED HERE" in doc
    assert "No candidate's memory effect is measured" in doc


def test_an_eligible_verdict_is_a_statement_about_size_and_shape_not_a_licence_to_run():
    note = REPORT["authorization_note"]
    assert "NOT a licence to run" in note
    assert "blocked_pending_gpu_authorization" in note
    for cid in ("S1", "S3", "B07", "B10"):
        assert RECS[cid]["verdict"] == cma.VERDICT_ELIGIBLE
        assert "GPU" in note or "gpu" in note.lower()


def test_every_gate_is_default_off_and_says_where_that_was_read_from():
    # B01's record explicitly states that the companion's engine gate is off. It is not an in-scope screening
    # candidate, so its record is checked too without treating that statement as companion admission.
    for cid in cma.CANDIDATES:
        rec = RECS[cid]
        assert rec["default_off_confirmed"] is True, f"{cid}: the default-off gate is not confirmed"
        assert "default" in rec["gate"].lower() or "unset" in rec["gate"].lower()
        assert rec["gate_source"].strip()


def test_the_report_is_json_serialisable_and_carries_the_decision_table_for_all_eight_candidates():
    import json
    text = json.dumps(REPORT, sort_keys=True, default=str)
    assert json.loads(text)
    table = REPORT["decision_table"]
    assert set(table) == set(cma.CANDIDATES)
    for cid in cma.CANDIDATES:
        row = table[cid]
        # All eight keys must be present on every row, including the excluded candidate.
        assert set(row) == set(DIMENSIONS)
        assert all(d in RECS[cid] for d in DIMENSIONS)
        assert row["persistent_allocation_delta"] == RECS[cid]["persistent_allocation_delta"]
        assert row["host_memory_delta"] == RECS[cid]["host_memory_delta"]
    # An unavailable B01 bound remains explicitly null, not a missing key masquerading as an assessment.
    b01 = table["B01"]
    assert b01["persistent_allocation_delta"] is None
    assert b01["temporary_peak_allocation_delta"] is None
    assert b01["host_memory_delta"] is None
    assert b01["required_baseline_headroom"] is None
    assert set(b01["unknown_or_unverified_allocations"]) == set(cmb.UNMEASURED_KEYS)


def test_the_b01_gate_is_read_through_the_model_and_not_hard_coded():
    # Flip nothing: assert the record tracks the live gate rather than a literal.
    live = cmb.gate_before_gpu_allocation()
    assert RECS["B01"]["gate_allowed"] is live["allowed"]
    assert RECS["B01"]["gate_class"] == live["class"]
    assert RECS["B01"]["gate_refusals"] == list(live["refusals"])
    assert list(cmb.UNMEASURED_KEYS) == cmb.report()["ledger"]["unmeasured"] if "ledger" in cmb.report() else True
