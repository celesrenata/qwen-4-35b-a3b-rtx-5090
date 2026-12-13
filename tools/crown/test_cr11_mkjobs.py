import hashlib, json, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr11_mkjobs as mk
import cr11_t0_report as rep

E, RC, P, M, V = "/nix/e", "/nix/rc", "/p/new.basalt", "/p/r0mkv.basalt", "/v/24k.bin"


class JobText(unittest.TestCase):
    def test_t0_job_gates_and_parts(self):
        t = (HERE / "jobs" / "job_cr11_t0.sh").read_text()
        for need in ("CR11_ENGINE_SHA256", "CR11_RC_SHA256", "CR11_PACK_SHA256", "CR11_R0MKV_SHA256", "30f10720df944a7ab3d9ec924788bafc78053cac9e7c77620d090a9fa71e911e",
                     "--modes $modes", "spec0,dflash8", "--conc 1,6 --eq-conc 6", "qwen4exp_dflash2_proposal_test", "--draft-vocab $V24", "--pool-mib $pool",
                     "for kv in k8v5 nvfp4", "for kv in int8 k8v5 nvfp4", "inert/rc $CR11_RC", "inert/rck8v5 $CR11_ENGINE"):
            self.assertIn(need, t)
        self.assertIn("exit 2", t)
        self.assertIn("echo fail > $GPUQ_JOB_DIR/verdict", t)

    def test_env(self):
        env = dict(l.split("=", 1) for l in mk.env_text().splitlines())
        self.assertEqual(env["CR11_ENGINE_SHA256"], mk.ENGINE_SHA); self.assertEqual(env["CR11_PACK_SHA256"], mk.PACK_SHA)
        self.assertEqual(len(env["CR11_PACK_SHA256"]), 64); self.assertTrue(env["CR11_PACK"].endswith("R0-dense-q8-dflash2.basalt"))

    def test_corpus_jobs(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            real = mk.JOBS; mk.JOBS = tmp
            # mkjob.py always writes beside itself, so generate there under a throwaway run name and read it back
            for tag, (pack, sha, extra) in mk.ARMS.items():
                p = mk.corpus_job(tag, "unittest", mk.MKJOB.parent / "jobs"); t = p.read_text(); p.unlink()
                self.assertIn(f"--pack {pack}", t); self.assertIn(f"sha256sum {pack}", t); self.assertIn(sha, t); self.assertIn(mk.ENGINE_SHA, t)
                self.assertIn("--spec 8 --drafter dflash2", t)
                if extra: self.assertIn(f'"--server-extra={extra}"', t)
                else: self.assertNotIn("--server-extra", t)
        finally:
            mk.JOBS = real; shutil.rmtree(tmp)
        self.assertEqual(mk.ARMS["crown-D"][0], mk.R0MKV)
        self.assertTrue(all(mk.ARMS[k][0] == mk.PACK for k in ("crown-A", "crown-B", "crown-C")))


def rec(text, tokens=100, finish="length"):
    return {"finish_reason": finish, "completion_tokens": tokens, "sha": hashlib.sha256(text.encode()).hexdigest()}


def mode(engine, kv, pack, spec, tweak=None, tag=""):
    m = {"loaded": True, "cmd": [engine + "/bin/basalt", "serve", pack, "--kv", "nvfp4", "--spec", "8", "--kv", kv], "engine_lines": ["x basalt generate: session is up (engine 0.7.2)"],
         "equivalence": {k: rec(k + tag) for k in rep.KINDS}, "equivalence_conc": {f"{k}_c6": [hashlib.sha256(f"{k}{i}{tag}".encode()).hexdigest() for i in range(6)] for k in rep.KINDS},
         "equivalence_conc_meta": {f"{k}_c6": [{"finish_reason": "length", "completion_tokens": 100}] * 6 for k in rep.KINDS}, "cells": [{"kind": "text", "conc": 1, "aggregate_tok_s": 300.0}],
         "windows": 12 if spec else 0, "acc_pct": 71.0 if spec else None, "tokens_per_window": 3.9 if spec else None, "drafter_lines": [], "boot_s": 60}
    if tweak: tweak(m)
    return m


def write(root, rel, engine, pack, kv, modes, banner_extra="", vocab=""):
    d = pathlib.Path(root) / rel; d.mkdir(parents=True, exist_ok=True)
    (d / "probe.json").write_text(json.dumps({"engine": engine, "pack": pack, "modes": modes}))
    for name in modes:
        (d / name).mkdir(exist_ok=True)
        (d / name / "server.out").write_text(f"[server] pack ctx=98304 drafter=dflash2 kv={kv} spec=8 {banner_extra}\n{vocab}")


class Grader(unittest.TestCase):
    def build(self, root, break_eq=False, no_windows=False, bad_v24=False, refuse=False):
        v24 = "draft vocabulary: 24000 tokens from x\ndraft head over 24000 listed tokens\n" if not bad_v24 else "draft head over 40282 listed tokens\n"
        for kv in ("int8", "k8v5", "nvfp4"):
            d8 = (lambda m: m["equivalence"].update({"code": rec("other")})) if (break_eq and kv == "k8v5") else None
            nw = (lambda m: m.update({"windows": 0, "acc_pct": None})) if (no_windows and kv == "nvfp4") else None
            write(root, f"eq/{kv}", E, P, kv, {"spec0": mode(E, kv, P, 0), "dflash8": mode(E, kv, P, 8, lambda m: (d8 or (lambda _: None))(m) or (nw or (lambda _: None))(m))})
            if refuse:
                write(root, f"acc/new-{kv}-24k", E, P, kv, {"dflash8": mode(E, kv, P, 8, lambda m: (m["cmd"].extend(["--draft-vocab", V]), m.update({"loaded": False})))},
                      vocab="[server] error: dflash2: --draft-vocab: this head scores the whole vocabulary\n" if refuse is True else "")
            else:
                write(root, f"acc/new-{kv}-24k", E, P, kv, {"dflash8": mode(E, kv, P, 8, lambda m: m["cmd"].extend(["--draft-vocab", V]))}, vocab=v24)
        write(root, "acc/r0mkv-nvfp4-default", E, M, "nvfp4", {"dflash8": mode(E, "nvfp4", M, 8)})
        write(root, "acc/r0mkv-nvfp4-24k", E, M, "nvfp4", {"dflash8": mode(E, "nvfp4", M, 8)}, vocab=v24)
        for n, eng in (("rc", RC), ("rck8v5", E)):
            write(root, f"inert/{n}", eng, M, "nvfp4", {"spec0": mode(eng, "nvfp4", M, 0), "dflash8": mode(eng, "nvfp4", M, 8)})

    def grade(self, **kw):
        root = pathlib.Path(tempfile.mkdtemp())
        try:
            self.build(root, **kw)
            self.assertEqual(rep.main(["--out", str(root), "--steps", "eq,acc,inert", "--engine", E, "--rc", RC, "--pack", P, "--r0mkv", M, "--v24", V]), 0)
            return {n: (root / f"{n}.verdict").read_text() for n in ("eq", "acc", "inert")}, json.loads((root / "t0_report.json").read_text())
        finally:
            shutil.rmtree(root)

    def test_all_pass(self):
        v, r = self.grade()
        self.assertEqual(v, {"eq": "pass\n", "acc": "pass\n", "inert": "pass\n"})
        self.assertEqual(r["acc"]["k8v5"]["dflash8_24k"]["tokens_per_window"], 3.9)
        self.assertGreater(r["eq"]["int8"]["compared_items"], 5)

    def test_hash_difference_fails_eq_and_acc(self):
        v, r = self.grade(break_eq=True)
        self.assertEqual(v["eq"], "fail\n")
        self.assertTrue(any("code differs" in p for p in r["verdicts"]["eq"]["problems"]))

    def test_no_spec_windows_fails(self):
        v, _ = self.grade(no_windows=True); self.assertEqual(v["eq"], "fail\n")

    def test_engine_refusal_of_24k_is_recorded_as_not_applicable(self):
        v, r = self.grade(refuse=True)
        self.assertEqual(v["acc"], "pass\n"); self.assertFalse(r["acc"]["int8"]["applicable"])
        self.assertIn("scores the whole vocabulary", r["acc"]["int8"]["engine_refusal"])

    def test_unexplained_load_failure_fails(self):
        v, _ = self.grade(refuse="silent"); self.assertEqual(v["acc"], "fail\n")

    def test_list_flag_must_be_read(self):
        v, _ = self.grade(bad_v24=True); self.assertEqual(v["acc"], "fail\n")


if __name__ == "__main__":
    unittest.main()
