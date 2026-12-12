"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_graders.py'
Every grader gets negative controls: a grader that cannot fail is worse than none."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graders as G  # noqa: E402
import repogen as R  # noqa: E402
import tasks as T  # noqa: E402
def oracle_calls(t):
    return [{"name": t.live["tool"], "args": {t.live["key"]: t.live["expect"]}}] if t.live else None
def corruptions(t):
    """five wrong replies for a turn"""
    good = T.oracle_reply(t)
    e = t.expected
    if e["kind"] == "answer":
        v = str(e["value"])
        wrong = str(int(v) + 1) if v.isdigit() else v + "x"
        return {"empty": "", "echo": t.question, "prose": f"The answer is {v}.", "neighbour": f"ANSWER: {wrong}", "truncated": good[:max(1, len(good) // 2)]}
    vals = e["values"]
    return {"empty": "", "echo": t.question, "prose": "The notes: " + ", ".join(map(str, vals)),
            "neighbour": good.replace(str(vals[0]), str(vals[0]) + "9", 1), "truncated": "\n".join(good.splitlines()[:3])}
class Graders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = T.build_plan(R.generate(1212), 1212)
    def test_oracle_scores_one_and_tasks_validate(self):
        grades = {n: G.grade_turn(t, T.oracle_reply(t), oracle_calls(t)) for n, t in self.plan.turns.items()}
        for n, g in grades.items():
            self.assertEqual(g["score"], 1.0, (n, g))
        for task in self.plan.tasks:
            self.assertTrue(G.validate_task(task, grades), task.name)
    def test_corruptions_fail_every_turn(self):
        for n, t in self.plan.turns.items():
            for kind, bad in corruptions(t).items():
                g = G.grade_turn(t, bad, oracle_calls(t))
                self.assertLess(g["score"], 1.0, (n, kind, bad[:80]))
    def test_live_wrong_or_missing_call_fails(self):
        for t in (t for t in self.plan.turns.values() if t.live):
            good = T.oracle_reply(t)
            self.assertEqual(G.grade_turn(t, good, oracle_calls(t))["score"], 1.0)
            wrong_path = [{"name": t.live["tool"], "args": {t.live["key"]: t.live["expect"] + "x"}}]
            self.assertLess(G.grade_turn(t, good, wrong_path)["score"], 1.0)
            self.assertLess(G.grade_turn(t, good, [])["score"], 1.0)
            self.assertLess(G.grade_turn(t, good, None)["score"], 1.0)
            self.assertLess(G.grade_turn(t, good, [{"name": "list_dir", "args": {t.live["key"]: t.live["expect"]}}])["score"], 1.0)
    def test_fork_parent_integrity(self):
        task = next(t for t in self.plan.tasks if t.name == "S3.p1")
        grades = {n: G.grade_turn(self.plan.turns[n], T.oracle_reply(self.plan.turns[n])) for n in task.turns}
        self.assertTrue(G.validate_task(task, grades))
        grades["S3.p1.t3"] = G.grade_turn(self.plan.turns["S3.p1.t3"], "ANSWER: nope")
        self.assertFalse(G.validate_task(task, grades))
        del grades["S3.p1.t3"]
        self.assertFalse(G.validate_task(task, grades))
    def test_extract_answer(self):
        self.assertEqual(G.extract_answer("thinking\nANSWER: 42\n"), "42")
        self.assertEqual(G.extract_answer("ANSWER: 1\nANSWER: `x/y.py`"), "x/y.py")
        self.assertIsNone(G.extract_answer("Reply with one line `ANSWER: <value>`."))
        self.assertIsNone(G.extract_answer("ANSWER: <value>"))
        self.assertIsNone(G.extract_answer(None))
if __name__ == "__main__":
    unittest.main()
