"""python3 -m pytest tools/crown/test_fold_probe.py  (pure graders, no engine)"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fold_probe as FP  # noqa: E402
def rec(tokens, lps, gap=2.0, fin="length"):
    lp = [{"token": t, "logprob": l, "top": [(t, l), ("alt", l - gap)]} for t, l in zip(tokens, lps)]
    return {"text": "".join(tokens), "sha": "x", "finish_reason": fin, "completion_tokens": len(tokens), "lp": lp}
class Compare(unittest.TestCase):
    def test_same(self):
        self.assertEqual(FP.compare_lp(rec("abc", [-0.1, -0.2, -0.3]), rec("abc", [-0.1, -0.2, -0.3 + 1e-8]))[0], "same")
    def test_logprob_drift_fails(self):
        self.assertEqual(FP.compare_lp(rec("abc", [-0.1, -0.2, -0.3]), rec("abc", [-0.1, -0.2, -0.31]))[0], "logprob_differs")
    def test_token_difference_fails_unless_near_tie(self):
        self.assertEqual(FP.compare_lp(rec("abc", [-0.1] * 3), rec("abd", [-0.1] * 3))[0], "tokens_differ")
        self.assertEqual(FP.compare_lp(rec("abc", [-0.1] * 3, gap=0.01), rec("abd", [-0.1] * 3))[0], "near_tie")
    def test_incomplete_fails(self):
        self.assertEqual(FP.compare_lp(rec("abc", [-0.1] * 3, fin="cancel"), rec("abc", [-0.1] * 3))[0], "incomplete")
        self.assertEqual(FP.compare_lp(rec("", []), rec("", []))[0], "incomplete")
    def test_compare_flags_new_solo_vs_together(self):
        a = {"solo_before": [rec("abc", [-0.1] * 3)], "together": [rec("abc", [-0.1] * 3)], "solo_after": [rec("abc", [-0.1] * 3)]}
        b = {"solo_before": [rec("abc", [-0.1] * 3)], "together": [rec("abd", [-0.1] * 3)], "solo_after": [rec("abc", [-0.1] * 3)]}
        self.assertEqual(FP.compare({"logprob": a}, {"logprob": a})["verdict"], "pass")
        self.assertEqual(FP.compare({"logprob": a}, {"logprob": b})["verdict"], "fail")
class Grade(unittest.TestCase):
    def good(self):
        s = {"text": "hi", "sha": "h", "finish_reason": "length", "completion_tokens": 5, "solo": "h", "name": "r0.0"}
        return {"up": True, "server_alive_at_end": True, "evidence": {"crash": [], "err_lines": [], "abandoned": 10, "cancelled_lines": 3}, "survivors": [s],
                "after": {"finish_reason": "stop", "completion_tokens": 3}}
    def test_pass(self):
        self.assertEqual(FP.grade(self.good())[0], "pass")
    def test_each_failure(self):
        r = self.good(); r["survivors"][0]["sha"] = "other"; self.assertEqual(FP.grade(r)[0], "fail")
        r = self.good(); r["survivors"][0]["finish_reason"] = "cancel"; self.assertEqual(FP.grade(r)[0], "fail")
        r = self.good(); r["evidence"]["crash"] = ["CUDA error"]; self.assertEqual(FP.grade(r)[0], "fail")
        r = self.good(); r["evidence"]["cancelled_lines"] = 0; self.assertEqual(FP.grade(r)[0], "fail")
        r = self.good(); r["after"] = {"error": True, "status": 503}; self.assertEqual(FP.grade(r)[0], "fail")
        r = self.good(); r["server_alive_at_end"] = False; self.assertEqual(FP.grade(r)[0], "fail")
if __name__ == "__main__":
    unittest.main()
