"""End-to-end certification of the five FLIGHTCHECK plans against the CPU stub (directive section 1). Used by tests/wildfire/test_flightcheck_certify.py (the suite) and runnable as a script:
  python tests/wildfire/flightcheck/certify.py [--only A3,C,E-A,B1,D1-A] [--out results/wildfire/wildfire2/flightcheck/certification.json]
For each plan: the generated spec (gen_flightcheck_campaign, the generator of the frozen v2 specs) runs through the real controller (campaign.Controller) with the stub engine, the plan's own steps,
arguments, HOME, run root, runtime gates and analysis tools. The positive run executes EVERY step of the plan. Analysis tools are then run on the produced evidence as the operator would.
Negative runs prove the repairs catch what failed in WILDFIRE II. The stub-substituted components are listed with the substitution diff of each plan. Never touches production, a GPU, the flake or the network
beyond loopback; every process belongs to a temporary sandbox and is checked gone at the end."""
from __future__ import annotations
import argparse
import copy
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import yaml
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import plan_runner as pr  # noqa: E402
import campaign as cp  # noqa: E402
ORDER = ["A3", "C", "E-A", "B1", "D1-A"]
CERT = REPO / "results" / "wildfire" / "wildfire2" / "flightcheck" / "certification.json"
IDENTITIES = REPO / "results" / "wildfire" / "wildfire2" / "flightcheck" / "identities-v2.json"
# Stub speeds. The plans size their burst trains and capture windows for the real engine; the stub engine is set to the measured real figures where the plan's timing depends on them (a fixture setting, not a
# measurement): A3 at 600 tok/s per session (long enough that two synchronized sessions overlap for the 0.80 gate), B1 at 330 tok/s with the A1 contention (230 tok/s per session at 2 sessions).
STUB = {"A3": dict(tok_s=600.0, live_period_s=0.1, run_to_cap=True), "B1": dict(tok_s=330.0, contention=0.43, run_to_cap=True)}
COLLAPSE = {"kv": "nvfp4", "ctx": 16384, "factor": 0.2}
def tool(*argv: str, env: dict | None = None, timeout: float = 600.0) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], cwd=REPO, env={**os.environ, **(env or {})}, capture_output=True, text=True, timeout=timeout)
def sandbox(tmp: pathlib.Path, gate: str, **extra) -> "pr.Sandbox":
    sb = pr.Sandbox(tmp)
    cfg = {**STUB.get(gate, {}), **extra}
    if cfg:
        sb.write_engine_config(**cfg)
    return sb
def spec_sha(gate: str, revision: str = "flightcheck") -> str:
    spec, _ = pr.generated(gate, revision)
    return cp.spec_canonical_sha256(yaml.safe_load(yaml.safe_dump(spec, sort_keys=False, width=200)))
def substitution_diff(sb: "pr.Sandbox", gate: str, revision: str = "flightcheck") -> dict:
    """What the sandbox changed in the generated plan, by class (everything else in every step is byte for byte the generator's output)."""
    spec, _ = pr.generated(gate, revision)
    sub = pr._subst(sb, spec, None)
    cnt: dict = {}
    def bump(k):
        cnt[k] = cnt.get(k, 0) + 1
    for a, b in zip(spec["commands"], sub["commands"]):
        for x, y in zip(a["argv"], b["argv"]):
            if x != y:
                if "18190" in str(x):
                    bump("loopback port (18190 -> free port)")
                elif x == "0.5":
                    bump("--smi-interval 0.5 -> 0.05")
                elif len(str(x)) == 64:
                    bump("--expected-sha256 (stub wrapper hash)")
                elif "/var/lib/foxfire/stage" in str(x):
                    bump("host staging directory -> sandbox stage")
                else:
                    bump("other")
        for k in set(a.get("env", {})) | set(b.get("env", {})):
            if a.get("env", {}).get(k) != b.get("env", {}).get(k):
                bump(f"env {k}")
    return dict(sorted(cnt.items()))
def output_paths(spec: dict, rr: "pr.RunResult") -> list[str]:
    """Evidence outputs the plan's own steps name (--json/--out/--report values under the run root) -> the paths that must exist in the sandbox."""
    outs = []
    for c in spec["commands"]:
        a = c["argv"]
        for i, t in enumerate(a[:-1]):
            if t in ("--json", "--out", "--report") and isinstance(a[i + 1], str) and a[i + 1].startswith("${FOXFIRE_RUN_ROOT}/"):
                outs.append(a[i + 1].replace("${FOXFIRE_RUN_ROOT}", str(rr.run_root)))
    return sorted(set(outs))
def positive(sb: "pr.Sandbox", gate: str, steps: list[str] | None = None, revision: str = "flightcheck") -> dict:
    spec, _rec = pr.generated(gate, revision)
    t0 = time.monotonic()
    rr = pr.run(sb, gate, steps, revision)
    wanted = [c["id"] for c in spec["commands"] if steps is None or c["id"] in steps or c["id"].startswith("version_")]
    outs = output_paths(spec, rr) if steps is None else []
    rec = {"gate": gate, "plan_id": spec["id"], "spec_sha256": spec_sha(gate, revision), "steps_in_spec": len(spec["commands"]), "steps_run": len(rr.commands), "complete_graph": steps is None and set(wanted) <= set(rr.commands),
           "step_exit_codes": {s: c["returncode"] for s, c in rr.commands.items()}, "all_steps_zero": bool(rr.commands) and all(c["returncode"] == 0 for c in rr.commands.values()),
           "controller_exit": rr.code, "status": rr.plan.get("status"), "reason": rr.plan.get("reason"), "missing_evidence": rr.plan.get("missing"), "release": rr.plan.get("release"),
           "controller_duration_s": rr.plan.get("duration_s"), "wall_s": round(time.monotonic() - t0, 1), "evidence_outputs_named": len(outs), "evidence_outputs_missing": [o for o in outs if not pathlib.Path(o).exists()],
           "substitutions": substitution_diff(sb, gate, revision), "processes_left": [r[3][:120] for r in sb.processes()], "production_calls": sb.prod_calls()}
    rec["ok"] = bool(rec["complete_graph"] and rec["all_steps_zero"] and rec["status"] == "evidence_complete" and not rec["missing_evidence"] and not rec["evidence_outputs_missing"]
                     and (rec["release"] or {}).get("ok") and not rec["processes_left"] and not rec["production_calls"])
    rec["_rr"] = rr
    return rec
def finish(rec: dict) -> dict:
    rec.pop("_rr", None)
    return rec
# ---------------------------------------------------------------------------------------------------------------------------------- analyses on the produced evidence
def jload(p) -> dict:
    return json.loads(pathlib.Path(p).read_text())
def a3_analysis(rr: "pr.RunResult", expect: str, expect_cells: dict) -> dict:
    g = jload(rr.path("wf2a-a3-geometry", "geometry.json"))
    i = g["interpretation"]
    cells = {c: {"kv": v["configured"]["kv"], "max_context": v["configured"]["max_context"], "kv_allocated_gib": v["configured"].get("kv_allocated_gib"), "slots": v["configured"]["slot_count"],
                 "max_running": v["configured"]["max_running"], "prefill": v["configured"]["prefill"], "prompt_tokens": v["occupied"]["prompt_tokens_client"],
                 "max_occupied_positions": v["occupied"]["max_occupied_positions"], "occupied_share": v["occupied"]["occupied_share_of_configured_context"],
                 "max_active_sequences": v["occupied"]["max_active_sequences"], "r21": v["scaling"]["r21"], "verdict": v["scaling"]["verdict"]} for c, v in g["cells"].items()}
    ok = (i["outcome"] == expect and {k: i["cells"][k] for k in expect_cells} == expect_cells and i["b2_trace"]["authorized"] is False
          and all(v["max_active_sequences"] >= 2 and v["max_occupied_positions"] > 0 and v["max_running"] == 6 and v["prefill"] == 256 and v["slots"] == 6 for v in cells.values()))
    return {"tool": "tools/wildfire/a3_geometry.py (step wf2a-a3-geometry)", "outcome": i["outcome"], "expected_outcome": expect, "cells": cells, "interpretation_cells": i["cells"], "b2_trace": i["b2_trace"], "ok": ok}
CHUNKS = (256, 1024, 2048, 4096, 8192)
def ea_analysis(rr: "pr.RunResult", chunks: tuple = CHUNKS) -> dict:
    sums = [str(rr.path(f"wf2e-32k-c{c}-sum", "summary.json")) for c in chunks]
    out = tool("tools/wildfire/prefill_select.py", "select", "--summaries", *sums, "--json", str(rr.path("select-verdict.json")))
    verdict = jload(rr.path("select-verdict.json"))
    per = []
    for c in chunks:
        cell = f"wf2e-32k-c{c}-upgl"
        v = jload(rr.path(f"{cell}-vram", "vram.json"))
        s = jload(rr.path(f"wf2e-32k-c{c}-sum", "summary.json"))
        log = pathlib.Path(v["engine_log"]).read_text()
        recheck = tool("tools/wildfire/vram_measure.py", "check", "--run-root", str(rr.run_root), "--plan-id", rr.plan_id, "--cell-id", cell)
        per.append({"chunk": c, "cell": cell, "prefill_in_server_banner": f"prefill={c}" in rr.path(cell, "bench.server.stdout").read_text(), "vram_samples": v["samples"], "min_free_mib": v["min_free_mib"],
                    "reserve_ok_1024": v["min_free_mib"] >= 1024, "engine_log_is_this_cells": f"for chunk {c}" in log, "native_fp4_dispatch_line_in_stub_log": "native FP4 gemm" in log,
                    "ttft_s_median": s["ttft_s_median"], "prefill_tok_s_median": s["prefill_tok_s_median"], "clean_stop": s["clean_stop"], "borrow_line": any("prompt path borrows" in x for x in log.splitlines()),
                    "independent_vram_check_rc": recheck.returncode})
    ok = (out.returncode == 5 and verdict.get("selected") in (None, False) and all(p["prefill_in_server_banner"] and p["reserve_ok_1024"] and p["engine_log_is_this_cells"] and p["independent_vram_check_rc"] == 0 and p["clean_stop"]
                                                                                    for p in per))
    return {"tool": "tools/wildfire/prefill_select.py select + vram_measure.py check (independent)", "select_exit": out.returncode, "selected": verdict.get("selected"), "reasons": (verdict.get("reasons") or verdict.get("why") or [])[:6],
            "promotion": "none: quality is unmeasured, an unmeasured gate never passes", "chunks": per, "ok": ok}
def b1_analysis(rr: "pr.RunResult", cells: list[str]) -> dict:
    out = {}
    for c in cells:
        d = rr.path(c)
        prov = jload(d / "server.provenance.json")
        rep = jload(d / "report.json")
        rec = {"identity_verified": prov.get("identity_verified"), "launched": prov.get("launched"), "refused": prov.get("refused"), "cell_id": prov.get("cell_id"), "port": prov.get("port")}
        if "-graph-" in c or "-node-" in c:
            lc = rep["profiler_lifecycle"]
            chk = tool("tools/wildfire/profiler_lifecycle.py", "check", "--lifecycle", str(d / "lifecycle.json"), "--requests", str(d / "requests.json"), "--cell", str(d), "--expected", str(lc["requests"]["expected"]))
            ck = json.loads(chk.stdout)
            rec.update(label=lc["label"], states=lc["states_reached"], independent_check_label=ck["label"], independent_check_rc=chk.returncode,
                       export=[(d / n).is_file() and (d / n).stat().st_size > 0 for n in (f"{c}.nsys-rep", f"{c}.sqlite")])
        out[c] = rec
    pairs = {}
    for c in cells:
        if "-graph-" in c:
            ctl = c.replace("-graph-", "-ctl-")
            lv = int(c.split("-l")[1].split("-")[0])
            r = tool("tools/wildfire/runtime_gates.py", "nsys", "--traced", str(rr.path(c, "report.json")), "--reference", str(rr.path(ctl, "report.json")), "--pattern", "conc", "--level", str(lv))
            pairs[c] = {"reference": ctl, "rc": r.returncode, "result": (json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}).get("result")}
    ids = {v["cell_id"] for v in out.values()}
    ports = {v["port"] for v in out.values()}
    ok = (all(v["identity_verified"] and not v["refused"] for v in out.values()) and len(ids) == len(out)
          and all(v.get("label") == "qualified_eligible" and v.get("independent_check_label") == "qualified_eligible" and all(v["export"]) for v in out.values() if "export" in v) and len(ports) == 1)
    return {"tool": "profiler_lifecycle.py check, runtime_gates.py nsys, server.provenance.json", "cells": out, "overhead_gate": pairs, "distinct_cell_identities": len(ids), "ok": ok}
def d1_analysis(rr: "pr.RunResult") -> dict:
    eq = {n: jload(rr.path(f"wf2d1-equiv-{n}", "equiv.json")).get("verdict") for n in ("tasks", "8k", "32k")}
    benches = [str(rr.path(f"wf2d1-{lbl}-{arm}", "bench.json")) for lbl in ("8k", "32k") for arm in ("direct", "direct-ctl", "mtp2", "dflash2")]
    gate = tool("tools/wildfire/wildfire2_gates.py", "d3-gate", "--equivalence", *[str(rr.path(f"wf2d1-equiv-{n}", "equiv.json")) for n in ("tasks", "8k", "32k")], "--bench", *benches)
    req = jload(rr.path("wf2d1-requests", "requests.json"))
    return {"tool": "spec_equivalence (in plan), dflash2_reconcile requests (in plan), wildfire2_gates.py d3-gate", "equivalence": eq, "d3_gate_rc": gate.returncode, "requests_pass": req["pass"], "requests_total": req["totals"]["requests"],
            "ok": set(eq.values()) == {"equivalent"} and gate.returncode == 0 and req["pass"] is True}
# ---------------------------------------------------------------------------------------------------------------------------------- negatives
def neg(name: str, expect: str, observed: str, ok: bool, **more) -> dict:
    return {"name": name, "expected": expect, "observed": observed, "caught": bool(ok), **more}
def stale_server_negative(tmp: pathlib.Path, gate: str, step: str, key: str) -> dict:
    """A server of ANOTHER cell identity (a supervisor that restarts its child, as in WILDFIRE II) already holds the port. The plan's cell must refuse to start and send nothing to it."""
    sb = sandbox(tmp, gate)
    flags = ["--spec", "0", "--max-running", "6"]
    stale = pr.start_server(sb, key, flags, cell_id="stale-plan:stale-cell:0000", new_session=True, name="stale")
    rr = None
    try:
        before = (sb.tmp / "stale.stdout").read_text().count(" done ")
        # the controller refuses to START a plan while a compute app holds the GPU (`gpu_not_exclusive`, checked separately below); to reach the step-level defence its admission probes are blinded here
        # (the plan-level refusal is the first line, the cell's own pre-start check and identity verification are the second, the one that failed in WILDFIRE II between two cells of a running plan)
        refused_at_start = pr.run(sb, gate, [step], "flightcheck")
        rr = pr.run(sb, gate, [step], "flightcheck", rt_kw=dict(gpu_pids=lambda *_a: [], port_free=lambda p: True))
        after = (sb.tmp / "stale.stdout").read_text().count(" done ")
        ident = pr.http_json(sb.port, "GET", "/stub/identity")[1]
        prov = pathlib.Path(rr.path(step, "server.provenance.json"))
        refused = json.loads(prov.read_text()).get("refused") if prov.is_file() else None
        ok = (refused_at_start.plan.get("status") == "not_started" and not refused_at_start.commands and rr.rc(step) != 0 and after == before == 0
              and ident["cell_id"] == "stale-plan:stale-cell:0000" and bool(refused))
        return neg(f"{gate} against a stale server of another identity holding the port",
                   "the controller does not start the plan (gpu_not_exclusive); with its probes blinded the cell refuses to start and no request reaches the stale server",
                   f"plan status {refused_at_start.plan.get('status')} ({refused_at_start.plan.get('reason')}); blinded run: step rc {rr.rc(step)}, requests served by the stale server {after - before}, refused: {refused}", ok,
                   step=step, stale_still_holds_port=True)
    finally:
        if stale.poll() is None:
            import signal
            os.killpg(os.getpgid(stale.pid), signal.SIGKILL)
        sb.cleanup()
def ambiguous_done_lines_negative(tmp: pathlib.Path, rr: "pr.RunResult") -> dict:
    """The A3 evidence with (a) the last done line missing and (b) the last done line duplicated: the burst whose cohort cannot be attributed one to one is excluded from the rate (fail closed),
    the unambiguous bursts keep their figures, and the geometry report says how many bursts were valid."""
    cell = "wf2a-g-up-fp1616k-l1_2"
    def valid_bursts(root: pathlib.Path) -> dict:
        out = tool("tools/wildfire/a3_geometry.py", "report", "--run-root", str(root), "--cells", cell, "--out", str(root / "geometry.json"))
        lv = jload(root / "geometry.json")["cells"][cell]["scaling"]["levels"]
        return {"rc": out.returncode, "valid": {k: v["valid_bursts"] for k, v in lv.items()}, "bursts": {k: v["bursts"] for k, v in lv.items()}}
    base = valid_bursts(rr.run_root)
    lines = rr.path(cell, "server.stdout").read_text().splitlines()
    done = [i for i, x in enumerate(lines) if "] s" in x and " done " in x]
    got = {}
    for name, mut in (("missing", [x for i, x in enumerate(lines) if i != done[-1]]), ("duplicate", lines[:done[-1] + 1] + [lines[done[-1]]] + lines[done[-1] + 1:])):
        root = tmp / f"mutated-{name}"
        shutil.copytree(rr.path(cell), root / cell)
        (root / cell / "server.stdout").write_text("\n".join(mut) + "\n")
        got[name] = valid_bursts(root)
    ok = all(g["valid"]["2"] < base["valid"]["2"] and g["valid"]["1"] == base["valid"]["1"] for g in got.values())
    return neg("ambiguous done-line set (last line missing; last line duplicated)", "the burst that cannot be attributed is excluded: fewer valid bursts, rates only from unambiguous bursts",
               f"valid bursts per level: intact {base['valid']}, missing {got['missing']['valid']}, duplicate {got['duplicate']['valid']} (of {base['bursts']})", ok)
def d1_refusals(tmp: pathlib.Path) -> list[dict]:
    res = []
    for name, verdict in (("no Plan C verdict file", None),
                          ("Plan C verdict `stop`", {"schema": "foxfire-wildfire2-c-verdict-v1", "gate": "WF2-C", "plan": "wf2-c-proposal-reconcile-v2", "verdict": "stop", "reasons": ["requests did not close"]}),
                          ("a PROCEED verdict of another plan", {"schema": "foxfire-wildfire2-c-verdict-v1", "gate": "WF2-C", "plan": "wf2-c-proposal-reconcile-v1", "verdict": "proceed", "reasons": []})):
        sub = pathlib.Path(tempfile.mkdtemp(prefix="fc-d1neg-", dir=tmp))
        sb = sandbox(sub, "D1-A")
        try:
            if verdict is not None:
                (sb.stage / "wf2c-v2-verdict.json").write_text(json.dumps(verdict))
            rr = pr.run(sb, "D1-A", None, "flightcheck")
            started = [s for s in rr.commands if s not in ("version_UPW2", "wf2d1-precondition")]
            res.append(neg(f"D1-A with {name}", "precondition exits 5, no window opens, no server starts", f"precondition rc {rr.rc('wf2d1-precondition')}, steps after it: {started}, plan status {rr.plan.get('status')}",
                           rr.rc("wf2d1-precondition") == 5 and not started and not sb.processes() and not sb.prod_calls()))
        finally:
            sb.cleanup()
    return res
def ea_wrong_context_negatives(rr: "pr.RunResult", cell: str = "wf2e-32k-c256-upgl", other: str = "wf2e-32k-c1024-upgl") -> list[dict]:
    out = []
    r1 = tool("tools/wildfire/vram_measure.py", "check", "--run-root", str(rr.run_root), "--plan-id", "wf2-e-prefill-v1", "--cell-id", cell)
    out.append(neg("E-A VRAM check against the stale plan directory of WILDFIRE II (wf2-e-prefill-v1)", "fails closed (nonzero, names the missing samples)", f"rc {r1.returncode}", r1.returncode != 0 and "does not exist" in r1.stdout))
    r2 = tool("tools/wildfire/vram_measure.py", "check", "--run-root", str(rr.run_root), "--plan-id", rr.plan_id, "--cell-id", cell, "--home", str(rr.run_root / other / "home"))
    out.append(neg("E-A VRAM check given a HOME next to the context (mismatched HOME)", "refused as a usage error (the context derives the HOME)", f"rc {r2.returncode}", r2.returncode == 2))
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="fc-ea-", dir=rr.run_root.parent))
    shutil.copytree(rr.run_root / cell, tmp / cell)
    (tmp / cell / "bench.server.stdout").write_text((rr.run_root / other / "bench.server.stdout").read_text())
    shutil.copytree(rr.run_root / rr.plan_id, tmp / rr.plan_id)
    r3 = tool("tools/wildfire/vram_measure.py", "check", "--run-root", str(tmp), "--plan-id", rr.plan_id, "--cell-id", cell)
    out.append(neg("E-A cell whose server stdout names another cell's engine log", "fails closed (engine log not under this cell's HOME)", f"rc {r3.returncode}", r3.returncode != 0))
    return out
# ---------------------------------------------------------------------------------------------------------------------------------- driver
def certify(only: list[str] | None = None, workdir: pathlib.Path | None = None, log=print) -> dict:
    only = only or ORDER
    base = pathlib.Path(tempfile.mkdtemp(prefix="fc-cert-", dir=workdir))
    cert: dict = {"schema": "foxfire-flightcheck-certification-v1", "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "git_head": subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
                  "controller_sha256": pr.sha256_file(REPO / "tools/wildfire/campaign.py"), "substituted_components": pr.SUBSTITUTIONS, "stub_fixture_settings": STUB, "plans": {}, "negatives": []}
    verdict_file: pathlib.Path | None = None
    for gate in ORDER:
        if gate not in only:
            continue
        log(f"== {gate}")
        tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"fc-{gate}-", dir=base))
        sb = sandbox(tmp, gate)
        try:
            if gate == "D1-A":
                cert["negatives"] += d1_refusals(base)
                if verdict_file is None:
                    raise RuntimeError("D1-A positive run needs the verdict written by the C run of this certification")
                shutil.copy(verdict_file, sb.stage / "wf2c-v2-verdict.json")
            rec = positive(sb, gate)
            rr = rec["_rr"]
            if gate == "A3":
                rec["analysis"] = a3_analysis(rr, "collapse_not_reproduced", {"nvfp4_8192": "scales", "fp16_16384": "scales", "nvfp4_16384_repro": "scales"})
                cert["negatives"].append(ambiguous_done_lines_negative(base, rr))
            elif gate == "C":
                v = jload(rr.path("wf2c-verdict", "verdict.json"))
                rq = jload(rr.path("wf2c-requests", "requests.json"))
                rec["analysis"] = {"verdict": v["verdict"], "verdict_plan": v.get("plan"), "reconcile_version": rq.get("reconcile_version"), "lifecycle": rq.get("lifecycle"), "requests_pass": rq["pass"],
                                   "requests": rq["totals"]["requests"], "prefill_windows": rq["totals"].get("prefill_windows"), "window_decision_records": rq["log"]["window_decision_records"],
                                   "wrapup_transitions": rq["totals"].get("wrapup_transitions"), "ok": v["verdict"] == "proceed" and v.get("plan") == "wf2-c-proposal-reconcile-v2" and rq["pass"] is True}
                verdict_file = base / "wf2c-v2-verdict.json"
                shutil.copy(rr.path("wf2c-verdict", "verdict.json"), verdict_file)
            elif gate == "E-A":
                rec["analysis"] = ea_analysis(rr)
                cert["negatives"] += ea_wrong_context_negatives(rr)
            elif gate == "B1":
                cells = [c for c in rec["step_exit_codes"] if c.startswith("wf2b-b1-") and any(k in c for k in ("-off-", "-ctl-", "-graph-", "-node-"))]
                rec["analysis"] = b1_analysis(rr, cells)
                en = {c: jload(rr.path(c, "families.json")) for c in rec["step_exit_codes"] if "-enum-" in c}
                rec["analysis"]["node_enumeration"] = {c: {"kernels_total": v["kernels_total"], "node_level": v["node_level"], "families": len(v["families"]), "unmapped_names": v["unmapped_names"]} for c, v in en.items()}
                rec["analysis"]["ok"] = rec["analysis"]["ok"] and bool(en) and all(v["node_level"] for v in en.values())
            elif gate == "D1-A":
                rec["analysis"] = d1_analysis(rr)
            rec["ok"] = rec["ok"] and rec["analysis"]["ok"]
            cert["plans"][rec["plan_id"]] = finish(rec)
            if gate == "A3":                      # the same graph again with a synthetic configuration-dependent collapse: the analysis path of the R4 reading
                sub = pathlib.Path(tempfile.mkdtemp(prefix="fc-A3c-", dir=base))
                sb2 = sandbox(sub, "A3", collapse=COLLAPSE)
                try:
                    r2 = positive(sb2, "A3")
                    r2["analysis"] = a3_analysis(r2["_rr"], "interaction", {"nvfp4_8192": "scales", "fp16_16384": "scales", "nvfp4_16384_repro": "collapses"})
                    r2["ok"] = r2["ok"] and r2["analysis"]["ok"]
                    cert["plans"][rec["plan_id"]]["collapse_fixture_run"] = finish(r2)
                finally:
                    sb2.cleanup()
            if gate in ("A3", "B1"):
                step = "wf2a-g-up-nvfp48k-l1_2" if gate == "A3" else "wf2b-b1-off-s0-l1-upgl"
                cert["negatives"].append(stale_server_negative(pathlib.Path(tempfile.mkdtemp(prefix="fc-stale-", dir=base)), gate, step, "UP" if gate == "A3" else "UPGL"))
            log(f"   ok={rec['ok']} steps={rec['steps_run']}/{rec['steps_in_spec']} wall={rec['wall_s']} s")
        finally:
            sb.cleanup()
    cert["negatives_all_caught"] = all(n["caught"] for n in cert["negatives"])
    cert["all_ok"] = all(p["ok"] for p in cert["plans"].values()) and cert["negatives_all_caught"] and set(cert["plans"]) >= {spec_id(g) for g in only}
    shutil.rmtree(base, ignore_errors=True)
    return cert
def spec_id(gate: str) -> str:
    return pr.generated(gate, "flightcheck")[0]["id"]
GPU_ONLY = [
    "Real decode and prefill throughput, TTFT and their ratios (every rate the stub prints is a fixture setting, never a measurement).",
    "Whether the Campaign G NVFP4/16384 collapse reproduces on esnixi, and which axis (KV precision, context allocation, batch geometry) it follows: A3's whole purpose. The stub proves only that the cells, the "
    "recorded geometry and the R4 reading execute; the `collapse` fixture is a synthetic stand-in.",
    "Native FP4 dispatch, kernel names, launch counts and the dispatch families of the node traces (the nsys shim writes three synthetic kernel names; dispatch_families.py ran on a trace-shaped table only).",
    "Real nvidia-smi samples: VRAM peak, minimum free against the 1,024 MiB gate, the reserve under larger chunks, scratch allocation and temporary expert displacement (the stub's `borrows N cache slots` line is a fixture).",
    "Restoration of expert residency after prefill and decode speed afterwards; numerical agreement and task quality of any prefill chunk (E-A reports them as unmeasured until the quality cells run; no chunk is promoted).",
    "Real Nsight Systems 2026.1.3.425 behaviour: `--kill=none` semantics, capture timing, export, trace size and the profiled/unprofiled overhead (the 0.80 ratio gate).",
    "Engine-written log fidelity under UPW2: proposal-log window, pass_begin and pass_end records, thinking-budget wrap-up lines and done-line fields (reconciler v3 is verified on the stub log and on the one real WILDFIRE II Plan C log, offline).",
    "A real Plan C PROCEED (the offline replay is not a verdict), the DFlash2 acceptance and BF16 behaviour, and DFlash2 versus direct versus MTP2 performance.",
    "BF16 and NVFP4 numerical qualification beyond the existing arithmetic replay (end-to-end correctness is what D1-A's equivalence step measures; D2-A stays blocked until an independent NVFP4 qualification).",
    "Linux process facts on esnixi: /proc listener-to-pid resolution and /proc/<pid>/environ nonce reads in proc_scope.py (the stub run used ps and lsof on macOS), real process-group and GPU-release timing.",
    "The host: archive identity and host freeze, production stop and restoration, the authorization ledger and its single-use consumption. None is exercised by the stub; it never calls them (shims only record).",
]
FINDINGS = [
    ("D1-A: `dflash2_reconcile.py requests` matched done lines to the wrong request", "The reconciler took the i-th server done line for the i-th entry of report.json. task_eval writes the report sorted by task id and runs the "
     "tasks in list order, so every one of D1-A's 14 graded requests was closed against another request's done line (`wf2d1-requests` exit 1). Plan C's three tasks happen to sort in run order, which hid it. "
     "Repair: the done line of the i-th engine request (arrival order, requests are sequential) and, for equal prompt lengths, the completion count. Red-then-green test: "
     "`test_done_lines_follow_execution_order_not_the_order_of_the_report` (failed before the repair, passes after), plus `test_a_done_line_that_belongs_to_another_prompt_is_refused`. "
     "The Plan C offline replay is unaffected (its order is the run order); `dflash2_reconcile.py` is a bound input of C v2 and D1-A v2."),
    ("Stub: prompt lengths of benchmark workload items", "The stub estimated prompt tokens as characters / 4, so D1-A's `*-dflash2-prov` steps refused the 8K and 32K cells (provenance length 7,661 not served). The stub now "
     "takes the tokenizer's count recorded in the committed workload index (by messages_sha256). Test infrastructure only."),
    ("Runner: an inherited blocked SIGINT", "Runs started from the background of a shell inherited SIGINT blocked; every server then ignored the graceful SIGINT and was stopped by the 60 s SIGTERM escalation "
     "(profiled B1 cells lost their export and were labelled diagnostic_only; every plan took minutes longer). proc_scope behaved as designed (bounded wait, scoped escalation). The sandbox now starts from the "
     "empty signal mask that systemd gives the window's processes (substitution `signal-mask`). Remaining contract: the window unit on esnixi must not block SIGINT (systemd does not by default)."),
    ("A3 stub speed", "At the stub's default 20,000 tok/s two synchronized 512-token sessions finish within their prefill skew and fail the 0.80 overlap gate (the A3 analysis then reads every split as `overlap_invalid`, correctly). "
     "Certification sets the stub to 600 tok/s per session for A3 (and the measured 330 tok/s with the A1 contention for B1), so the plan's own overlap gate passes as it does on the GPU."),
]
def render_md(cert: dict, ident: dict, checks: str = "") -> str:
    L = ["# FOXFIRE FLIGHTCHECK part 3: end-to-end plan certification against the CPU stub", "",
         f"Generated {cert['generated_utc']} from `tests/wildfire/flightcheck/certify.py` at git head `{cert['git_head'][:12]}`. Machine-readable record: `results/wildfire/wildfire2/flightcheck/certification.json`.",
         "The run used the working tree that the commit recording this document contains (the head above is its parent).",
         f"Controller `tools/wildfire/campaign.py` is unchanged: sha256 `{cert['controller_sha256']}` (frozen d37f3add...). No controller change was needed, so none is versioned.", "",
         f"**Result: {'ALL FIVE PLANS FINISH THEIR COMPLETE GRAPH' if cert['all_ok'] else 'NOT CERTIFIED'}; negative runs {'all caught' if cert['negatives_all_caught'] else 'NOT all caught'}.** "
         "Each plan was generated by `gen_flightcheck_campaign` (the generator of the frozen v2 specs) and run through the real `campaign.Controller` against the stub engine: the plan's own steps, arguments, "
         "environment, HOME and run root, runtime gates, evidence paths and analysis tools. Only the components in section 3 are substituted.", "", "## 1. Positive runs: complete generated graphs", "",
         "| Order | Plan | Spec sha256 (identities-v2) | Steps run / in spec | Every step rc 0 | Controller status | Evidence outputs named, missing | Wall s | Analysis |", "|---|---|---|---|---|---|---|---:|---|"]
    for pid, p in sorted(cert["plans"].items(), key=lambda kv: ident["plans"][kv[0]]["order"]):
        L.append(f"| {ident['plans'][pid]['order']} | {p['gate']} `{pid}` | `{p['spec_sha256']}` {'= frozen' if p['spec_sha256'] == ident['plans'][pid]['spec_sha256'] else '**DIFFERS**'} | {p['steps_run']} / {p['steps_in_spec']} | {p['all_steps_zero']} | "
                 f"{p['status']} (release ok {p['release']['ok']}) | {p['evidence_outputs_named']}, {len(p['evidence_outputs_missing'])} | {p['wall_s']} | {p['analysis'].get('tool', 'wildfire2_gates.py write-c-verdict, dflash2_reconcile.py requests (in plan)')}: {'pass' if p['analysis']['ok'] else 'FAIL'} |")
    L += ["", "Step exit codes (all zero unless listed): " + "; ".join(f"{p['gate']}: " + (", ".join(f"{k}={v}" for k, v in p["step_exit_codes"].items() if v) or "none non-zero") for p in cert["plans"].values()), ""]
    a3 = cert["plans"]["wf2-a3-repro-config-v2"]
    L += ["### A3 (configuration isolation)", "", "Stub run with every cell at the same synthetic speed (no collapse): the three cells scale, the reading is `collapse_not_reproduced` and B2's trace is not justified. "
          "Second run of the same complete graph with a synthetic configuration-dependent collapse fixture (`collapse` on NVFP4 KV / 16,384 context only): the reading is `" + a3["collapse_fixture_run"]["analysis"]["outcome"] +
          "`, B2's trace is recorded as justified and `authorized: false`. The fixture exercises the analysis path; it is not evidence about the engine. "
          "Prompt tokens below are the stub's character estimate of the Campaign G decode prompts (the real tokenizer gives 50, see the references in `a3_geometry.py`), and the KV allocation is the stub's banner; "
          "both are recorded from the cell's own evidence exactly as the GPU run will record them.", "",
          "| Cell | KV | Configured ctx | KV allocated GiB | Slots / max-running / prefill | Prompt tokens | Largest occupied positions | Active sequences | R21 | Reading |", "|---|---|---:|---:|---|---|---:|---:|---:|---|"]
    for c, v in a3["analysis"]["cells"].items():
        L.append(f"| `{c}` | {v['kv']} | {v['max_context']} | {v['kv_allocated_gib']} | {v['slots']} / {v['max_running']} / {v['prefill']} | {v['prompt_tokens']} | {v['max_occupied_positions']} ({100 * v['occupied_share']:.1f}% of configured) | {v['max_active_sequences']} | {v['r21']:.2f} | {v['verdict']} |")
    c1 = cert["plans"]["wf2-c-proposal-reconcile-v2"]["analysis"]
    L += ["", "### C (corrected reconciliation)", "", f"Reconciler version {c1['reconcile_version']}, lifecycle `{c1['lifecycle']}`; {c1['requests']} requests reconciled, {c1['prefill_windows']} prefill windows, {c1['window_decision_records']} window decisions, "
          f"{c1['wrapup_transitions']} wrap-up transition(s); the plan's last step wrote verdict `{c1['verdict']}` naming `{c1['verdict_plan']}`. That is the stub's verdict. The real PROCEED needs the GPU rerun.", "",
          "### E-A (five-chunk sweep)", "", "| Chunk | Server banner prefill | VRAM samples | Min free MiB (stub) | >= 1,024 MiB gate | Engine log is this cell's | Independent VRAM check rc | Native FP4 line (stub log) |", "|---:|---|---:|---:|---|---|---:|---|"]
    for c in cert["plans"]["wf2-e1a-prefill-32k-v2"]["analysis"]["chunks"]:
        L.append(f"| {c['chunk']} | {c['prefill_in_server_banner']} | {c['vram_samples']} | {c['min_free_mib']} | {c['reserve_ok_1024']} | {c['engine_log_is_this_cells']} | {c['independent_vram_check_rc']} | {c['native_fp4_dispatch_line_in_stub_log']} |")
    ea = cert["plans"]["wf2-e1a-prefill-32k-v2"]["analysis"]
    L += ["", f"`prefill_select.py select` over the five summaries exits {ea['select_exit']} (no chunk selected): {ea['promotion']}.", "", "### B1 (process ownership and lifecycle)", "",
          f"{cert['plans']['wf2-b1-gridlock-traces-h-config-v2']['analysis']['distinct_cell_identities']} server cells, each with its own verified cell identity (`server.provenance.json`: launched, identity_verified, nothing refused), "
          "traced cells `qualified_eligible` by both the in-plan lifecycle and the independent `profiler_lifecycle.py check`, exports non-empty, `runtime_gates.py nsys` run per graph/control pair, no process left after the plan. "
          "Speculation-off instrumentation-disabled control cells (`wf2b-b1-off-s0-l1/l2`) and the instrumentation-enabled controls both ran; node-level enumeration ran for each node trace (the kernel table is a synthetic stub table).", "",
          "### D1-A (conditional BF16 DFlash2 qualification)", "", "Ran only after the C v2 plan's own verdict file was placed in the sandbox staging directory: the precondition accepted it (verdict `proceed`, plan `wf2-c-proposal-reconcile-v2`) and the BF16 numerical record "
          "`numerical-bf16.json`; the whole 36-step graph then finished: five quality-stage servers, reconciliation of 14 graded tasks, three equivalence verdicts `equivalent`, 8K and 32K arms, 12 VRAM checks; `wildfire2_gates.py d3-gate` accepts the produced evidence. "
          "D1-A is held conditional and never launched automatically.", "", "## 2. Negative runs", "", "| Negative | Expected | Observed | Caught |", "|---|---|---|---|"]
    for n in cert["negatives"]:
        L.append(f"| {n['name']} | {n['expected']} | {n['observed'].replace('|', '/')} | {n['caught']} |")
    L += ["", "## 3. Stub-substituted hardware-dependent components", "", "| Id | Real | Stub | Why |", "|---|---|---|---|"]
    for s in cert["substituted_components"]:
        L.append(f"| {s['id']} | {s['real']} | {s['stub']} | {s['why']} |")
    L += ["", "Stub fixture settings (engine speed only; the plans size burst trains and capture windows for the real engine): " + json.dumps(cert["stub_fixture_settings"]) + ".", "", "Substitutions applied per plan (count of changed argv tokens or env values; every other token of every step is the generator's output):", ""]
    for p in cert["plans"].values():
        L.append(f"- {p['gate']}: " + ", ".join(f"{k} x{v}" for k, v in p["substitutions"].items()))
    L += ["", "## 4. Frozen plans, windows and identities (CPU precomputed; host freeze pending)", "",
          "Execution order A3, C, E-A, B1, D1-A. One plan per window and per single-use authorization; cap = admission + 210 s restoration reserve + 30 s start margin, rounded up to 100 s. "
          "`plan_sha256_precomputed` is not an authorizable identity: the host freeze binds the host plan hash. Source: `results/wildfire/wildfire2/flightcheck/identities-v2.json` (generator `tools/wildfire/gen_flightcheck_campaign.py`).", "",
          "| Order | Plan | Steps | Spec sha256 | Plan sha256 (precomputed) | Admission s | Reserve s | Cap = outage ceiling s | Estimate s | Run root | Condition |", "|---|---|---:|---|---|---:|---:|---:|---:|---|---|"]
    for pid, p in sorted(ident["plans"].items(), key=lambda kv: kv[1]["order"]):
        L.append(f"| {p['order']} | {p['gate']} `{pid}` | {p['steps']} | `{p['spec_sha256']}` | `{p['plan_sha256_precomputed']}` | {p['admission_total_s']:.0f} | {p['restoration_reserve_s']} | {p['cap_s']} | {p['estimate_s']} | `{p['run_root']}` | "
                 + ("held conditional: actual C v2 PROCEED + BF16 numerical qualification; never auto-launched" if p["conditional"] else "independent") + " |")
    L += ["", f"Sum of estimates {ident['totals']['estimate_s']} s; sum of absolute outage ceilings {ident['totals']['absolute_outage_ceiling_s']} s (separate windows, not one combined window).",
          "D2-A stays blocked until an independent NVFP4 numerical qualification. B2 is not authorized: A3's geometry step records only whether B2's problematic-configuration trace is justified (`b2_trace`, `authorized: false`). "
          "Every superseded or input-changed WILDFIRE II plan is marked `do not use` in `stale_until_refrozen`: " + ", ".join(f"`{k}` ({v['status']})" for k, v in sorted(ident["stale_until_refrozen"].items())) + "."]
    L += ["", "## 5. Findings during certification (fixed before freezing)", ""] + [f"- **{a}.** {b}" for a, b in FINDINGS]
    L += ["", "## 6. Remaining GPU-only contracts", ""] + [f"- {x}" for x in GPU_ONLY]
    if checks:
        L += ["", "## 7. CPU checks", "", checks]
    return "\n".join(L) + "\n"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only")
    ap.add_argument("--md", help="write the certification document from --out (no run) when --render is given")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--checks", default="")
    ap.add_argument("--out", default=str(CERT))
    a = ap.parse_args(argv)
    if a.render:
        cert = json.loads(pathlib.Path(a.out).read_text())
        pathlib.Path(a.md).write_text(render_md(cert, json.loads(IDENTITIES.read_text()), pathlib.Path(a.checks).read_text() if a.checks else ""))
        return 0
    cert = certify(a.only.split(",") if a.only else None)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(cert, indent=1, sort_keys=True, default=str) + "\n")
    print(json.dumps({k: cert[k] for k in ("all_ok", "negatives_all_caught")}), {p["gate"]: p["ok"] for p in cert["plans"].values()})
    return 0 if cert["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
