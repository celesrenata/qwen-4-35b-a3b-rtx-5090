import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import identity_guard as g
GOOD = {"sha": "aa", "completion_tokens": 12, "finish_reason": "stop"}
def test_good(): assert g.complete(GOOD) and g.complete({**GOOD, "finish_reason": "length"}) and g.complete({**GOOD, "finish_reason": "tool_calls"})
def test_cancelled(): assert not g.complete({**GOOD, "finish_reason": "cancelled"})
def test_insufficient_room(): assert not g.complete({**GOOD, "finish_reason": "insufficient_room"}) and not g.complete({**GOOD, "finish_reason": "error"})
def test_error_status(): assert not g.complete({"error": True, "status": 503}) and not g.complete({**GOOD, "status": 500})
def test_error_string(): assert not g.complete({"error": "URLError timed out"})
def test_zero_tokens(): assert not g.complete({**GOOD, "completion_tokens": 0}) and not g.complete({**GOOD, "completion_tokens": None}) and not g.complete({**GOOD, "completion_tokens": True})
def test_missing_finish(): assert not g.complete({"sha": "aa", "completion_tokens": 3}) and g.complete({"sha": "aa", "completion_tokens": 3}, require_finish=False)
def test_equal_error_pair_is_not_identical():
    e = {"error": True, "status": 503, "sha": "aa"}
    assert not g.identical(e, dict(e))
def test_equal_zero_pair_is_not_identical():
    z = {**GOOD, "completion_tokens": 0}
    assert not g.identical(z, dict(z))
def test_identical(): assert g.identical(GOOD, dict(GOOD)) and not g.identical(GOOD, {**GOOD, "sha": "bb"}) and not g.identical(GOOD, {**GOOD, "completion_tokens": 13})
