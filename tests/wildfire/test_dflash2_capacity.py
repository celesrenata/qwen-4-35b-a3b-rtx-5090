"""dflash2_capacity: the arithmetic of the DFlash 2 allocations against the numbers the task and the source give."""
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_capacity as dc  # noqa: E402
def test_draft_kv_ring_and_section_constants():
    assert dc.kv_bytes_per_token() == 5120
    assert dc.ring_cap() == 2112
    assert dc.ring_bytes(1) == 10_813_440 and dc.ring_bytes(6) == 6 * 10_813_440
    assert dc.SECTION_BYTES == 790_326_352
def test_lane_buffers_and_plan_understatement():
    parts, lane = dc.lane_bytes()
    assert lane == 146_825_216 and sum(parts.values()) == lane
    assert dc.plan_taps_bytes() == 125_829_120
    assert dc.document()["plan_understates_lanes_by"] == 2 * lane - 125_829_120 - 64 * 2**20 == 100_712_448
def test_nvfp4_projection_rounding_saves_between_the_claim_and_the_section():
    sec, bf, rounded = dc.rounded_section_bytes()
    assert bf - rounded == dc.SECTION_BYTES - sec == 368_640_000
    assert 306 < (dc.SECTION_BYTES - sec) / dc.MIB < 360       # PR 1341 claims 306 MiB net of the rounded formats' workspace
def test_nvfp4_kv_equations_and_mtp_comparison():
    assert dc.nvfp4_main_kv(8192) == 73_575_424 + 7310 * 8192
    assert dc.mtp_draft_kv(65536) == 3552 + 705 * 65536
    m = dc.model(1, 131072)
    assert m["dflash2"]["draft_kv_vs_positions"] == 0
    assert m["dflash2_minus_mtp"] == m["dflash2_total_known"] - (279 * 2**20 + 3552 + 705 * 131072)
    assert 1_100_000 < dc.break_even_positions() < 1_200_000      # DFlash 2 BF16 beats the MTP's growing draft KV only past about 1.14 M positions
    assert dc.model(1, 1_572_864)["dflash2_minus_mtp"] < 0 < dc.model(1, 131072)["dflash2_minus_mtp"]
def test_throughput_requirement_arithmetic():
    assert dc.requirement(412, 5.02) == 2.06824 and round(dc.requirement(600, 5.02), 3) == 3.012
def test_committed_json_matches_the_model(tmp_path):
    out = tmp_path / "c.json"
    assert dc.main(["--json", str(out)]) == 0
    assert json.loads(out.read_text())["draft_kv_bytes_per_token"] == 5120
