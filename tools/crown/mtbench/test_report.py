"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_report.py'"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as C  # noqa: E402
import report as RP  # noqa: E402
import test_runner as TR  # noqa: E402
class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.paths = {}
        for mode in ("oracle", "corrupt"):
            _, r, out = TR.run_mock(mode, cls.tmp.name, mode, scenarios="S1,S4")
            cls.paths[mode] = (r, out / "result.json")
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_table_has_a_row_per_result(self):
        t = RP.table([("good", self.paths["oracle"][0]), ("bad", self.paths["corrupt"][0])])
        lines = t.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[2].startswith("| good |") and lines[3].startswith("| bad |"))
        self.assertIn("n/a", lines[2])           # no GPU or host samples on this machine
        self.assertIn("0/", lines[3])
    def test_cli(self):
        label, r = RP.load(f"x={self.paths['oracle'][1]}")
        self.assertEqual(label, "x")
        self.assertEqual(RP.main([f"x={self.paths['oracle'][1]}"]), 0)
    def test_compare_flags_different_runs(self):
        good, bad = self.paths["oracle"][0], self.paths["corrupt"][0]
        rep = C.compare(good, bad)
        self.assertTrue(rep["workload_equal"])
        self.assertFalse(rep["validated_vector_equal"])
        self.assertFalse(rep["ok"])
        self.assertLess(rep["reply_sha_agreement"], 1.0)
        self.assertIsNotNone(rep["first_divergence"])
        self.assertEqual(C.main([str(self.paths["oracle"][1]), str(self.paths["corrupt"][1])]), 1)
        self.assertEqual(C.main([str(self.paths["oracle"][1]), str(self.paths["oracle"][1])]), 0)
    def test_compare_different_workload(self):
        a = json.loads(self.paths["oracle"][1].read_text())
        b = dict(a, workload_sha256="0" * 64)
        self.assertFalse(C.compare(a, b)["ok"])
if __name__ == "__main__":
    unittest.main()
