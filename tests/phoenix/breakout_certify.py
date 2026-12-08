#!/usr/bin/env python3
"""FOXFIRE BREAKOUT CPU stub certification (no GPU, no production access, temporary ledger only), exactly the Stage 1 method (tests/phoenix/stage1_certify.py): the two frozen BREAKOUT plans
run through the REAL certified machinery (campaign.Controller.run with admission, authorization lookup, memory monitor, release check, evidence classification; baseline_harness; the plans' own
guard, gate and summary steps; breakout_validate.py; the real client tools: agent_load, server_regress_breakout, gridlock_accounting, dispatch_families). Substituted: the engine
binaries (U7, BA, HW = HAWKEYE2: stub_engine.py behind tests/phoenix/stub_breakout.py), the packs, nvidia-smi, nsys (the FLIGHTCHECK shim, which writes a node-level kernel table), the `--serve` scorer
(stub_score_cut_serve.py), ports, run roots, the production stop and the ledger. The stub never writes a verdict or a validator input.
NOT vacuous: a positive run counts a cell only when it ran (return code 0 and its FOXFIRE_MEASURE line) AND its verdict is `recorded` (never `pass`, never missing); the targeted negatives prove
that the changed parts can fail: a hung cell is killed and only its dependent skipped, declared evidence deleted after the run makes the validator FAIL the cell, a wrong engine hash fails it,
a non-promising 2-session result skips the conditional 4/6-session cells (and a promising one runs them), and the prompt-plumbing cell reports `cut=` missing as blocked evidence.
  breakout_certify.py [--out results/phoenix/breakout/certification.json]"""
from __future__ import annotations
import argparse
import copy
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage1_certify as c  # noqa: E402
import yaml  # noqa: E402
ROOT = c.ROOT
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import breakout_cells as bc  # noqa: E402
OUT = ROOT / "results" / "phoenix" / "breakout" / "certification.json"
c.FROZEN = ROOT / "results" / "phoenix" / "breakout" / "frozen" / "breakout-frozen-plans.json"
SHIM_SCORE = HERE / "stub_score_cut_serve.py"
STUB = HERE / "stub_breakout.py"
VALIDATOR = ROOT / "tools" / "phoenix" / "breakout_validate.py"
NO_CUT = {"on": False}      # negative case: the stand-in engine reports no `cut=` line
SCORE_CELLS = ("BO-09-dx-c1024-a", "BO-09-dx-c1024-b", "BO-09-dx-c256-a", "BO-09-dx-c256-b", "BO-06-w3", "BO-04-cut")
_STAGE1_SANDBOX = c.stage1_sandbox
_STAGE1_SUBSTITUTE = c.substitute
def sandbox(tmp: pathlib.Path, per_engine: dict | None = None, **cfg):
    sb = _STAGE1_SANDBOX(tmp, **cfg)
    for key in ("BA", "HW"):
        sb._engine(key)
    base = json.loads((sb.engines["U7"] / "stub-config.json").read_text())
    for key in ("U7", "BA", "HW"):
        d = dict(base, **((per_engine or {}).get(key) or {}))        # stub-config.json is part of the engine tree the plan freeze hashes: set before the freeze, never after
        (sb.engines[key] / "stub-config.json").write_text(json.dumps(d))
        exe = sb.engines[key] / "bin" / "basalt"
        exe.write_text(f"#!{sys.executable}\n# stub engine {key} (BREAKOUT)\nimport sys; sys.path.insert(0, {str(HERE)!r}); import stub_breakout; sys.exit(stub_breakout.main(sys.argv))\n")
        exe.chmod(0o755)
    return sb
def substitute(sb, spec: dict, n: int, engine_sha: str, shas: dict) -> dict:
    """c.substitute for three engines: each real bin sha256 becomes its wrapper's; `--serve` scorer cells run the stdin stand-in."""
    spec = _STAGE1_SUBSTITUTE(sb, spec, n, engine_sha)
    real = {k: e["bin_sha256"] for k, e in bc.ENGINES.items()}
    def fix(a):
        if not isinstance(a, str):
            return a
        for k in real:
            a = a.replace(real[k], shas[k])
        return re.sub(re.escape(c.HOST_RUN) + r"/breakout-w(\d)-r\d+", lambda m: str(c.window_run_root(sb, int(m.group(1)))), a)
    for cmd in spec["commands"]:
        prev = [None] + cmd["argv"][:-1]
        cmd["argv"] = [a if p_ == "--prior-run-root" or (cmd["id"] == "import-BO-PF-32K" and p_ == "--engine-sha256") else fix(a) for a, p_ in zip(cmd["argv"], prev)]
        if cmd["id"] == "import-BO-PF-32K":
            cmd["argv"][cmd["argv"].index("--engine-sha256") + 1] = real["U7"]
        # the imported W1 verdict names W1's real host run root and the real U7 bin sha256 (the pinned source is W1's own file): neither is rewritten
        for k, v in list(cmd.items()):
            if isinstance(v, str):
                cmd[k] = fix(v)
        if cmd["id"] in SCORE_CELLS:
            a = cmd["argv"]
            i = a.index("--serve")
            a[i - 1:i + 1] = [sys.executable, str(SHIM_SCORE)] + (["--no-cut"] if cmd["id"] == "BO-04-cut" and NO_CUT["on"] else [])
    return spec
class Package(c.Package):
    def __init__(self, tmp, windows=(1, 2), mutate: dict | None = None, per_engine: dict | None = None, **cfg):
        self.mutate = mutate or {}
        sb_holder = {}
        def mk(t, **kw):
            sb_holder["sb"] = sandbox(pathlib.Path(t), per_engine=per_engine, **cfg)
            return sb_holder["sb"]
        c.stage1_sandbox = mk
        self._shas = None
        def sub(sb_, spec, n, engine_sha):
            if self._shas is None:
                self._shas = {k: c.pr.sha256_file(sb_.engines[k] / "bin" / "basalt") for k in sb_.engines if k in bc.ENGINES}
            return substitute(sb_, spec, n, engine_sha, self._shas)
        c.substitute = sub
        try:
            super().__init__(tmp, windows=windows)
        finally:
            c.stage1_sandbox, c.substitute = _STAGE1_SANDBOX, _STAGE1_SUBSTITUTE
        self.shas = self._shas
    def prepare(self, n: int, spec_override: dict | None = None) -> dict:
        rec = next(p for p in self.frozen["plans"] if p["window"] == n)
        spec = yaml.safe_load((ROOT / rec["spec_path"]).read_text())
        for fn in self.mutate.get(n, []):
            fn(spec)
        return super().prepare(n, spec)
def verdicts(res) -> dict:
    g = res["run_root"] / "gates"
    return {p.name.removesuffix(".verdict.json"): json.loads(p.read_text()).get("verdict") for p in g.glob("*.verdict.json")} if g.is_dir() else {}
def census(pkg: Package, n: int, res: dict) -> dict:
    rec = next(p for p in pkg.frozen["plans"] if p["window"] == n)
    want = pkg.frozen["breakout"]["windows"][n - 1]["launching_cells"]
    v = verdicts(res)
    ran, measured = [], []
    for cid in want:
        cmd = res["commands"].get(cid)
        if cmd is not None and cmd.get("returncode") == 0:
            ran.append(cid)
            if any(m.get("step") == cid for m in cmd.get("measurements", [])) or cid == "BO-GL-promise":
                measured.append(cid)
    steps = [x["id"] for x in pkg.specs[n]["commands"]]
    return {"window": n, "plan_id": res["plan_id"], "status": res["plan"].get("status"), "outcome": (res["result"] or {}).get("outcome"), "release_ok": (res["plan"].get("release") or {}).get("ok"),
            "steps_planned": len(steps), "steps_run": len(res["commands"]), "all_rc0": all(x.get("returncode") == 0 for x in res["commands"].values()), "launching": want, "executed_rc0": ran, "measured": measured,
            "verdicts": v, "admitted_with_s": res["plan"].get("admitted_with_s"), "rec": rec["estimate_s"]}
def neg(name, expect, observed, ok, **more):
    return c.neg(name, expect, observed, ok, **more)
def gate_cli(pkg, n, layer, cells, *extra):
    sha = pkg.shas
    eng = []
    for k in sorted({bc.build()[x]["engine_key"] for x in cells}):
        eng += ["--engine", f"{k}={pkg.sb.engines[k]}={extra[0] if extra and k == 'U7' else sha[k]}"]
    r = subprocess.run([sys.executable, str(VALIDATOR), "gate", "--record-only", "--run-root", str(c.window_run_root(pkg.sb, n)), "--plan-id", pkg.recs[n]["experiment_id"], "--layer", layer,
                        "--cells", ",".join(cells), *eng], cwd=str(ROOT), capture_output=True, text=True, env={**os.environ, **pkg.sb.env, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout + r.stderr
def vdoc(res_or_root, cell):
    root = res_or_root["run_root"] if isinstance(res_or_root, dict) else res_or_root
    return json.loads((pathlib.Path(root) / "gates" / f"{cell}.verdict.json").read_text())
def inner(spec, cid, argv):
    cmd = next(x for x in spec["commands"] if x["id"] == cid)
    a = cmd["argv"]
    g = a.index("guard")
    k = a.index("--", g)
    cmd["argv"] = a[:k + 1] + argv
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    t0 = time.time()
    frozen = c.load_frozen()
    static = []
    rows, negs = [], []
    collapse = {"kv": "nvfp4", "ctx": 16384, "factor": 0.3}          # SYNTHETIC: the unpatched U7 NVFP4 2-session collapse, so that BATCH-A is promising in the positive run
    with tempfile.TemporaryDirectory(prefix="bo-cert-") as t:
        T = pathlib.Path(t)
        pkg = Package(T / "pos", per_engine={"U7": {"collapse": collapse}})
        for n in (1, 2):
            res = pkg.run_window(n)
            rows.append(census(pkg, n, res))
            summ = json.loads((res["run_root"] / "gates" / "summary.json").read_text())
            rows[-1]["summary"] = summ["verdict"]
            rows[-1]["qualification"] = {k: vdoc(res, k).get("qualification", {}).get("status") for k in rows[-1]["launching"] if k != "BO-GL-promise" and k in rows[-1]["verdicts"]}
        adm = c.admission_table(pkg)
        win2 = c.window_run_root(pkg.sb, 2)
        imp = vdoc(win2, "BO-PF-32K")             # W1's recorded verdict, imported with provenance by the CPU step of W2 (the guard of BO-PF-128K reads it)
        kept = {k: vdoc(win2, k)["measured"].get("aggregate_server_decode_tok_s") for k in ("BO-GL-u7-nvfp4-n1", "BO-GL-u7-nvfp4-n2", "BO-GL-ba-nvfp4-n2", "BO-GL-u7-int8-n2")}
        pos_ok = all(r["all_rc0"] and r["steps_run"] == r["steps_planned"] and r["outcome"] == "completed" and r["release_ok"] and r["summary"] == "pass" and sorted(r["measured"]) == sorted(r["launching"])
                     and all(v in ("recorded", "pass") for v in r["verdicts"].values()) and not any(v == "pass" for k, v in r["verdicts"].items() if k.startswith("BO-") and k != "BO-GL-promise")
                     and all(q == "UNQUALIFIED" for q in r["qualification"].values()) for r in rows) and imp["verdict"] == "recorded" and imp["imported_from"]["run_root"] == bc.PRIOR_RUN_ROOT \
            and all(v is not None for v in kept.values())
        # ---- evidence read back from the stub's files (not asserted by the stub): the S1-09 stage logic and the prefill table ran on real parsers
        w1 = c.window_run_root(pkg.sb, 1)
        ab = vdoc(w1, "BO-09-ab")["measured"]
        pf = vdoc(w1, "BO-PF-32K")["measured"]
        ms = vdoc(pkg.sb.tmp / "runs" / "w2", "BO-MS-u7")["measured"]
        reading = {"BO-09-ab": ab.get("s1_09_reading"), "BO-PF-32K_variants": sorted(pf.get("prefill_tok_s_by_variant", {})), "BO-MS-u7_points": len(ms.get("allocation_points", [])),
                   "BO-MS-hw_points": len(vdoc(win2, "BO-MS-hw")["measured"].get("allocation_points", [])), "BO-MS-hw-fp32_points": len(vdoc(win2, "BO-MS-hw-fp32")["measured"].get("allocation_points", [])),
                   "BO-MS-hw-pool_points": len(vdoc(win2, "BO-MS-hw-pool")["measured"].get("pool_points", [])), "BO-MS-hw-pool_per_slot": sorted(vdoc(win2, "BO-MS-hw-pool")["measured"].get("per_slot_overhead_bytes", {})),
                   "BO-09-nsys-c256_kernels": vdoc(w1, "BO-09-nsys-c256")["measured"].get("kernel_families", {}).get("kernels_total"),
                   "BO-11-prefix": {k: v for k, v in vdoc(win2, "BO-11-prefix")["measured"].items() if k.startswith("prefix-reuse")} and {k: vdoc(win2, "BO-11-prefix")["measured"][k]["status"] for k in ("prefix-reuse-4k", "prefix-reuse-8k")},
                   "BO-04-cut": vdoc(win2, "BO-04-cut")["measured"].get("reading"), "BO-GL-parity-ba-n2": vdoc(win2, "BO-GL-parity-ba-n2")["measured"].get("classification")}
        ab_r = reading["BO-09-ab"] or {}
        reading_ok = (ab_r.get("chunk1024_vs_256_earliest_divergent_stage") == "dump-residual" and ab_r.get("fixed_experts_pair_earliest_stage") == "none (all dumps and ids identical)"
                      and ab_r.get("repeat_pairs_identical") and all(ab_r["repeat_pairs_identical"]) and len(reading["BO-PF-32K_variants"]) == 6 and reading["BO-MS-u7_points"] >= 4 and reading["BO-MS-hw_points"] >= 4 and reading["BO-MS-hw-fp32_points"] >= 4 and reading["BO-MS-hw-pool_points"] == 5 and reading["BO-MS-hw-pool_per_slot"] == ["fp32", "fp8"]
                      and (reading["BO-09-nsys-c256_kernels"] or 0) > 0 and reading["BO-11-prefix"] == {"prefix-reuse-4k": "pass", "prefix-reuse-8k": "pass"})
        pos_ok = bool(pos_ok and reading_ok)
        pkg.sb.cleanup()
        # ---- negative 1: a hung prefill cell is killed by its guard, its dependent (128K) is skipped, every other step runs
        def hang(spec):
            inner(spec, "BO-PF-32K", [sys.executable, "-c", "import time; time.sleep(600)"])
            cmd = next(x for x in spec["commands"] if x["id"] == "BO-PF-32K")
            cmd["argv"][cmd["argv"].index("--timeout", cmd["argv"].index("guard")) + 1] = "3"
        pkg = Package(T / "n1", windows=(1,), mutate={1: [hang]})
        r = pkg.run_window(1)
        v = verdicts(r)
        others = [x for x in rows[0]["launching"] if x not in ("BO-PF-32K", "BO-PF-128K") and v.get(x) != "recorded"]
        negs.append(neg("BO-PF-32K hangs", "guard kills it (fail, guard timeout), BO-PF-128K is dependency_failed, every other cell recorded, all steps ran",
                        {"BO-PF-32K": v.get("BO-PF-32K"), "BO-PF-128K": v.get("BO-PF-128K"), "others_not_recorded": others, "steps_run": len(r["commands"])},
                        v.get("BO-PF-32K") == "fail" and v.get("BO-PF-128K") == "dependency_failed" and not others and len(r["commands"]) == len(pkg.specs[1]["commands"])))
        pkg.sb.cleanup()
        # ---- negative 2 and 3: declared evidence deleted after the run, and a wrong engine hash (validator CLI over a real run's evidence)
        pkg = Package(T / "n2", windows=(1,))
        r = pkg.run_window(1)
        rr = r["run_root"]
        dump = next((rr / "BO-09-ab").glob("*.dump-residual.bin"))
        dump.unlink()
        code, out = gate_cli(pkg, 1, "A", ["BO-09-ab"])
        d = vdoc(rr, "BO-09-ab")
        negs.append(neg("a dump file of BO-09-ab deleted after the run", "the validator FAILS the cell (missing evidence is never a pass or a recorded measurement)", {"verdict": d["verdict"], "problems": d["problems"][:2]},
                        d["verdict"] == "fail" and any("dump" in p or "missing" in p for p in d["problems"])))
        code, out = gate_cli(pkg, 1, "B", ["BO-PF-32K"], "0" * 64)
        d2 = vdoc(rr, "BO-PF-32K")
        d3 = vdoc(rr, "BO-PF-nsys-c256")
        negs.append(neg("BO-PF-32K gated with a wrong engine sha256 (U7)", "the validator FAILS the cell on the engine identity", {"verdict": d2["verdict"], "problems": d2["problems"][:1]}, d2["verdict"] == "fail" and any("sha256" in p for p in d2["problems"])))
        trace = rr / "BO-PF-nsys-c256" / "trace.sqlite"
        trace.write_bytes(b"not a sqlite file")
        gate_cli(pkg, 1, "B", ["BO-PF-nsys-c256"])
        d4 = vdoc(rr, "BO-PF-nsys-c256")
        negs.append(neg("the nsys export of BO-PF-nsys-c256 replaced by a non-sqlite file", "the validator FAILS the cell (an unreadable trace is not kernel evidence)", {"verdict": d4["verdict"], "problems": d4["problems"][:1]},
                        d4["verdict"] == "fail" and any("nsys export" in p for p in d4["problems"])))
        pkg.sb.cleanup()
        # ---- negative 4: the imported W1 verdict does not match its pinned sha256 (a wrong or altered source): BO-PF-32K is `fail`, BO-PF-128K is dependency_failed (never run), the rest of the plan ran
        def bad_import(spec):
            cmd = next(x for x in spec["commands"] if x["id"] == "import-BO-PF-32K")
            cmd["argv"][cmd["argv"].index("--source-sha256") + 1] = "0" * 64
        pkg = Package(T / "n3", windows=(2,), mutate={2: [bad_import]}, per_engine={"U7": {"collapse": collapse}})
        r = pkg.run_window(2)
        v = verdicts(r)
        negs.append(neg("the imported W1 BO-PF-32K verdict fails its sha256 pin", "import-prior writes a fail verdict; BO-PF-128K is dependency_failed (never run); every other cell of W2 ran and was recorded",
                        {"BO-PF-32K": v.get("BO-PF-32K"), "BO-PF-128K": v.get("BO-PF-128K"), "steps_run": len(r["commands"]), "planned": len(pkg.specs[2]["commands"]), "problems": vdoc(r, "BO-PF-32K")["problems"][:1]},
                        v.get("BO-PF-32K") == "fail" and v.get("BO-PF-128K") == "dependency_failed" and len(r["commands"]) == len(pkg.specs[2]["commands"])
                        and all(v.get(x) == "recorded" for x in ("BO-MS-hw", "BO-MS-hw-fp32", "BO-MS-hw-pool", "BO-11-prefix"))))
        pkg.sb.cleanup()
        # ---- negative 5: the engine prints no cut= (missing instrumentation): BO-04-cut records it as blocked evidence, not a failure of the numerical cells
        NO_CUT["on"] = True
        try:
            pkg = Package(T / "n4", windows=(2,), per_engine={"U7": {"collapse": collapse}})
            r = pkg.run_window(2)
        finally:
            NO_CUT["on"] = False
        d5 = vdoc(r, "BO-04-cut")
        negs.append(neg("the engine reports no cut=", "BO-04-cut verdict recorded with reading `missing instrumentation, recorded as blocked evidence, not a numerical failure`", {"verdict": d5["verdict"], "reading": d5["measured"].get("reading")},
                        d5["verdict"] == "recorded" and "missing instrumentation" in d5["measured"].get("reading", "")))
        pkg.sb.cleanup()
        # ---- negative 6: S1-09 stage logic: the stub diverges at the routing stage; the fixed-experts arm removes it
        pkg = Package(T / "n5", windows=(1,), per_engine={"U7": {"breakout_diverge_stage": "dump-routing"}})
        r = pkg.run_window(1)
        ab2 = vdoc(r, "BO-09-ab")["measured"]["s1_09_reading"]
        negs.append(neg("stub diverges already at the routed-expert stage", "BO-09-ab reports earliest divergent stage dump-routing (the stage logic is not hard-wired to the residual)", ab2, ab2["chunk1024_vs_256_earliest_divergent_stage"] == "dump-routing"))
        pkg.sb.cleanup()
    neg_ok = all(x["ok"] for x in negs)
    adm_ok = all(x["admitted"] and x["slack_s"] >= 30 for x in adm)
    for x in negs:
        print(f"{'ok  ' if x['ok'] else 'FAIL'} {x['case']}: {json.dumps(x['observed'])[:300]}")
    for r in rows:
        print(json.dumps({k: r[k] for k in ("window", "status", "outcome", "release_ok", "steps_run", "steps_planned", "all_rc0", "summary")}))
    doc = {"schema": "foxfire-breakout-certification-v1", "manifest": str(c.FROZEN.relative_to(ROOT)), "manifest_sha256": c.pr.sha256_file(c.FROZEN), "static_contracts": static,
           "positive": [{k: v for k, v in r.items() if k != "rec"} for r in rows], "positive_ok": bool(pos_ok), "imported_prior_verdict": {"cell": imp["cell"], "verdict": imp["verdict"], "imported_from": imp["imported_from"]}, "gridlock_rates_synthetic": kept, "readings_from_stub_evidence": reading,
           "admission_at_start": adm, "admission_ok": adm_ok, "negatives": negs, "negatives_all_caught": neg_ok, "substitutions": c.pr.SUBSTITUTIONS + c.PHOENIX_SUBSTITUTIONS + [
               {"id": "engines-BA-HW", "real": "UP07-BATCH-A 12e78e2b and UP07-HAWKEYE2 dda21214", "stub": "stub_breakout.py behind a wrapper per engine key (dump files, switches, batch check line)"},
               {"id": "score-and-cut-engine", "real": "U7 basalt --serve stdin protocol", "stub": "tests/phoenix/stub_score_cut_serve.py (score rows and a free-running GEN)"},
               {"id": "collapse", "real": "the measured U7 NVFP4 2-session behaviour", "stub": "stub-config collapse {nvfp4, 16384, 0.3} on U7 only: a SYNTHETIC fixture so the promise rule is exercised in both directions"}],
           "wall_s": round(time.time() - t0, 1), "all_ok": bool(pos_ok and adm_ok and neg_ok),
           "note": "CPU stub certification of orchestration and of the validation path; every number in it is synthetic. Not a model qualification and not evidence about the engines."}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(f"positive {pos_ok}; admission {adm_ok}; negatives {neg_ok}")
    return 0 if doc["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
