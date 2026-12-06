"""Campaign G reprocessing on the real logs (fixtures copied byte for byte from results/campaign-g-cg-w1-r1/raw/cg-w1-r1; see fixtures/campaign_g/README.md)."""
import hashlib
import json
import pathlib
import re
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import agent_load as al  # noqa: E402
import campaign_g_reprocess as cgr  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import spec_counters as sc  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "campaign_g"
BATCH = "DONE 64 120 80.5 210.2 length 20 30 0 0 0 0 0 0 0 0 12\n"
def test_readme_hashes_match_the_fixture_files():
    for m in re.finditer(r"\| `([^`]+)` \| `[^`]+` \| `([0-9a-f]{64})` \|", (FX / "README.md").read_text()):
        assert hashlib.sha256((FX / m[1]).read_bytes()).hexdigest() == m[2], m[1]
@pytest.mark.parametrize("cell,n", [("gl-m8k-s0-up", 7), ("gl-m128k-s0-up", 3)])
def test_real_server_lines_parse_and_tg_equals_client_tokens(cell, n):
    text = (FX / cell / "bench.server.stdout").read_text()
    bench = json.loads((FX / cell / "bench.json").read_text())
    done = sc.parse_done_lines(text)
    assert len(done) == n == len(bench["requests"]) and all(d["format"] == "server" for d in done)
    assert [d["generated"] for d in done] == [r["completion_tokens"] for r in bench["requests"]]
    assert [d["prompt"] for d in done] == [r["prompt_tokens"] for r in bench["requests"]]
    assert all(d["decode_ms_derived"] == pytest.approx(d["generated"] / d["decode_tok_s"] * 1000) and "decode_ms" not in d for d in done)
def test_done_gate_passes_on_real_inputs_and_failed_on_the_old_parser_output():
    for cell in ("gl-m8k-s0-up", "gl-m128k-s0-up"):
        text = (FX / cell / "bench.server.stdout").read_text()
        recs = json.loads((FX / cell / "bench.json").read_text())["requests"]
        sbc.attach_done(recs, text)
        assert sbc.done_gate(recs, True, text)["result"] == "pass"
        assert all(r["engine_decode_tok_s"] == r["done"]["decode_tok_s"] for r in recs)
def test_batch_line_still_parses_and_mixed_text_keeps_order():
    d = sc.parse_done_lines(BATCH)
    assert len(d) == 1 and d[0]["format"] == "batch" and d[0]["generated"] == 64 and d[0]["decode_ms"] == 210.2 and d[0]["windows"] == 12 and "decode_ms_derived" not in d[0]
    srv = (FX / "gl-m8k-s0-up" / "bench.server.stdout").read_text()
    mixed = BATCH + srv + BATCH.replace("64", "65", 1)
    got = sc.parse_done_lines(mixed)
    assert [x["format"] for x in got] == ["batch"] + ["server"] * 7 + ["batch"] and got[-1]["generated"] == 65
    assert sc.derive_done(got)["requests"] == 2          # server-mode lines have no windows column: they are counted apart, not reconciled
def test_server_parser_agrees_with_agent_load_field_by_field():
    for p in FX.rglob("*server.stdout"):
        text = p.read_text()
        a, b = al.server_done(text), [x for x in sc.parse_done_lines(text) if x["format"] == "server"]
        assert len(a) == len(b), p
        for x, y in zip(a, b):
            assert (x["slot"], x["prompt"], x["cached"], x["prefill_s"], x["generated"], x["decode_tok_s"], x["ttft_s"]) == \
                   (y["slot"], y["prompt"], y["cached"], y["prefill_s"], y["generated"], y["decode_tok_s"], y["ttft_s"])
            assert (x["acc_pct"], x["tokens_per_window"], x["prefill_tok_s"]) == (y.get("acc_pct"), y.get("tokens_per_window"), y.get("prefill_tok_s"))
            assert x["end"] == y["finish"]
def test_speculative_server_line_keeps_acc_and_window_fields():
    d = sc.parse_done_lines((FX / "g01-bf16-updf" / "server.stdout").read_text())
    assert len(d) == 1 and d[0]["acc_pct"] == 93 and d[0]["tokens_per_window"] == 6.6 and d[0]["generated"] == 105
def test_recovery_of_the_two_no_speculation_cells(tmp_path):
    out = tmp_path / "c"
    assert cgr.main(["--raw", str(FX), "--out", str(out)]) == 0
    doc = json.loads((out / "correction.json").read_text())
    c8, c128 = doc["context_cells"]
    assert (c8["result"], c8["banner"]["ctx"], c8["banner"]["kv"], c8["banner"]["spec"], c8["server_done_lines"]) == ("recovered_no_speculation", 8192, "fp16", 0, 7)
    assert (c128["result"], c128["banner"]["ctx"], c128["banner"]["kv"], c128["banner"]["spec"], c128["server_done_lines"]) == ("recovered_no_speculation", 131072, "nvfp4", 0, 3)
    assert c8["done_gate_original"] == "fail" and c8["done_gate_reparsed"] == "pass"
    assert (c8["server_decode_tok_s"]["min"], c8["server_decode_tok_s"]["max"]) == (284.7, 297.3)
    assert (c128["server_decode_tok_s"]["min"], c128["server_decode_tok_s"]["max"]) == (287.8, 294.8)
    assert c8["mtp"]["measured"] is False and c8["mtp"]["derived"] is False
    assert "FP16 KV" in doc["precision_statement"] and "NVFP4 KV" in doc["precision_statement"] and "do not establish context-length invariance" in doc["precision_statement"]
    assert "FP16 KV" in (out / "CORRECTION.md").read_text()
def test_second_run_is_byte_identical_and_append_only(tmp_path):
    out = tmp_path / "c"
    assert cgr.main(["--raw", str(FX), "--out", str(out)]) == 0
    first = {p.name: p.read_bytes() for p in out.iterdir()}
    assert cgr.main(["--raw", str(FX), "--out", str(out)]) == 0
    assert {p.name: p.read_bytes() for p in out.iterdir()} == first
    (out / "CORRECTION.md").write_text("edited")
    assert cgr.main(["--raw", str(FX), "--out", str(out)]) == 2 and (out / "CORRECTION.md").read_text() == "edited"
def test_refuses_an_output_path_under_raw(tmp_path, capsys):
    raw = tmp_path / "raw" / "cg"
    (raw).mkdir(parents=True)
    assert cgr.main(["--raw", str(raw), "--out", str(raw / "x")]) == 2
    assert "refused" in capsys.readouterr().err and not (raw / "x").exists()
def test_tg_mismatch_is_not_recovered(tmp_path):
    raw = tmp_path / "raw"
    for cell in ("gl-m8k-s0-up", "gl-m128k-s0-up"):
        (raw / cell).mkdir(parents=True)
        (raw / cell / "bench.server.stdout").write_text((FX / cell / "bench.server.stdout").read_text())
        b = json.loads((FX / cell / "bench.json").read_text())
        b["requests"][0]["completion_tokens"] += 1
        (raw / cell / "bench.json").write_text(json.dumps(b))
    assert cgr.main(["--raw", str(raw), "--out", str(tmp_path / "o")]) == 0
    for c in json.loads((tmp_path / "o" / "correction.json").read_text())["context_cells"]:
        assert c["result"] == "not_recovered" and any("server tg" in r for r in c["reasons"]) and c["done_gate_reparsed"] == "fail"
def test_unclean_shutdown_or_spec_on_is_not_recovered(tmp_path):
    raw = tmp_path / "raw"
    for cell in ("gl-m8k-s0-up", "gl-m128k-s0-up"):
        (raw / cell).mkdir(parents=True)
        (raw / cell / "bench.server.stdout").write_text((FX / cell / "bench.server.stdout").read_text().replace("spec=0", "spec=2").replace("[server] stopped", ""))
        (raw / cell / "bench.json").write_text((FX / cell / "bench.json").read_text())
    assert cgr.main(["--raw", str(raw), "--out", str(tmp_path / "o")]) == 0
    for c in json.loads((tmp_path / "o" / "correction.json").read_text())["context_cells"]:
        assert c["result"] == "not_recovered" and any("spec=2" in r for r in c["reasons"]) and any("unclean shutdown" in r for r in c["reasons"])
