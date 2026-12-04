"""Engine-derived allocation model: the directive's payload arithmetic, derived-vs-payload ordering, matrix invariants."""
import pytest

from foxfire_quantize import kv_alloc as k


def test_directive_payload_arithmetic():
    b = k.payload_bounds()
    assert b == {"bytes_per_head_row": 144, "bytes_per_layer_position": 576, "backbone_bytes_per_position": 5760,
                 "with_mtp_bytes_per_position": 6336}


def test_engine_cell_bytes_match_kernel_headers():
    assert k.cell_payload("nvfp4") == 576          # kv_q4.hpp: 144 B per head and array, 576 B per cell
    assert k.cell_payload("int8") == 1056          # kv_q8.hpp
    assert k.cell_payload("k8v5") == 928           # kv_k8v5.hpp
    assert k.cell_payload("k8v4") == 816           # help text: 816 B/cell
    assert k.cell_payload("fp16") == 2048


def test_gdn_session_state_matches_conversation_state_sizes():
    assert k.GDN_RECURRENCE == 2 * 2**20 and k.GDN_CONV == 98304
    assert k.GDN_PER_SESSION == 30 * (2 * 2**20 + 98304) and k.GDN_PER_SESSION / 2**20 == pytest.approx(62.8125)


def test_derived_per_position_exceeds_payload_and_names_every_category():
    d = k.per_position_bytes("nvfp4")
    assert d["backbone_kv_payload"] == 5760 and d["mtp_kv_payload"] == 576
    assert d["backbone_indexer_keys"] == 10 * 128 and d["rope_tables"] == 256
    assert sum(d.values()) == 8004


def test_mtp_falls_back_to_int8_for_hybrid_formats():
    assert k.per_position_bytes("k8v5")["mtp_kv_payload"] == k.cell_payload("int8")
    assert k.per_position_bytes("nvfp4")["mtp_kv_payload"] == k.cell_payload("nvfp4")
    assert "mtp_kv_payload" not in k.per_position_bytes("nvfp4", mtp="none")


def test_no_measured_values_are_ever_claimed():
    assert k.allocation("nvfp4", 1000, 6).measured == {}


@pytest.mark.parametrize("fmt", k.KV_FORMATS)
def test_payload_basis_always_at_least_derived(fmt):
    w = 20.4 * k.GIB
    assert k.positions_that_fit(w, fmt, 2 * k.GIB, basis="payload") >= k.positions_that_fit(w, fmt, 2 * k.GIB)


def test_positions_monotone_in_reserve_and_weights():
    a = k.positions_that_fit(20 * k.GIB, "nvfp4", 1.5 * k.GIB)
    assert a > k.positions_that_fit(20 * k.GIB, "nvfp4", 2.5 * k.GIB) > k.positions_that_fit(20 * k.GIB, "nvfp4", 3.5 * k.GIB)
    assert a > k.positions_that_fit(22 * k.GIB, "nvfp4", 1.5 * k.GIB)


def test_matrix_has_60_packs_and_only_nvfp4_class_reaches_target_at_22gib_and_below():
    rows = k.matrix()
    assert len(rows) == 60
    for r in rows:
        if r["budget_gib"] <= 22 and r["meets_target"]:
            assert r["kv"] in ("nvfp4",)


def test_allocation_totals_are_sums_of_their_categories():
    a = k.allocation("nvfp4", 1_081_296, 6)
    assert a.derived_total == sum(a.derived.values()) > a.payload_total == sum(a.payload.values())
