import copy, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import cancel_probe as cp
S = lambda name, sha="a": {"name": name, "sha": sha, "finish_reason": "length", "completion_tokens": 500, "solo_before": "a", "solo_after": "a"}
GOOD = {"up": True, "server_alive_at_end": True, "evidence": {"cancelled_mid_read": 3, "crash": []}, "survivors": [S("s0.r0"), S("s1.r0")],
        "after": {"finish_reason": "stop", "completion_tokens": 8}}
def with_(**kw):
    r = copy.deepcopy(GOOD); r.update(kw); return r
def test_pass(): assert cp.grade(GOOD) == ("pass", [])
def test_no_cancel_line_fails():
    v, why = cp.grade(with_(evidence={"cancelled_mid_read": 0, "crash": []})); assert v == "fail" and "no mid-prefill" in why[0]
def test_crash_fails(): assert cp.grade(with_(evidence={"cancelled_mid_read": 2, "crash": ["CUDA error: illegal memory access"]}))[0] == "fail"
def test_survivor_differs_fails():
    v, why = cp.grade(with_(survivors=[S("s0.r0", "b")])); assert v == "fail" and "differs" in why[0]
def test_survivor_error_fails():
    assert cp.grade(with_(survivors=[{"name": "s0.r0", "error": True, "status": 503}]))[0] == "fail"
def test_empty_survivors_fail(): assert cp.grade(with_(survivors=[]))[0] == "fail"
def test_after_request_failure_fails(): assert cp.grade(with_(after={"error": "x"}))[0] == "fail"
def test_server_down_fails(): assert cp.grade(with_(server_alive_at_end=False))[0] == "fail"
def test_not_up_fails(): assert cp.grade(with_(up=False))[0] == "fail"
