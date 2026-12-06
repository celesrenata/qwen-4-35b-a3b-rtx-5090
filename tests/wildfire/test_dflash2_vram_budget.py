"""dflash2_vram_budget.py on the real G-02 and G-01 engine logs: the auto-sizing arithmetic is replayed, the margin's sign asserted, and H2 read from the sources."""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_vram_budget as vb  # noqa: E402

RAW = ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1"
G02 = next((RAW / "g02-dump-short-updf/home/.cache/basalt").glob("*/engine.log")).read_text(errors="replace")
G01 = next((RAW / "g01-bf16-updf/home/.cache/basalt").glob("*/engine.log")).read_text(errors="replace")
PIN = ROOT / "work/upstream/basalt"


def test_g02_log_facts():
    f = vb.parse_log(G02)
    assert (f["free_after_sessions_gib"], f["free_at_sizing_gib"], f["reserve_mib"], f["late_mib"], f["draft_head_mib"]) == (28.22, 26.46, 1024, 158, 0)
    assert f["auto_slots"] == f["cache_slots"] == f["prefilled"] == f["prefilled_of"] == f["profile_slots"] == 10240
    assert f["prefilled_mb"] == 18120 and f["cache_gib"] == 16.88 and f["hc8_mib"] == 347 and f["dflash2_device_weight_bytes"] == 790_757_456
    assert f["verify_error"] and f["no_pool"] and f["prompt_path"] == "own_buffers"


def test_auto_sizing_arithmetic_is_replayed_and_the_margin_is_positive():
    g02 = vb.parse_log(G02)
    b = vb.budget(g02, vb.parse_log(G01), vb.smallest_context(600, 512), vb.h2_from_source(PIN if PIN.exists() else None))
    assert b["auto_replay_matches_log"] and b["auto_replay_slots"] == 10240
    assert b["margin_positive"] and 8000 < b["margin_after_cache_and_reserve_mib"] < 9000        # 27,095 - 17,281 - 1,182 MiB
    assert b["uncapped_auto_slots"] > 10240                                                      # the VRAM would hold more than the profile
    assert "does not fail on VRAM" in b["why_auto_fails"]
    assert b["decision"]["expert_cache"] == 10240 and b["decision"]["vram_reserve_mib"] == 1024 and b["decision"]["flags_removed"] == ["--no-capture", "--no-pool"]
    assert b["diagnostic_mode_allocations"]["device_bytes"] == 0


def test_the_budget_table_closes_at_the_logged_free_vram():
    b = vb.budget(vb.parse_log(G02), None, None, {})
    free_sizing = next(r for r in b["rows"] if r["item"].startswith("free VRAM when"))["mib"]
    steps = [r["mib"] for r in b["rows"][:6]]
    assert sum(steps) == pytest.approx(free_sizing, abs=0.5)        # weights placed ... down to the sizing line, the gap itself carried as `difference`
    unattributed = next(r for r in b["rows"] if r["class"] == "difference")
    assert -450 < unattributed["mib"] < -380                         # ~411 MiB, named as not attributed


def test_working_run_shows_the_post_cache_allocations():
    b = vb.budget(vb.parse_log(G02), vb.parse_log(G01), None, {})
    assert b["reference_same_sizing_run"]["free_everything_loaded_mib"] == 9483 and b["reference_same_sizing_run"]["verify_error"] is False
    assert 300 < b["loaded_after_cache_mib"] < 360                    # 27,095 - 17,281 - 9,483 MiB: the verify buffers (114 MiB), graphs, lazy kernels
    assert b["after_everything_loaded_mib_minus_reserve"] == 8459


def test_no_blind_increase_when_the_margin_is_negative():
    g = dict(vb.parse_log(G02))
    g["free_at_sizing_gib"] = 18.0                                    # a hypothetical card with too little room
    b = vb.budget(g, None, None, {})
    assert not b["margin_positive"] and b["decision"]["expert_cache"] is None
    assert vb.auto_slots(18.0, 1024, 158, 0, b["slot_bytes"], 10240) < 10240


def test_smallest_context_rule():
    assert vb.smallest_context(84, 256)["context"] == 4096
    assert vb.smallest_context(600, 512)["context"] == 4096
    assert vb.smallest_context(3000, 1024)["context"] == 4096 and vb.smallest_context(3500, 1024)["context"] == 6144
    assert vb.smallest_context(8000, 512)["context"] == 10240


def test_residency_check_needs_the_whole_profile_resident():
    assert vb.residency_check(G01)["pass"]
    r = vb.residency_check(G02)
    assert not r["pass"] and r["missing_or_unequal"] == ["vram_resident"]   # G-02's cache was full and pre-filled; the engine stopped before it printed the residency summary
    assert vb.ERR_RE.search(G02)
    short = G01.replace("pre-filled 10240 of 10240 slots", "pre-filled 9000 of 10240 slots")
    assert not vb.residency_check(short)["pass"]


@pytest.mark.skipif(not PIN.exists(), reason="the pinned upstream tree is not checked out")
def test_h2_is_confirmed_by_the_sources():
    h = vb.h2_from_source(PIN)
    assert h["confirmed"] and h["graph_hits_needs_pool"] and h["table_filled_only_with_capture"] and h["verify_fails_on_null_table"]
    assert h["verify_error_names_vram"] and h["no_capture_requires_no_pool"]
