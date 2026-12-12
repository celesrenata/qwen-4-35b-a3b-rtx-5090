"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_tasks.py'"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import repogen as R  # noqa: E402
import tasks as T  # noqa: E402
PLAN_SHA_1212 = "6736e1d461870a626ef264f9c43043a2f754a27ddd3dddd64d768c4a8ba2dea5"
class P(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = R.generate(1212)
        cls.plan = T.build_plan(cls.repo, 1212)
    def test_plan_hash(self):
        self.assertEqual(self.plan.sha256(), T.build_plan(R.generate(1212), 1212).sha256())
        self.assertEqual(self.plan.sha256(), PLAN_SHA_1212)
        self.assertNotEqual(self.plan.sha256(), T.build_plan(R.generate(1213), 1213).sha256())
    def test_every_turn_in_one_step_and_tasks_cover_turns(self):
        stepped = [n for s in self.plan.steps for n in s["turns"]]
        self.assertEqual(sorted(stepped), sorted(self.plan.turns))
        self.assertEqual(len(stepped), len(set(stepped)))
        tasked = [n for t in self.plan.tasks for n in t.turns]
        self.assertEqual(sorted(tasked), sorted(self.plan.turns))
    def test_bases_run_before_dependents(self):
        pos = {n: i for i, s in enumerate(self.plan.steps) for n in s["turns"]}
        for t in self.plan.turns.values():
            if t.base:
                self.assertLess(pos[t.base], pos[t.name], t.name)
    def test_scenarios_present(self):
        self.assertEqual({t.scenario for t in self.plan.tasks}, set(T.SCENARIOS))
        self.assertGreaterEqual(len(self.plan.tasks), 20)
    def test_answers_recomputed_independently(self):
        f = self.repo.facts
        for t in self.plan.turns.values():
            e = t.expected
            srcs = [e["src"]] if e["kind"] == "answer" else e["src"]
            vals = [e["value"]] if e["kind"] == "answer" else e["values"]
            for s, v in zip(srcs, vals):
                txt = self.repo.files
                if s["q"] == "const":
                    import re
                    self.assertEqual(re.findall(rf"^{s['name']} = (\d+)", txt[s["path"]], re.M), [v])
                elif s["q"] == "ret":
                    import re
                    body = txt[s["path"]].split(f"def {s['fn']}(")[1].split("\ndef ")[0].split("\nclass ")[0]
                    self.assertEqual(re.findall(r'return "([^"]+)"', body), [v])
                elif s["q"] == "def":
                    self.assertEqual([p for p, x in txt.items() if f"def {s['fn']}(" in x], [v])
                elif s["q"] == "rev":
                    hits = [m for p, x in txt.items() for m in [p] if f'return "{s["tag"]}"' in x]
                    self.assertEqual(len(hits), 1)
                    self.assertEqual(f"def {v}(" in txt[hits[0]], True)
                else:
                    self.fail(s)
    def test_questions_and_answers_unique(self):
        qs = [t.question for t in self.plan.turns.values() if t.expected["kind"] == "answer"]
        self.assertEqual(len(qs), len(set(qs)))
        # the same answer string may repeat only across different questions; no single constant answers more than 3 turns
        from collections import Counter
        c = Counter(t.expected["value"] for t in self.plan.turns.values() if t.expected["kind"] == "answer")
        self.assertLessEqual(max(c.values()), 3)
    def test_forks_share_the_parents_prefix(self):
        for pre in ("S3.p1", "S3.p2"):
            reps = {n: T.oracle_reply(t) for n, t in self.plan.turns.items()}
            p1 = T.messages_for(self.plan, f"{pre}.t1", reps) + [{"role": "assistant", "content": reps[f"{pre}.t1"]}]
            for k in (1, 2, 3):
                m = T.messages_for(self.plan, f"{pre}.f{k}", reps)
                self.assertEqual(m[:len(p1)], p1)
                self.assertEqual(len(m), len(p1) + 1)
            m3 = T.messages_for(self.plan, f"{pre}.t3", reps)
            self.assertEqual(m3[:len(p1)], p1)
    def test_fork_step_is_concurrent(self):
        forks = [s for s in self.plan.steps if len(s["turns"]) == 3]
        self.assertEqual(len(forks), 2)
        self.assertTrue(all(s["concurrent"] for s in forks))
    def test_compaction_summary_flows_into_fresh_session(self):
        reps = T.oracle_replies(self.plan)
        m = T.messages_for(self.plan, "S5.k1.f1", reps)
        self.assertEqual([x["role"] for x in m], ["system", "user"])
        self.assertIn(reps["S5.k1.compact"], m[1]["content"])
        self.assertNotIn("{reply:", m[1]["content"])
    def test_token_budget(self):
        reps = T.oracle_replies(self.plan)
        per = [T.est_msgs(T.messages_for(self.plan, n, reps)) for n in self.plan.turns]
        self.assertTrue(250_000 <= sum(per) <= 600_000, sum(per))
        self.assertLess(max(per), 100_000)
    def test_long_and_short_classes(self):
        cls = {t.cls for t in self.plan.turns.values()}
        self.assertTrue({"short", "long", "fork", "resume"} <= cls)
        self.assertLess(max(t.max_tokens for t in self.plan.turns.values() if t.expected["kind"] == "answer"), 161)
    def test_live_turns_have_tool_expectation(self):
        live = [t for t in self.plan.turns.values() if t.live]
        self.assertEqual(len(live), 3)
        for t in live:
            self.assertIn(t.live["expect"], t.question + t.expected["value"] + t.live["expect"])
