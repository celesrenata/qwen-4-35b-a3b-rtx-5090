"""GRIDLOCK cells (gen_gridlock_cells.py): committed file equals the generator, arms and concurrency, the exact F-06 cell, corrected MTP cells, trace cells,
preserved findings, and preflight certification of every cell. CPU only."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells as gg  # noqa: E402
import o2_cells  # noqa: E402
import preflight as pf  # noqa: E402
DOC = gg.document()
CELLS = {c["id"]: c for c in DOC["cells"]}
def test_committed_files_equal_the_generator():
    assert gg.main(["--check"]) == 0
def test_cells_validate_against_the_cell_schema():
    eng = o2_cells.known_engines() | {"UPDF"}
    assert [e for c in DOC["cells"] for e in o2_cells.validate_cell(c, eng)] == []
def test_a_b_c_cover_three_arms_s0_first_with_fixed_controls():
    for tag in "abc":
        ids = [c["id"] for c in DOC["cells"] if c["id"].startswith(f"gl-{tag}-")]
        assert ids == [f"gl-{tag}-{a}-up" for a in ("s0", "mtp2", "mtp4")]
    for c in DOC["cells"]:
        if c["id"].startswith(("gl-a-", "gl-b-", "gl-c-", "gl-trace-")):
            a = c["argv"][c["argv"].index("--") + 1:]
            a = a[a.index("${FOXFIRE_ENGINE_BIN_UP}"):]
            assert c["engine_key"] == "UP" and a[a.index("--max-context") + 1] == "16384" and a[a.index("--kv") + 1] == "nvfp4"
            assert a[a.index("--max-running") + 1] == "6" and a[a.index("--prefill") + 1] == "256" and a[a.index("--spec") + 1] in ("0", "2", "4")
def test_bursts_run_concurrency_1_2_4_6_and_a_is_the_decode_saturation_equivalent():
    for arm in ("s0", "mtp2", "mtp4"):
        for tag, pat in (("a", "decode"), ("b", "arrival")):
            c = CELLS[f"gl-{tag}-{arm}-up"]
            assert c["workload"]["levels"] == [1, 2, 4, 6] and c["workload"]["pattern"] == pat
            assert c["argv"][c["argv"].index("--burst") + 1] == pat
    assert "nearest valid equivalent" in CELLS["gl-a-s0-up"]["decode_only_note"]
def test_c_is_the_exact_f06_workload():
    for arm in ("s0", "mtp2", "mtp4"):
        f06, c = gf.agent_cell(arm), CELLS[f"gl-c-{arm}-up"]
        assert c["argv"] == [x.replace(f06["id"], c["id"]) for x in f06["argv"]]
        assert {k: v for k, v in c["workload"].items() if k != "concurrency"} == f06["workload"]
def test_corrected_mtp_cells_use_workloads_v2_and_server_rates():
    for cid in ("gl-m8k-s0-up", "gl-m8k-mtp2-up", "gl-m8k-mtp4-up", "gl-m8k-mtp8-up", "gl-m128k-s0-up", "gl-m128k-mtp2-up", "gl-m128k-mtp8-up"):
        c = CELLS[cid]
        assert gg.WL2 in c["argv"] and gg.WL1 not in " ".join(c["argv"]) and c["measure"]["decode_rate_source"] == "server_done_lines"
        assert "--done-log" in c["argv"] and c["preflight"]["decode_rate_source"] == "server_done_lines"
    assert "structured_json-8K-0" in CELLS["gl-m8k-s0-up"]["workload"]["requests"] and "novel_code-128K-0" in CELLS["gl-m128k-s0-up"]["workload"]["requests"]
def test_trace_cells_are_nsight_systems_with_two_intervals_and_no_rate_comparison():
    for arm in ("s0", "mtp2"):
        c = CELLS[f"gl-trace-{arm}-up"]
        a = c["argv"]
        assert "${FOXFIRE_NSYS_BIN}" in a and not any("ncu" in x.lower() for x in a) and "--delay=75" in a
        assert a[a.index("--burst") + 1] == "decode,arrival" and a[a.index("--levels") + 1] == "6"
        assert len(c["trace"]["intervals"]) == 2 and "untraced" in c["trace"]["never_compare_rates_with"] and c["comparison"] is False
def test_preserved_findings():
    p = DOC["preserved_findings"]
    assert (p["mtp"]["32K_novel_s0_tok_s"], p["mtp"]["32K_novel_mtp2_tok_s"], p["mtp"]["32K_novel_mtp8_tok_s"], p["mtp"]["32K_copy_heavy_mtp8_tok_s"]) == (292.0, 456.5, 450.3, 810.2)
    assert p["mtp"]["reference_depth_novel"] == 2 and "not a universal optimum" in p["mtp"]["note"]
    assert p["six_agents"]["mtp4_tok_s"] == 114.1 and p["six_agents"]["inter_token_ms_median"] == 72.0
    assert p["task_quality"]["runnable_passed"] == 12 and p["task_quality"]["invalid_harness_cases"] == 2 and "no 14/14" in p["task_quality"]["claim"]
    text = (ROOT / "docs" / "FIREBREAK_CAMPAIGN_F_RESULTS.md").read_text()
    for s in ("292.0", "456.5", "450.3", "810.2", "114"):
        assert s in text
@pytest.mark.skipif(not pf.encoder_available(), reason="authoritative encoder absent")
def test_preflight_certifies_every_cell():
    assert pf.check_cells(DOC["cells"]) == []
