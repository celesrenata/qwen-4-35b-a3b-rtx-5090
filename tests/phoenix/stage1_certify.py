#!/usr/bin/env python3
"""PHOENIX Stage 1 REFORGE CPU certification (no GPU, no production access, temporary ledger only).
It executes the three regenerated Stage 1 plans (recipes/foxfire/phoenix/phoenix-stage1-w{1,2,3}-v2.yaml and the frozen manifest of tools/phoenix/gen_stage1_reforge.py) through the REAL
certified machinery: campaign.Controller.run (admission, authorization lookup, process lifecycle, memory monitor, release verification, evidence classification), the quantize
executor, baseline_harness.py (FOXFIRE_MEASURE), the plans' own gate steps (tools/phoenix/stage1_validate.py) and the real client tools (spec_bench_client, task_eval,
server_regress). Only the hardware-dependent components are substituted, exactly as tests/wildfire/flightcheck/plan_runner.SUBSTITUTIONS lists them (engine binary -> tests/wildfire/
flightcheck/stub_engine.py, packs, nvidia-smi, port, run roots, production stop, temporary ledger) plus the substitutions PHOENIX adds (PHOENIX_SUBSTITUTIONS). The stub never writes a
measure line, a verdict or a validator input: that evidence comes from the real harness, parsers and validators.
Admission is real: the manifest's own estimate_s is kept (plan_runner.prepare's estimate_s = 10**5 bypass is NOT used) and the controller deadline is the window's cap_s.
  stage1_certify.py [--out results/phoenix/reforge/certification.json] [--windows 1,2,3]"""
from __future__ import annotations
import copy
import json
import os
import pathlib
import re
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tests" / "wildfire" / "flightcheck"))
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
sys.path.insert(0, str(ROOT))
import plan_runner as pr  # noqa: E402  (the certified FLIGHTCHECK sandbox; imported, not edited)
import yaml  # noqa: E402

cp = pr.cp
gfc = pr.gfc
ledger = pr.ledger
import stage1_cells as sc  # noqa: E402

FROZEN = ROOT / "results" / "phoenix" / "reforge" / "frozen" / "phoenix-stage1-frozen-plans.json"
CERT_OUT = ROOT / "results" / "phoenix" / "reforge" / "certification.json"
HOST_RUN = "/var/lib/foxfire/runs"
PHOENIX_SUBSTITUTIONS = [
    {"id": "engine-key-U7", "real": "${FOXFIRE_ENGINE_BIN_U7}: the accepted rebuilt UP07-R0D engine (bin/basalt 8ca94396, CUDA 13.3)", "stub": "stub_engine.py behind a wrapper (serve and generate mode)",
     "why": "needs the GPU and the 44-45 GB packs"},
    {"id": "engine-sha256", "real": "--engine-sha256 8ca943963fa9... in every gate step", "stub": "the sha256 of the sandbox engine wrapper, substituted textually", "why": "the stub cannot have the frozen hash; the validators' comparison is unchanged"},
    {"id": "packs", "real": "R0 qwen4-radixark-nvfp4-text.basalt, R0D ...-dflash2.basalt", "stub": "small files with the same names in the sandbox", "why": "the validators check the pack name in the effective command line"},
    {"id": "stub-thinking", "real": "Qwen4 thinking and answer-room handling of the real server", "stub": "stub-config think_budget 0: the canned task answer follows the wrap-up tokens directly",
     "why": "the stub's synthetic 120-360 token thinking phase would exhaust task_eval's 64-256 token budgets; task grading itself (task_eval.grade) is unchanged and is shown to fail on wrong answers"},
    {"id": "stub-prefix-cache", "real": "the server's conversation cache (usage.prompt_tokens_details.cached_tokens)", "stub": "stub-config prefix_cache: common character prefix with an earlier prompt / 4",
     "why": "S1-11 cache-reuse asserts a cache hit; the stub has no KV cache"},
    {"id": "run-roots", "real": "/var/lib/foxfire/runs/phoenix-s1-w<N>-r2", "stub": "<sandbox>/runs/w<N>, substituted textually (also in --prior-run-root)", "why": "isolation"},
]
SANDBOX_KEEP = ("U7",)


def stage1_sandbox(tmp: pathlib.Path, **engine_cfg):
    """A plan_runner.Sandbox with engine key U7 added (U7's stub config says: the stored BF16 DFlash2 drafter), packs under the plan's own file names, packs of both roles."""
    sb = pr.Sandbox(pathlib.Path(tmp), engine_cfg=engine_cfg)
    sb._engine("U7")
    cfgp = sb.engines["U7"] / "stub-config.json"
    d = json.loads(cfgp.read_text())
    d["dflash2_stored"] = True
    d["prefix_cache"] = True       # usage.cached_tokens from the common prefix with an earlier prompt (S1-11 cache-reuse reads it)
    d["think_budget"] = 0          # the stub's synthetic thinking phase (120-360 tokens) would consume task_eval's 64-256 token budgets before the canned answer; see PHOENIX_SUBSTITUTIONS
    cfgp.write_text(json.dumps(d))
    plan = sc.load_plan()
    for var, role in (("FOXFIRE_PACK", "R0"), ("FOXFIRE_PACK_DFLASH2", "R0D")):
        f = sb.tmp / "packs" / pathlib.Path(plan["packs"][role]["path"]).name
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(b"stub pack " + role.encode())
        sb.env[var] = str(f)
    return sb


def window_run_root(sb, n: int) -> pathlib.Path:
    return sb.tmp / "runs" / f"w{n}"


def load_frozen() -> dict:
    return json.loads(FROZEN.read_text())


def substitute(sb, spec: dict, n: int, engine_sha: str) -> dict:
    """The sandbox substitutions of the module docstring, applied to every argv, env and string field of the spec; nothing else is edited."""
    spec = copy.deepcopy(spec)
    port = str(sb.port)
    sha_real = sc.ENGINE_SHA256

    def fix(a: str) -> str:
        a = a.replace("18190", port).replace(sha_real, engine_sha)
        for w in (1, 2, 3):
            a = a.replace(f"{HOST_RUN}/phoenix-s1-w{w}-r2", str(window_run_root(sb, w)))
        return a

    for c in spec["commands"]:
        env = c.get("env", {})
        if "PATH" in env:
            env["PATH"] = sb.path
        if "FL_NVIDIA_SMI" in env:
            env["FL_NVIDIA_SMI"] = sb.env["FL_NVIDIA_SMI"]
        c["argv"] = [fix(a) if isinstance(a, str) else a for a in c["argv"]]
        if "--smi-interval" in c["argv"]:
            c["argv"][c["argv"].index("--smi-interval") + 1] = "0.05"
        for k, v in list(c.items()):
            if isinstance(v, str):
                c[k] = fix(v)
    return spec


class Package:
    """The three regenerated plans prepared in one sandbox: spec files written, plans frozen, temporary authorizations recorded (optionally)."""

    def __init__(self, tmp, windows=(1, 2, 3), steps: dict | None = None, **engine_cfg):
        """steps: {window: [step ids]} keeps only those steps (and version_*) of a window's plan, for the targeted negative cases; estimate_s stays the generated one."""
        self.sb = stage1_sandbox(pathlib.Path(tmp), **engine_cfg)
        self.frozen = load_frozen()
        self.engine_sha = pr.sha256_file(self.sb.engines["U7"] / "bin" / "basalt")
        self.environ = {**os.environ, **self.sb.env}
        self.recs: dict[int, dict] = {}
        self.specs: dict[int, dict] = {}
        for n in windows:
            spec = None
            if steps and n in steps:
                rec = next(p for p in self.frozen["plans"] if p["window"] == n)
                spec = yaml.safe_load((ROOT / rec["spec_path"]).read_text())
                spec["commands"] = [c for c in spec["commands"] if c["id"] in steps[n] or c["id"].startswith("version_")]
            self.prepare(n, spec)
        self.manifest = {"campaign_id": self.frozen["campaign_id"], "plans": [self.recs[n] for n in sorted(self.recs)], "windows": copy.deepcopy(self.frozen["windows"]),
                         "_path": str(self.sb.manifest_path), "host_frozen": True}
        self.sb.manifest_path.write_text(json.dumps(self.manifest))

    def prepare(self, n: int, spec_override: dict | None = None) -> dict:
        sb = self.sb
        rec = copy.deepcopy(next(p for p in self.frozen["plans"] if p["window"] == n))
        spec = yaml.safe_load((ROOT / rec["spec_path"]).read_text()) if spec_override is None else spec_override
        spec = substitute(sb, spec, n, self.engine_sha)
        path = sb.root / rec["spec_path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        text = yaml.safe_dump(spec, sort_keys=False, width=200)
        path.write_text(text)
        reloaded = yaml.safe_load(text)
        rr = window_run_root(sb, n)
        rr.mkdir(parents=True, exist_ok=True)
        rec.update(spec_sha256=cp.spec_canonical_sha256(reloaded), ports=[sb.port], run_root=str(rr), run_dir=str(rr / f"executor-{spec['id']}"),
                   required_evidence=cp.required_evidence(reloaded))                  # estimate_s, memory, window, authorization_step stay exactly as generated
        with_env = {**self.environ, "FOXFIRE_RUN_ROOT": str(rr)}
        saved = dict(os.environ)
        os.environ.update(with_env)                      # xe.freeze expands the declared variables from the process environment
        try:
            rec["plan_sha256"] = cp.freeze_plan(rec, reloaded, sb.root, with_env).plan_sha256
        finally:
            os.environ.clear()
            os.environ.update(saved)
        self.recs[n], self.specs[n] = rec, reloaded
        return rec

    def authorize(self, n: int, plan_sha: str | None = None) -> None:
        rec = self.recs[n]
        ledger.record_authorization(rec["authorization_step"], "stage1 certification (temporary ledger)", ledger_path=self.sb.ledger_path, experiment_id=rec["experiment_id"],
                                    plan_sha256=plan_sha or rec["plan_sha256"])

    def controller(self, n: int, *, deadline_s: float | None = None, rt_kw: dict | None = None, now: float | None = None):
        rt = cp.Runtime(**{"gpu_pids": self.sb.gpu_pids, "gpu_mib": self.sb.gpu_used, "poll_s": 0.05, **(rt_kw or {})})
        cap = next(w["cap_s"] for w in self.frozen["windows"] if w["index"] == n)
        t0 = time.time() if now is None else now
        manifest = {**self.manifest, "plans": [self.recs[k] for k in sorted(self.recs)]}
        self.sb.manifest_path.write_text(json.dumps(manifest))
        return cp.Controller(manifest, n, self.sb.root, window_run_root(self.sb, n), self.sb.ledger_path, t0 + (cap if deadline_s is None else deadline_s), rt, environ=dict(self.environ))

    def run_window(self, n: int, *, authorize: bool = True, deadline_s: float | None = None, rt_kw: dict | None = None) -> dict:
        """Controller.run for window n with the process environment of the sandbox. -> dict(code, campaign, commands, run_root, plan_id)."""
        if authorize:
            self.authorize(n)
        saved = dict(os.environ)
        os.environ.update(self.sb.env)
        try:
            ctl = self.controller(n, deadline_s=deadline_s, rt_kw=rt_kw)
            code = ctl.run()
        finally:
            os.environ.clear()
            os.environ.update(saved)
        rr = window_run_root(self.sb, n)
        camp = json.loads((rr / "campaign-result.json").read_text())
        pid = self.recs[n]["experiment_id"]
        rp = rr / f"executor-{pid}" / "result.json"
        result = json.loads(rp.read_text()) if rp.exists() else None
        return {"code": code, "campaign": camp, "plan": camp["plans"][0], "result": result, "commands": {c["id"]: c for c in (result or {}).get("commands", [])}, "run_root": rr, "plan_id": pid}


def census(pkg: Package, n: int, res: dict) -> dict:
    """Execution census of window n: the launching cell ids that ran with returncode 0 AND printed their FOXFIRE_MEASURE line, against the manifest's list."""
    want = pkg.frozen["phoenix"]["windows"][n - 1]["launching_cells"]
    ran, measured = [], []
    for cid in want:
        c = res["commands"].get(cid)
        if c is not None and c.get("returncode") == 0:
            ran.append(cid)
            if any(m.get("step") == cid for m in c.get("measurements", [])):
                measured.append(cid)
    gates = pkg.frozen["phoenix"]["windows"][n - 1]["gate_steps"]
    gate_ok = [g for g in gates if g in res["commands"] and res["commands"][g].get("returncode") == 0]
    verdicts = sorted(p.name for p in (res["run_root"] / "gates").glob("*.verdict.json")) if (res["run_root"] / "gates").is_dir() else []
    return {"window": n, "expected": want, "executed_rc0": ran, "measured": measured, "missing": [c for c in want if c not in measured], "gate_steps": gates, "gate_steps_rc0": gate_ok,
            "verdict_files": len(verdicts)}


def admission_table(pkg: Package) -> list[dict]:
    out = []
    for n in sorted(pkg.recs):
        for lag in (0.0, 7.0):
            t0 = time.time()
            ctl = pkg.controller(n, now=t0 - lag, rt_kw={"poll_s": 1.0})   # production monitor poll (1 s); the window opened `lag` seconds before the controller looked (measured FLIGHTCHECK start lag 3.5-7 s)
            ok, avail, b = ctl.admission(pkg.recs[n])
            cap = next(w["cap_s"] for w in pkg.frozen["windows"] if w["index"] == n)
            out.append({"window": n, "lag_s": lag, "cap_s": cap, "admitted": ok, "available_s": round(avail, 1), "total_s": b["total_s"], "slack_s": round(avail - b["total_s"], 1),
                        "restoration_reserve_s": ctl.reserve_s, "estimate_s": pkg.recs[n]["estimate_s"]})
    return out




# ---------------------------------------------------------------------------------------------------------------------------------- the certifier's static check and the positive run
def contracts(manifest: dict, root: pathlib.Path = ROOT) -> list[str]:
    import stage1_contracts as sct
    return sct.check(manifest, root)


def positive(tmp) -> tuple[Package, list[dict]]:
    """All three windows, in order, through the real controller. -> (package, per-window rows with the execution census)."""
    pkg = Package(tmp)
    rows = []
    for n in (1, 2, 3):
        t0 = time.time()
        res = pkg.run_window(n)
        cen = census(pkg, n, res)
        rel = res["plan"].get("release") or {}
        rows.append({"window": n, "plan_id": res["plan_id"], "controller_code": res["code"], "status": res["plan"].get("status"), "outcome": (res["result"] or {}).get("outcome"),
                     "release_ok": rel.get("ok"), "admitted_with_s": res["plan"].get("admitted_with_s"), "budget_total_s": (res["plan"].get("budget") or {}).get("total_s"),
                     "steps_run": len(res["commands"]), "steps_planned": len(pkg.specs[n]["commands"]), "all_steps_rc0": all(c.get("returncode") == 0 for c in res["commands"].values()),
                     "production_calls": pkg.sb.prod_calls(), "wall_s": round(time.time() - t0, 1), **cen})
    return pkg, rows


def certified(rows: list[dict], frozen: dict) -> tuple[bool, dict]:
    executed = [c for r in rows for c in r["measured"]]
    expected = [c for w in frozen["phoenix"]["windows"] for c in w["launching_cells"]]
    blocked = sorted(frozen["phoenix"]["blocked"])
    ok = (all(r["status"] == "evidence_complete" and r["outcome"] == "completed" and r["release_ok"] and r["all_steps_rc0"] and r["steps_run"] == r["steps_planned"]
              and not r["missing"] and r["gate_steps_rc0"] == r["gate_steps"] for r in rows)
          and sorted(executed) == sorted(expected) and len(set(executed)) == len(executed) and not set(executed) & set(blocked))
    return ok, {"executed": len(executed), "expected": len(expected), "blocked": blocked, "executed_ids": executed}


# ---------------------------------------------------------------------------------------------------------------------------------- negative cases
VALIDATOR = ROOT / "tools" / "phoenix" / "stage1_validate.py"


def validate_cli(pkg: Package, *args: str) -> tuple[int, str]:
    import subprocess
    r = subprocess.run([sys.executable, str(VALIDATOR), *args], cwd=str(ROOT), capture_output=True, text=True, env={**os.environ, **pkg.sb.env, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout + r.stderr


def eng(pkg: Package) -> list[str]:
    return ["--engine-root", str(pkg.sb.engines["U7"]), "--engine-sha256", pkg.engine_sha]


def neg(name: str, expect: str, observed, ok: bool, **more) -> dict:
    return {"case": name, "expect": expect, "observed": observed, "ok": bool(ok), **more}


def copy_root(src: pathlib.Path, dst: pathlib.Path) -> pathlib.Path:
    import shutil
    shutil.copytree(src, dst, symlinks=True)
    return dst


def neg_over_budget(tmp) -> list[dict]:
    import gen_stage1_reforge as gen
    import gen_wildfire2_campaign as gwc
    out = []
    m = load_frozen()
    w = copy.deepcopy(m)
    p0 = w["plans"][0]
    w["windows"][0]["cap_s"] = int(p0["admission_total_s"]) + 210 + 30 - 1
    v = contracts(w)
    out.append(neg("over-budget window: cap_s below admission + 210 s reserve + 30 s margin", "stage1_contracts violation (the certifier refuses the manifest)", v[:2],
                   any("window 1" in x and "slack" in x for x in v)))
    try:
        gwc.cap_for(7200 - 240 + 1)
        raised = None
    except ValueError as e:
        raised = str(e)
    out.append(neg("over-budget window: an admission that needs more than 7,200 s", "certified cap_for raises ValueError (the generator refuses)", raised, raised is not None))
    items = gen.sc.items()
    with gen.registered():
        two = gen.search(items, 2)
    out.append(neg("over-budget partition: every 2-window cut", "no feasible candidate (each needs > 7,200 s)", {"candidates": len(two), "feasible": sum(c["feasible"] for c in two)},
                   two and not any(c["feasible"] for c in two)))
    pkg = Package(pathlib.Path(tmp) / "ob", windows=(1,), steps={1: ["pre-w1"]})
    total = pkg.controller(1).plan_budget(pkg.recs[1])["total_s"]
    res = pkg.run_window(1, deadline_s=total + 210 - 1)
    still = True
    try:
        ledger.require_scoped_authorization(pkg.recs[1]["authorization_step"], pkg.recs[1]["experiment_id"], pkg.recs[1]["plan_sha256"], pkg.sb.ledger_path)
    except ledger.AuthorizationRequiredError:
        still = False
    out.append(neg("over-budget window at the controller: deadline = total_s + 210 - 1 s", "not_started, `insufficient time`, controller exit EXIT_NO_TIME, authorization unconsumed, nothing ran",
                   {"status": res["plan"]["status"], "reason": res["plan"].get("reason"), "code": res["code"], "authorization_unconsumed": still, "steps_run": len(res["commands"])},
                   res["plan"]["status"] == "not_started" and "insufficient time" in res["plan"].get("reason", "") and res["code"] == cp.EXIT_NO_TIME and still and not res["commands"]))
    old = json.loads((ROOT / "results/phoenix/ignition/b6/host-manifests/phoenix-host-frozen-plans.json").read_text())
    v = contracts(old)
    out.append(neg("old package (7909b9ea): schema and admission", "stage1_contracts rejects it (no estimate_s, memory, required_evidence, window plans/total_s)", v[:4], len(v) > 0))
    return out


def neg_no_contract(tmp) -> list[dict]:
    """A qualification cell whose step is a bare engine command (no harness, no FOXFIRE_MEASURE requirement, nothing validates it)."""
    out = []
    m = load_frozen()
    root = pathlib.Path(tmp) / "nc"
    for p in m["plans"]:
        d = root / p["spec_path"]
        d.parent.mkdir(parents=True, exist_ok=True)
        spec = yaml.safe_load((ROOT / p["spec_path"]).read_text())
        if p["window"] == 1:
            c = next(c for c in spec["commands"] if c["id"] == "S1-06")
            a = c["argv"]
            c["argv"] = a[a.index("--", a.index("--") + 1) + 1:] if a.count("--") > 1 else a[a.index("--") + 1:]
        d.write_text(yaml.safe_dump(spec, sort_keys=False, width=200))
    for rel in ("results", "tools"):
        (root / rel).symlink_to(ROOT / rel)
    v = contracts(m, root)
    out.append(neg("qualification cell without an evidence contract: S1-06 as a bare engine command", "stage1_contracts violation: S1-06 has no required FOXFIRE_MEASURE evidence",
                   [x for x in v if "S1-06" in x][:2], any("S1-06 has no required FOXFIRE_MEASURE" in x for x in v)))
    m2 = copy.deepcopy(m)
    m2["plans"][0]["required_evidence"] = []
    v2 = contracts(m2)
    out.append(neg("qualification plan with an empty required_evidence list", "stage1_contracts violation", [x for x in v2 if "required_evidence" in x][:1],
                   any("required_evidence differs" in x for x in v2)))
    return out


def neg_missing_evidence(tmp, pos: Package) -> list[dict]:
    out = []
    rr = window_run_root(pos.sb, 1)
    res = json.loads((rr / f"executor-{pos.recs[1]['experiment_id']}" / "result.json").read_text())
    mut = copy.deepcopy(res)
    for c in mut["commands"]:
        if c["id"] == "S1-01":
            c["measurements"] = []
    cl = cp.classify(mut, pos.recs[1]["required_evidence"])
    out.append(neg("missing FOXFIRE_MEASURE line of S1-01 (certified classify on the real result.json)", "missing_evidence", cl["status"], cl["status"] == "missing_evidence"))
    cp_root = copy_root(rr, pathlib.Path(tmp) / "me-w1")
    (cp_root / pos.recs[1]["experiment_id"] / "S1-01.stdout").unlink()
    rc, txt = validate_cli(pos, "gate", "--run-root", str(cp_root), "--plan-id", pos.recs[1]["experiment_id"], "--layer", "L0", "--cells", "S1-01", *eng(pos))
    out.append(neg("deleted S1-01 harness stdout", "gate-L0 exits 1 with a missing-evidence problem", {"rc": rc, "out": txt[-300:]}, rc == 1 and "missing evidence" in txt))
    cp2 = copy_root(rr, pathlib.Path(tmp) / "me-w1b")
    (cp2 / "S1-06" / "runs.json").write_text("{\"schema\": \"phoenix-stage1-runs-v1\", \"mode\": \"gen")
    rc, txt = validate_cli(pos, "forced", "--run-root", str(cp2), "--plan-id", pos.recs[1]["experiment_id"], "--cell", "S1-06", *eng(pos))
    out.append(neg("malformed S1-06 runs.json (truncated JSON)", "validator exits 1 (malformed JSON)", {"rc": rc, "out": txt[-200:]}, rc == 1 and "malformed" in txt))
    # through the controller: a step that exits 0 without its measure line
    pkg = Package(pathlib.Path(tmp) / "me", windows=(1,), steps={1: ["pre-w1", "S1-01"]})
    want = list(pkg.recs[1]["required_evidence"])
    spec = copy.deepcopy(pkg.specs[1])
    for c in spec["commands"]:
        if c["id"] == "S1-01":
            c["argv"] = [sys.executable, "-c", "print('S1-01 ran without its harness')"]
    pkg.prepare(1, spec)
    pkg.recs[1]["required_evidence"] = want                         # the generated plan's evidence contract; the executed step no longer satisfies it
    r = pkg.run_window(1)
    out.append(neg("controller: S1-01 exits 0 without its FOXFIRE_MEASURE line", "status missing_evidence", {"status": r["plan"]["status"], "missing": r["plan"].get("missing")},
                   r["plan"]["status"] == "missing_evidence"))
    return out


def neg_numerical(tmp) -> list[dict]:
    out = []
    pkg = Package(pathlib.Path(tmp) / "nq", windows=(1, 2), steps={2: ["pre-w2", "S1-08"]}, gen_faults={"diverge_at": {"cell": "S1-05", "from_call": 2, "index": 3}})
    r1 = pkg.run_window(1)
    ids = list(r1["commands"])
    gate = r1["commands"].get("gate-L2", {})
    out.append(neg("S1-05 generated ids diverge between its two runs", "gate-L2 exits non-zero, the executor stops: S1-06 and every later step never run",
                   {"gate-L2_rc": gate.get("returncode"), "last_step": ids[-1] if ids else None, "status": r1["plan"]["status"]},
                   gate.get("returncode") not in (0, None) and ids[-1] == "gate-L2" and "S1-06" not in r1["commands"]))
    v = json.loads((window_run_root(pkg.sb, 1) / "gates" / "S1-05.verdict.json").read_text())
    out.append(neg("S1-05 verdict file", "verdict fail with token_identity problem", {"verdict": v["verdict"], "problems": v["problems"][:1]}, v["verdict"] == "fail"))
    r2 = pkg.run_window(2)
    pre = r2["commands"].get("pre-w2", {})
    out.append(neg("window 2 after the failed window 1", "pre-w2 exits 5, S1-08 never runs", {"pre-w2_rc": pre.get("returncode"), "S1-08_ran": "S1-08" in r2["commands"]},
                   pre.get("returncode") == 5 and "S1-08" not in r2["commands"]))
    for val, expect_ok in ((0.3, False), (0.04, True)):
        pk = Package(pathlib.Path(tmp) / f"dn{val}", windows=(1,), steps={1: ["pre-w1", "S1-06"]}, gen_faults={"dnll": {"cell": "S1-06", "from_call": 2, "value": val}})
        rr = pk.run_window(1)
        rc, txt = validate_cli(pk, "forced", "--run-root", str(rr["run_root"]), "--plan-id", rr["plan_id"], "--cell", "S1-06", *eng(pk))
        vd = json.loads((rr["run_root"] / "gates" / "S1-06.verdict.json").read_text())
        dn = (vd.get("measured") or {}).get("base.r1~base.r2", {}).get("max_abs_dnll")
        out.append(neg(f"S1-06 second run with top logit shifted by {val}", "fails (|dNLL| not below 0.05)" if not expect_ok else "passes (counter-check below the 0.05 noise bound)",
                       {"rc": rc, "verdict": vd["verdict"], "max_abs_dnll": dn, "plan_status": rr["plan"]["status"]}, (rc == 0) == expect_ok and rr["plan"]["status"] == "evidence_complete"))
    return out


def neg_identity(tmp, pos: Package) -> list[dict]:
    out = []
    rr = window_run_root(pos.sb, 1)
    pid = pos.recs[1]["experiment_id"]
    z = copy_root(rr, pathlib.Path(tmp) / "id-z")                      # validators write verdict files: never into the positive run root
    rc, txt = validate_cli(pos, "load", "--run-root", str(z), "--plan-id", pid, "--cell", "S1-01", "--engine-root", str(pos.sb.engines["U7"]), "--engine-sha256", sc.ENGINE_SHA256)
    out.append(neg("engine identity: the stub binary against the frozen 8ca94396 hash", "fails (engine sha256 is not the frozen one)", {"rc": rc}, rc == 1 and "is not the frozen" in txt))
    a = copy_root(rr, pathlib.Path(tmp) / "id-a")
    (a / "S1-01" / "runs.json").write_text((a / "S1-03" / "runs.json").read_text())
    rc, txt = validate_cli(pos, "load", "--run-root", str(a), "--plan-id", pid, "--cell", "S1-01", *eng(pos))
    out.append(neg("evidence of another cell: S1-03 runs.json under S1-01", "fails (runs.json belongs to cell S1-03)", {"rc": rc}, rc == 1 and "belongs to cell" in txt))
    b = copy_root(rr, pathlib.Path(tmp) / "id-b")
    d = json.loads((b / "S1-01" / "runs.json").read_text())
    for r in d["runs"]:
        r["argv"][r["argv"].index("--model") + 1] = r["argv"][r["argv"].index("--model") + 1].replace("qwen4-radixark-nvfp4-text.basalt", "qwen4-radixark-nvfp4-text-dflash2.basalt")
    (b / "S1-01" / "runs.json").write_text(json.dumps(d))
    rc, txt = validate_cli(pos, "load", "--run-root", str(b), "--plan-id", pid, "--cell", "S1-01", *eng(pos))
    out.append(neg("pack identity: S1-01's effective argv names the R0D pack", "fails (effective argv does not name pack R0)", {"rc": rc}, rc == 1 and "does not name pack" in txt))
    y = copy_root(rr, pathlib.Path(tmp) / "id-y")
    rc, txt = validate_cli(pos, "load", "--run-root", str(y), "--plan-id", pos.recs[2]["experiment_id"], "--cell", "S1-01", *eng(pos))
    out.append(neg("plan identity: window 1 evidence validated as plan phoenix-stage1-w2-v2", "fails (no evidence of that plan)", {"rc": rc}, rc == 1))
    c = copy_root(rr, pathlib.Path(tmp) / "id-c")
    (c / pid / "S1-01.stdout.gpu.jsonl").write_text((c / pid / "S1-03.stdout.gpu.jsonl").read_text())
    (c / "S1-01").rename(c / "S1-01-x")
    (c / "S1-01").symlink_to(rr / "S1-03")
    rc, txt = validate_cli(pos, "load", "--run-root", str(c), "--plan-id", pid, "--cell", "S1-01", *eng(pos))
    out.append(neg("other-cell evidence through a symlinked cell directory", "fails (path leaves the cell: verify_same_cell or runs.json cell)", {"rc": rc}, rc == 1))
    return out


def neg_memory(tmp) -> list[dict]:
    out = []
    cases = [("GPU whole-device usage 31,600 MiB (above 31,583, below FLIGHTCHECK's 31,744)", {"gpu_mib": lambda *a: 31600.0}, "memory_limit"),
             ("host process-group RSS 49,153 MiB", {"rss_kib": lambda pid: 49153 * 1024}, "memory_limit"),
             ("nvidia-smi memory query fails", {"gpu_mib": lambda *a: None}, "monitor_failed")]
    for i, (name, kw, want) in enumerate(cases):
        pkg = Package(pathlib.Path(tmp) / f"mem{i}", windows=(1,), steps={1: ["pre-w1", "S1-01"]}, gen_hold_s=1.0)
        r = pkg.run_window(1, rt_kw=kw)
        rel = r["plan"].get("release") or {}
        out.append(neg(name, f"status {want}, SIGINT to the plan group, release verified", {"status": r["plan"]["status"], "detail": r["plan"].get("memory_detail"), "release_ok": rel.get("ok")},
                       r["plan"]["status"] == want and rel.get("ok") is True))
    pkg = Package(pathlib.Path(tmp) / "mem-total", windows=(1,), steps={1: ["pre-w1", "S1-01"]})
    st = json.loads(pkg.sb.state.read_text())
    st["total_mib"] = 32000
    pkg.sb.state.write_text(json.dumps(st))
    r = pkg.run_window(1)
    pre = r["commands"].get("pre-w1", {})
    out.append(neg("runtime GPU capacity 32,000 MiB (32,000 - 1,024 < 31,583)", "pre-w1 exits 5, S1-01 never runs", {"pre-w1_rc": pre.get("returncode"), "S1-01_ran": "S1-01" in r["commands"]},
                   pre.get("returncode") == 5 and "S1-01" not in r["commands"]))
    pkg = Package(pathlib.Path(tmp) / "mem-stub", windows=(1,), steps={1: ["pre-w1", "S1-01", "gate-L0"]}, gpu_engine_mib=31000, gen_hold_s=1.0)
    r = pkg.run_window(1)
    rel = r["plan"].get("release") or {}
    out.append(neg("the stub engine itself holds 31,000 MiB (31,600 MiB whole-device, through the nvidia-smi shim)", "status memory_limit from the real monitor, release verified, gate-L0 never runs",
                   {"status": r["plan"]["status"], "detail": r["plan"].get("memory_detail"), "release_ok": rel.get("ok"), "gate-L0_ran": "gate-L0" in r["commands"]},
                   r["plan"]["status"] == "memory_limit" and rel.get("ok") is True and "gate-L0" not in r["commands"]))
    return out


def neg_free_vram(tmp, pos: Package) -> list[dict]:
    rr = window_run_root(pos.sb, 1)
    pid = pos.recs[1]["experiment_id"]
    c = copy_root(rr, pathlib.Path(tmp) / "fv")
    g = c / pid / "S1-01.stdout.gpu.jsonl"
    rows = [json.loads(x) for x in g.read_text().splitlines() if x.strip()]
    for x in rows:
        x["total_mib"] = 31900                                                   # a card reporting 31,900 MiB: 900 MiB free while the engine holds 31,000 MiB
        if x["used_mib"] > sc.PRE_LOAD_USED_MAX_MIB:
            x["used_mib"] = 31000.0
    g.write_text("".join(json.dumps(x) + "\n" for x in rows))
    rc, txt = validate_cli(pos, "load", "--run-root", str(c), "--plan-id", pid, "--cell", "S1-01", *eng(pos))
    return [neg("S1-01 GPU samples with 900 MiB free (validator)", "fails (minimum free VRAM below 1,024 MiB)", {"rc": rc}, rc == 1 and "below 1024 MiB" in txt)]


def neg_reserve(tmp) -> list[dict]:
    out = []
    pkg = Package(pathlib.Path(tmp) / "rs", windows=(1,), steps={1: ["pre-w1"]})
    cap = next(w["cap_s"] for w in pkg.frozen["windows"] if w["index"] == 1)
    full = pkg.recs[1]["admission_total_s"]
    total = pkg.controller(1, rt_kw={"poll_s": 1.0}).plan_budget(pkg.recs[1])["total_s"]
    ctl = pkg.controller(1, now=time.time() - (cap - total - 210) - 1, rt_kw={"poll_s": 1.0})  # started one second after its last admissible instant (production poll 1 s)
    ok, avail, b = ctl.admission(pkg.recs[1])
    out.append(neg("restoration reserve would be spent: window 1 opened cap - total_s - 210 + 1 s ago", "Controller.admission refuses (remaining - 210 < total_s)",
                   {"admitted": ok, "available_s": round(avail, 1), "total_s": b["total_s"], "reserve_s": ctl.reserve_s}, not ok and ctl.reserve_s == 210))
    m = load_frozen()
    m["windows"][1]["restoration_reserve_s"] = 180
    m["windows"][2]["start_margin_s"] = 20
    v = contracts(m)
    out.append(neg("manifest with restoration_reserve_s 180 and start_margin_s 20", "stage1_contracts refuses both", v, any("below 210" in x for x in v) and any("below 30" in x for x in v)))
    return out


def neg_authorization(tmp) -> list[dict]:
    out = []
    pkg = Package(pathlib.Path(tmp) / "au0", windows=(1,), steps={1: ["pre-w1"]})
    r = pkg.run_window(1, authorize=False)
    out.append(neg("no authorization in the ledger", "status refused, nothing ran", {"status": r["plan"]["status"], "steps_run": len(r["commands"])}, r["plan"]["status"] == "refused" and not r["commands"]))
    pkg = Package(pathlib.Path(tmp) / "au1", windows=(1,), steps={1: ["pre-w1"]})
    pkg.authorize(1, plan_sha="0" * 64)
    r = pkg.run_window(1, authorize=False)
    out.append(neg("authorization for another plan hash", "status refused, nothing ran", {"status": r["plan"]["status"], "steps_run": len(r["commands"])}, r["plan"]["status"] == "refused" and not r["commands"]))
    pkg = Package(pathlib.Path(tmp) / "au2", windows=(1,), steps={1: ["pre-w1"]})
    first = pkg.run_window(1)
    again = pkg.run_window(1, authorize=False)
    out.append(neg("authorization already consumed by a completed run", "second run refused", {"first": first["plan"]["status"], "second": again["plan"]["status"]},
                   first["plan"]["status"] == "evidence_complete" and again["plan"]["status"] == "refused"))
    return out


def neg_prerequisite(tmp, pos: Package) -> list[dict]:
    out = []
    pkg = Package(pathlib.Path(tmp) / "pq0", windows=(2,), steps={2: ["pre-w2", "S1-08"]})
    r = pkg.run_window(2)
    pre = r["commands"].get("pre-w2", {})
    out.append(neg("window 2 started without window 1 verdicts", "pre-w2 exits 5 before any engine step", {"pre-w2_rc": pre.get("returncode"), "S1-08_ran": "S1-08" in r["commands"]},
                   pre.get("returncode") == 5 and "S1-08" not in r["commands"]))
    spec2 = pos.specs[2]
    pre_argv = next(c for c in spec2["commands"] if c["id"] == "pre-w2")["argv"]
    inner = pre_argv[pre_argv.index("--") + 3:]                    # stage1_validate.py precondition ... as the plan runs it (sandbox paths)
    w1 = window_run_root(pos.sb, 1)

    def run_pre(gates_mut, argv=inner):
        import shutil
        work = pathlib.Path(tmp) / f"pq-{len(out)}"
        root1 = work / "w1"
        (root1 / "gates").mkdir(parents=True)
        for f in (w1 / "gates").glob("*.verdict.json"):
            shutil.copy(f, root1 / "gates" / f.name)
        gates_mut(root1 / "gates")
        a = [str(root1) if x == str(w1) else x for x in argv]
        a[a.index("--run-root") + 1] = str(work / "w2")
        rc, txt = validate_cli(pos, *a)
        return rc, txt, root1

    def rewrite_root(g):
        for f in g.glob("*.verdict.json"):
            d = json.loads(f.read_text())
            d["run_root"] = str(g.parent)
            f.write_text(json.dumps(d))
    rc, txt, _ = run_pre(rewrite_root)
    out.append(neg("control: window 1 verdicts copied with their run root", "pre-w2 passes", {"rc": rc}, rc == 0))

    def fail_one(g):
        rewrite_root(g)
        f = g / "S1-05.verdict.json"
        d = json.loads(f.read_text())
        d["verdict"], d["problems"] = "fail", ["synthetic"]
        f.write_text(json.dumps(d))
    rc, txt, _ = run_pre(fail_one)
    out.append(neg("a window 1 verdict is fail (S1-05)", "pre-w2 exits 5", {"rc": rc, "out": txt[-200:]}, rc == 5 and "S1-05" in txt))

    def other_plan(g):
        rewrite_root(g)
        for f in g.glob("*.verdict.json"):
            d = json.loads(f.read_text())
            d["plan_id"] = "phoenix-stage1-w3-v2"
            f.write_text(json.dumps(d))
    rc, txt, _ = run_pre(other_plan)
    out.append(neg("window 1 verdicts bearing another plan id", "pre-w2 exits 5", {"rc": rc}, rc == 5 and "belongs to" in txt))

    def no_dflash2(g):
        rewrite_root(g)
        for c in ("S1-02", "S1-16"):
            (g / f"{c}.verdict.json").unlink()
    spec3 = pos.specs[3]
    pre3 = next(c for c in spec3["commands"] if c["id"] == "pre-w3")["argv"]
    inner3 = pre3[pre3.index("--") + 3:]
    w2 = window_run_root(pos.sb, 2)
    import shutil
    work = pathlib.Path(tmp) / "pq-p03"
    for src in (w1, w2):
        (work / src.name / "gates").mkdir(parents=True)
        for f in (src / "gates").glob("*.verdict.json"):
            shutil.copy(f, work / src.name / "gates" / f.name)
        rewrite_root(work / src.name / "gates")
    for c in ("S1-02", "S1-16"):
        (work / "w1" / "gates" / f"{c}.verdict.json").unlink()
    a = [str(work / "w1") if x == str(w1) else str(work / "w2") if x == str(w2) else x for x in inner3]
    a[a.index("--run-root") + 1] = str(work / "w3")
    rc, txt = validate_cli(pos, *a)
    out.append(neg("P-03 (window 3) without the S1-02 and S1-16 DFlash2 verdicts", "pre-w3 exits 5", {"rc": rc}, rc == 5 and "S1-02" in txt and "S1-16" in txt))
    return out


def neg_restoration(tmp) -> list[dict]:
    out = []
    pkg = Package(pathlib.Path(tmp) / "rf", windows=(1,), steps={1: ["pre-w1", "S1-01"]}, gen_faults={"orphan_gpu": {"cell": "S1-01", "from_call": 1, "mib": 2000, "hold_s": 120}})
    try:
        r = pkg.run_window(1)
    finally:
        pkg.sb.cleanup()
    rel = r["plan"].get("release") or {}
    out.append(neg("a detached process keeps 2,000 MiB of GPU memory after the plan exits", "release_failed (FATAL), controller exit EXIT_FATAL",
                   {"status": r["plan"]["status"], "release": rel, "code": r["code"], "fatal": r["campaign"].get("fatal")},
                   r["plan"]["status"] == "release_failed" and r["code"] == cp.EXIT_FATAL and rel.get("ok") is False))
    return out


NEGATIVES = {"over_budget": neg_over_budget, "no_evidence_contract": neg_no_contract, "missing_evidence": neg_missing_evidence, "numerical": neg_numerical, "identity": neg_identity,
             "memory": neg_memory, "free_vram": neg_free_vram, "restoration_reserve": neg_reserve, "authorization": neg_authorization, "prerequisite": neg_prerequisite, "restoration": neg_restoration}
NEEDS_POSITIVE = {"missing_evidence", "identity", "prerequisite", "free_vram"}


def run_negatives(tmp, pos: Package, names=None) -> dict[str, list[dict]]:
    out = {}
    for name, fn in NEGATIVES.items():
        if names and name not in names:
            continue
        d = pathlib.Path(tmp) / f"neg-{name}"
        d.mkdir(parents=True, exist_ok=True)
        out[name] = fn(d, pos) if name in NEEDS_POSITIVE else fn(d)
    return out


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(CERT_OUT))
    ap.add_argument("--no-negatives", action="store_true")
    a = ap.parse_args(argv)
    frozen = load_frozen()
    static = contracts(frozen)
    with tempfile.TemporaryDirectory(prefix="ph-cert-") as t:
        t0 = time.time()
        pkg, rows = positive(pathlib.Path(t) / "pos")
        ok, counts = certified(rows, frozen)
        adm = admission_table(pkg)
        for r in rows:
            print(json.dumps({k: r[k] for k in ("window", "controller_code", "status", "outcome", "release_ok", "steps_run", "wall_s", "missing")}))
        negs = {} if a.no_negatives else run_negatives(pathlib.Path(t) / "neg", pkg)
        pkg.sb.cleanup()
    neg_ok = all(x["ok"] for v in negs.values() for x in v)
    adm_ok = all(x["admitted"] and x["slack_s"] >= 30 for x in adm)
    for k, v in negs.items():
        for x in v:
            print(f"{'ok  ' if x['ok'] else 'FAIL'} {k}: {x['case']}")
    doc = {"schema": "phoenix-stage1-certification-v2", "manifest": str(FROZEN.relative_to(ROOT)), "manifest_sha256": pr.sha256_file(FROZEN),
           "plans": {p["experiment_id"]: {"plan_sha256_precomputed": p["plan_sha256_precomputed"], "spec_sha256": p["spec_sha256"], "cap_s": w["cap_s"], "admission_total_s": p["admission_total_s"],
                                          "estimate_s": p["estimate_s"]} for p, w in zip(frozen["plans"], frozen["windows"])},
           "static_contracts": static, "windows": rows, "census": counts, "admission_at_start": adm, "negatives": negs,
           "substitutions": pr.SUBSTITUTIONS + PHOENIX_SUBSTITUTIONS, "wall_s": round(time.time() - t0, 1),
           "all_ok": bool(ok and not static and adm_ok and (neg_ok or a.no_negatives)), "positive_ok": ok, "admission_ok": adm_ok, "negatives_all_caught": neg_ok if negs else None,
           "note": "CPU stub certification of orchestration and of the validation path. It is not a model qualification: every engine output here is synthetic."}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(f"census: {counts['executed']}/{counts['expected']} executed, blocked {counts['blocked']}; static contracts {len(static)} violation(s); admission ok {adm_ok}; negatives ok {neg_ok}")
    return 0 if doc["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
