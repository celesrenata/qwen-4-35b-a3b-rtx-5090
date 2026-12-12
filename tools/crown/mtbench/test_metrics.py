"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_metrics.py'"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import enginelog as E  # noqa: E402
import metrics as M  # noqa: E402
def line(n, r, x, full=None):
    of = f" of {full}" if full else ""
    return f"basalt serve: prompt {n} tokens = {r} reused + {x}{of} read in 500.0 ms (100.0 tok/s), 10 generated in 100.0 ms (100.0 tok/s)\n"
LOG = line(1000, 0, 1000) + line(1100, 1000, 100) + "KV ledger: x host 512.5 MiB committed\n" + line(500, 0, 500)
class Metrics(unittest.TestCase):
    def test_totals_independent_of_pairing(self):
        t = M.totals_from_log(LOG)
        self.assertEqual((t["lines"], t["prompt_tokens"], t["reused_tokens"], t["read_tokens"]), (3, 2600, 1000, 1600))
        self.assertAlmostEqual(t["avoided_prefill_pct"], 38.46, places=2)
        self.assertEqual(t["prefill_s"], 1.5)
        self.assertEqual(t["decode_tok_s"], 100.0)
    def test_totals_empty_log(self):
        t = M.totals_from_log("nothing")
        self.assertEqual((t["lines"], t["prompt_tokens"], t["avoided_prefill_pct"]), (0, 0, 0.0))
    def test_pair_by_length_then_order(self):
        lines = E.done_lines(line(1000, 0, 1000) + line(1100, 1000, 100) + line(500, 0, 500))
        reqs = [{"prompt_tokens": 500}, {"prompt_tokens": 1100}, {"prompt_tokens": 1000}]
        self.assertEqual(M.pair_requests(reqs, lines), 0)
        self.assertEqual([r["engine"]["prompt"] for r in reqs], [500, 1100, 1000])
        reqs = [{"prompt_tokens": 500}, {"prompt_tokens": 7}, {"prompt_tokens": None}]
        self.assertEqual(M.pair_requests(reqs, lines), 2)
        self.assertTrue(reqs[1]["paired_by_order"] and not reqs[0]["paired_by_order"])
    def test_pair_fewer_lines_than_requests(self):
        lines = E.done_lines(line(10, 0, 10))
        reqs = [{"prompt_tokens": 10}, {"prompt_tokens": 11}]
        M.pair_requests(reqs, lines)
        self.assertIsNone(reqs[1]["engine"])
    def test_of_variant_counts_prompt_n(self):
        t = M.totals_from_log(line(2000, 0, 500, full=2000))
        self.assertEqual((t["prompt_tokens"], t["read_tokens"]), (2000, 500))
    def test_percentiles(self):
        p = M.percentiles([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, None])
        self.assertEqual((p["p50"], p["p95"], p["max"], p["sum"], p["n"]), (5, 10, 10, 55, 10))
        self.assertIsNone(M.percentiles([])["p50"])
    def test_wilson_known_values(self):
        lo, hi = M.wilson(8, 10)
        self.assertAlmostEqual(lo, 0.4902, places=3)
        self.assertAlmostEqual(hi, 0.9433, places=3)
        self.assertEqual(M.wilson(0, 0), (0.0, 0.0))
        lo, hi = M.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=3)
    def test_summarize_arithmetic(self):
        reqs = [{"cls": "short", "ttft_s": 0.5, "prompt_tokens": 1000}, {"cls": "resume", "ttft_s": 1.5, "prompt_tokens": 1100},
                {"cls": "long", "ttft_s": 3.0, "prompt_tokens": 500}, {"cls": "short", "ttft_s": None, "error": True}]
        M.pair_requests([r for r in reqs if not r.get("error")], E.done_lines(LOG))
        tasks = [{"name": f"t{i}", "scenario": "S1" if i < 2 else "S2", "validated": i != 2} for i in range(4)]
        rec = {"requests": reqs, "log": LOG, "run_wall_s": 360.0, "boot_s": 40.0, "tasks": tasks, "gpu": {"mem_used_mib_peak": 30000.0, "energy_wh": 5.0}, "host": {"rss_mib_peak": 10.0}}
        m = M.summarize(rec)
        self.assertEqual((m["tasks"], m["validated_tasks"]), (4, 3))
        self.assertEqual(m["validated_tasks_per_gpu_hour"], 30.0)
        self.assertEqual(m["validated_tasks_per_gpu_hour_incl_boot"], round(3 / (400 / 3600), 2))
        self.assertEqual(m["per_scenario"], {"S1": {"tasks": 2, "validated": 2}, "S2": {"tasks": 2, "validated": 1}})
        self.assertEqual((m["prompt_tokens"], m["reused_tokens"], m["read_tokens"]), (2600, 1000, 1600))
        self.assertEqual(m["request_errors"], 1)
        self.assertEqual(m["client_vs_engine_prompt_mismatches"], 0)
        self.assertEqual(m["ttft_s"]["by_class"]["resume"]["p50"], 1.5)
        self.assertEqual(m["host"]["ledger_host_mib_last"], 512.5)
        self.assertEqual(m["vram_peak_mib"], 30000.0)
        self.assertEqual(m["reuse_by_class"]["resume"]["reused"], 1000)
    def test_samplers_degrade_without_tools(self):
        g = M.GpuSampler()
        self.assertIsInstance(g.result(), dict)
        h = M.HostSampler(None).start()
        self.assertIn("note", h.stop())
if __name__ == "__main__":
    unittest.main()
