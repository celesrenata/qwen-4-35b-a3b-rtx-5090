#!/usr/bin/env python3
"""PHOENIX Stage 1 evidence-contract and admission check of a frozen CPU manifest (CPU only; reads the manifest and the plan specs it names).
  stage1_contracts.py check MANIFEST.json [--root DIR]      exit 0 when the manifest honours every contract, 1 with every violation printed
It catches the two defects of the first Stage 1 package before anything is frozen:
  1. a window whose admission requirement exceeds its available budget (cap_s - restoration reserve - start margin), and
  2. a qualification cell with no applicable evidence contract (no required FOXFIRE_MEASURE line for its step, no gate step that validates it, an empty required-evidence list).
check(manifest, root) -> list of violations (empty = honoured). A qualification cell is a launching cell whose plan threshold kind is `exact` or `bound`; observe_only cells (M rows, P cells) need
their measure line too but are not qualification cells. campaign.required_evidence is the certified definition of the evidence a plan must produce."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import campaign as cp  # noqa: E402
MAX_WINDOW_S, COMBINED_CEILING_S, RESERVE_MIN_S, MARGIN_MIN_S = 7200, 17200, 210, 30
MEMORY = {"host_mib_max": 49152, "gpu_mib_max": 31583}
REQUIRED_PLAN_FIELDS = ("estimate_s", "memory", "ports", "required_evidence", "admission_total_s")
REQUIRED_WINDOW_FIELDS = ("plans", "total_s", "cap_s", "restoration_reserve_s", "start_margin_s")
def qualification_cells() -> dict[str, str]:
    """{cell id: threshold name} of the launching cells whose threshold kind is exact or bound."""
    plan = json.loads((ROOT / "results" / "phoenix" / "ignition" / "stage1-plan.json").read_text())
    kinds = {k: v["kind"] for k, v in plan["thresholds"].items()}
    import stage1_cells as sc
    return {c["id"]: c["threshold"] for c in plan["cells"] if c["status"] == "planned" and c["flags"] and c["id"] not in sc.BLOCKED and kinds.get(c["threshold"]) in ("exact", "bound")}
def load_spec(plan: dict, root: pathlib.Path) -> dict | None:
    if plan.get("spec_path") and (root / plan["spec_path"]).is_file():
        return yaml.safe_load((root / plan["spec_path"]).read_text())
    if isinstance(plan.get("commands"), list):
        return {"commands": plan["commands"]}
    return None
def gate_cells(spec: dict) -> dict[str, set[str]]:
    """{gate step id: cell ids named by its --cells}."""
    out = {}
    for c in spec.get("commands", []):
        a = c["argv"]
        if "tools/phoenix/stage1_validate.py" in a and "gate" in a and "--cells" in a:
            out[c["id"]] = set(a[a.index("--cells") + 1].split(","))
    return out
def check(manifest: dict, root: pathlib.Path | str = ROOT) -> list[str]:
    root = pathlib.Path(root)
    v: list[str] = []
    qual = qualification_cells()
    plans, windows = manifest.get("plans"), manifest.get("windows")
    if not isinstance(plans, list) or not plans:
        return ["manifest has no plans"]
    if not isinstance(windows, list) or not windows:
        return ["manifest has no windows"]
    by_id = {}
    for p in plans:
        pid = p.get("experiment_id") or p.get("id") or "?"
        by_id[pid] = p
        missing = [k for k in REQUIRED_PLAN_FIELDS if k not in p]
        if missing:
            v.append(f"plan {pid}: missing {missing}")
        if p.get("memory") != MEMORY:
            v.append(f"plan {pid}: memory {p.get('memory')} is not {MEMORY}")
        spec = load_spec(p, root)
        if spec is None:
            v.append(f"plan {pid}: no spec to derive the required evidence from")
            continue
        steps = {c["id"]: c for c in spec.get("commands", [])}
        required = cp.required_evidence(spec)
        have = {r["command"] for r in required}
        if "required_evidence" in p and p["required_evidence"] != required:
            v.append(f"plan {pid}: required_evidence differs from campaign.required_evidence of its spec ({len(p['required_evidence'])} vs {len(required)})")
        gates = gate_cells(spec)
        held = [c for c in qual if c in steps]
        if held and not required:
            v.append(f"plan {pid}: holds qualification cells {held[:3]} but its required-evidence list is empty")
        for cid in held:
            if cid not in have:
                v.append(f"plan {pid}: qualification cell {cid} has no required FOXFIRE_MEASURE evidence (a bare command proves only that it exited)")
            if not any(cid in cells for cells in gates.values()):
                v.append(f"plan {pid}: qualification cell {cid} is named by no gate step (nothing validates its evidence)")
        for gid in gates:
            if gid not in have:
                v.append(f"plan {pid}: gate step {gid} has no required evidence of its own")
        if "estimate_s" in p and spec.get("commands"):
            want = sum(c["timeout_s"] for c in spec["commands"]) + 90
            if p["estimate_s"] != want:
                v.append(f"plan {pid}: estimate_s {p['estimate_s']} is not the sum of step timeouts + 90 s ({want})")
    caps = []
    for w in windows:
        miss = [k for k in REQUIRED_WINDOW_FIELDS if k not in w]
        if miss:
            v.append(f"window {w.get('index', '?')}: missing {miss}")
            continue
        caps.append(w["cap_s"])
        if w["cap_s"] > MAX_WINDOW_S:
            v.append(f"window {w['index']}: cap_s {w['cap_s']} exceeds {MAX_WINDOW_S} s")
        if w["restoration_reserve_s"] < RESERVE_MIN_S:
            v.append(f"window {w['index']}: restoration_reserve_s {w['restoration_reserve_s']} is below {RESERVE_MIN_S} s")
        if w["start_margin_s"] < MARGIN_MIN_S:
            v.append(f"window {w['index']}: start_margin_s {w['start_margin_s']} is below {MARGIN_MIN_S} s")
        adm = sum(float((by_id.get(pid) or {}).get("admission_total_s") or 0) for pid in w["plans"])
        for pid in w["plans"]:
            if pid not in by_id:
                v.append(f"window {w['index']}: plan {pid} is not in the manifest")
        slack = w["cap_s"] - adm - w["restoration_reserve_s"]
        if slack < w["start_margin_s"] or adm == 0:
            v.append(f"window {w['index']}: admission {adm:.0f} s + restoration reserve {w['restoration_reserve_s']} s needs {adm + w['restoration_reserve_s']:.0f} s of a {w['cap_s']} s window "
                     f"(slack {slack:.0f} s, start margin {w['start_margin_s']} s required)")
    if len(caps) == len(windows) and sum(caps) > COMBINED_CEILING_S:
        v.append(f"combined cap {sum(caps)} s exceeds the {COMBINED_CEILING_S} s planning ceiling")
    return v
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("manifest")
    c.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    v = check(json.loads(pathlib.Path(a.manifest).read_text()), a.root)
    for x in v:
        print("contract:", x)
    print(f"stage1_contracts: {len(v)} violation(s)")
    return 1 if v else 0
if __name__ == "__main__":
    sys.exit(main())
