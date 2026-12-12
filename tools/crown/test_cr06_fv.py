"""Tests of the CR-06 full-vocabulary repair (tools/crown/cr06_fv.py). The pure parts run anywhere; the engine-backed check reads the unit.json of the gpuq job and is gated behind
CR06_FV_UNIT_JSON=/path/to/unit.json (written by job_cr06_fv.sh as the first check of the job)."""
import json, math, os, pathlib, struct, sys
import numpy as np
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr06_fv as F
V = 4096
def row_and_text(seed=0, k=256, pos=7, target=11):
    rng = np.random.default_rng(seed); logits = rng.normal(size=V) * 3; lp = (logits - np.logaddexp.reduce(logits.astype(np.float64))).astype(np.float32)
    top = np.argsort(-lp.astype(np.float64), kind="stable")[:k]
    text = dict(pos=pos, tok=target, lp=float(lp[target]), top={int(i): float(lp[i]) for i in top})
    raw = struct.pack("<q", pos) + struct.pack("<i", target) + lp.tobytes()
    return raw, text, int(np.argmax(lp))
def test_stream_for_keeps_the_target_token_the_old_slice_dropped():
    ids = list(range(100, 140))
    assert F.stream_for(ids, 20) == ids[:22] and len(F.stream_for(ids, 20)) - 1 > 20          # engine bound: first < n - 1
    assert F.stream_for(ids, 38) == ids[:40]
    with pytest.raises(ValueError): F.stream_for(ids, 39)                                         # the last token has no successor to score
def test_record_roundtrip_and_size():
    raw, text, g = row_and_text()
    assert len(raw) == 12 + 4 * V
    p, t, r = F.parse_record(raw, V); assert (p, t, r.shape) == (7, 11, (V,))
    with pytest.raises(ValueError): F.parse_record(raw[:-4], V)
    assert F.record_size() == 12 + 4 * 248320
def test_check_row_passes_on_consistent_rows_and_fails_on_tampered_ones():
    raw, text, g = row_and_text(); rec = F.parse_record(raw, V)
    ok = F.check_row(rec, text, g, 7, 11)
    assert all(ok[k] is True for k in ("position_and_target", "normalised", "top256_ids", "top256_values", "target_equal", "greedy")), ok
    assert F.check_row(rec, text, g + 1, 7, 11)["greedy"] is False
    assert F.check_row(rec, dict(text, lp=text["lp"] + 0.01), g, 7, 11)["target_equal"] is False
    bad = dict(text, top=dict(text["top"])); k0 = next(iter(bad["top"])); bad["top"][k0] += 0.01
    assert F.check_row(rec, bad, g, 7, 11)["top256_values"] is False
    short = dict(text, top=dict(list(text["top"].items())[:200])); assert F.check_row(rec, short, g, 7, 11)["top256_ids"] is False
    assert F.check_row(rec, text, g, 8, 11)["position_and_target"] is False
def test_unnormalised_row_is_caught():
    raw, text, g = row_and_text(); p, t, r = F.parse_record(raw, V)
    assert F.check_row((p, t, r + 0.5), text, g, 7, 11)["normalised"] is False
def test_parse_text_row():
    r = F.parse_text_row("1\t74211\t-5.247416\t17.77\t3443:-2.05\t615:-2.87\n"); assert r["pos"] == 1 and r["tok"] == 74211 and r["top"] == {3443: -2.05, 615: -2.87}
@pytest.mark.skipif(not os.environ.get("CR06_FV_UNIT_JSON"), reason="engine-backed: set CR06_FV_UNIT_JSON to the unit.json of job_cr06_fv.sh")
def test_engine_unit_json_all_checks_hold():
    u = json.loads(pathlib.Path(os.environ["CR06_FV_UNIT_JSON"]).read_text())
    assert u["all_checks_hold"] is True and set(u["positions"]) == {"3", "20", "37"}
    for p, row in u["positions"].items():
        assert row["bytes"] == F.record_size() and row["boundary"] is True and row["repeat_identical"] is True, (p, row)
