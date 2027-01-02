"""STARFIRE S5-ANALYSIS: the missing fused QSA Q/K/V projection -- the model's invariants (tools/starfire/qsa_qkv_fusion.py).

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. These tests pin the ARITHMETIC of the analysis: that fusion saves zero
weight bytes, that the removable activation re-read is bounded, that the launch count drops by exactly 20 per
window, and that a 3-slot triple kernel at the production int8-row format is over the 99 KiB shared-memory cap
by exactly the number the analysis claims. They carry NO durations, NO occupancy and NO speedup claim; every
quantity that could make fusion faster or slower on the device is recorded as blocked pending GPU authorization
(see the module's `blocked_pending_gpu_authorization` list and docs/starfire/QSA_FUSED_QKV_ANALYSIS.md).

Provenance the tests below pin: the analysis is of Strata PR #8684's `dense_i8_tc_q8_multi_mmvq` (QSA Q+K+V
fusion) against the Basalt engine's record_qsa.cpp path (three separate dense_proj calls on three PDL streams,
per the six-item audit in patches/starfire/basalt-sglang/README.md). The five other safe-tier items already
exist in Basalt and are NOT reimplemented here. The S4 pair-ring-depth candidate is untouched by this file.

Run:  pytest tests/starfire/test_starfire_s5_qsa_qkv_fusion.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import qsa_qkv_fusion as qf  # noqa: E402
import pair_ring as pr  # noqa: E402


def test_qsa_shapes_match_the_recorded_geometry():
    # docs/ARCHITECTURE.md: q_proj 8192x2048 (2x the 16x256 query width), o_proj 2048x4096;
    # docs/phoenix/QSA_RESTORE.md: attn_q 8192x2048, attn_k 512x2048, attn_v 512x2048.
    assert qf.N_EMBD == 2048
    assert qf.N_OUT_Q == 8192 == 16 * 2 * 256
    assert qf.N_OUT_K == 512 == 2 * 256
    assert qf.N_OUT_V == 512 == 2 * 256
    assert qf.N_QSA_LAYERS == 10  # every 4th of 40 layers (docs/HAWKEYE_ALLOCATION.md)


def test_fusion_saves_zero_weight_bytes():
    # The whole point of the dispatch's "do not assume fusion is faster": the weight traffic is unchanged.
    # Each of the three matrices is read exactly once per layer per window in BOTH arms; a GEMV is
    # weight-bound and splitting it across three launches does not make a launch read its matrix twice.
    wt = qf.weight_traffic_delta_bytes()
    assert wt["weight_bytes_saved_by_fusion"] == 0
    # the bytes read per layer are the three matrices' int8-row sizes, codes + one fp32 scale per row:
    per_layer = wt["weight_bytes_read_per_layer_per_window"]
    assert per_layer == 8192 * (2048 + 4) + 512 * (2048 + 4) + 512 * (2048 + 4)
    assert per_layer == qf.qsa_qkv_weight_bytes()["total"]
    # and the three matrices' sizes individually:
    w = qf.qsa_qkv_weight_bytes()
    assert w["attn_q"] == 8192 * 2052
    assert w["attn_k"] == w["attn_v"] == 512 * 2052
    # the removable traffic is the 2nd and 3rd launch's x re-read, bounded, NOT a measurement:
    b = wt["removable_x_reread_bytes_per_layer_per_window_bound"]
    row = 2048 + 2048 // 64
    assert b["rows_1"] == 2 * row
    assert b["rows_8"] == 2 * 8 * row
    assert b["rows_18"] == 2 * 18 * row
    assert b["rows_1"] < b["rows_8"] < b["rows_18"]
    # the bound is tiny against the weights it sits beside: at 18 rows it is 74,880 B against 18.9 MB:
    assert b["rows_18"] / per_layer < 0.005


def test_launch_count_drops_by_twenty_per_window_and_the_caveat_is_pdl():
    lo = qf.launches_removed_per_window()
    assert lo["today"]["per_layer"] == 3
    assert lo["today"]["all_10_layers"] == 30
    assert lo["fused_triple"]["per_layer"] == 1
    assert lo["fused_triple"]["all_10_layers"] == 10
    assert lo["removed_per_window"] == 20
    # the three calls run on three PDL streams; the model must NOT claim the full launch cost is removable:
    assert "PDL" in lo["caveat"]
    assert "no CPU model" in lo["caveat"]


def test_triple_kernel_at_production_format_is_over_the_cap_and_by_exactly_that_much():
    # A dense_tc-style Q+K+V kernel at n_in 2048 with three int8-row tiles:
    #   base 6,272 B + 3 * 32,768 B slot = 104,576 B = 102.1 KiB > the 99 KiB cap (SMEM_CAP = 99 * 1024).
    # This is the same overage S4's depth-3 ring hits at the same shape (pair_ring.py's kMoe/kA3b row),
    # which is why the analysis says the fusion cannot reuse the pair kernel's shape at this format.
    adm = qf.triple_admission()
    i8 = adm["int8-row (kNativeI8Row 1001) x3"]
    assert i8["slot_bytes"] == 32768          # 16 rows * (2048/256) super-blocks * 256 B
    assert i8["total"] == 6272 + 3 * 32768 == 104576
    assert i8["fits_cap_99k"] is False
    assert i8["over_cap_by_bytes"] == 3200
    # Q4_K x3 fits (the same 60.1 KiB S4's depth-3 kMoe row fits at):
    q4 = adm["Q4_K (12) x3"]
    assert q4["fits_cap_99k"] is True
    assert q4["total"] == 61568
    # the mixed case takes the LARGEST tile (the pair kernel's slot is max(tb0, tb1); the triple's is the
    # max over all three), so it is over by the same 3,200 B:
    assert adm["mixed: Q int8-row, K/V Q4_K"]["over_cap_by_bytes"] == 3200


def test_the_pair_reference_and_the_triple_agree_on_the_overage():
    # Cross-check against pair_ring.py's own numbers: the pair at depth 3 int8-row kA3b is 102.1 KiB,
    # over by 3,200 B (README "The honest finding on S4"). The triple's overage at the same width is the
    # SAME 3,200 B, because the triple adds one more slot of the same 32,768 B size and the cap arithmetic
    # is linear in the slot count.
    ref = qf.pair_vs_triple_smem()
    assert ref["pair_depth3_int8row_kib"] == 102.1
    assert ref["pair_depth3_int8row_over_cap_by"] == 3200
    adm = qf.triple_admission()
    assert adm["int8-row (kNativeI8Row 1001) x3"]["over_cap_by_bytes"] == ref["pair_depth3_int8row_over_cap_by"]
    # and the pair at depth 2 (today's kernel) is under the cap, 70.1 KiB:
    assert ref["pair_depth2_int8row_kib"] == 70.1


def test_the_verdict_claims_no_speed_and_names_the_blocked_items():
    v = qf.verdict()
    assert v["timing"] is None                       # no durations, by construction
    assert v["fusion_is_not_assumed_faster"] is True
    assert v["weight_traffic"]["weight_bytes_saved_by_fusion"] == 0
    # the four blocked items are the four GPU quantities the analysis refuses to guess:
    blocked = " ".join(v["blocked_pending_gpu_authorization"])
    assert "nsys" in blocked                         # launch gaps inside a captured graph
    assert "L2" in blocked                           # the x re-read's cache behaviour
    assert "occupancy" in blocked                    # register count / occupancy of a triple kernel
    assert "bit-exactness" in blocked                # parity against the three separate calls
    # and the recommendation must be "measure first, kernel later", not "build it":
    assert "do not write the kernel" in v["conclusion"]
    assert "nsys" in v["conclusion"]


def test_no_strata_optimization_is_reimplemented_and_s4_is_untouched():
    # The dispatch's two constraints, asserted so a future edit cannot quietly break them:
    # (1) the five safe-tier items that already exist in Basalt are not proposed here;
    # (2) the S4 pair-ring-depth candidate stays an independent experiment.
    v = qf.verdict()
    assert "dense_tc_pair" in v["not_reimplemented"] or "GDN QKV+Z" in v["not_reimplemented"]
    assert "UNTOUCHED" in v["pair_ring_depth_candidate"]
    # this file adds no patch, no flag and no gate: the only engine-side artifact would be a new kernel,
    # and the verdict says not to write it. The module defines no gate helper:
    assert not hasattr(qf, "gate_value") or qf.gate_value is pr.gate_value  # reused, not redefined
    # and the analysis module imports pair_ring's constants rather than re-deriving them:
    assert qf.SMEM_CAP is pr.SMEM_CAP
    assert qf.K_NATIVE_I8_ROW is pr.K_NATIVE_I8_ROW


def test_the_model_is_deterministic_and_pure():
    # Same inputs, same outputs, twice; no clock, no randomness, no I/O:
    a, b = qf.verdict(), qf.verdict()
    assert a == b
    assert qf.triple_admission() == qf.triple_admission()
    assert qf.weight_traffic_delta_bytes() == qf.weight_traffic_delta_bytes()
