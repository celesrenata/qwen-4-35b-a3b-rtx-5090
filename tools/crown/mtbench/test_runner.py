"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_runner.py'
End to end against the stdlib mock, in --url mode, in a temp dir (no GPU)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mockserver as MS  # noqa: E402
import repogen as R  # noqa: E402
import runner as RN  # noqa: E402
import tasks as T  # noqa: E402
PLAN = T.build_plan(R.generate(1212), 1212)
def run_mock(mode, tmp, name, scenarios=None):
    out = Path(tmp) / name
    log = Path(tmp) / f"{name}.log"
    log.write_text("")
    m = MS.Mock(PLAN, mode, str(log)).start()
    try:
        argv = ["--url", m.url, "--log", str(log), "--out", str(out), "--settle", "0.02"] + (["--scenarios", scenarios] if scenarios else [])
        rc = RN.main(argv)
    finally:
        m.stop()
    return rc, json.loads((out / "result.json").read_text()), out
class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_oracle_validates_everything(self):
        rc, r, out = run_mock("oracle", self.tmp.name, "oracle")
        self.assertEqual(rc, 0)
        m = r["metrics"]
        self.assertEqual((m["validated_tasks"], m["tasks"]), (len(PLAN.tasks), len(PLAN.tasks)))
        self.assertEqual(r["verdict"], "pass", r["harness_checks"])
        self.assertEqual(r["workload_sha256"], PLAN.sha256())
        self.assertGreater(m["reused_tokens"], 0)
        self.assertGreater(m["validated_tasks_per_gpu_hour"], 0)
        self.assertEqual(m["request_errors"], 0)
        self.assertEqual(m["client_vs_engine_prompt_mismatches"], 0)
        self.assertEqual(m["paired_by_order"], 0)
        for f in ("responses.jsonl", "graded.json", "result.json"):
            self.assertTrue((out / f).exists())
        self.assertEqual(sum(1 for _ in open(out / "responses.jsonl")), m["requests"])
        self.assertGreater(m["reuse_by_class"]["fork"]["reused"], 0)
    def test_corrupted_validates_nothing_but_harness_passes(self):
        rc, r, _ = run_mock("corrupt", self.tmp.name, "corrupt")
        m = r["metrics"]
        self.assertEqual(m["validated_tasks"], 0)
        self.assertEqual(m["validated_tasks_per_gpu_hour"], 0.0)
        self.assertEqual(r["verdict"], "pass", r["harness_checks"])
        for k in ("prompt_tokens", "reused_tokens", "read_tokens", "ttft_s", "gpu", "host", "per_scenario", "pass_rate_wilson95"):
            self.assertIn(k, m)
    def test_missing_engine_lines_fail_the_verdict(self):
        rc, r, _ = run_mock("nolog", self.tmp.name, "nolog", scenarios="S1")
        self.assertEqual(r["verdict"], "fail")
        self.assertFalse(r["harness_checks"]["engine_lines_for_all_requests"])
        self.assertEqual(r["metrics"]["validated_tasks"], 4)
    def test_unreachable_server_fails(self):
        out = Path(self.tmp.name) / "dead"
        rc = RN.main(["--url", "http://127.0.0.1:9", "--out", str(out), "--settle", "0.01", "--scenarios", "S1"])
        r = json.loads((out / "result.json").read_text())
        self.assertEqual(r["verdict"], "fail")
        self.assertEqual(r["metrics"]["validated_tasks"], 0)
        self.assertFalse(r["harness_checks"]["some_requests_succeeded"])
    def test_runs_are_comparable(self):
        import compare as C
        _, r1, _ = run_mock("oracle", self.tmp.name, "det1", scenarios="S1,S2,S4,S5")
        _, r2, _ = run_mock("oracle", self.tmp.name, "det2", scenarios="S1,S2,S4,S5")
        rep = C.compare(r1, r2)
        self.assertTrue(rep["workload_equal"])
        self.assertTrue(rep["validated_vector_equal"])
        self.assertEqual(rep["reply_sha_agreement"], 1.0)
        self.assertIsNone(rep["first_divergence"])
        self.assertTrue(rep["ok"])
    def test_boot_mode_with_a_fake_engine(self):
        """the runner boots bin/basalt in its own process group, waits for `loaded`, runs, stops it, and reads the engine lines from server.out"""
        eng = Path(self.tmp.name) / "fake-engine"
        (eng / "bin").mkdir(parents=True)
        b = eng / "bin" / "basalt"
        here = Path(__file__).resolve().parent
        b.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(here)!r})\nimport mockserver as MS, repogen as R, tasks as T, time, argparse\n"
                     "ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('pack'); ap.add_argument('--python'); ap.add_argument('--port', type=int)\n"
                     "a, _ = ap.parse_known_args()\n"
                     "m = MS.Mock(T.build_plan(R.generate(1212), 1212), 'oracle', '/dev/stdout', port=a.port).start()\n"
                     "while True: time.sleep(1)\n")
        b.chmod(0o755)
        pack = Path(self.tmp.name) / "pack.bin"
        pack.write_bytes(b"pack")
        out = Path(self.tmp.name) / "boot"
        import socket
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        rc = RN.main(["--engine", str(eng), "--pack", str(pack), "--serve-py", str(Path(sys.executable).parent.parent), "--out", str(out), "--port", str(port),
                      "--settle", "0.05", "--scenarios", "S1", "--server-args", "--max-context 1000 --kv nvfp4"])
        r = json.loads((out / "result.json").read_text())
        self.assertEqual(rc, 0)
        self.assertEqual(r["verdict"], "pass", r["harness_checks"])
        self.assertEqual(r["metrics"]["validated_tasks"], 4)
        self.assertIn("--max-context", (out / "cmd.txt").read_text())
        self.assertEqual(r["engine"]["sha256"], RN.file_sha(str(b)))
        self.assertGreater(r["metrics"]["boot_s"], 0)
    def test_wrong_engine_sha_refuses(self):
        eng = Path(self.tmp.name) / "fake-engine2"
        (eng / "bin").mkdir(parents=True)
        (eng / "bin" / "basalt").write_text("x")
        self.assertEqual(RN.main(["--engine", str(eng), "--expect-engine-sha", "0" * 64, "--out", str(Path(self.tmp.name) / "refused")]), 2)
    def test_grader_self_check(self):
        self.assertTrue(RN.grader_self_check(PLAN))
if __name__ == "__main__":
    unittest.main()
