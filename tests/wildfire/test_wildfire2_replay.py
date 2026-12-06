"""The Campaign F/G/H replay through the canonical accounting: append-only outputs, raw never written, evidence labels, and the preserved single-session figures."""
import json
import pathlib
import shutil
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import wildfire2_replay as rp  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "campaign_h"
def results_with_h(tmp_path):
    res = tmp_path / "results"
    run = res / "campaign-h-ch-w1-r1" / "raw" / "run"
    for c in ("h04-conc-s0-off-upgl", "h05-conc-mtp2-off-upgl"):
        shutil.copytree(FX / c, run / c)
    bench = run / "h06-8k-s0-nvfp4-upgl"
    bench.mkdir()
    (bench / "bench.json").write_text(json.dumps({"requests": [
        {"id": "a", "counts_valid": True, "completion_tokens": 384, "prompt_tokens": 7661, "content_events": 192, "decode_tok_s": 625.0, "finish_reason": "length",
         "done_matched": True, "done": {"generated": 384, "decode_tok_s": 312.7, "ttft_s": 2.7, "prefill_tok_s": 2886.0, "finish": "length"}}]}))
    return res
def test_h_replay_is_written_beside_the_original_and_never_into_raw(tmp_path):
    res = results_with_h(tmp_path)
    out = rp.write("h", res)
    assert out == res / "campaign-h-ch-w1-r1" / "analysis" / "correction-1" and "raw" not in out.relative_to(res).parts
    doc = json.loads((out / "throughput-replay.json").read_text())
    c = doc["cells"]["h04-conc-s0-off-upgl"]
    assert c["evidence"] == "sufficient" and c["levels"]["conc:1"]["aggregate_tok_s_all_median"] == pytest.approx(302.2, abs=0.2)
    assert doc["cells"]["h06-8k-s0-nvfp4-upgl"]["server_decode_tok_s"]["median"] == 312.7 and doc["cells"]["h06-8k-s0-nvfp4-upgl"]["client_over_server_median"] == pytest.approx(625 / 312.7)
    for line in (out / "SHA256SUMS").read_text().splitlines():
        h, name = line.split("  ")
        assert rp.sha((out / name).read_bytes()) == h
    assert rp.write("h", res) == out                                          # a rerun reproduces identical bytes
def test_an_existing_correction_with_other_bytes_is_refused(tmp_path):
    res = results_with_h(tmp_path)
    out = rp.write("h", res)
    (out / "THROUGHPUT_CORRECTION.md").write_text("edited\n")
    with pytest.raises(FileExistsError):
        rp.write("h", res)
def test_output_under_raw_is_refused(tmp_path):
    res = results_with_h(tmp_path)
    with pytest.raises(ValueError):
        rp.write("h", res, res / "campaign-h-ch-w1-r1" / "raw" / "run" / "correction")
def test_a_cell_without_matching_done_lines_is_insufficient_not_guessed(tmp_path):
    res = results_with_h(tmp_path)
    (res / "campaign-h-ch-w1-r1" / "raw" / "run" / "h04-conc-s0-off-upgl" / "server.stdout").write_text("[server] ready\n")
    doc = rp.replay("h", res)
    c = doc["cells"]["h04-conc-s0-off-upgl"]
    assert c["evidence"] == "insufficient" and any("no matching server done line" in r for r in c["evidence_reasons"])
