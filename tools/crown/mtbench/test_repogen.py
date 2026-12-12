"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_repogen.py'"""
import re
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import repogen as R  # noqa: E402

GOLDEN_1212 = "ea9b920de9737bf5483f78ffe638032484d4a4424f155bd17eebf0250fb68608"


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = R.generate(1212)

    def test_deterministic(self):
        self.assertEqual(R.generate(1212).digest(), self.repo.digest())
        self.assertNotEqual(R.generate(1213).digest(), self.repo.digest())

    def test_golden(self):
        self.assertEqual(self.repo.digest(), GOLDEN_1212)
        self.assertEqual(len(self.repo.files), R.N_MODULES)

    def test_facts_by_independent_scan(self):
        repo = self.repo
        for c in repo.facts["consts"]:
            m = re.findall(rf"^{c['name']} = (\d+)", repo.files[c["path"]], re.M)
            self.assertEqual(m, [str(c["value"])], c)
        for r in repo.facts["rets"]:
            txt = repo.files[r["path"]]
            i = txt.index(f"def {r['fn']}(")
            j = txt.find("\ndef ", i + 1)
            k = txt.find("\nclass ", i + 1)
            end = min(x for x in (j, k, len(txt)) if x > 0)
            self.assertEqual(re.findall(r'return "([^"]+)"', txt[i:end]), [r["tag"]], r)
        for fn, path in repo.facts["defs"].items():
            owners = [p for p, t in repo.files.items() if re.search(rf"^def {fn}\(", t, re.M)]
            self.assertEqual(owners, [path], fn)
        for c in repo.facts["classes"]:
            self.assertEqual(re.findall(rf"^class {c['cls']}\((\w+)\):", repo.files[c["path"]], re.M), [c["base"]])
        for p, n in repo.facts["counts"].items():
            self.assertEqual(len(re.findall(r"^def ", repo.files[p], re.M)), n)

    def test_unique_answers(self):
        f = self.repo.facts
        vals = [c["value"] for c in f["consts"]]
        tags = [r["tag"] for r in f["rets"]]
        self.assertEqual(len(vals), len(set(vals)))
        self.assertEqual(len(tags), len(set(tags)))
        self.assertEqual(len(f["defs"]), len(f["rets"]))

    def test_tools(self):
        repo = self.repo
        p = repo.paths()[0]
        self.assertEqual(R.read_file(repo, p), repo.files[p])
        self.assertEqual(R.read_file(repo, "nope.py"), "error: no such file: nope.py")
        self.assertEqual(R.list_dir(repo, "nope/"), "error: no such directory: nope/")
        self.assertIn(p, R.list_dir(repo, p[:3]).split("\n"))
        fn = repo.facts["rets"][0]["fn"]
        g = R.grep(repo, f"def {fn}(")
        self.assertEqual(g.split(":")[0], repo.facts["defs"][fn])
        self.assertEqual(R.grep(repo, "zzz-not-present"), "no matches")
        self.assertEqual(R.grep(repo, ""), "error: empty pattern")
        self.assertLessEqual(len(R.grep(repo, "def ").split("\n")), R.GREP_CAP + 1)
        self.assertTrue(R.grep(repo, "def ").endswith("more"))
        self.assertTrue(R.run_tool(repo, "read_file", {}).startswith("error: bad arguments"))
        self.assertTrue(R.run_tool(repo, "rm", {}).startswith("error: unknown tool"))
        self.assertEqual(R.run_tool(repo, "read_file", {"path": p}), repo.files[p])


if __name__ == "__main__":
    unittest.main()
