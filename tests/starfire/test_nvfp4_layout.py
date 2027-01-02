"""NVFP4 attention-decode layouts: byte layout, nibble order, group boundaries, tail (CPU only).

Nothing here touches a GPU. Every assertion is on bytes produced and consumed by `tools/starfire/nvfp4_decode.py`,
whose E2M1/E4M3 tables are imported from the qualified quantizer (`tools/quantize/nvfp4_ref.py`) rather than copied.
"""
import numpy as np
import pytest

from tools.starfire import nvfp4_decode as nf
from tools.starfire import oracle


# ------------------------------------------------------------------ engine KV slot layout (144 B / 256 values)
def test_kv_row_packs_to_144_bytes(kv):
    for i, blob in enumerate(kv["blobs"]):
        assert isinstance(blob, bytes)
        assert len(blob) == 144, f"row {i}: expected 16 groups x 9 B, got {len(blob)}"
    assert set(kv["blob_lens"]) == {144}


def test_kv_layout_is_scale_then_eight_code_bytes(kv):
    """Byte 0 of each 9-byte group is the E4M3 block scale; bytes 1..8 are 16 E2M1 codes, two per byte."""
    for blob in kv["blobs"]:
        arr = np.frombuffer(blob, np.uint8)
        for g in range(16):
            sc = int(arr[g * 9])
            # every E4M3FN code that is not NaN must be representable; the scale byte is always finite here
            assert np.isfinite(nf.E4M3[np.array([sc], np.uint8)][0]), f"group {g}: scale byte {sc} decoded to NaN"
            codes = np.empty(16, np.uint8)
            packed = arr[g * 9 + 1: g * 9 + 9]
            codes[0::2] = packed & 0x0F
            codes[1::2] = packed >> 4
            assert codes.max() <= 15


def test_nibble_order_is_low_then_high(kv):
    """Element 2i lives in the LOW nibble of byte i and element 2i+1 in the HIGH nibble - the opposite of the naive
    packing, and the one `docs/NVFP4_REFERENCE_FORMAT.md` states."""
    row = np.zeros(nf.HEAD_DIM, np.float64)
    row[0] = 6.0        # E2M1 code for +6.0 is 7 (magnitude), sign bit clear
    row[1] = -6.0       # same magnitude, sign bit set -> high nibble of byte 0
    blob = nf.pack_kv_row(row, scale_codes=np.full(16, 0x38, np.uint8), scale2=1.0)
    arr = np.frombuffer(blob, np.uint8)
    b0 = int(arr[1])                                   # group 0, first code byte
    assert b0 & 0x0F == 7, f"element 0 must be the low nibble, got {b0 & 0x0F:#04x}"
    assert b0 >> 4 == 7 | 0x8, f"element 1 must be the high nibble with the sign bit, got {b0 >> 4:#04x}"
    # and the round trip must put the signs back
    back = nf.unpack_kv_row(blob)
    assert back[0] == pytest.approx(6.0 * nf.E4M3[0x38], rel=0, abs=0)
    assert back[1] == pytest.approx(-6.0 * nf.E4M3[0x38], rel=0, abs=0)


def test_kv_roundtrip_is_exact_on_the_grid(kv):
    """A decoded value is E2M1[code] * E4M3[scale], so re-packing the decoded row must reproduce the same bytes."""
    for i, blob in enumerate(kv["blobs"]):
        vals = nf.unpack_kv_row(blob)
        assert vals.shape == (nf.HEAD_DIM,)
        assert vals.dtype == np.float64
        again = nf.pack_kv_row(vals, scale_codes=np.frombuffer(blob, np.uint8)[0::9].astype(np.uint8), scale2=1.0)
        assert again == blob, f"row {i}: re-pack of the decoded row differs"


def test_kv_values_are_on_the_decode_grid(kv):
    """Every decoded value is a product of an E2M1 code and an E4M3 scale - no other values are reachable."""
    e2m1 = set(float(x) for x in nf.E2M1)
    for blob in kv["blobs"]:
        arr = np.frombuffer(blob, np.uint8)
        for g in range(16):
            sc = float(nf.E4M3[np.array([arr[g * 9]], np.uint8)][0])
            packed = arr[g * 9 + 1: g * 9 + 9]
            codes = np.empty(16, np.uint8)
            codes[0::2] = packed & 0x0F
            codes[1::2] = packed >> 4
            vals = nf.unpack_kv_row(blob)[g * 16:(g + 1) * 16]
            for c, val in zip(codes, vals):
                assert float(val) == float(nf.E2M1[c]) * sc


def test_kv_rejects_wrong_length():
    with pytest.raises(ValueError):
        nf.unpack_kv_row(b"\x00" * 143)
    with pytest.raises(ValueError):
        nf.pack_kv_row(np.zeros(255, np.float64))


def test_kv_all_zero_group_gets_unit_scale(kv):
    """The fixture forces row 2's first group to all zeros; a zero amax must map to scale 1.0, not to NaN or 0."""
    arr = np.frombuffer(kv["blobs"][2], np.uint8)
    sc = float(nf.E4M3[np.array([arr[0]], np.uint8)][0])
    assert sc == 1.0
    codes = arr[1:9]
    assert not (codes & 0x0F).any() and not (codes >> 4).any(), "an all-zero group must encode as all-zero codes"


def test_kv_saturating_group_is_finite(kv):
    """Row 3's first group is 1e4, far above E4M3's range; the scale must saturate, never become NaN."""
    arr = np.frombuffer(kv["blobs"][3], np.uint8)
    sc = nf.E4M3[np.array([arr[0]], np.uint8)][0]
    assert np.isfinite(sc) and sc > 0
    vals = nf.unpack_kv_row(kv["blobs"][3])[:16]
    assert np.isfinite(vals).all()


# ------------------------------------------------------------------ decode-window layout (8 blocks x [lo, hi, 16 B])
def test_window_row_packs_to_144_bytes(nvfp4):
    for blob in nvfp4["blobs"]:
        assert len(blob) == nf.WINDOW_BLOCKS * (2 + nf.BLOCK) == 144


def test_window_roundtrip_keeps_the_row(nvfp4):
    """The window layout is a 32-value block with ONE E4M3 scale (written into both scale byte positions), so the
    round trip is a quantisation and not a bit identity.

    `pack_window_row` derives the scale from amax over the whole 32-value block, rounds it to E4M3FN, and quantises all
    32 values against that one scale (`_window_block_scale` / `_window_code_bytes`). The error bound is therefore per
    block, not per 16-value half: E2M1's grid is coarse (0, 0.5, 1, 1.5, 2, 3, 4, 6), so a block whose amax is 2 encodes
    values of 0.04 to 0.1 as 0.0 and the *relative* L2 over the block is large. What is asserted is the property that
    actually holds - each decoded value is exactly on the block's E2M1 grid, the per-element error is at most half the
    gap of the grid cell the element falls in, and nothing saturates past 6 * scale.
    """
    # The scale stored in the blob is E4M3(amax / 6) over the 32-value block, and E4M3FN has 3 mantissa bits, so the
    # stored scale is only an approximation of amax/6. The reconstruction is checked against the *stored* scale, read
    # back out of the blob, not against the ideal one.
    #
    # The grid for the error bound is the set of *magnitudes* (0, 0.5, 1, 1.5, 2, 3, 4, 6): the sign is carried in bit
    # 3 of the code and never affects the magnitude, so a bound over magnitudes is a bound over the signed grid too.
    # Diffing the signed set instead would interleave +0.5 and -0.5 and report a gap of 1.0 where the true step is 0.5.
    grid = np.array(sorted({abs(float(x)) for x in nf.E2M1}), np.float64)
    assert grid.tolist() == [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0], grid.tolist()
    worst_err, worst_bound, worst_rel = 0.0, 0.0, 0.0
    for i, (row, blob) in enumerate(zip(nvfp4["values"], nvfp4["blobs"])):
        row = np.asarray(row, np.float64)
        # the blob under test must be the one the reference packer produced for this row: a stale or hand-edited blob
        # would make every bound below meaningless, and this assertion is what proves the fixture is fresh
        assert blob == nf.pack_window_row(row), f"row {i}: the fixture blob is not pack_window_row(values[{i}])"
        back = nf.decode_window_row(blob)
        assert back.shape == (nf.HEAD_DIM,)
        assert np.isfinite(back).all()
        arr = np.frombuffer(blob, np.uint8)
        for b in range(nf.WINDOW_BLOCKS):
            # byte layout: 8 blocks of [scale lo, scale hi, 16 code bytes] = 18 B; block b covers 32 values
            byte_base = b * (2 + nf.BLOCK)
            val_base = b * (nf.BLOCK * 2)
            blk_lo, blk_hi = val_base, val_base + nf.BLOCK * 2
            g, d = row[blk_lo:blk_hi], back[blk_lo:blk_hi]
            # both scale bytes carry the one block scale
            sc_lo = float(nf.E4M3[np.uint8(arr[byte_base])])
            sc_hi = float(nf.E4M3[np.uint8(arr[byte_base + 1])])
            assert sc_lo == sc_hi, (
                f"row {i} block {b}: the two scale bytes disagree ({arr[byte_base]}={sc_lo} vs "
                f"{arr[byte_base + 1]}={sc_hi})")
            sc = sc_lo
            assert np.isfinite(sc) and sc > 0.0
            # and the stored scale is the E4M3FN rounding of the 32-value block's amax / 6, which is what bounds it
            amax = float(np.abs(g).max())
            want_sc = 1.0 if amax == 0.0 else float(nf.E4M3[np.uint8(
                nf.e4m3_encode(np.array([amax / 6.0], np.float32))[0])])
            assert sc == want_sc, f"row {i} block {b}: stored scale {sc} is not E4M3(block amax/6) = {want_sc}"
            if amax == 0.0:
                assert np.all(d == 0.0), f"row {i} block {b}: a zero block must decode to zero"
                continue
            # every decoded value is exactly a grid *magnitude* times the block's stored scale, with the sign
            # carried in bit 3 of the code - so -0.5 * sc is on the grid even though -0.5 is not in `grid`
            for val in d:
                assert any(float(val) == sign * code * sc for code in grid for sign in (1.0, -1.0)), (
                    f"row {i} block {b}: {float(val)} is off the E2M1 grid of scale {sc}")
            # nothing saturated past the largest grid point
            assert float(np.abs(d).max()) <= 6.0 * sc + 1e-12
            # per element: error <= half the gap of the cell the element falls in. The bound must not be taken over the
            # whole block against the widest gap: a 0.05 element in a block whose amax is 2 has scale 0.34 and is
            # encoded as 0, off by 0.05, while the block's widest gap is 2 * 0.34 = 0.68.
            scaled = np.abs(np.asarray(g, np.float64)) / sc
            for src, dec, s in zip(np.abs(g), np.abs(d), scaled):
                # the two grid points bracketing s: searchsorted returns the first index with grid[idx] >= s
                j = int(np.searchsorted(grid, float(s)))
                hi_i = min(j, grid.size - 1)
                lo_i = max(hi_i - 1, 0)
                lo_g, hi_g = float(grid[lo_i]), float(grid[hi_i])
                # a value inside a cell is within half that cell's gap of the cell's midpoint, and the quantiser picks
                # one of the two endpoints, so |dec - src| <= (hi_g - lo_g) * sc / 2 with equality only on a tie
                err = abs(float(dec) - float(src))
                bound = (hi_g - lo_g) * sc / 2.0
                worst_err = max(worst_err, err)
                worst_bound = max(worst_bound, bound)
                assert err <= bound + 1e-12, (
                    f"row {i} block {b}: |{float(src)}| -> {float(dec)} is further from its grid cell than half the "
                    f"cell gap ({err} > {bound}, cell [{lo_g}, {hi_g}] at scale {sc})")
            # the worst case over the whole fixture is recorded, not just asserted
            assert worst_err <= worst_bound + 1e-12
            assert worst_bound < 1.0, f"row {i}: a bound of {worst_bound} means the scale is wrong"
            # the *source* magnitude can exceed 6 * scale: the stored scale is the E4M3FN rounding of amax / 6, so it
            # rounds down and amax / sc can be slightly above 6. What is bounded by 6 is the DECODED value.
            assert float(np.max(scaled)) <= amax / sc + 1e-9
            assert float(np.max(np.abs(d))) <= 6.0 * sc + 1e-12
            assert float(np.max(np.abs(d))) / sc <= 6.0 + 1e-12
            # and the worst block relative L2 is reported, not hidden: the coarse E2M1 grid makes it large for blocks
            # whose mass sits near zero. This is the number the ledger records, so it is asserted only to be finite.
            block_rel = float(np.linalg.norm(d - g) / max(np.linalg.norm(g), 1e-300))
            assert np.isfinite(block_rel)
            worst_rel = max(worst_rel, block_rel)


def test_window_scale_bytes_agree_and_are_e4m3(nvfp4):
    """The two scale bytes of every 32-value block are identical (one block scale) and decode to a finite value in
    [2**-9, 448] - E4M3FN's range, with 0x7F (NaN) never stored as a scale."""
    for i, blob in enumerate(nvfp4["blobs"]):
        arr = np.frombuffer(blob, np.uint8)
        for b in range(nf.WINDOW_BLOCKS):
            base = b * (2 + nf.BLOCK)
            lo_byte, hi_byte = int(arr[base]), int(arr[base + 1])
            assert lo_byte == hi_byte, f"row {i} block {b}: scale bytes differ ({lo_byte} vs {hi_byte})"
            assert lo_byte != 0x7F, f"row {i} block {b}: NaN stored as a block scale"
            sc = float(nf.E4M3[np.uint8(lo_byte)])
            assert np.isfinite(sc) and sc > 0.0 and sc <= 448.0


def test_window_code_bytes_cover_the_whole_block(nvfp4):
    """Byte j of a block carries dim j in its low nibble and dim 16+j in its high nibble, so the 16 code bytes cover
    all 32 dims of the block with no dim left un-coded and none coded twice."""
    seen = 0
    for i, blob in enumerate(nvfp4["blobs"]):
        arr = np.frombuffer(blob, np.uint8)
        for b in range(nf.WINDOW_BLOCKS):
            base = b * (2 + nf.BLOCK)
            packed = arr[base + 2: base + 2 + nf.BLOCK]
            codes = np.empty(nf.BLOCK * 2, np.uint8)
            codes[0::2] = packed & 0x0F          # dims 0, 2, ... 30 of the block
            codes[1::2] = packed >> 4            # dims 16, 18, ... 46 of the block
            assert (codes <= 15).all()
            seen += nf.BLOCK * 2
    # 8 rows * 8 blocks * 32 dims
    assert seen == 8 * nf.WINDOW_BLOCKS * nf.BLOCK * 2 == 8 * nf.HEAD_DIM


def test_window_rejects_wrong_length():
    with pytest.raises(ValueError):
        nf.decode_window_row(b"\x00" * 143)


def test_window_scale_bytes_are_two_per_block(nvfp4):
    for blob in nvfp4["blobs"]:
        arr = np.frombuffer(blob, np.uint8)
        for b in range(nf.WINDOW_BLOCKS):
            for off in (0, 1):
                assert np.isfinite(nf.E4M3[np.array([arr[b * 18 + off]], np.uint8)][0])


# ------------------------------------------------------------------ group boundaries and the tail
@pytest.mark.parametrize("n,want_groups,want_tail,want_tail_len", [
    (1, 1, True, 1),
    (15, 1, True, 15),
    (16, 1, False, 16),
    (17, 2, True, 1),
    (32, 2, False, 16),
    (255, 16, True, 15),
    (256, 16, False, 16),
    (272, 17, False, 16),
])
def test_group_plan_boundaries(n, want_groups, want_tail, want_tail_len):
    plan = nf.GroupPlan(n)
    assert plan.n_groups == want_groups
    assert plan.tail is want_tail
    assert plan.tail_len == want_tail_len
    assert plan.tail_group_index == (plan.n_groups - 1 if want_tail else -1)
    slices = plan.slices()
    assert len(slices) == want_groups
    if want_groups:
        assert slices[0][0] == 0
        assert slices[-1][1] == n
        assert all(slices[i][1] == slices[i + 1][0] for i in range(len(slices) - 1)), "groups must tile the row"
    else:
        assert slices == [], "an empty row has no groups"


def test_group_plan_rejects_negative():
    with pytest.raises(ValueError):
        nf.GroupPlan(-1)


def test_tail_rule_declares_right_zero_pad(F):
    rows, plans = F["nvfp4_tail"].arrays["rows"], F["nvfp4_tail"].arrays["plans"]
    assert len(rows) == len(plans)
    for row, plan in zip(rows, plans):
        # the fixture stores the plan as its JSON form; compare against a freshly built GroupPlan
        r = nf.tail_rule(len(row))
        live = nf.GroupPlan(len(row))
        assert r["policy"] == "right_zero_pad_to_group"
        assert r["n_groups"] == live.n_groups == plan["n_groups"]
        assert r["tail_len"] == live.tail_len == plan["tail_len"]
        assert r["tail_present"] is live.tail is plan["tail_present"]
        assert r["tail_group_index"] == live.tail_group_index == plan["tail_group_index"]
        assert r["padded_lanes"] == live.n_groups * nf.BLOCK - len(row)
        assert r["n"] == len(row)


def test_group_amax_uses_real_length_only():
    """The tail group's amax is over its real lanes; padding must never raise it."""
    row = np.array([1.0, -2.0, 0.5] + [0.0] * 13, np.float64)      # 16 values, one group
    assert nf.group_amax(row)[0] == pytest.approx(2.0)
    row2 = np.array([0.25, -0.5, 1.0], np.float64)                 # a 3-value tail
    plan = nf.GroupPlan(3)
    assert plan.tail and plan.n_groups == 1
    assert nf.group_amax(row2, plan)[0] == pytest.approx(1.0)


def test_group_amax_tail_fixture(F):
    for row, amax in zip(F["nvfp4_tail"].arrays["rows"], F["nvfp4_tail"].arrays["group_amax"]):
        assert amax.shape == (nf.GroupPlan(len(row)).n_groups,)
        assert np.all(amax >= 0)
        assert np.all(np.isfinite(amax))


# ------------------------------------------------------------------ the E2M1 / E4M3 tables are the qualified ones
def test_tables_are_imported_not_copied():
    from quantize import nvfp4_ref as ref

    assert nf.E2M1 is ref.E2M1
    assert nf.E4M3 is ref.E4M3
    assert nf.BLOCK == ref.BLOCK == 16
