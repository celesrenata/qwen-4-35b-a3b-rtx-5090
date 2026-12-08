#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5 comparison CPU stub certification (no GPU, no production access, temporary ledger only), the BREAKOUT method (tests/phoenix/breakout_certify.py) on the one frozen
cuda135 plan: the REAL controller, guard, gate, summary and validator steps, cuda135_drive.py (chunk substitution), cuda135_validate.py chunk / compare; substituted: the two engines (U7, C5:
stub_engine.py behind stub_breakout.py), packs, nvidia-smi, nsys shim, the --serve scorer. Every number is synthetic. NOT vacuous: a cell counts only when it ran (rc 0 and its FOXFIRE_MEASURE line)
and its verdict is `recorded`; the negatives prove the changed parts fail: a hung cell is killed and the rest recorded, deleted evidence fails the validator, a wrong engine hash fails it,
the chunk comes from a BREAKOUT verdict when there is one (8192 here) and falls back to the cell default (4096, said so) when there is none.
  cuda135_certify.py [--out results/phoenix/cuda135/certification.json]"""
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
import cuda135_cells as bc  # noqa: E402
OUT = ROOT / "results" / "phoenix" / "cuda135" / "certification.json"
c.FROZEN = ROOT / "results" / "phoenix" / "cuda135" / "frozen" / "cuda135-frozen-plans.json"
SHIM_SCORE = HERE / "stub_score_cut_serve.py"
STUB = HERE / "stub_breakout.py"
VALIDATOR = ROOT / "tools" / "phoenix" / "cuda135_validate.py"
BO_VERDICT = {"on": True, "doc": {"cell": "BO-PF-32K", "verdict": "recorded", "measured": {"prefill_tok_s_by_variant": {
    "base": {"median": 9000.0}, "c1024": {"median": 11000.0}, "c2048": {"median": 12000.0}, "c4096": {"median": 13000.0}, "c8192": {"median": 14000.0}, "c16384": {"median": 12500.0}},
    "pairs": [{"kind": "arm_vs_base", "b": f"coding_32K.c{x}.r1", "ids_identical": True} for x in (1024, 2048, 4096, 8192, 16384)]}}}   # SYNTHETIC BREAKOUT result: 8192 fastest
SCORE_CELLS = tuple(i for i in bc.build() if i.startswith("CX-TF-"))
_STAGE1_SANDBOX = c.stage1_sandbox
_STAGE1_SUBSTITUTE = c.substitute
def sandbox(tmp: pathlib.Path, per_engine: dict | None = None, **cfg):
    sb = _STAGE1_SANDBOX(tmp, **cfg)
    sb._engine("C5")
    sb.env["FOXFIRE_BREAKOUT_W1_ROOT"] = str(sb.tmp / "breakout-w1")
    if BO_VERDICT["on"]:
        g = sb.tmp / "breakout-w1" / "gates"
        g.mkdir(parents=True, exist_ok=True)
        (g / "BO-PF-32K.verdict.json").write_text(json.dumps(BO_VERDICT["doc"]))
    base = json.loads((sb.engines["U7"] / "stub-config.json").read_text())
    for key in ("U7", "C5"):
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
        return re.sub(re.escape(c.HOST_RUN) + r"/cuda135-w(\d)-r\d+", lambda m: str(c.window_run_root(sb, int(m.group(1)))), a)
    for cmd in spec["commands"]:
        cmd["argv"] = [fix(a) for a in cmd["argv"]]
        for k, v in list(cmd.items()):
            if isinstance(v, str):
                cmd[k] = fix(v)
        if cmd["id"] in SCORE_CELLS:
            a = cmd["argv"]
            i = a.index("--serve")
            a[i - 1:i + 1] = [sys.executable, str(SHIM_SCORE)]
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
        eng += ["--engine", f"{k}={pkg.sb.engines[k]}={extra[0] if extra and k == 'C5' else sha[k]}"]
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
    rows, negs = [], []
    with tempfile.TemporaryDirectory(prefix="cx-cert-") as t:
        T = pathlib.Path(t)
        pkg = Package(T / "pos", windows=(1,))
        res = pkg.run_window(1)
        rows.append(census(pkg, 1, res))
        rr = res["run_root"]
        summ = json.loads((rr / "gates" / "summary.json").read_text())
        rows[-1]["summary"] = summ["verdict"]
        cmp_ = vdoc(res, "CX-compare")["measured"]
        chunk = json.loads((rr / "CX-chunk" / "chunk.json").read_text())
        used = {c: json.loads((rr / c / "chunk-used.json").read_text())["chunk"] for c in ("CX-PF-33-a", "CX-PF-35-a", "CX-NSYS-PF-33", "CX-NSYS-PF-35")}
        argvs = {c: [r["argv"][r["argv"].index("--prefill") + 1] for r in json.loads((rr / c / "runs.json").read_text())["runs"]] for c in ("CX-PF-33-a", "CX-PF-35-b")}
        reading = {"chunk_json": chunk["chunk"], "chunk_used_by_cells": used, "engine_argv_prefill": argvs, "compare_rule_result": cmp_["rule_result"], "compare_lines": {k: v["result"] for k, v in cmp_["lines"].items()},
                   "ids_detail_keys": sorted(cmp_["lines"]["ids"]["detail"]["decode_and_mtp"])}
        r = rows[0]
        chunk_ok = chunk["chunk"] == "8192" and set(used.values()) == {"8192"} and all(set(v) == {"8192"} for v in argvs.values())
        lines_ok = all(cmp_["lines"][k]["result"] in ("pass", "not_evaluated") for k in cmp_["lines"]) and cmp_["lines"]["ids"]["result"] == "pass" and cmp_["lines"]["decode_native"]["result"] != "fail"
        v = verdicts(res)
        pos_ok = bool(r["all_rc0"] and r["steps_run"] == r["steps_planned"] and r["outcome"] == "completed" and r["release_ok"] and r["summary"] == "pass" and sorted(r["measured"]) == sorted(r["launching"])
                      and all(x in ("recorded", "pass") for x in v.values()) and chunk_ok and lines_ok)
        adm = c.admission_table(pkg)
        pkg.sb.cleanup()
        # ---- negative 1: a hung large-chunk cell is killed; every other step still runs
        def hang(spec):
            inner(spec, "CX-PF-35-a", [sys.executable, "-c", "import time; time.sleep(600)"])
            cmd = next(x for x in spec["commands"] if x["id"] == "CX-PF-35-a")
            cmd["argv"][cmd["argv"].index("--timeout", cmd["argv"].index("guard")) + 1] = "3"
        pkg = Package(T / "n1", windows=(1,), mutate={1: [hang]})
        r1 = pkg.run_window(1)
        v1 = verdicts(r1)
        others = [x for x in rows[0]["launching"] if x != "CX-PF-35-a" and v1.get(x) != "recorded"]
        negs.append(neg("CX-PF-35-a hangs", "guard kills it (fail), every other cell recorded, all steps ran; CX-compare still records (missing pairs reduce its lines, never a pass)",
                        {"CX-PF-35-a": v1.get("CX-PF-35-a"), "others_not_recorded": others, "steps_run": len(r1["commands"]), "compare": v1.get("CX-compare")},
                        v1.get("CX-PF-35-a") == "fail" and not others and len(r1["commands"]) == len(pkg.specs[1]["commands"])))
        pkg.sb.cleanup()
        # ---- negative 2 and 3: evidence deleted after the run; wrong engine hash
        pkg = Package(T / "n2", windows=(1,))
        r2 = pkg.run_window(1)
        rr2 = r2["run_root"]
        next((rr2 / "CX-DM-35-a").glob("*.stdout")).unlink()
        gate_cli(pkg, 1, "B", ["CX-DM-35-a"])
        d = vdoc(rr2, "CX-DM-35-a")
        negs.append(neg("a stdout file of CX-DM-35-a deleted after the run", "the validator FAILS the cell", {"verdict": d["verdict"], "problems": d["problems"][:1]}, d["verdict"] == "fail"))
        gate_cli(pkg, 1, "C", ["CX-PF-35-b"], "0" * 64)
        d2 = vdoc(rr2, "CX-PF-35-b")
        negs.append(neg("CX-PF-35-b gated with a wrong engine sha256 (C5)", "the validator FAILS the cell on the engine identity", {"verdict": d2["verdict"], "problems": d2["problems"][:1]},
                        d2["verdict"] == "fail" and any("sha256" in p for p in d2["problems"])))
        pkg.sb.cleanup()
        # ---- negative 4: no BREAKOUT result: the chunk falls back to the cell default and the cells still run with it
        BO_VERDICT["on"] = False
        try:
            pkg = Package(T / "n3", windows=(1,))
            r3 = pkg.run_window(1)
        finally:
            BO_VERDICT["on"] = True
        ch = json.loads((r3["run_root"] / "CX-chunk" / "chunk.json").read_text())
        u3 = json.loads((r3["run_root"] / "CX-PF-33-a" / "chunk-used.json").read_text())
        negs.append(neg("BREAKOUT has no prefill result", "CX-chunk falls back to the cell default 4096 and says so; the large-chunk cells run with it", {"chunk": ch["chunk"], "source": ch["source"], "used": u3["chunk"],
                        "pf_verdict": verdicts(r3).get("CX-PF-33-a")}, ch["chunk"] == "4096" and "default" in ch["source"] and u3["chunk"] == "4096" and verdicts(r3).get("CX-PF-33-a") == "recorded"))
        pkg.sb.cleanup()
    neg_ok = all(x["ok"] for x in negs)
    adm_ok = all(x["admitted"] and x["slack_s"] >= 30 for x in adm)
    for x in negs:
        print(f"{'ok  ' if x['ok'] else 'FAIL'} {x['case']}: {json.dumps(x['observed'])[:300]}")
    print(json.dumps({k: rows[0][k] for k in ("window", "status", "outcome", "release_ok", "steps_run", "steps_planned", "all_rc0", "summary")}), json.dumps(reading)[:600])
    doc = {"schema": "foxfire-cuda135-certification-v1", "manifest": str(c.FROZEN.relative_to(ROOT)), "manifest_sha256": c.pr.sha256_file(c.FROZEN), "positive": [{k: v_ for k, v_ in x.items() if k != "rec"} for x in rows],
           "positive_ok": bool(pos_ok), "readings_from_stub_evidence": reading, "admission_at_start": adm, "admission_ok": adm_ok, "negatives": negs, "negatives_all_caught": neg_ok,
           "substitutions": c.pr.SUBSTITUTIONS + c.PHOENIX_SUBSTITUTIONS + [
               {"id": "engines-U7-C5", "real": "UP07-R0D CUDA 13.3 (8ca94396) and CUDA 13.5 (efc2e9a2)", "stub": "stub_breakout.py behind a wrapper per engine key"},
               {"id": "breakout-result", "real": "BREAKOUT's BO-PF-32K verdict in /var/lib/foxfire/runs/breakout-w1-r1", "stub": "a SYNTHETIC verdict file in the sandbox (8192 fastest)"}],
           "wall_s": round(time.time() - t0, 1), "all_ok": bool(pos_ok and adm_ok and neg_ok),
           "note": "CPU stub certification of orchestration and the validation path; every number is synthetic. Not a qualification and not evidence about the engines."}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(f"positive {pos_ok}; admission {adm_ok}; negatives {neg_ok}")
    return 0 if doc["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
