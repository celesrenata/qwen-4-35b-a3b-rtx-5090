"""Tests for foxfire_quantize.pack_select (Task 11.1, Requirements 10.1-10.5)."""
import random

import pytest
from foxfire_quantize import pack_select as ps

GIB = ps.GIB
try:
    from hypothesis import given, settings, strategies as st
    HAVE_HYPOTHESIS = True
except ImportError:  # the flake pins Hypothesis; fall back to seeded random locally
    HAVE_HYPOTHESIS = False


def _check_property_11(weights_gib, kv, reserve):
    w = weights_gib * GIB
    fits, blocking = ps.budget_check(w, kv, reserve)
    total = w + ps.kv_bytes(kv, ps.TARGET_POSITIONS) + ps.gdn_bytes()
    assert fits == (total <= ps.DEVICE_BYTES - reserve * GIB)
    if fits:
        assert blocking is None
    else:
        avail = ps.DEVICE_BYTES - reserve * GIB
        terms = {"weights": w, "KV": ps.kv_bytes(kv, ps.TARGET_POSITIONS), "GDN_state": ps.gdn_bytes()}
        fixers = [n for n, v in terms.items() if total - v <= avail]
        expected = fixers[0] if fixers else max(terms, key=terms.get)
        assert blocking.startswith(expected + ":")


# Feature: foxfire-qwen4-quantization-pipeline, Property 11: Pack budget arithmetic is consistent with its inputs
# **Validates: Requirements 10.3**
if HAVE_HYPOTHESIS:
    @settings(max_examples=200, deadline=None)
    @given(st.floats(0, 40), st.sampled_from(ps.KV_FORMATS), st.sampled_from(ps.RESERVES_GIB + (0.0, 5.0)))
    def test_property_11_budget_arithmetic(w, kv, r):
        _check_property_11(w, kv, r)
else:
    def test_property_11_budget_arithmetic():
        rng = random.Random(11)
        for _ in range(200):
            _check_property_11(rng.uniform(0, 40), rng.choice(ps.KV_FORMATS), rng.choice(ps.RESERVES_GIB + (0.0, 5.0)))


def test_matrix_is_complete():
    reports = ps.generate_packs(disk_extra_bytes=0)
    assert len(reports) == 4 * len(ps.KV_FORMATS) * 3
    assert {r.pack.budget_gib for r in reports} == {24, 22, 21, 20}
    assert {r.pack.reserve_gib for r in reports} == {1.5, 2.5, 3.5}


def test_unachievable_has_named_blocking_constraint():
    for r in ps.generate_packs(disk_extra_bytes=0):
        p = r.pack
        assert (p.status == "achievable") == (p.blocking_constraint is None)


def test_non_nvfp4_rejected_at_20_21_22():
    for r in ps.generate_packs(disk_extra_bytes=0):
        p = r.pack
        if p.budget_gib in (20, 21, 22) and not ps.is_nvfp4_class(p.kv_format):
            assert p.status == "unachievable" and "not NVFP4-class" in p.blocking_constraint


def test_only_nvfp4_kv_is_ever_achievable():
    packs = [r.pack for r in ps.generate_packs(disk_extra_bytes=0)]
    assert all(ps.is_nvfp4_class(p.kv_format) for p in packs if p.status == "achievable")
    assert any(p.status == "achievable" for p in packs if p.budget_gib == 20 and p.kv_format == "nvfp4_rotated")
    # 24 GiB of resident weights leaves too little for the 1,081,296-position pool at any reserve
    blocked = [p for p in packs if p.budget_gib == 24 and p.reserve_gib == 1.5 and p.kv_format == "nvfp4_rotated"]
    assert blocked[0].status == "unachievable" and blocked[0].blocking_constraint.startswith("weights:")


def test_flags_match_positions_and_slots():
    for r in ps.generate_packs(disk_extra_bytes=0):
        assert r.below_target_positions == (r.pack.kv_positions < ps.TARGET_POSITIONS)
        if r.pack.status == "achievable":
            assert r.pack.kv_positions >= ps.TARGET_POSITIONS and r.supports_six_slots
        assert r.supports_six_slots == (not r.below_target_positions)


def test_evidence_labels():
    r = ps.make_pack(24, "nvfp4_rotated", 1.5)
    assert set(r.measured_terms) | set(r.estimated_terms) == set(r.terms)
    assert "device_bytes" in r.measured_terms and "long_context_recall" in r.estimated_terms
