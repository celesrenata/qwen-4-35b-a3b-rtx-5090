"""Plan E (prefill candidates) and the chunk selector: isolation of the one changed variable, memory stance, no new build, selector rule. Data only, no GPU."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wildfire2_e as ge  # noqa: E402
import prefill_select as ps  # noqa: E402
@pytest.fixture(scope="module")
def plan():
    return ge.doc()
def flag(argv, name):
    return argv[argv.index(name) + 1]
def server(c):
    return c["argv"][c["argv"].index("--") + 1:]
def test_committed_plan_matches_its_generator_and_validates(plan):
    assert ge.main(["--check"]) == 0 and plan["validation_errors"] == []
    assert plan["new_build_required"] is False and plan["candidates"]["kernel"].startswith("none")
def test_e1_changes_only_the_chunk_on_the_h_engine(plan):
    bench = [c for c in plan["cells"] if c["kind"] == "prefill-benchmark"]
    assert {c["chunk"] for c in bench} == {256, 1024, 2048, 4096, 8192} and {c["context"] for c in bench} == {"32K", "128K"} and len(bench) == 10
    for c in bench:
        assert c["engine_key"] == "UPGL" and c["env"] == {} and flag(server(c), "--prefill") == str(c["chunk"]) and flag(server(c), "--spec") == "0"
        assert flag(server(c), "--kv") == "nvfp4" and flag(server(c), "--max-context") == str(ge.LABELS[c["context"]])
    for lab in ("32K", "128K"):
        masked = {json.dumps([x for i, x in enumerate(server(c)) if i != server(c).index("--prefill") + 1]) for c in bench if c["context"] == lab}
        assert len(masked) == 1
def test_the_control_is_chunk_256_and_native_fp4_dispatch_is_traced_per_chunk(plan):
    nsys = {c["prefill_chunk"]: c for c in plan["cells"] if c["kind"] == "prefill-dispatch"}
    assert sorted(nsys) == [256, 1024, 2048, 4096, 8192]
    assert "MMQ only" in " ".join(nsys[256]["acceptance"]) and "fp4 gemm for every full chunk" in " ".join(nsys[1024]["acceptance"])
    assert all("wrapper" in c and "--kill" not in " ".join(c["wrapper"]) for c in nsys.values())     # generate mode ends by itself: no server for the profiler to kill
    assert all(c["mode"] == "generate" and flag(c["argv"], "--max-new") == "1" for c in nsys.values())
def test_toolchain_cells_change_only_the_toolchain_at_one_chunk_each(plan):
    e2 = [c for c in plan["cells"] if c.get("stage") == "E2"]
    assert {c["engine_key"] for c in e2} == {"UP", "UP135"} and {c["prefill_chunk"] for c in e2} == {4096, 8192} and len(e2) == 8
    for ch in (4096, 8192):
        grp = [c for c in e2 if c["prefill_chunk"] == ch]
        norm = {json.dumps(c["argv"]).replace(c["id"], "X") for c in grp}
        assert len(norm) == 1 and [c["abba_label"] for c in grp] == ["A1", "B1", "B2", "A2"] and all(c["only_if_selected_chunk"] == ch for c in grp)
    assert plan["stages"]["E2"]["optional"] is True
def test_no_cell_mixes_engine_and_chunk_changes(plan):
    for c in plan["cells"]:
        if c["mode"] == "serve":
            assert c["engine_key"] == "UPGL"
        if c.get("stage") == "E2":
            assert c["engine_key"] in ("UP", "UP135")
    assert {c["engine_key"] for c in plan["cells"] if c.get("stage") in ("E-A", "E-B", "E-C")} == {"UPGL"}
def test_memory_stance_is_stated_with_its_evidence_and_every_serve_cell_has_a_vram_check(plan):
    assert "dropped, not shrunk" in plan["memory"]["128K_decision"] and "9,828" in plan["memory"]["evidence"]
    ids = {c["id"] for c in plan["cells"]}
    for c in plan["cells"]:
        if c["kind"] == "prefill-benchmark":
            assert c["id"] + "-vram" in ids and c["id"].replace("-upgl", "-sum") in ids
    assert plan["stages"]["E-B"]["optional"] is True
def test_measures_cover_the_directive_list(plan):
    text = json.dumps(plan["cells"])
    for need in ("prefill tok/s", "TTFT", "prefill::fp4::gemm_kernel", "peak", "borrows", "inter-token gap P50", "task_eval grade", "first differing id"):
        assert need in text
def test_stage_budgets_fit_the_window_cap(plan):
    assert all(s["budget_s"] <= 7200 and s["budget_s"] % 300 == 0 for s in plan["stages"].values())
def test_the_plan_does_not_touch_the_held_plans(plan):
    text = json.dumps(plan)
    assert "f-03-dflash2" not in text and "f-04-dflash2" not in text and "f02-verdict" not in text
def S(chunk, ctx, ttft, free=9000.0, q=True, p99=None, clean=True):
    return {"chunk": chunk, "context": ctx, "ttft_s_median": ttft, "min_free_mib": free, "quality_ok": q, "p99_gap_ms": p99, "clean_stop": clean, "token_agreement": None}
def test_selector_picks_the_smallest_chunk_near_the_best_that_cuts_ttft_enough():
    rows = [S(256, "32K", 8.6), S(1024, "32K", 4.4), S(2048, "32K", 4.1), S(4096, "32K", 3.4), S(8192, "32K", 3.3),
            S(256, "128K", 38.0), S(1024, "128K", 18.0), S(2048, "128K", 14.5), S(4096, "128K", 12.0), S(8192, "128K", 11.5)]
    v = ps.select(rows)
    assert v["verdict"] == "selected" and v["chunk"] == 4096 and v["per_context"]["32K"]["candidate"] == 4096     # 1024..2048 are not within 10 % of 3.3 s
def test_selector_gates_never_pass_unmeasured_and_block_on_quality_memory_or_p99():
    base = [S(256, "32K", 8.6), S(4096, "32K", 3.4)]
    assert ps.select(base)["chunk"] == 4096
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 3.4, free=None)])["verdict"] == "none"          # unmeasured memory
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 3.4, free=900.0)])["verdict"] == "none"          # reserve breached
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 3.4, q=None)])["verdict"] == "none"              # unmeasured quality
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 3.4, q=False)])["verdict"] == "none"
    assert ps.select([S(256, "32K", 8.6, p99=80), S(4096, "32K", 3.4, p99=400.0)])["verdict"] == "none"    # interference above 2.0 x the control
    assert ps.select([S(256, "32K", 8.6, p99=80), S(4096, "32K", 3.4, p99=150.0)])["chunk"] == 4096
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 3.4, clean=False)])["verdict"] == "none"
def test_selector_needs_a_material_gain_and_the_largest_context_choice_wins():
    assert ps.select([S(256, "32K", 8.6), S(4096, "32K", 7.0)])["verdict"] == "none"                      # 19 % is not material
    rows = [S(256, "32K", 8.6), S(1024, "32K", 4.0), S(4096, "32K", 3.9), S(256, "128K", 38.0), S(1024, "128K", 25.0), S(4096, "128K", 12.0)]
    assert ps.select(rows)["chunk"] == 4096                                                               # 32K alone would stop at 1024; 128K needs 4096
    assert ps.select([S(1024, "32K", 4.0)])["verdict"] == "none"                                           # no control
def test_summarize_reads_server_done_lines_and_cli_exit_codes(tmp_path):
    bench = {"requests": [{"id": "a", "counts_valid": True, "done_matched": True, "completion_tokens": 10, "content_events": 5, "decode_tok_s": 600.0,
                           "done": {"generated": 10, "decode_tok_s": 300.0, "ttft_s": 8.6, "prefill_tok_s": 3700.0, "finish": "length"}},
                          {"id": "b", "counts_valid": True, "done_matched": True, "completion_tokens": 10, "content_events": 5, "decode_tok_s": 600.0,
                           "done": {"generated": 10, "decode_tok_s": 300.0, "ttft_s": 8.8, "prefill_tok_s": 3600.0, "finish": "length"}}],
             "server_stop": {"returncode": 0, "killed_after_grace": False}}
    s = ps.summarize(bench, 256, "32K", 9000.0, True)
    assert s["ttft_s_median"] == 8.7 and s["prefill_tok_s_median"] == 3650.0 and s["clean_stop"] is True and s["requests"] == 2
    f = tmp_path / "b.json"
    f.write_text(json.dumps(bench))
    out = tmp_path / "s.json"
    assert ps.main(["summarize", "--bench", str(f), "--chunk", "256", "--context", "32K", "--json", str(out)]) == 0 and json.loads(out.read_text())["chunk"] == 256
    assert ps.main(["select", "--summaries", str(out), "--json", str(tmp_path / "v.json")]) == 5
