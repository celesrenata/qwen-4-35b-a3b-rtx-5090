#!/usr/bin/env python3
"""PHOENIX B6/B7: order the Stage 1 engine commands by the owner's B7 priorities, split them into windows within the approved B6 planning budget, and freeze one spec per window
with the FLIGHTCHECK campaign tooling in a CPU-only dry form (CPU only; records no authorization, runs no engine, touches no GPU, writes no ledger).
  gen_b6_windows.py [--check] [--out-dir results/phoenix/ignition/b6] [--head SHA]
Inputs: results/phoenix/ignition/stage1-plan.json (cells, dependencies, thresholds) and tools/phoenix/gen_stage1_authorization.py (command builder, window arithmetic: reused, not copied).
Outputs under --out-dir: b6-windows-spec-w{1,2,3}.yaml (one campaign.py spec per window), b6-frozen-plans.json (campaign.py manifest, host_frozen false, plan_sha256 null),
b6-dry-freeze.json (the manifest after a local `campaign.py freeze`, hash_inputs on this machine) and b6-windows.json (the identity file the authorization request doc binds to).
The dry freeze is NOT the host freeze: host-readable inputs (engine store path, packs) are absent here, so its plan hashes are not authorizable identities."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gen_stage1_authorization as ga  # noqa: E402
OUT_DIR = "results/phoenix/ignition/b6"
DOC = "docs/PHOENIX_AUTHORIZATION_REQUEST.md"
S1_AUTH = "results/phoenix/ignition/stage1-authorization-manifest.json"
B5_BINDING = "results/phoenix/ignition/b5/b5-corpus-binding.json"
FLIGHTCHECK_COMMIT = "5926c37be5819cb2a6ed99510f8f364300281430"
CAMPAIGN_SHA256 = "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5"
CAMPAIGN_ID = "phoenix-stage1-v1"
HOST_RUNS = "/var/lib/foxfire/runs"
HOST_PACKS = "/var/lib/foxfire/packs"  # esnixi: the packs stay where FLIGHTCHECK left them; the specs name them by absolute host path (the repo-relative work/packs/ path does not exist on the host)
HOST_MANIFESTS = "host-manifests"
HOST_FROZEN = "host-frozen-plans.json"  # written by the host freeze, copied back next to the other b6 outputs
# B6 approved planning limits (owner directive, PART B6). They approve a planning budget, not GPU execution.
B6 = {"max_individual_window_s": 7200, "combined_absolute_ceiling_s": 16400, "estimated_total_outage_s": 8430, "protected_restoration_reserve_s": 210}
B7_TITLES = {1: "R0/R0D loading and provenance", 2: "numerical baseline against existing references", 3: "engine-level tokenizer plumbing", 4: "scratch-overlap regression tests",
             5: "long-context trailing instruction recovery", 6: "batched token identity and sequence isolation", 7: "stored BF16 DFlash2 representation and correctness",
             8: "actual cache allocation and memory measurements", 9: "inexpensive performance smoke measurements"}
# Own B7 priority of each launching cell. Cells that only read memory (M-01..M-11) launch nothing and are priority 8: they are read inside the numerical cells that launch the engine.
OWN_PRIORITY = {"S1-01": 1, "S1-02": 1, "S1-03": 1,
                "S1-05": 2, "S1-06": 2, "S1-08": 2, "S1-09": 2, "S1-14": 2, "S1-15": 2,
                "S1-04": 3,
                "S1-17-8K": 4, "S1-17-16K": 4, "S1-17-32K": 4, "S1-17-64K": 4, "S1-17-128K": 4, "S1-17-256K": 4,
                "S1-12": 5, "S1-13": 5, "S1-18": 5, "S1-19": 5,
                "S1-07": 6, "S1-10": 6, "S1-11": 6,
                "S1-16": 7,
                "P-01": 9, "P-02": 9, "P-03": 9, "P-04": 9, "P-05": 9, "P-06": 9, "P-07": 9, "P-08": 9}
BATCH_A_GATE = {"candidate": "UP07-BATCH-A (PR #1554, head 12188917f1fd661dd59e5cf9653580fc773e1998)", "fallback": "IGNITION G1 (PR #1445, head bb0270b3072124695c035294e596919919582046), never combined",
                "launching_commands_in_these_windows": 0,
                "rule": "BATCH-A qualification starts only after the baseline cells (B7 priorities 1 to 5 on the unbatched U7 engine) have passed; S1-07 and S1-10 are the U7 reference it is compared against. "
                        "A BATCH-A plan is a separate, later freeze; none is scheduled here."}
A3_REDUCTION = {"applied": False, "source": "flightcheck-complete.json and docs/FLIGHTCHECK_RESULTS.md (A3 verdict nvfp4_kv_at_this_geometry)",
                "reason": "The A3 results exist (docs/FLIGHTCHECK_RESULTS.md) but U7 is not defined in any document in the repository or the phoenix notes, so no A3-based reduction can be derived or checked. "
                          "The U7 matrix is frozen WITHOUT any A3-based reduction.",
                "flightcheck_complete_json_sha256": None}
S1_20 = {"id": "S1-20", "status": "blocked", "reason": "adapter and Qwen-tokenizer hash registration missing (b5-corpus-recovery.md): the recovered corpus is Inkling-tokenizer-bound; the Inkling hashes are not Qwen pass criteria",
         "waived": False, "note": "representative coding-agent qualification remains a production promotion requirement; S1-19 firebreak tasks are the runnable coding-agent evidence"}
def sha256_file(p) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
GATED_AFTER_ALL_SHORTER = {"S1-17-128K", "S1-17-256K"}  # plan rule: 128K and 256K run only after every shorter numerical cell passes; their blanket dependencies do not pull cells up
def effective_priorities(plan: dict, ids: set[str]) -> dict[str, int]:
    """A cell that a higher-priority cell depends on is pulled up to that priority (dependencies always run first)."""
    deps = {c["id"]: [d for d in c.get("depends_on", []) if d in ids] for c in plan["cells"] if c["id"] in ids}
    eff = {i: OWN_PRIORITY[i] for i in ids}
    changed = True
    while changed:
        changed = False
        for i, ds in deps.items():
            if i in GATED_AFTER_ALL_SHORTER:
                continue
            for d in ds:
                if eff[d] > eff[i]:
                    eff[d], changed = eff[i], True
    return eff
def order_commands(plan: dict, commands: list[dict]) -> tuple[list[dict], dict[str, int]]:
    ids = {c["id"] for c in commands}
    missing = ids - set(OWN_PRIORITY)
    assert not missing, f"cells without a B7 priority: {sorted(missing)}"
    eff = effective_priorities(plan, ids)
    deps = {c["id"]: [d for d in c.get("depends_on", []) if d in ids] for c in plan["cells"] if c["id"] in ids}
    pos = {c["id"]: n for n, c in enumerate(plan["cells"])}
    by_id = {c["id"]: c for c in commands}
    done: list[str] = []
    while len(done) < len(ids):
        ready = [i for i in ids if i not in done and all(d in done for d in deps[i])]
        assert ready, "dependency cycle"
        done.append(min(ready, key=lambda i: (eff[i], pos[i])))
    return [by_id[i] for i in done], eff
def window_spec(plan: dict, win: dict, by_id: dict, n: int) -> dict:
    spec = ga.build_spec(plan, [by_id[i] for i in win["commands"]])
    spec.update(id=f"phoenix-stage1-w{n}-v1", authorization_step=f"gpu:phoenix-stage1-w{n}-v1 (NOT AUTHORIZED: none recorded, none consumed)",
                run_dir=f"{OUT_DIR}/run-w{n}")
    spec["write_prefixes"] = [OUT_DIR]
    for c in spec["commands"]:
        if "FOXFIRE_PACK" in c.get("env", {}):
            c["env"]["FOXFIRE_PACK"] = f"{HOST_PACKS}/{pathlib.PurePosixPath(c['env']['FOXFIRE_PACK']).name}"
    return spec
def canonical(o) -> bytes:
    return json.dumps(o, sort_keys=True, separators=(",", ":")).encode()
def build(root: pathlib.Path, head: str | None = None) -> dict:
    plan = ga.load_plan(root)
    commands = ga.build_commands(plan)
    ordered, eff = order_commands(plan, commands)
    wins = ga.split_windows(ordered)
    by_id = {c["id"]: c for c in ordered}
    assert len(wins) == 3, f"expected the accepted three-window split, got {len(wins)}"
    assert all(w["ceiling_s"] <= B6["max_individual_window_s"] for w in wins), "a window exceeds the 7,200 s limit"
    total = sum(w["ceiling_s"] for w in wins)
    assert total <= B6["combined_absolute_ceiling_s"], f"combined ceilings {total} exceed {B6['combined_absolute_ceiling_s']}"
    assert all(w["admission_s"] + B6["protected_restoration_reserve_s"] + ga.MARGIN_S <= w["ceiling_s"] for w in wins), "reserve not protected"
    expected = sum(w["expected_s"] for w in wins)
    specs, plans, windows = {}, [], []
    for n, w in enumerate(wins, 1):
        spec = window_spec(plan, w, by_id, n)
        specs[f"b6-window-spec-w{n}.yaml"] = (f"# PHOENIX Stage 1 window W{n}. Prepared only: NOT AUTHORIZED; needs its own single-use authorization for its exact host plan hash.\n"
                                              "# Generated by tools/phoenix/gen_b6_windows.py. Do not edit.\n" + yaml.safe_dump(spec, sort_keys=False, width=200))
        reloaded = yaml.safe_load(specs[f"b6-window-spec-w{n}.yaml"])
        rr = f"{HOST_RUNS}/phoenix-s1-w{n}-r1"
        plans.append({"experiment_id": spec["id"], "window": n, "run_root": rr, "spec_path": f"{OUT_DIR}/b6-window-spec-w{n}.yaml", "spec_sha256": spec_sha(reloaded), "plan_sha256": None,
                      "authorization_step": spec["authorization_step"], "engine_role": "control", "commands": w["commands"], "admission_total_s": w["admission_s"]})
        windows.append({"index": n, "run_root": rr, "cap_s": w["ceiling_s"], "admission_s": w["admission_s"], "expected_s": w["expected_s"], "restoration_reserve_s": B6["protected_restoration_reserve_s"],
                        "start_margin_s": ga.MARGIN_S, "commands": w["commands"], "cells": [{"id": i, "b7_priority": eff[i], "own_b7_priority": OWN_PRIORITY[i]} for i in w["commands"]],
                        "cap_basis": "admission + 210 s restoration reserve + 30 s start margin, rounded up to 100 s", "max_window_s": B6["max_individual_window_s"]})
    manifest = {"schema": "phoenix-stage1-frozen-plans-v1", "campaign_id": CAMPAIGN_ID, "host_frozen": False, "plans": plans, "windows": windows,
                "note": "plan_sha256 is null: the host freeze (`campaign.py freeze` on esnixi) binds it at staging. Re-freeze any plan whose bound input or archive identity changes."}
    ident = {"schema": "phoenix-b6-windows-v1", "status": "NOT AUTHORIZED", "campaign_id": CAMPAIGN_ID, "local_head": head or ga.git_head(root),
             "flightcheck_commit": FLIGHTCHECK_COMMIT, "controller": {"path": "tools/wildfire/campaign.py", "sha256": sha256_file(root / "tools/wildfire/campaign.py"), "pinned_sha256": CAMPAIGN_SHA256},
             "stage1_plan": {"path": ga.PLAN_FILE, "plan_sha256": plan["plan_sha256"], "file_sha256": sha256_file(root / ga.PLAN_FILE)},
             "b6_limits": B6, "b7_priorities": {str(k): v for k, v in B7_TITLES.items()}, "own_priority": OWN_PRIORITY, "effective_priority": eff,
             "order": [c["id"] for c in ordered], "windows": windows,
             "outage": {"expected_total_s": expected, "absolute_ceiling_total_s": total, "windows": len(wins), "max_window_ceiling_s": max(w["ceiling_s"] for w in wins),
                        "within_b6": True, "tag": "C on H (step timeouts are hypotheses; no Stage 1 measurement exists)"},
             "memory_observation_cells": {"priority": 8, "launch_nothing": True, "ids": [c["id"] for c in plan["cells"] if c["id"].startswith("M-")],
                                          "note": "read inside the numerical cells that launch the engine; observe-only"},
             "batch_a_gate": BATCH_A_GATE, "a3_reduction": A3_REDUCTION, "s1_20": S1_20, "combined_1554_1445": False,
             "specs": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in specs.items()},
             "authorizations_recorded_or_consumed": 0, "host_frozen": False}
    ident["identity_sha256"] = hashlib.sha256(canonical({k: v for k, v in ident.items() if k != "identity_sha256"})).hexdigest()
    return {"specs": specs, "manifest": manifest, "identity": ident}
def host_frozen(root: pathlib.Path) -> dict | None:
    p = root / OUT_DIR / HOST_FROZEN
    return json.loads(p.read_text()) if p.is_file() else None
def render_doc(root: pathlib.Path, ident: dict, manifest: dict) -> str:
    """The request document. Every hash line has the form `- <label>: `<hex>`` so tests/phoenix/test_authorization_request_binding.py can bind it to the manifests. It records no authorization."""
    s1 = json.loads((root / S1_AUTH).read_text())
    b5 = json.loads((root / B5_BINDING).read_text()) if (root / B5_BINDING).is_file() else {}
    o = ident["outage"]
    host = host_frozen(root)
    L = ["# PHOENIX authorization request (NOT AUTHORIZED)", "",
         "**Status: NOT AUTHORIZED.** This document asks for authorization and records none. It permits no GPU use, production stop, engine run, deployment, routing change or promotion. "
         "No authorization is recorded or consumed (`authorizations_recorded_or_consumed`: 0). The B6 limits approve a planning budget, not GPU execution. Generated by `tools/phoenix/gen_b6_windows.py`; "
         "the manifests under `results/phoenix/ignition/b6/` are authoritative. Evidence tags: [V] verified, [C] calculated, [H] hypothesis, [U] unknown.", "",
         ("**Host-frozen identities: PENDING.** The plan hashes below come from a local CPU dry freeze and are not authorizable. The host freeze (`campaign.py freeze` on esnixi, after FLIGHTCHECK has finished and Inkling's restoration is independently verified) "
          "binds the authorizable plan hashes, and this document is then regenerated against the host-frozen manifest. " if not host else
          "**Host-frozen identities: BOUND.** The plan hashes below come from `campaign.py freeze` run on esnixi without GPU (`host-frozen-plans.json`); they are frozen identities only and authorize nothing. ")
         + "`tests/phoenix/test_authorization_request_binding.py` checks every hash here against the manifests.", "",
         "## 1. Identities", "",
         f"- FLIGHTCHECK harness commit: `{ident['flightcheck_commit']}`",
         f"- campaign.py controller sha256: `{ident['controller']['sha256']}`",
         f"- Stage 1 plan sha256: `{ident['stage1_plan']['plan_sha256']}`",
         f"- Stage 1 plan file sha256: `{ident['stage1_plan']['file_sha256']}`",
         f"- B6 identity sha256 (`b6-windows.json`, canonical JSON without this field): `{ident['identity_sha256']}`",
         f"- Stage 1 authorization manifest sha256 (`stage1-authorization-manifest.json`): `{s1['manifest_sha256']}`",
         f"- Upstream baseline: `{s1['upstream']['primary']}`; fallback `{s1['upstream']['fallback']}`; v0.7.1 or newer is not adopted.",
         f"- Local commit: `{ident['local_head']}` on branch `phoenix` (the parent of the commit that stores this package).", "",
         "### Engines and packs (never modified)", "", "| id | store path or file | SHA-256 |", "|---|---|---|"]
    for e in s1["engines"]:
        L.append(f"| {e['id']}{'' if e['used_in_stage1'] else ' (not used in Stage 1)'} | `{e['store_path']}` | `{e['bin_sha256']}` |")
    for k in s1["packs"]:
        L.append(f"| {k['id']} | `{HOST_PACKS}/{pathlib.PurePosixPath(k['path']).name}` | `{k['sha256']}` |")
    L += ["", "## 2. Windows", "",
          f"Approved B6 planning limits: individual window at most {B6['max_individual_window_s']:,} s; combined absolute ceilings at most {B6['combined_absolute_ceiling_s']:,} s; estimated total outage {B6['estimated_total_outage_s']:,} s; "
          f"protected restoration reserve {B6['protected_restoration_reserve_s']} s per window. Planned: {o['windows']} windows, estimated {o['expected_total_s']:,} s, combined absolute ceilings {o['absolute_ceiling_total_s']:,} s, largest window "
          f"{o['max_window_ceiling_s']:,} s [{o['tag']}]. Each window is its own single-use authorization; a later window runs only if every gate of the earlier ones passed and Inkling's restoration is independently VERIFIED. "
          "Any RESTORE_FAILED stops the sequence. No automatic retries or deadline extensions.", "",
          "| window | cells | admission s | expected s | absolute outage ceiling s |", "|---|---|---:|---:|---:|"]
    for w in ident["windows"]:
        L.append(f"| W{w['index']} | {w['commands'][0]} to {w['commands'][-1]} ({len(w['commands'])}) | {w['admission_s']:,} | {w['expected_s']:,} | {w['cap_s']:,} |")
    L += ["", "### Window plan identities", ""]
    for p in manifest["plans"]:
        hp = next((h for h in host["plans"] if h["window"] == p["window"]), None) if host else None
        L += [f"- W{p['window']} spec sha256: `{p['spec_sha256']}`", f"- W{p['window']} host-frozen plan sha256: " + (f"`{hp['plan_sha256']}`" if hp else "PENDING (bound at the host freeze)")]
    hm = root / OUT_DIR / HOST_MANIFESTS
    if host and hm.is_dir():
        L += ["", "### Host manifests (saved copies of the esnixi freeze outputs, `host-manifests/`)", ""]
        for f in sorted(hm.iterdir()):
            L.append(f"- host-manifest {f.name} sha256: `{sha256_file(f)}`")
    L += ["", "### Cells per window, in execution order (B7 priority in brackets)", ""]
    for w in ident["windows"]:
        L.append(f"- W{w['index']}: " + ", ".join(f"{c['id']} [{c['b7_priority']}]" for c in w["cells"]))
    L += ["", "## 3. Stage 1 order (owner B7)", ""]
    for k, v in ident["b7_priorities"].items():
        L.append(f"{k}. {v}.")
    L += ["", "A cell that a higher-priority cell depends on runs earlier than its own priority (S1-04, the engine-level tokenizer check, runs inside the baseline group because S1-05 depends on it). The 128K and 256K scratch-overlap cells run only after "
          "every shorter numerical cell has passed. Memory cells M-01 to M-11 (priority 8) launch nothing: they are read inside the numerical cells. Performance smoke cells (priority 9) run last, are observe-only and are not a matched performance result.", "",
          "## 4. Gates and open items", "",
          f"- UP07-BATCH-A: {ident['batch_a_gate']['rule']} Candidates stay separate: {ident['batch_a_gate']['candidate']}; fallback {ident['batch_a_gate']['fallback']}. Launching commands for BATCH-A in these windows: {ident['batch_a_gate']['launching_commands_in_these_windows']}.",
          f"- A3 reduction of the U7 matrix: **not applied.** {ident['a3_reduction']['reason']}",
          f"- S1-20 ({ident['s1_20']['status']}): {ident['s1_20']['reason']}. Not waived. {ident['s1_20']['note']}."]
    if b5:
        L.append(f"- B5 corpus binding: `results/phoenix/ignition/b5/b5-corpus-binding.json` (sha256 `{sha256_file(root / B5_BINDING)}`); it recovers the Inkling-tokenizer-bound fixture only.")
    L += ["", "## 5. Owner fields (OPEN)", "", "- Maintenance ceiling the owner accepts: OPEN.", "- Authorization signature per window: OPEN (none recorded, none consumed).", "",
          "## 6. Preconditions before any window", "",
          "FLIGHTCHECK complete and Inkling restoration independently verified; frozen artifact identities verified; production health verified; host-ledger continuity verified; restoration verifier armed; launcher signal environment checked; "
          "only the applicable single-use authorization recorded; the ceiling enforced; mutable ledger data isolated from immutable archive trees (no recursive ownership change across staged artifacts). "
          "Inkling is never stopped by CPU preparation. " + ("Nothing here touches esnixi." if not host else "The host freeze staged files under /var/lib/foxfire/phoenix/ on esnixi only (FLIGHTCHECK's tree, stage files and the ledger untouched) and ran no engine and no GPU."), ""]
    return "\n".join(L)
def spec_sha(spec: dict) -> str:
    import foxfire_env  # noqa: F401
    from foxfire_quantize import executor as xe
    return hashlib.sha256(xe._canonical(spec)).hexdigest()
def dry_freeze(root: pathlib.Path, out_dir: pathlib.Path) -> tuple[int, str]:
    """Run the pinned `campaign.py freeze` locally on a scratch copy of the manifest. hash_inputs stays on; absent host inputs are recorded as absent, not invented."""
    r = subprocess.run([sys.executable, str(root / "tools/wildfire/campaign.py"), "freeze", "--manifest", str(out_dir / "b6-frozen-plans.json"), "--root", str(root),
                        "--out", str(out_dir / "b6-dry-freeze.json")], capture_output=True, text=True, cwd=root, env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(pathlib.Path.home())})
    return r.returncode, (r.stdout + r.stderr)
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--head")
    a = ap.parse_args(argv)
    out = ROOT / a.out_dir
    head = a.head
    if a.check and not head and (out / "b6-windows.json").is_file():
        head = json.loads((out / "b6-windows.json").read_text())["local_head"]  # local_head is the generation-time parent commit, not part of what --check compares
    pkg = build(ROOT, head)
    files = {**pkg["specs"], "b6-frozen-plans.json": json.dumps(pkg["manifest"], indent=1, sort_keys=True) + "\n", "b6-windows.json": json.dumps(pkg["identity"], indent=1, sort_keys=True) + "\n"}
    doc = render_doc(ROOT, pkg["identity"], pkg["manifest"])
    if a.check:
        bad = [n for n, t in files.items() if not (out / n).is_file() or (out / n).read_text() != t]
        if not (ROOT / DOC).is_file() or (ROOT / DOC).read_text() != doc:
            bad.append(DOC)
        print("differs:", bad) if bad else print("b6 outputs are current")
        return 1 if bad else 0
    out.mkdir(parents=True, exist_ok=True)
    for n, t in files.items():
        (out / n).write_text(t)
    (ROOT / DOC).write_text(doc)
    rc, log = dry_freeze(ROOT, out)
    (out / "b6-dry-freeze.log").write_text(f"exit={rc}\n{log}")
    print(log, end="")
    i = pkg["identity"]
    print(f"windows={len(i['windows'])} expected_s={i['outage']['expected_total_s']} ceiling_s={i['outage']['absolute_ceiling_total_s']} identity={i['identity_sha256']} dry_freeze_exit={rc}")
    return rc
if __name__ == "__main__":
    sys.exit(main())
