"""Leak-check entry point (Req 11.5-11.7): fails if the Calibration_Set contains held-out data."""
import json
import os
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.quantize.calibration import (  # noqa: E402
    CalibrationLeakError,
    Sample,
    assert_no_overlap,
    build_calibration_set,
)


def _samples(prefix, n, seed):
    r = random.Random(seed)
    return [Sample(f"{prefix}{i}", tuple(r.randrange(50000) for _ in range(40))) for i in range(n)]


def test_leak_check_passes_when_disjoint():
    cal, held = _samples("c", 10, 1), _samples("h", 5, 2)
    assert_no_overlap(cal, held_out_hashes=[s.content_hash for s in held])


def test_leak_check_fails_on_held_out_sample():
    cal, held = _samples("c", 10, 1), _samples("h", 5, 2)
    leaked = Sample("leak", held[3].tokens)
    with pytest.raises(CalibrationLeakError) as e:
        assert_no_overlap(cal + [leaked], held_out_hashes=[s.content_hash for s in held])
    assert e.value.overlaps["held_out_set"] == ["leak"]


def test_leak_check_fails_on_ratfire_sample():
    cal = _samples("c", 10, 1)
    with pytest.raises(CalibrationLeakError) as e:
        build_calibration_set(cal, 0, 2, 64, ratfire_hashes=[cal[0].content_hash])
    assert e.value.overlaps["ratfire_split"] == ["c0"]


@pytest.mark.skipif(
    not (os.environ.get("FOXFIRE_CALIBRATION_JSONL") and os.environ.get("FOXFIRE_HELDOUT_HASHES")),
    reason="set FOXFIRE_CALIBRATION_JSONL and FOXFIRE_HELDOUT_HASHES to check real data",
)
def test_real_calibration_set_has_no_held_out_samples():
    rows = [json.loads(l) for l in Path(os.environ["FOXFIRE_CALIBRATION_JSONL"]).read_text().splitlines() if l.strip()]
    cal = [Sample(r["id"], tuple(r["tokens"]), r.get("category", "")) for r in rows]
    held = [h.strip() for h in Path(os.environ["FOXFIRE_HELDOUT_HASHES"]).read_text().splitlines() if h.strip()]
    assert_no_overlap(cal, held_out_hashes=held)
