import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.quantize.calibration import (  # noqa: E402
    CalibrationLeakError,
    Sample,
    build_calibration_set,
)


def _cands(n=20):
    r = random.Random(1)
    return [Sample(f"s{i}", tuple(r.randrange(1000) for _ in range(50))) for i in range(n)]


def test_deterministic_and_order_independent():
    c = _cands()
    a = build_calibration_set(c, seed=3, num_sequences=4, seq_len=64)
    b = build_calibration_set(list(reversed(c)), seed=3, num_sequences=4, seq_len=64)
    assert a == b
    assert a[1].sample_count == 4 and a[1].token_count == 256


def test_overlap_aborts_with_ids():
    c = _cands()
    with pytest.raises(CalibrationLeakError) as e:
        build_calibration_set(c, 3, 4, 64, held_out_hashes=[c[5].content_hash])
    assert e.value.overlaps["held_out_set"] == ["s5"]
