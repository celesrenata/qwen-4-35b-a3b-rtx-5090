"""python3 -m pytest tools/crown/test_short_burst.py  (no GPU: fake chat function, synthetic logs)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import short_burst as SB  # noqa: E402
def fake_chat(ttft=0.5, fin="length", toks=192, error=False):
    def f(url, msgs, mt):
        if error:
            return {"error": True, "status": 503, "body": "x", "wall_s": 0.1}
        return {"text": "x", "tool_calls": [], "prompt_tokens": 48, "completion_tokens": toks, "finish_reason": fin, "ttft_s": ttft, "wall_s": 2.0}
    return f
LINE = "basalt serve: prompt 48 tokens = 0 reused + 48 read in 120 ms (400.0 tok/s), 192 generated in 2000 ms (96.0 tok/s), drafts accepted 0 of 0, %d checkpoints\n"
def run_json(size_ttfts, ckpt, incomplete=False):
    bursts = []
    for size, t in size_ttfts.items():
        recs, wall = SB.burst(fake_chat(t, fin=None if incomplete else "length"), "u", size, "n")
        bursts.append({"size": size, "repeat": 0, "stats": SB.burst_stats(recs, wall), "records": recs,
                       "engine_lines": SB.engine_lines(LINE % ckpt * size)})
    return {"bursts": bursts}
class ShortBurst(unittest.TestCase):
    def test_prompts_distinct_short_and_nonced(self):
        ps = [SB.make_prompt(i, "abc") for i in range(32)]
        self.assertEqual(len(set(ps)), 32)
        self.assertTrue(all(10 <= len(p.split()) <= 24 and 60 <= len(p) <= 110 for p in ps), [len(p) for p in ps][:3])
        self.assertNotEqual(SB.make_prompt(1, "a"), SB.make_prompt(1, "b"))
    def test_engine_lines_parse_checkpoints(self):
        ls = SB.engine_lines(LINE % 1 + LINE % 0 + "basalt serve: prompt 9 tokens = 0 reused + 3 of 9 read in 5 ms (1.0 tok/s), 0 generated in 1 ms (0.0 tok/s), 0 checkpoints (cancelled)\n")
        self.assertEqual([l["checkpoints"] for l in ls], [1, 0, 0])
        self.assertTrue(ls[2]["cancelled"])
        self.assertEqual(SB.engine_summary(ls)["split_reads"], 1)
    def test_burst_stats_and_guard(self):
        recs, wall = SB.burst(fake_chat(0.4), "u", 8, "n")
        st = SB.burst_stats(recs, wall)
        self.assertEqual((st["requests"], st["incomplete"], st["ttft_mean_s"]), (8, [], 0.4))
        recs, wall = SB.burst(fake_chat(error=True), "u", 4, "n")
        self.assertEqual(len(SB.burst_stats(recs, wall)["incomplete"]), 4)
        recs, wall = SB.burst(fake_chat(toks=0), "u", 4, "n")
        self.assertEqual(len(SB.burst_stats(recs, wall)["incomplete"]), 4)
        recs, wall = SB.burst(fake_chat(fin="cancel"), "u", 4, "n")
        self.assertEqual(len(SB.burst_stats(recs, wall)["incomplete"]), 4)
    def test_decide_reproduces_only_with_excess_and_split_reads(self):
        sizes = {8: 1.0, 16: 1.0, 32: 1.0}
        slow = {8: 3.0, 16: 3.0, 32: 3.0}
        d = SB.decide([run_json(slow, 1)] * 2, [run_json(sizes, 0)] * 2)
        self.assertTrue(d["reproduces"] and d["harness_complete"])
        # TTFT excess but no split reads in the engine log: not reproduced
        d = SB.decide([run_json(slow, 0)] * 2, [run_json(sizes, 0)] * 2)
        self.assertFalse(d["reproduces"])
        # split reads but no TTFT excess: not reproduced
        d = SB.decide([run_json(sizes, 1)] * 2, [run_json(sizes, 0)] * 2)
        self.assertFalse(d["reproduces"])
        # excess inside the A/A spread: not reproduced
        d = SB.decide([run_json({8: 1.0, 16: 1.0, 32: 1.0}, 1), run_json({8: 3.0, 16: 3.0, 32: 3.0}, 1)], [run_json(sizes, 0)] * 2)
        self.assertFalse(d["reproduces"])
        # an incomplete record makes the harness incomplete, so never reproduces
        d = SB.decide([run_json(slow, 1, incomplete=True)] * 2, [run_json(sizes, 0)] * 2)
        self.assertFalse(d["harness_complete"] or d["reproduces"])
    def test_compare_arms(self):
        a, b = {8: 2.0, 16: 2.0, 32: 2.0}, {8: 1.0, 16: 1.0, 32: 1.0}
        c = SB.compare_arms([run_json(a, 1)] * 2, [run_json(b, 1)] * 2)
        self.assertEqual(c["improved_sizes"], ["8", "16", "32"])
        self.assertTrue(c["harness_complete"] and not c["regressed_sizes"])
        c = SB.compare_arms([run_json(b, 1)] * 2, [run_json(a, 1)] * 2)
        self.assertEqual(c["regressed_sizes"], ["8", "16", "32"])
        c = SB.compare_arms([run_json(a, 1), run_json(b, 1)], [run_json(a, 1), run_json(b, 1)])
        self.assertEqual((c["improved_sizes"], c["regressed_sizes"]), ([], []))
        self.assertFalse(SB.compare_arms([run_json(a, 1, incomplete=True)], [run_json(b, 1)])["harness_complete"])
    def test_decide_cli(self):
        with tempfile.TemporaryDirectory() as t:
            for n, (tt, c) in {"d": ({8: 3.0, 16: 3.0, 32: 3.0}, 1), "o": ({8: 1.0, 16: 1.0, 32: 1.0}, 0)}.items():
                Path(t, n + ".json").write_text(json.dumps(run_json(tt, c)))
            rc = SB.main(["decide", "--default", f"{t}/d.json", "--off", f"{t}/o.json", "--out", f"{t}/dec.json"])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(Path(t, "dec.json").read_text())["reproduces"])
if __name__ == "__main__":
    unittest.main()
