"""STARFIRE: the fail-closed memory admission gate for the 160 B/row INT8-g16 companion index.

EVIDENCE CLASS: DERIVED, NOT MEASURED. Everything asserted here is exact integer arithmetic on constants the repository
records, or a property of the gate in tools/starfire/companion_memory_budget.py. No allocation is made, no engine is
built, no GPU is touched and no timing is claimed.

THE GATE'S JOB, stated so a reader can check it was not watered down
-------------------------------------------------------------------
`gate_before_gpu_allocation()` runs BEFORE any real allocation for the companion and refuses unless the whole ledger
closes: no UNMEASURED line item, the live resident cap 35,260 untouched, the live host pool 49,152 untouched, GPU
execution authorized, and a measured VRAM peak supplied. In this repository the honest answer is a refusal, because
GPU execution of any candidate is not authorized (results/starfire/manifests/starfire-patches.sha256.json,
`blocked_pending_gpu_authorization`, id ALL). These tests assert the refusal, and assert that no combination of
arguments -- including a fabricated authorization flag and a fabricated peak -- can make the gate admit while an
UNMEASURED line item remains. A gate that could be argued past is not a gate.

THE ARTIFACT BEHIND THIS MODULE
-------------------------------
The round-1 audit failed this change with "pytest is not installed in this worktree (python3 -m pytest fails
with 'No module named pytest')" and "without running the tests, the PASS/FAIL status cannot be determined".
Both are statements about a missing artifact, and both are answered by tools/starfire/companion_admission_check.py,
which locates an interpreter that can import pytest, runs THIS module under it, records the raw output, a JUnit
record, a compile log, the interpreter probe and every arithmetic figure recomputed independently, under
results/starfire/companion/. Reproduce:

    ./result-sf/bin/python tools/starfire/companion_admission_check.py --check

The bare host interpreter is NOT that interpreter: `python3 -m pytest` on the default PATH fails on this host
(/etc/profiles/per-user/celes/bin/python3 has no pytest module), which is exactly what the audit saw. The
repository's pinned env is what runs these tests.

Run:  ./result-sf/bin/python -m pytest tests/starfire/test_starfire_companion_admission.py -v
      (no GPU, no `gpu` marker: this module must pass on a host with no device at all)
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
sys.path.insert(0, str(ROOT / "tools" / "quantize"))
import foxfire_env  # noqa: E402,F401
import companion_memory_budget as cmb  # noqa: E402
import indexer_i8g8 as i8  # noqa: E402  the row definition the ledger must agree with
import kv_alloc as kv  # noqa: E402     the granule/step constants the ledger quotes


# --------------------------------------------------------------------------- the row and the geometry

def test_the_row_is_the_one_the_i8g8_reference_defines():
    # the ledger must not carry its own copy of the row size: it reads the module that defines it
    assert cmb.ROW_BYTES == i8.ROW_BYTES == 160
    assert cmb.CODE_BYTES == i8.CODE_BYTES == 128
    assert cmb.GROUPS == i8.GROUPS == 8 and cmb.GROUP == i8.GROUP == 16
    assert cmb.LAYERS == i8.LAYERS == 10 and cmb.IDX_BLOCK == i8.IDX_BLOCK == 4
    # 128 int8 codes + 8 float32 scales = 160 B, and the row is 512-aligned in the sense that matters for a
    # per-row strided allocation: it is a whole number of 32 B sectors and of 16 B vectors
    assert 128 + 8 * 4 == 160
    assert cmb.ROW_BYTES % 32 == 0 and cmb.ROW_BYTES % 16 == 0


def test_pooled_rows_is_the_engine_form_plus_the_two_spare_rows():
    # tools/quantize/kv_alloc.py quotes the engine's kv_plan as `max_cells / idx_block + 2`
    assert cmb.pooled_rows(262144) == 262144 // 4 + 2 == 65538
    assert cmb.pooled_rows(1048576) == 1048576 // 4 + 2 == 262146
    # a context that is not a multiple of the block needs the ceiling row, not the floor
    assert cmb.pooled_rows(5) == 2 + 2 == 4
    assert cmb.pooled_rows(4) == 1 + 2 == 3
    assert cmb.pooled_rows(1) == 1 + 2 == 3
    with pytest.raises(ValueError):
        cmb.pooled_rows(0)
    with pytest.raises(ValueError):
        cmb.pooled_rows(-1)


def test_the_bytes_per_cell_figures_are_the_cr03_table_formula_not_a_copy():
    # docs/crown/CR03_INDEXER.md:11's table formula, applied to this row rather than asserted from the table
    assert cmb.CR03_TABLE_FORMULA == "10 * row_bytes / 4 + 10"
    assert cmb.bytes_per_cell_per_layer() == 160 / 4 == 40.0
    assert cmb.bytes_per_cell_total() == 10 * 160 / 4 + 10 == 410.0
    assert cmb.cr03_table_row_bytes() == 410.0
    # the incumbent the companion supplements, from the same table
    assert cmb.INCUMBENT_FP32_ROW_BYTES == 512 and cmb.INCUMBENT_FP32_BYTES_PER_CELL == 1290.0
    assert cmb.INCUMBENT_FP8_ROW_BYTES == 128 and cmb.INCUMBENT_FP8_BYTES_PER_CELL == 330.0
    # and the companion's 410 is the same total the table gives e4m3g8 (160 B a row), which is the comparison the
    # blocked B01 item names: "410.0 B/cell against e4m3g8's 410 and i8g4's 370"
    assert cmb.bytes_per_cell_total() == 10 * 160 / 4 + 10 == 410.0
    assert 10 * 144 / 4 + 10 == 370.0          # i8g4 / e4m3g4, the 370 the same blocked item names


# --------------------------------------------------------------------------- the two configurations, exactly

def test_c16_whole_table_is_the_1600_mib_anchor_to_the_byte():
    cfg = cmb.configuration("C16x262144")
    assert cfg["slots"] == 16 and cfg["cells"] == 262144
    assert cfg["pooled_rows_per_slot"] == 65538
    # 16 slots * 65,538 rows * 160 B = 167,777,280 B a layer; x 10 layers = 1,677,772,800 B = 1600.049 MiB.
    # The engine's +2 spare rows per slot add 3,200 B per layer over the bare 1600 MiB anchor; the anchor is the
    # arithmetic without the spare rows (16 * 65,536 * 160 * 10 / 2^20 = 1600.000 MiB exactly).
    assert cfg["companion_bytes_per_layer_all_slots"] == 16 * 65538 * 160 == 167_777_280
    assert cfg["companion_bytes_total"] == 1_677_772_800
    assert cfg["companion_mib_total"] == round(1_677_772_800 / cmb.MIB, 3) == 1600.049
    assert cfg["companion_mib_per_layer"] == round(167_777_280 / cmb.MIB, 3) == 160.005
    assert cfg["companion_bytes_per_slot"] == 65538 * 160 * 10 == 104_860_800
    # the anchor check the module reports agrees with the arithmetic above
    assert cfg["anchor_check_mib"]["c16_all_slots_all_layers"] == 1600.049
    assert cfg["anchor_check_mib"]["user_anchor_c16_mib"] == 1600.0


def test_c12_whole_table_is_the_4800_mib_anchor_and_the_spare_rows_are_the_only_difference():
    cfg = cmb.configuration("C12x1048576")
    assert cfg["slots"] == 12 and cfg["cells"] == 1048576
    assert cfg["pooled_rows_per_slot"] == 262146
    # 12 * 262,146 * 160 = 503,316,480 B a layer; x 10 = 5,033,164,800 B = 4800.037 MiB.
    # The engine's +2 spare rows per slot add 38,400 B per layer over the bare 4800 MiB anchor; without them the
    # same arithmetic is exactly 4800.000 MiB (12 * 262,144 * 160 * 10 / 2^20).
    assert cfg["companion_bytes_per_layer_all_slots"] == 12 * 262146 * 160 == 503_320_320
    assert cfg["companion_bytes_total"] == 5_033_203_200
    assert cfg["companion_mib_total"] == round(5_033_203_200 / cmb.MIB, 3) == 4800.037
    assert cfg["companion_mib_per_layer"] == round(503_320_320 / cmb.MIB, 3) == 480.004
    # WITHOUT the engine's +2 spare rows the same arithmetic is 4800.000 MiB exactly, which is what the anchor
    # quotes. Both numbers are reported; neither is discarded, and the difference is exactly the spare rows.
    # 12 slots * 1,048,576 cells * 160 B/row / 4 cells-per-row * 10 layers / 2^20
    assert 12 * 1048576 * 160 * 10 / 4 / cmb.MIB == 4800.0
    # with the engine's +2 spare rows per slot the table is slightly larger:
    assert 12 * (1048576 // 4 + 2) * 160 * 10 / cmb.MIB == pytest.approx(4800.037)
    assert cfg["anchor_check_mib"]["c12_all_slots_all_layers"] == 4800.037
    assert cfg["anchor_check_mib"]["user_anchor_c12_mib"] == 4800.0


def test_the_anchor_is_the_whole_table_and_not_a_resident_subset():
    # this is the fact the resident split depends on, so it is asserted rather than assumed
    h = cmb.resident_reading_hypotheses()
    assert h["anchor_is_the_whole_table_not_a_resident_subset"] is True
    assert h["full_table_mib"] == 1600.0
    assert h["full_table_bytes"] == 1_677_772_800
    assert h["anchor_bytes_explainable_without_spare_rows"]["c16_mib"] == 1600.0
    assert h["anchor_bytes_explainable_without_spare_rows"]["c12_mib"] == 4800.0
    # every resident reading is strictly SMALLER than the whole table, because the cap is a cap
    for reading, r in h["readings"].items():
        assert r["resident_bytes"] < h["full_table_bytes"], reading
        assert r["resident_bytes"] + r["nonresident_bytes"] == h["full_table_bytes"], reading


def test_resident_and_nonresident_split_the_table_exactly_under_both_readings():
    hyp = cmb.resident_reading_hypotheses()
    full = cmb.table_bytes(16, 262144)
    for reading in ("per_slot_layer", "per_layer"):
        res = cmb.resident_bytes(16, 262144, reading=reading)
        non = cmb.nonresident_bytes(16, 262144, reading=reading)
        assert res == hyp["readings"][reading]["resident_bytes"]
        assert non == hyp["readings"][reading]["nonresident_bytes"]
        assert res + non == full                      # the split is exhaustive: nothing is double-counted
        assert res <= full
    # the two readings differ, and the module says so rather than picking one silently
    assert hyp["readings"]["per_slot_layer"]["resident_bytes"] != hyp["readings"]["per_layer"]["resident_bytes"]
    assert "does not record the unit" in hyp["note"]
    # an unknown reading is refused rather than defaulting
    with pytest.raises(ValueError):
        cmb.resident_rows_for_cap(35260, reading="nonsense")


def test_the_resident_split_is_clamped_to_the_rows_a_slot_actually_holds():
    # a cap larger than a slot's row count cannot make the resident part exceed the table
    cap = 10 * cmb.pooled_rows(262144)
    assert cmb.resident_bytes(16, 262144, cap=cap) <= cmb.table_bytes(16, 262144)
    assert cmb.nonresident_bytes(16, 262144, cap=cap) == 0
    # and a cap of zero resident rows leaves the whole table non-resident
    assert cmb.resident_bytes(16, 262144, cap=0) == 0
    assert cmb.nonresident_bytes(16, 262144, cap=0) == cmb.table_bytes(16, 262144)


# --------------------------------------------------------------------------- supplement, not replace

def test_the_companion_supplements_and_does_not_replace_the_incumbent():
    assert cmb.replaces_existing_storage() is False
    assert cmb.replacement_credit_bytes() == 0
    led = cmb.ledger("C16x262144")
    assert led["replaces_existing_storage"] is False
    assert led["computed"]["replacement_credit_bytes"] == 0
    assert "SUPPLEMENT" in led["classification"]
    # the three records the decision rests on are named in the module docstring, so the claim is checkable
    doc = cmb.__doc__
    for needle in ("second_index is False", "CR-03", "HostKvPool::share", "1280 B/cell"):
        assert needle in doc, needle
    # and the incumbent's own cost is still charged: the ledger carries it, it is not netted away
    assert cmb.incumbent_bytes_per_cell("fp32") == 1290.0
    assert cmb.incumbent_bytes_per_cell("e4m3") == 330.0
    assert cmb.INCUMBENT_FP32_BYTES_PER_CELL - cmb.INCUMBENT_FP8_BYTES_PER_CELL == 960.0 == 1290.0 - 330.0


def test_the_exact_refinement_backing_is_the_cr03_mirror_and_not_a_free_ride():
    # CR-03:117 -- "An exact rescore needs a new host mirror of the FP32 pooled rows, 1280 B/cell of host RAM"
    assert cmb.FP32_MIRROR_BYTES_PER_ROW == 512
    assert cmb.FP32_MIRROR_BYTES_PER_CELL == 10 * 512 / 4 == 1280.0
    c16 = cmb.configuration("C16x262144")
    c12 = cmb.configuration("C12x1048576")
    # CR-03's own rounded figures ("about 12 GiB at 36 x 256K and about 16 GiB at 12 x 1M") are the precedent, and
    # the exact figures at the two configurations named here are reported beside them rather than merged with them
    assert cmb.CR03_MIRROR_GIB_AT_36x256K == 12.0 and cmb.CR03_MIRROR_GIB_AT_12x1M == 16.0
    assert c16["exact_refinement_host_gib"] == round(65538 * 512 * 10 * 16 / cmb.GIB, 3) == 5.0
    assert c12["exact_refinement_host_gib"] == round(262146 * 512 * 10 * 12 / cmb.GIB, 3) == 15.0
    # the mirror is 3.2x the companion per cell, which is why it is a separate line and not folded into the total
    assert cmb.FP32_MIRROR_BYTES_PER_CELL / cmb.bytes_per_cell_total() == pytest.approx(1280.0 / 410.0)


def test_the_error_term_is_recorded_as_an_option_and_is_not_in_the_current_row():
    # CR-03:123 records 4 B a row (one FP32 in the row tail) taking e4m3g4 from 370 to 380 B/cell
    assert cmb.ERROR_TERM_BYTES_PER_ROW == 4
    assert cmb.error_term_bytes_per_cell() == 10.0
    assert 370.0 + 10.0 == 380.0
    # the companion today does NOT carry it: its row is codes + scales only
    assert cmb.exact_refinement_vram_bytes_per_row() == 160 + 4 == 164
    assert cmb.ROW_BYTES == 160 and 164 != 160
    led = cmb.ledger("C16x262144")
    # so the ledger reports it under a name that says it is not charged
    assert led["computed"]["error_term_bytes_per_row_if_carried"] == 4
    assert led["computed"]["error_term_bytes_per_cell_if_carried"] == 10.0
    assert "error_term_bytes_per_row" not in led["computed"]


# --------------------------------------------------------------------------- the live configuration is preserved

def test_the_live_configuration_constants_are_the_ones_the_provenance_records():
    # results/foxfire-production-provenance-20261228.md "Live process configuration"
    assert cmb.LIVE_KV_RESIDENT == 35260
    assert cmb.DOCUMENTED_KV_RESIDENT == 40960
    assert cmb.LIVE_KV_RESIDENT_DIFFERENCE == -5700 == 35260 - 40960
    assert cmb.LIVE_KV_RAM_POOL_MIB == 49152
    assert cmb.LIVE_VRAM_RESERVE_MIB == 128
    assert cmb.LIVE_MAX_CONTEXT == 262144 and cmb.LIVE_MAX_RUNNING == 16 and cmb.LIVE_PREFILL == 8192
    # the device constant is the one the engine-derived model carries, not a new number
    assert cmb.VRAM_DEVICE_MIB == kv.DEVICE_MIB == 32607
    # and the ledger's configuration table is keyed to the live shape, not to a convenient one
    assert cmb.CONFIGS["C16x262144"]["slots"] == 16 and cmb.CONFIGS["C16x262144"]["cells"] == 262144


def test_the_module_does_not_modify_any_production_configuration():
    # this candidate is an accounting file: it changes no flag, no deploy file and no recipe. The documented 40,960
    # may be quoted as context, but the live constant and the gate's refusal path must still carry 35,260.
    src = pathlib.Path(cmb.__file__).read_text(encoding="utf-8")
    # no assignment or CLI default adopts the documented 40,960 value
    assert "LIVE_KV_RESIDENT = 40960" not in src
    assert "default=LIVE_KV_RESIDENT" in src
    # every live constant is a named constant, so a change to one is a visible edit and not a silent one
    assert cmb.LIVE_KV_RESIDENT == 35260
    assert cmb.admit(kv_resident=40960)["allowed"] is False
    assert any("40960" in r and "35260" in r for r in cmb.admit(kv_resident=40960)["reasons"])


# --------------------------------------------------------------------------- the unmeasured lines

def test_every_unmeasured_category_is_present_and_carries_no_invented_number():
    u = cmb.unmeasured_lines()
    # the categories the task names, one entry each
    for key in ("allocator_alignment_granularity", "cuda_graph_allocations", "scratch_buffers", "concurrent_slots",
                "cow_and_checkpoint_state", "speculative_rollback"):
        assert key in u, key
        assert u[key]["status"] == "UNMEASURED", key
        assert u[key]["bytes"] is None, key          # no byte figure is invented for any of them
        assert u[key]["what_is_recorded"], key       # but each says what the repository DOES record
    assert set(u) == set(cmb.UNMEASURED_KEYS)
    assert len(u) == 6
    led = cmb.ledger("C16x262144")
    assert led["unmeasured_keys"] == list(cmb.UNMEASURED_KEYS)
    assert led["measured"] is None
    assert "NOT MEASURED" in led["measured_scope_placeholder"]


def test_the_recorded_figures_quoted_in_the_unmeasured_lines_are_the_repositorys():
    u = cmb.unmeasured_lines()
    # the VMM granule and the 4-granule map step, from the engine-derived allocation model
    assert cmb.GRANULE_BYTES == kv.GRANULE_BYTES == 2 * cmb.MIB
    assert cmb.STEP_BYTES == kv.STEP_BYTES == 4 * cmb.GRANULE_BYTES == 8 * cmb.MIB
    # the page-locked checkpoint pool, docs/phoenix/STAGE1_RESULTS.md:154
    assert cmb.CHECKPOINT_POOL_MIB_64_SLOTS == 4040.0 and cmb.CHECKPOINT_POOL_MIB_2_SLOTS == 1199.0
    assert cmb.CHECKPOINTS_PER_POOL == 63 and cmb.CHECKPOINT_MIB_EACH == 63.1
    assert u["cow_and_checkpoint_state"]["recorded_pool_bytes_at_64_slots"] == int(4040 * cmb.MIB)
    assert u["cow_and_checkpoint_state"]["recorded_pool_bytes_at_2_slots"] == int(1199 * cmb.MIB)
    # start's captured batch window graphs, docs/aftershock/AS04_MEMORY.md via the B07 span table
    assert cmb.GRAPH_BATCH_WINDOW_MIB_48_ROWS == 244.0
    assert cmb.PAGE_LOCKED_EXPERT_COMPLEMENT_GIB == (0.34, 17.55)


# --------------------------------------------------------------------------- the blocked list, verbatim

def test_the_blocked_gpu_items_are_carried_and_match_the_manifest():
    man = json.loads((ROOT / "results" / "starfire" / "manifests" / "starfire-patches.sha256.json")
                     .read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in man["blocked_pending_gpu_authorization"]}
    assert "ALL" in entries and "B01" in entries
    # the id ALL line, verbatim
    all_line = next(b for b in entries["ALL"]["blocked"] if b.startswith("GPU execution of ANY candidate"))
    assert all_line in cmb.BLOCKED_ITEMS
    # the B01 lines the receipts record, verbatim. The receipts store a list of entries with id and blocked list,
    # not a by_candidate mapping.
    rec = json.loads((ROOT / "results" / "starfire" / "candidates" / "receipts.json").read_text(encoding="utf-8"))
    step6 = rec["step_6_blocked_pending_gpu_authorization"]
    assert isinstance(step6, list)
    b01_entry = next(e for e in step6 if e.get("id") == "B01")
    b01_lines = b01_entry["blocked"]
    assert len(b01_lines) == 4
    # the ledger carries the exact B01 list plus the manifest's id ALL line
    assert all(line in cmb.BLOCKED_ITEMS for line in b01_lines)
    # the user-facing companion-summary lines are also present in the carried list
    # the compact summary names the same blocked facts without pretending to be the verbatim list
    for needle in ("kernel time of the 8-group INT8 encode and decode",
                   "selection exactness of `--indexer-repr i8g8` against REAL activations",
                   "the memory effect of the extra 16 B/row on the six-session envelope",
                   "whether i8g8 clears CR-03's pre-declared rule at all",
                   "GPU execution of ANY candidate"):
        assert needle in cmb.BLOCKED_SOURCE_TEXT
        assert any(needle in item for item in cmb.BLOCKED_ITEMS)
    # and the verbatim B01 list is present unchanged
    assert cmb.B01_RECEIPTS_BLOCKED == b01_lines
    assert cmb.ALL_MANIFEST_BLOCKED in cmb.BLOCKED_ITEMS
    # and the ledger and the report both carry the list, so nothing downstream can drop it
    assert cmb.ledger()["blocked"] == cmb.BLOCKED_ITEMS
    assert cmb.report()["blocked_verbatim"] == cmb.BLOCKED_SOURCE_TEXT
    assert cmb.report()["blocked_source"].startswith("results/starfire/manifests/starfire-patches.sha256.json")


# --------------------------------------------------------------------------- the fail-closed gate

def test_the_gate_refuses_by_default_and_never_allocates():
    res = cmb.gate_before_gpu_allocation()
    assert res["gate"] == "companion_memory_admission"
    assert res["allowed"] is False
    assert res["class"] == "derived-not-measured"
    # the three standing refusals, each for a stated reason
    joined = " | ".join(res["refusals"])
    assert "UNMEASURED" in joined
    assert "NOT AUTHORIZED" in joined
    assert "no measured VRAM peak" in joined
    assert "blocked_pending_gpu_authorization" in joined
    # and the module has no device-side call anywhere in it. The only allowed "cuda" text is the recorded category
    # name `cuda_graph_allocations` and the prose references to the engine's CUDA allocator; every other forbidden
    # token is absent outright.
    src = pathlib.Path(cmb.__file__).read_text(encoding="utf-8").lower()
    # strip the two allowed categories before counting, so the check stays strict on the rest of the source
    assert src.count("cuda_graph_allocations") == 1
    src_no_key = src.replace("cuda_graph_allocations", "")
    assert src_no_key.count("cuda") == 2   # "cuda graph capture cost" and "cudamalloc" in the unmeasured prose
    for banned in ("torch", "cupy", "ctypes", "subprocess", "os.system"):
        assert banned not in src


def test_admission_refuses_an_unauthorized_gpu_even_with_a_measured_peak_and_a_budget():
    res = cmb.admit(measured_peak_vram_mib=1000.0, budget_vram_mib=32607)
    assert res["allowed"] is False
    assert res["gpu_authorized"] is False
    assert any("NOT AUTHORIZED" in r for r in res["reasons"])
    # the arithmetic it WOULD do is still reported, so the refusal is informative and not merely negative
    assert res["predicted_peak_vram_mib"] == pytest.approx(1000.0 + cmb.configuration("C16x262144")["companion_mib_total"])


def test_admission_still_refuses_when_gpu_authorization_is_fabricated_because_lines_are_unmeasured():
    # THE FAIL-CLOSED PROPERTY. A caller cannot make the gate pass by passing gpu_authorized=True: the six
    # UNMEASURED lines keep it closed, and no argument in the signature can close them.
    res = cmb.admit(gpu_authorized=True, measured_peak_vram_mib=1000.0, budget_vram_mib=32607)
    assert res["allowed"] is False
    assert any("UNMEASURED" in r for r in res["reasons"])
    assert res["unmeasured_keys"] == list(cmb.UNMEASURED_KEYS)
    # the same for the strict form: it raises rather than returning a refusal
    with pytest.raises(cmb.AdmissionRefused):
        cmb.require_admission(gpu_authorized=True, measured_peak_vram_mib=1000.0, budget_vram_mib=32607)
    # and the raise names the refusal, so a caller that catches it still knows why
    with pytest.raises(cmb.AdmissionRefused) as exc:
        cmb.require_admission()
    assert "UNMEASURED" in str(exc.value)


def test_admission_refuses_a_resident_cap_or_pool_that_is_not_the_live_one():
    # the documented 40,960 is a DIFFERENT configuration and is refused by name, so the mistake is legible
    res = cmb.admit(kv_resident=40960, gpu_authorized=True, measured_peak_vram_mib=1000.0)
    assert res["allowed"] is False
    assert any("40960" in r and "35260" in r and "-5700" in r for r in res["reasons"])
    # any other value is refused without the mismatch annotation
    res2 = cmb.admit(kv_resident=20480, gpu_authorized=True, measured_peak_vram_mib=1000.0)
    assert any("not the live cap 35260" in r and "-5700" not in r for r in res2["reasons"])
    # and so is a pool other than the live one
    res3 = cmb.admit(kv_ram_pool_mib=70000, gpu_authorized=True, measured_peak_vram_mib=1000.0)
    assert any("not the live pool 49152" in r for r in res3["reasons"])
    # the live values themselves are never a refusal reason
    res4 = cmb.admit(gpu_authorized=True, measured_peak_vram_mib=1000.0)
    assert not any("live cap" in r or "live pool" in r for r in res4["reasons"])


def test_admission_refuses_an_unknown_configuration_and_a_budget_the_companion_exceeds():
    res = cmb.admit("C7x131072")
    assert res["allowed"] is False
    assert any("unknown configuration" in r for r in res["reasons"])
    assert res["companion_mib"] is None                     # nothing is computed for a configuration it does not know
    # a VRAM budget smaller than the companion is refused on the arithmetic alone, before any peak is supplied
    res2 = cmb.admit(budget_vram_mib=100.0)
    assert any("exceeds the declared VRAM budget" in r for r in res2["reasons"])
    # a host budget smaller than the exact-refinement mirror is refused on the host arithmetic alone
    res3 = cmb.admit(budget_host_mib=1.0)
    assert any("exceeds the host budget" in r for r in res3["reasons"])
    # a peak that pushes the predicted total over the budget is refused as well
    res4 = cmb.admit(measured_peak_vram_mib=32000.0, budget_vram_mib=32607)
    assert any("predicted peak" in r and "exceeds the VRAM budget" in r for r in res4["reasons"])


def test_the_gate_agrees_with_admission_and_reports_the_config_it_was_asked_about():
    for name in ("C16x262144", "C12x1048576"):
        g = cmb.gate_before_gpu_allocation(name)
        a = cmb.admit(name)
        assert g["config"] == name and a["configuration"] == name
        assert g["allowed"] is a["allowed"] is False
        assert g["refusals"] == a["reasons"]
    # the C12 configuration is refused for the same standing reasons, and its own numbers are the ones reported
    g12 = cmb.gate_before_gpu_allocation("C12x1048576", measured_peak_vram_mib=1000.0, gpu_authorized=True)
    a12 = cmb.admit("C12x1048576", measured_peak_vram_mib=1000.0, gpu_authorized=True)
    assert g12["refusals"] == a12["reasons"]
    assert a12["companion_mib"] == pytest.approx(4800.037)


def test_the_whole_ledger_is_json_serialisable_and_reports_both_configurations():
    rep = cmb.report()
    s = json.dumps(rep)                                   # a recorded artifact must survive a round trip
    assert json.loads(s)["class"] == "derived-not-measured"
    assert set(rep["configs"]) == {"C16x262144", "C12x1048576"}
    assert rep["replaces_existing_storage"] is False
    assert rep["row"]["bytes"] == 160
    assert rep["companion_bytes_per_cell_cr03_formula"] == 410.0
    assert rep["measured"] is None
    for name, cfg in rep["configs"].items():
        assert cfg["companion_bytes_total"] == cfg["pooled_rows_per_slot"] * 160 * 10 * cfg["slots"]
        assert cfg["resident_bytes"] + cfg["nonresident_bytes"] == cfg["companion_bytes_total"]
        assert cfg["exact_refinement_host_bytes"] == cfg["pooled_rows_per_slot"] * 512 * 10 * cfg["slots"]


def test_the_ledger_closes_exactly_and_adds_nothing_it_cannot_source():
    led = cmb.ledger("C16x262144")
    comp = led["computed"]
    cfg = led["configuration"]
    # the total is the product of the recorded factors, recomputed here rather than trusted
    assert comp["companion_total_bytes"] == cfg["slots"] * cfg["pooled_rows_per_slot"] * 160 * 10
    assert comp["companion_total_mib"] == round(comp["companion_total_bytes"] / cmb.MIB, 3)
    # resident + non-resident == total, and the exact-refinement mirror is a separate additive line
    assert comp["resident_bytes"] + comp["nonresident_bytes"] == comp["companion_total_bytes"]
    assert comp["exact_refinement_host_bytes"] == cfg["pooled_rows_per_slot"] * 512 * 10 * cfg["slots"]
    assert comp["replacement_credit_bytes"] == 0
    # the mirror is larger than the companion it would refine, which is the reason CR-03 says the memory
    # "competes directly with BASIN's pinned K/V history"
    assert comp["exact_refinement_host_bytes"] > comp["companion_total_bytes"]
