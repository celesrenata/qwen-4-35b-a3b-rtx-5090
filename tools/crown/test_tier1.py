"""tier1_report.py on a synthetic reference and rows, mk_tier1_jobs.py's scripts and verdict.
    python3 -m unittest discover -s tools/crown -p 'test_tier1.py'"""
import json
import math
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mk_tier1_jobs as M  # noqa: E402
import tier1_report as T  # noqa: E402
K = 4   # reference ids per row
def write_reference(path: Path, lens=(6, 5, 7)):
    rng = np.random.default_rng(1)
    n = sum(lens)
    conv_off = np.concatenate([[0], np.cumsum(lens)]).astype("<i8")
    tokens = rng.integers(10, 50, n).astype("<i4")
    roles = np.ones(n, "u1")
    roles[0] = 0
    ids, lps, row_off = [], [], [0]
    for i in range(n):
        if i + 1 < n:
            cand = rng.choice(np.arange(10, 50), K, replace=False)
            cand[0] = tokens[i + 1] if i + 1 < n else cand[0]
            cand = np.unique(cand)[:K] if len(set(cand)) == K else cand
            p = np.sort(rng.dirichlet(np.ones(K) * 2))[::-1] * 0.99
            ids += list(cand[:K])
            lps += list(np.log(p))
            row_off.append(row_off[-1] + K)
        else:
            row_off.append(row_off[-1])
    leftover = np.full(n, 0.01, "<f4")
    arrays = {"conv_off": conv_off, "row_off": np.array(row_off, "<i8"), "tokens": tokens, "roles": roles,
              "topk_ids": np.array(ids, "<i4"), "topk_lp": np.array(lps, "<f4"), "leftover": leftover}
    head, blobs, at = {}, [], 0
    dt = {"<i8": "I64", "<i4": "I32", "|u1": "U8", "<f4": "F32"}
    for k, v in arrays.items():
        b = v.tobytes()
        head[k] = {"dtype": dt[v.dtype.str], "shape": list(v.shape), "data_offsets": [at, at + len(b)]}
        blobs.append(b)
        at += len(b)
    h = json.dumps(head).encode()
    path.write_bytes(struct.pack("<Q", len(h)) + h + b"".join(blobs))
    return arrays
def rows_for(arrays, perturb=0.0):
    """The engine's rows: every reference id listed with the reference's own log-prob (plus `perturb` on the first), positions
    from 0, one block per conversation; a row written for every position the reference scores (the roles are all assistant but 0)."""
    out = []
    co, ro = arrays["conv_off"], arrays["row_off"]
    for c in range(len(co) - 1):
        a, b = int(co[c]), int(co[c + 1])
        for i in range(a, b):
            r0, r1 = int(ro[i]), int(ro[i + 1])
            if r1 <= r0:
                continue
            ids, lp = arrays["topk_ids"][r0:r1], arrays["topk_lp"][r0:r1].astype(float).copy()
            lp[0] += perturb
            out.append(f"{i - a}\t{arrays['tokens'][i + 1]}\t{lp[0]:.6f}\t0.0\t" + "\t".join(f"{x}:{y:.6f}" for x, y in zip(ids, lp)))
    return "\n".join(out) + "\n"
class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.arrays = write_reference(self.tmp / "ref.safetensors")
        self.ref = T.load_reference(self.tmp / "ref.safetensors")
    def job(self, name, perturb, verdict="pass"):
        d = self.tmp / name
        (d / "logs").mkdir(parents=True)
        rows = rows_for(self.arrays, perturb)
        (d / "logs" / "quality_rows.txt").write_text(rows)
        sc = T.score(self.ref, T.parse_rows(d / "logs" / "quality_rows.txt"), T.select_convs(self.ref, False))
        s = T.summary(sc)
        (d / "result.json").write_text(json.dumps({"quality": {"ran": True, "error": "", "rows": s["rows"], "kld_mean": s["kld"], "top1_pct": s["top1_pct"],
                                                              "conversations": 3, "smoke": False, "load_s": 1, "run_s": 2}, "engine_info": {}}))
        (d / "verdict").write_text(verdict + "\n")
        return d, sc
    def test_identical_rows_have_the_leftover_term_only_and_perturbation_moves_kld(self):
        _, a = self.job("a", 0.0)
        _, b = self.job("b", -0.3)
        sa, sb = T.summary(a), T.summary(b)
        self.assertGreater(sb["kld"], sa["kld"])
        # row 0 against a direct computation: sum p log(p/q) over the listed ids plus the leftover bucket
        r0, r1 = int(self.arrays["row_off"][0]), int(self.arrays["row_off"][1])
        p = self.arrays["topk_lp"][r0:r1].astype(float)
        q = p.copy()
        q[0] -= 0.3
        q = np.round(q, 6)
        want = float(np.sum(np.exp(p) * (p - q))) + 0.01 * math.log(0.01 / max(1 - float(np.sum(np.exp(q))), 1e-12))
        self.assertAlmostEqual(float(b["kld_rows"][0]), want, places=5)
        pr = T.paired(a, b, T.boot_idx(len(a["sums"])))
        self.assertGreater(pr["kld"]["diff"], 0)
        self.assertEqual(T.paired(a, a, None)["kld"]["diff"], 0.0)
    def test_cli_cross_checks_and_excludes_a_failed_verdict(self):
        a, _ = self.job("a", 0.0)
        b, _ = self.job("b", -0.3)
        c, _ = self.job("c", -0.3, verdict="fail")
        run = subprocess.run([sys.executable, str(Path(__file__).parent / "tier1_report.py"), "--reference", str(self.tmp / "ref.safetensors"),
                              "--baseline", str(a), str(b), str(c)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("fail (excluded)", run.stdout)
        self.assertRegex(run.stdout, r"\| b \| pass \|")
        # a result.json that disagrees with the rows fails the report
        r = json.loads((b / "result.json").read_text())
        r["quality"]["kld_mean"] += 0.01
        (b / "result.json").write_text(json.dumps(r))
        run = subprocess.run([sys.executable, str(Path(__file__).parent / "tier1_report.py"), "--reference", str(self.tmp / "ref.safetensors"), str(b)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("differ from the engine's", run.stderr)
    def test_misaligned_rows_fail(self):
        a, _ = self.job("a", 0.0)
        lines = (a / "logs" / "quality_rows.txt").read_text().splitlines()
        bad = [l.split("\t") for l in lines]
        for p in bad:
            p[1] = str(int(p[1]) + 1)       # every target token wrong
        (a / "logs" / "quality_rows.txt").write_text("\n".join("\t".join(p) for p in bad) + "\n")
        with self.assertRaisesRegex(T.ReportError, "align"):
            T.score(self.ref, T.parse_rows(a / "logs" / "quality_rows.txt"), T.select_convs(self.ref, False))
class ExcludeTest(unittest.TestCase):
    def test_remainder_is_every_conversation_minus_the_excluded_ids(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ex.json"
            f.write_text(json.dumps({"conversations": [1, 3]}))
            self.assertEqual(T.without(None, [0, 1, 2, 3, 4], str(f)), [0, 2, 4])
            self.assertEqual(T.without([1, 2, 4], [0, 1, 2, 3, 4], str(f)), [2, 4])
class JobTest(unittest.TestCase):
    SPEC = {"run": "t1", "engine": {"bin": "/nix/store/x/bin", "sha256": "a" * 64}, "set": "smoke", "expect_rows": 13288,
            "candidates": [{"name": "hc", "pack": "/p/x.basalt", "pack_sha256": "b" * 64, "engine_flags": ["--exp", "hc_bf16=1"],
                            "env": {"BASALT_X": "1"}, "forbid_log": ["basalt hc8"], "expect_log": ["elastic KV"]}]}
    def test_script_has_the_gates_and_flags(self):
        s = M.job_for(self.SPEC, self.SPEC["candidates"][0])
        for want in ("--smoke", "--exp hc_bf16=1", "export BASALT_X=1", "sha256sum -c SHA256SUMS", "engine hash", "pack hash", "exit 2"):
            self.assertIn(want, s)
        self.assertIn("> $GPUQ_JOB_DIR/verdict", s)
        self.assertNotIn("echo pass", s)
    def test_verdict_script_passes_only_what_the_engine_logged(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "logs").mkdir()
            good = {"quality": {"ran": True, "error": "", "rows": 100, "kld_mean": 0.08, "top1_pct": 93.0}}
            def run(res, log, expect=("elastic KV",), forbid=("basalt hc8",), rows=100):
                (d / "result.json").write_text(json.dumps(res))
                (d / "logs" / "engine-quality.log").write_text(log)
                (d / "stderr").write_text("")
                p = subprocess.run([sys.executable, "-c", M.VERDICT, str(d), str(rows), json.dumps(list(expect)), json.dumps(list(forbid))],
                                   capture_output=True, text=True)
                return p.stdout.strip()
            self.assertEqual(run(good, "basalt serve: elastic KV: 1 cells\n"), "pass")
            self.assertEqual(run(good, "basalt hc8: 3 matrices held only as 8-bit copies\nelastic KV\n"), "fail")      # forbidden line
            self.assertEqual(run(good, "nothing\n"), "fail")                                                          # expected line absent
            self.assertEqual(run(good, "elastic KV\n", rows=99), "fail")                                              # wrong row count
            for k, v in (("kld_mean", float("nan")), ("top1_pct", 20.0), ("rows", 0), ("error", "boom"), ("ran", False)):
                bad = {"quality": {**good["quality"], k: v}}
                self.assertEqual(run(bad, "elastic KV\n", rows=0), "fail", k)
            self.assertEqual(run({}, "elastic KV\n"), "fail")
    def test_spec_checks(self):
        for tweak in (lambda s: s.update(run="a b"), lambda s: s["engine"].update(sha256="zz"),
                      lambda s: s["candidates"][0].update(pack="rel.basalt"), lambda s: s["candidates"].append(dict(s["candidates"][0])),
                      lambda s: s["candidates"][0]["env"].update({"bad-name": "1"}), lambda s: s.update(set="half")):
            spec = json.loads(json.dumps(self.SPEC))
            tweak(spec)
            with self.assertRaises(M.SpecError):
                M.check(spec)
        M.check(self.SPEC)
if __name__ == "__main__":
    unittest.main()
