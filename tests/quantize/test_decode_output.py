import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import decode_output as D  # noqa: E402

PACK = ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"


def test_decode_run_reports_eos_and_unfinished_runs(tmp_path):
    (tmp_path / "greedy_run_1.stdout").write_text("prompt  : 1 2\noutput  : 10 11 248046\ndecode   3 tokens in 5.0 ms  ->  1.0 tok/s\n")
    (tmp_path / "load.stdout").write_text("")
    res = D.decode_run(tmp_path, lambda ids: "|".join(map(str, ids)))
    g = res["greedy_run_1"]
    assert g["output_text"] == "10|11|248046" and g["eos_position"] == 2 and g["ended_by"] == "eos" and g["prompt_text"] == "1|2"
    assert "error" in res["load"]


@pytest.mark.skipif(not PACK.exists(), reason="pack not present")
def test_decode_with_the_pack_tokenizer_round_trips_the_authoritative_prompt():
    import json
    decode = D.load_decoder(PACK)
    p = json.loads((ROOT / "results" / "firstlight" / "prompts.json").read_text())["prompts"]["greedy_short"]
    assert decode(p["token_ids"]) == p["text"]
