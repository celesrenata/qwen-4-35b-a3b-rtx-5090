#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5: the one compact matched 13.3 / 13.5 GPU comparison as campaign.py specs with immutable identities, built through the certified generator path exactly as gen_stage1_reforge.py builds Stage 1
(gen_wildfire2_campaign.make_group: spec builder, cli_conformance preflight gate, admission arithmetic, cap_for, manifest assembly). CPU only; records no authorization, runs nothing.
  gen_cuda135.py [--check]
Two engines are registered for the duration of a build: U7 (UP07-R0D, CUDA 13.3, the unchanged baseline) and C5 (the same drv inputs, CUDA 13.5); identities come from
results/phoenix/cuda135/engines.json. The single window is cuda135_cells.WINDOWS, each ending in its own gate-final. Nothing is hand-written: estimate_s,
admission_total_s, cap_s, required_evidence and memory come from the certified code. Host freezing is a separate, later step: host_frozen is false everywhere.
Writes recipes/foxfire/phoenix/foxfire-cuda135-w1-v1.yaml, results/phoenix/cuda135/frozen/cuda135-frozen-plans.json and results/phoenix/cuda135/identities.json."""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import json
import pathlib
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_campaign_f as gfc  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
import preflight  # noqa: E402
import cuda135_cells as bc  # noqa: E402
import gen_stage1_reforge as g1  # noqa: E402  (its module constants and the pure helpers are reused: RESERVE_S, START_MARGIN_MIN_S, MAX_WINDOW_S)
import stage1_cells as sc  # noqa: E402
CAMPAIGN_ID = "foxfire-cuda135-v1"
OUT_DIR = ROOT / "results" / "phoenix" / "cuda135"
FROZEN = OUT_DIR / "frozen" / "cuda135-frozen-plans.json"
IDENTITIES = OUT_DIR / "identities.json"
RECIPES = ROOT / "recipes" / "foxfire" / "phoenix"
PRE_CHECKS = "pre-w{n}"
def plan_id(n: int) -> str:
    return f"foxfire-cuda135-w{n}-v1"
def run_root(n: int) -> str:
    return f"{gcs.HOST_RUNS}/cuda135-w{n}-r1"
def sha_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
@contextlib.contextmanager
def registered():
    """Engine keys U7, BA, HW, the memory limits and the host variables, for the duration of a build (module state restored afterwards)."""
    saved = (dict(gfc.IDENT["engines"]), dict(gfc.SUFFIX), dict(gfc.CLOSURE), dict(gfc.LABEL), dict(gwc.HOST_VARS), dict(gcs.MEMORY), gcs.MEMORY)
    for key, e in bc.ENGINES.items():
        sfx = "_" + key
        gfc.IDENT["engines"][key] = {"bin_sha256": e["bin_sha256"], "store_path": e["store_path"], "closure_manifest": e["closure_manifest"],
                                     "closure_manifest_sha256": sha_file(ROOT / e["closure_manifest"]), "cli_table": f"results/wildfire/cli-options/engine-{key}.json",
                                     "upstream": "a8c99e072946458da9744423202cb2d3795cefa9"}
        gfc.SUFFIX[key], gfc.CLOSURE[key], gfc.LABEL[key] = sfx, e["closure_manifest"], e["label"]
        gwc.HOST_VARS.update({f"FOXFIRE_ENGINE_BIN{sfx}": e["store_path"] + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{sfx}": e["store_path"],
                              f"FOXFIRE_CLOSURE_MANIFEST{sfx}": f"{gcs.HOST_REPO}/{e['closure_manifest']}"})
    gwc.HOST_VARS["FOXFIRE_BREAKOUT_W1_ROOT"] = f"{gcs.HOST_RUNS}/breakout-w1-r1"
    gcs.MEMORY = {"host_mib_max": sc.HOST_MIB_MAX, "gpu_mib_max": sc.GPU_MIB_MAX}
    try:
        yield
    finally:
        gfc.IDENT["engines"].clear(); gfc.IDENT["engines"].update(saved[0])
        for d, s in ((gfc.SUFFIX, saved[1]), (gfc.CLOSURE, saved[2]), (gfc.LABEL, saved[3]), (gwc.HOST_VARS, saved[4])):
            d.clear(); d.update(s)
        gcs.MEMORY = saved[6]
def window_cells(n: int) -> tuple[list[dict], list[tuple[str, str]]]:
    """(ordered o2 cells of window n, items (kind, id)): pre-wN, then per layer its cells and its gate (decisive cells first), then gate-final."""
    cells = bc.build()
    pid = plan_id(n)
    out = [sc.pre_cell(n, pid, [], [], []), bc.chunk_cell(pid)]
    items: list[tuple[str, str]] = [("cell", f"pre-w{n}"), ("cell", "CX-chunk")]
    targets: list[str] = ["CX-chunk"]
    for layer in bc.WINDOWS[n]:
        ids = [i for i, c in cells.items() if c["workload"]["layer"] == layer]
        for i in ids:
            out.append(cells[i]); items.append(("cell", i))
        out.append(bc.gate_cell(layer, pid, ids)); items.append(("gate", layer)); targets += ids
    out.append(bc.compare_cell(pid, targets)); items.append(("cell", "CX-compare")); targets.append("CX-compare")
    out.append(bc.final_cell(pid, targets)); items.append(("gate", "final"))
    return out, items
def defn_of(n: int, allc: list[dict]) -> dict:
    launching = [c["id"] for c in allc if c["id"].startswith("CX-") and c["mode"] != "cpu"]
    return dict(gate=f"X{n}", id=plan_id(n), cells=[c["id"] for c in allc], mandatory=True, depends_on=[], h_gate="H-04", est_basis="cells",
                analog="step timeouts are hypotheses (no CUDA 13.5 measurement of this engine exists); admission uses the full timeouts",
                desc=f"FOXFIRE CUDA 13.5 matched comparison, window {n}: {', '.join(launching)}. Diagnostic and unqualified; every launching step runs under the failure-tolerant guard, gate steps record verdicts.",
                control="UP07-R0D built with CUDA 13.3 (U7, unchanged BREAKOUT baseline) against the same drv inputs built with CUDA 13.5 (C5), ABBA",
                stop=gwc.STOP_COMMON, acceptance=["every gate step exits 0; gate-final exits 1 only if a verdict is fail (missing or malformed evidence), never for a measurement"])
@contextlib.contextmanager
def patched(n: int, src: dict, defn: dict):
    saved = (gwc.SRC["a"], gwc.GROUPS["a"], gwc.run_root, gcs.finalize)
    orig_finalize = gcs.finalize
    def finalize(s):
        """gwc.build_spec binds the ${FOXFIRE_SERVE_PY} tree whenever ${FOXFIRE_REPO_ROOT} is used, but declares the variable only when a cell names it: a window without a serve cell would
        carry an input whose variable it never declares (the plan would be refused). Declared here, before the certified finalize hashes the spec."""
        if any(isinstance(i, dict) and i.get("path") == "${FOXFIRE_SERVE_PY}" for i in s["inputs"]) and "FOXFIRE_SERVE_PY" not in s["variables"]:
            s["variables"] = list(s["variables"]) + ["FOXFIRE_SERVE_PY"]
        return orig_finalize(s)
    gcs.finalize = finalize
    gwc.SRC["a"] = src
    gwc.GROUPS["a"] = dict(saved[1], campaign=CAMPAIGN_ID, title=f"FOXFIRE CUDA 13.5 comparison window {n}", plans=lambda: [defn], engines=["U7", "C5"], packs=["R0"])
    gwc.run_root = lambda _g: run_root(n)
    try:
        yield
    finally:
        gwc.SRC["a"], gwc.GROUPS["a"], gwc.run_root, gcs.finalize = saved
def evaluate(n: int) -> dict:
    allc, _ = window_cells(n)
    defn = defn_of(n, allc)
    byid = {c["id"]: c for c in allc}
    with patched(n, {"cells": allc}, defn):
        s, _exp, _meta = gwc.strip_private(gwc.build_spec(defn, byid), byid)
    est, adm, ports = gfc.admission_of(s)
    need = adm + gfc.reserve_s()
    try:
        cap = gwc.cap_for(adm)
    except ValueError:
        cap = None
    return {"window": n, "steps": len(s["commands"]), "timeout_sum_s": sum(c["timeout_s"] for c in s["commands"]), "estimate_s": est, "admission_s": adm, "need_s": need, "cap_s": cap,
            "slack_s": None if cap is None else round(cap - need, 1)}
def build() -> tuple[dict[pathlib.Path, str], dict]:
    outs: dict[pathlib.Path, str] = {}
    manifests, plans = [], {}
    for n in sorted(bc.WINDOWS):
        allc, items = window_cells(n)
        defn = defn_of(n, allc)
        byid = {c["id"]: c for c in allc}
        with patched(n, {"cells": allc}, defn):
            m = gwc.make_group("a", write=False)
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(defn, byid), byid)
        assert len(m["plans"]) == 1 and m["preflight"], n
        rec, win = m["plans"][0], m["windows"][0]
        text = (f"# FOXFIRE CUDA 13.5 plan {rec['experiment_id']} (window {n}). Prepared only: NOT AUTHORIZED; needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/phoenix/gen_cuda135.py through the certified generator. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        assert cp.spec_canonical_sha256(yaml.safe_load(text)) == rec["spec_sha256"], f"window {n}: the rebuilt spec differs from the manifest's"
        rec["spec_path"] = f"recipes/foxfire/phoenix/{rec['experiment_id']}.yaml"
        outs[ROOT / rec["spec_path"]] = text
        rec.update(order=n, window=n, gate=f"X{n}", feat="FOXFIRE-CUDA135")
        win.update(index=n, gates=[f"X{n}"])
        assert win["cap_s"] - rec["admission_total_s"] - g1.RESERVE_S >= g1.START_MARGIN_MIN_S and win["cap_s"] <= g1.MAX_WINDOW_S, f"window {n}: admission/cap rule"
        launching = [i for k, i in items if k == "cell" and i.startswith("CX-") and i not in ("CX-chunk", "CX-compare")]
        m["breakout"] = {"window": n, "launching_cells": launching, "gate_steps": [f"gate-{v}" for k, v in items if k == "gate"], "first_step": f"pre-w{n}"}
        manifests.append(m)
        plans[rec["experiment_id"]] = {"window": n, "run_root": rec["run_root"], "spec_path": rec["spec_path"], "spec_sha256": rec["spec_sha256"], "plan_sha256_precomputed": rec["plan_sha256_precomputed"],
                                       "plan_sha256_host_frozen": None, "authorization_step": rec["authorization_step"], "steps": len(rec["steps"]), "estimate_s": rec["estimate_s"],
                                       "admission_total_s": rec["admission_total_s"], "restoration_reserve_s": g1.RESERVE_S, "start_margin_s": win["start_margin_s"], "cap_s": win["cap_s"],
                                       "launching_cells": launching, "gate_steps": m["breakout"]["gate_steps"], "required_evidence": len(rec["required_evidence"]), "memory": rec["memory"],
                                       "bound_input_count": len(yaml.safe_load(text)["inputs"])}
    top = dict(manifests[0])
    top.update(campaign_id=CAMPAIGN_ID, title="FOXFIRE CUDA 13.5: one matched 13.3 / 13.5 comparison (diagnostic)", plans=[m["plans"][0] for m in manifests], windows=[m["windows"][0] for m in manifests])
    top["cap"] = {"default_s": g1.MAX_WINDOW_S, "used_s": max(w["cap_s"] for w in top["windows"]), "combined_cap_s": sum(w["cap_s"] for w in top["windows"]), "owner_may_change": False,
                  "basis": "one plan per window; each cap_s explicit, validated against MAX_WINDOW 7,200 s"}
    top["preflight"] = {"windows": [m["preflight"] for m in manifests], "manifest_errors": preflight.check_manifest(top)}
    assert not top["preflight"]["manifest_errors"], top["preflight"]["manifest_errors"]
    top["breakout"] = {"windows": [m["breakout"] for m in manifests], "engines": {k: {kk: v for kk, v in e.items() if kk != "label"} | {"closure_manifest_sha256": sha_file(ROOT / e["closure_manifest"])}
                                                                                for k, e in bc.ENGINES.items()},
                       "campaign": "FOXFIRE CUDA 13.5 consolidation: one matched comparison of UP07-R0D, CUDA 13.3 (U7) against CUDA 13.5 (C5), ABBA; the pre-registered pass rule is cuda135_cells.PASS_RULE",
                       "pass_rule": bc.PASS_RULE,
                       "classification": "every cell is DIAGNOSTIC and UNQUALIFIED; CX-compare records the pass rule result and never edits a default",
                       "failure_tolerance": "every launching step under stage1_validate.py guard (skips on a not-passed in-plan dependency, kills at step timeout - 15 s, exit 0); gate steps --record-only; gate-final exits 1 only on a fail verdict"}
    outs[FROZEN] = json.dumps(top, indent=1, sort_keys=True) + "\n"
    ident = {"schema": "foxfire-cuda135-identities-v1", "campaign_id": CAMPAIGN_ID, "authorized": False, "host_frozen": False,
             "controller_sha256": sha_file(ROOT / "tools/wildfire/campaign.py"), "engines": top["breakout"]["engines"],
             "packs": {"R0": {"var": "FOXFIRE_PACK", "sha256_prefix": sc.PACK_SHA_PREFIX["R0"]}}, "plans": plans,
             "totals": {"windows": len(plans), "launching_cells": sum(len(p["launching_cells"]) for p in plans.values()), "estimate_s": sum(p["estimate_s"] for p in plans.values()),
                        "absolute_outage_ceiling_s": sum(p["cap_s"] for p in plans.values())},
             "note": "plan_sha256_precomputed is computed without reading the host inputs and is not an authorizable identity; the host-frozen plan_sha256 and the host manifest sha256 are bound at the freeze step"}
    outs[IDENTITIES] = json.dumps(ident, indent=1, sort_keys=True) + "\n"
    for rel, text in bc.derived_ids().items():
        outs[ROOT / rel] = text
    return outs, ident
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true", help="admission table of each window, writes nothing")
    a = ap.parse_args(argv)
    for rel, text in bc.derived_ids().items():
        p = ROOT / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    with registered():
        if a.report:
            for n in sorted(bc.WINDOWS):
                print(json.dumps(evaluate(n), sort_keys=True))
            return 0
        outs, ident = build()
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        print("differs:", bad) if bad else print("cuda135 outputs are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    for pid, p in ident["plans"].items():
        print(f"{p['window']} {pid} cap {p['cap_s']} s admission {p['admission_total_s']} s estimate {p['estimate_s']} s steps {p['steps']} cells {len(p['launching_cells'])} plan {p['plan_sha256_precomputed'][:12]}")
    print(f"combined cap {ident['totals']['absolute_outage_ceiling_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())
