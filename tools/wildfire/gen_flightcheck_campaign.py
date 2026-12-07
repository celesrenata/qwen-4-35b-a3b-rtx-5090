#!/usr/bin/env python3
"""FOXFIRE FLIGHTCHECK: the five repaired plans as campaign.py specs with immutable identities (deterministic; CPU only; records no authorization, runs nothing).
  gen_flightcheck_campaign.py [--check]
Order of execution (directive section 10): 1 A3 configuration isolation, 2 corrected C, 3 corrected E-A, 4 corrected B1, 5 D1-A (held conditional: never launched automatically).
Writes recipes/foxfire/wildfire/wildfire2/<plan id>-v2 specs (one per plan), results/wildfire/wildfire2/flightcheck/frozen/<gate>-frozen-plans.json (the CPU manifest of each plan, host_frozen
false) and results/wildfire/wildfire2/flightcheck/identities-v2.json. It reuses gen_wildfire2_campaign (`make_group`: the same spec builder, preflight gate, admission arithmetic and cap rule as
the WILDFIRE II freeze) with the v2 cell data of the generators; the WILDFIRE II files under results/wildfire/wildfire2/frozen/ and the v1 recipes are never rewritten.
  - every plan has its own window, run root (`wf2fc-<gate>-r1`, never a WILDFIRE II run root) and cap: admission + the 210 s restoration reserve + the 30 s start margin, rounded up to 100 s;
  - the identity of a plan is its canonical spec sha256 and its precomputed plan sha256 over the bound inputs; the host freeze (`campaign.py freeze` on esnixi) adds the host-bound plan sha256;
  - bound inputs are the repository files the spec hashes (sha256 recorded in identities-v2.json): a change to one of them changes the host plan hash, and `--check` fails until the identities are
    regenerated and the plan is re-frozen;
  - D1-A requires a real Plan C v2 PROCEED (its first step refuses with exit 5 otherwise) and the BF16 numerical qualification; it consumes no old authorization; D2-A stays blocked;
  - `stale_until_refrozen`: every WILDFIRE II plan whose hashed repository input differs from the blob at the base commit. They are not authorized and not frozen here."""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import json
import pathlib
import subprocess
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import campaign as cp  # noqa: E402
import gen_campaign_f as gfc  # noqa: E402
import gen_wildfire2_a as ga  # noqa: E402
import gen_wildfire2_b as gb  # noqa: E402
import gen_wildfire2_c as gc  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
import gen_wildfire2_d as gd  # noqa: E402
import gen_wildfire2_e as ge  # noqa: E402
BASE_COMMIT = "484c1a0"
OUT_DIR = ROOT / "results" / "wildfire" / "wildfire2" / "flightcheck"
FROZEN_DIR = OUT_DIR / "frozen"
IDENTITIES = OUT_DIR / "identities-v2.json"
CONTROLLER_SHA256_PREFIX = "d37f3add"
RESERVE_S = 210
# Measured analogs of the WILDFIRE II execution (docs/WILDFIRE2_RESULTS.md section 2): A1 147 s for 3 cells, C 115 s for its 4 steps, E-A 90 s for ONE cell, B1 265 s for the cells it reached.
MEASURED_S = {"A1": 147, "C": 115, "E-A one cell": 90, "B1": 265}
# Measured-analog estimate of each repaired plan, from those figures: A3 = A1's 49 s per A1-sized cell x 3 cells + the 10 s geometry step; C = its measured 115 s + the verdict step (5 s);
# E-A = 5 cells x the measured 90 s of one cell. The plan's estimate is the larger of this and the admission/ratio estimate of the freeze rule (a conservative figure, never the smaller).
ANALOG_S = {"A3": 157, "C": 120, "E-A": 450}
ORDER = ["A3", "C", "E-A", "B1", "D1-A"]
REPLACED_V1 = {"wf2-a3-repro-config-v1", "wf2-c-proposal-reconcile-v1", "wf2-e1a-prefill-32k-v1", "wf2-b1-gridlock-traces-h-config-v1", "wf2-d1-dflash2-bf16-v1"}
def defs() -> dict[str, dict]:
    """gate -> {group, src (the v2 cell document), defn (the plan definition)}."""
    gd.set_revision("v2")
    try:
        d_doc = gd.doc("D1")
    finally:
        gd.set_revision("v1")                                  # module state of the D generator is only v2 while its document is built
    a_doc, b_doc, c_doc, e_doc = ga.doc("v2"), gb.doc("v2"), gc.doc("v2"), ge.doc("v2")
    a3 = next(d for d in gwc.plans_a() if d["gate"] == "A3")
    a3.update(id=ga.A3_PLAN_ID["v2"], cells=a_doc["stages"]["A3"]["cells"], depends_on=["wf2-a1-repro-c1-c2-v1 verdict (rule R1: M3 scales); executed"],
              desc="Configuration isolation of the Campaign G collapse: G x UP (original UP engine 91d60ed1, Campaign G workload) at concurrency 1 and 2 under NVFP4 KV / 8,192 context, FP16 KV / 16,384 context and a fresh NVFP4 / 16,384 "
                   "reproduction, everything else fixed (--max-running 6, --prefill 256, --spec 0). Compared with the A1 FP16/8K control and the historical Campaign G NVFP4/16K cell; records configured versus occupied context, "
                   "actual prompt lengths, KV allocation, active sequences and scheduler geometry.",
              control="the A1 FP16/8K control (M3) and the historical Campaign G NVFP4/16K cell are existing evidence; the fresh NVFP4/16K cell controls for drift since Campaign G",
              acceptance=["R21 thresholds unchanged (scales >= 1.30, collapses < 0.60, between = unresolved) and mean active decodes >= 0.95 x level at every level >= 2 burst",
                          "a3_geometry.py geometry.json: configured vs occupied context, prompt lengths, KV allocation, active sequences, scheduler geometry, R4 reading; NVFP4 is not declared defective when the evidence tracks batch geometry or context allocation; B2 is not authorized"])
    b1 = next(d for d in gwc.plans_b() if d["gate"] == "B1")
    b1.update(id=gb.B1_PLAN_ID["v2"], cells=b_doc["stages"]["B1"]["cells"],
              desc=b1["desc"] + " v2: every server runs in an owned process group and the next cell starts only when the previous server, its engine children and every owned descendant are gone; adds the speculation-off "
                                "instrumentation-disabled control (the instrumentation-enabled arm is kept), the one-to-two-session traces and the node-level kernel enumeration steps.")
    c = gwc.plans_c()[0]
    c.update(id=gc.PLAN_ID["v2"], cells=[x["id"] for x in c_doc["cells"]],
             desc="DFlash2 proposal reconciliation, corrected: the same two UPW2 server cells and three tasks as the WILDFIRE II Plan C; the reconciler reads each logical pass as a prefill sub-pass plus a decode sub-pass; the last "
                  "step writes the verdict. The original failed gate verdict is preserved and not edited.",
             acceptance=c_doc["gate"]["proceed_iff"] + ["wf2c-verdict writes `proceed` (naming this plan id) only when all of the above hold"])
    saved_d = gwc.SRC["d1"]
    gwc.SRC["d1"] = d_doc
    try:
        d1 = gwc.plans_d("d1")[0]
    finally:
        gwc.SRC["d1"] = saved_d
    d1.update(depends_on=[f"actual Plan C v2 PROCEED verdict file {gd.C_VERDICT_V2} naming {gc.PLAN_ID['v2']}", f"BF16 numerical qualification ({gd.PLANS['D1']['numerical']}) = proceed"])
    e1 = gwc.plans_e("v2")[0]
    return {"A3": dict(group="a", src=a_doc, defn=a3), "C": dict(group="c", src=c_doc, defn=c), "E-A": dict(group="e", src=e_doc, defn=e1),
            "B1": dict(group="b", src=b_doc, defn=b1), "D1-A": dict(group="d1", src=d_doc, defn=d1)}
@contextlib.contextmanager
def patched(g: str, gate: str, src: dict, defn: dict):
    """gen_wildfire2_campaign.make_group for ONE plan of the v2 data: its own campaign id and run root."""
    saved = (gwc.SRC[g], gwc.GROUPS[g], gwc.run_root)
    gwc.SRC[g] = src
    gwc.GROUPS[g] = dict(saved[1], campaign=f"foxfire-flightcheck-{gate.lower()}-v2", title=f"FLIGHTCHECK {gate}: {saved[1]['title']}", plans=lambda: [defn])
    gwc.run_root = lambda _g: f"{gwc.gcs.HOST_RUNS}/wf2fc-{gate.lower().replace('-', '')}-r1"
    try:
        yield
    finally:
        gwc.SRC[g], gwc.GROUPS[g], gwc.run_root = saved
def sha_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def bound_inputs(spec: dict) -> dict[str, str]:
    """repository-relative file inputs the spec hashes -> sha256 of the file in this tree"""
    out = {}
    for i in spec["inputs"]:
        if i["kind"] == "file" and not i["path"].startswith(("/", "$")) and (ROOT / i["path"]).is_file():
            out[i["path"]] = sha_file(ROOT / i["path"])
    return dict(sorted(out.items()))
def git_blob_sha(path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:{path}"], capture_output=True)
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None
def stale_list(replaced: set[str]) -> dict:
    """Every WILDFIRE II plan (v1 recipe) whose hashed repository inputs differ between the base commit and this tree."""
    out: dict = {}
    for f in sorted((ROOT / "recipes/foxfire/wildfire/wildfire2").glob("*-v1.yaml")):
        s = yaml.safe_load(f.read_text())
        changed = []
        for i in s["inputs"]:
            if i["kind"] != "file" or i["path"].startswith(("/", "$")) or not (ROOT / i["path"]).is_file():
                continue
            if git_blob_sha(i["path"]) != sha_file(ROOT / i["path"]):
                changed.append(i["path"])
        out[s["id"]] = {"status": "superseded_by_v2" if s["id"] in replaced else ("stale_until_refrozen" if changed else "inputs_unchanged"), "changed_inputs": sorted(changed),
                        "authorized": False, "frozen_here": False,
                        "marker": "do not use: " + ("replaced by its v2 plan" if s["id"] in replaced else ("a hashed input changed since the base commit; regenerate and re-freeze before any authorization" if changed else "not re-frozen by FLIGHTCHECK"))}
    return out
def build() -> tuple[dict[pathlib.Path, str], dict]:
    outs: dict[pathlib.Path, str] = {}
    plans: dict = {}
    for gate, d in defs().items():
        with patched(d["group"], gate, d["src"], d["defn"]):
            m = gwc.make_group(d["group"], write=False)
        assert len(m["plans"]) == 1 and m["preflight"], gate
        rec, win = m["plans"][0], m["windows"][0]
        spec_text = (f"# FOXFIRE FLIGHTCHECK plan {rec['experiment_id']} ({gate}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                     "# Generated by tools/wildfire/gen_flightcheck_campaign.py. Do not edit.\n")
        # the spec text is what make_group writes under write=True: rebuilt here with the same builder and dump
        with patched(d["group"], gate, d["src"], d["defn"]):
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(d["defn"], {c["id"]: c for c in d["src"]["cells"]}), {c["id"]: c for c in d["src"]["cells"]})
        text = spec_text + yaml.safe_dump(s, sort_keys=False, width=200)
        reloaded = yaml.safe_load(text)
        assert cp.spec_canonical_sha256(reloaded) == rec["spec_sha256"], f"{gate}: the rebuilt spec differs from the manifest's"
        outs[ROOT / rec["spec_path"]] = text
        m["flightcheck"] = {"gate": gate, "order": ORDER.index(gate) + 1, "base_commit": BASE_COMMIT, "conditional": gate == "D1-A", "auto_launch": False,
                            "blocked": ["D2-A (needs an independent NVFP4 numerical qualification)"] if gate == "D1-A" else []}
        outs[FROZEN_DIR / f"{gate.lower().replace('-', '')}-frozen-plans.json"] = json.dumps(m, indent=1, sort_keys=True) + "\n"
        te = rec["time_estimate"]
        plans[rec["experiment_id"]] = {
            "gate": gate, "order": ORDER.index(gate) + 1, "window": 1, "run_root": rec["run_root"], "spec_path": rec["spec_path"], "spec_sha256": rec["spec_sha256"],
            "plan_sha256_precomputed": rec["plan_sha256_precomputed"], "plan_sha256_host_frozen": None, "authorization_step": rec["authorization_step"],
            "steps": len(rec["steps"]), "admission_total_s": rec["admission_total_s"], "restoration_reserve_s": RESERVE_S, "cap_s": win["cap_s"], "absolute_outage_ceiling_s": win["cap_s"],
            "cap_rule": win["cap_basis"], "estimate_basis": te["estimate_basis"] + (" (max with the measured analog)" if gate in ANALOG_S else ""), "estimate_s": max(te["estimate_s"], ANALOG_S.get(gate, 0)),
            "freeze_rule_estimate_s": te["estimate_s"], "measured_analog_estimate_s": ANALOG_S.get(gate), "cell_est_sum_s": te["cell_est_sum_s"], "expected_s_manifest_rule": te["expected_s_manifest_rule"],
            "engines": rec["also_uses_engines"], "bound_inputs": bound_inputs(reloaded), "bound_input_count": len(reloaded["inputs"]),
            "conditional": gate == "D1-A", "auto_launch": False, "depends_on": rec["depends_on"],
            "preflight_cells_checked": m["preflight"]["preflight"]["cells"]}
    cap_sum = sum(p["cap_s"] for p in plans.values())
    est_sum = sum(p["estimate_s"] for p in plans.values())
    ident = {"schema": "flightcheck-frozen-identities-v1", "base_commit": BASE_COMMIT, "controller": "tools/wildfire/campaign.py unchanged (sha256 prefix " + CONTROLLER_SHA256_PREFIX + ")",
             "controller_sha256": sha_file(ROOT / "tools/wildfire/campaign.py"), "order": ORDER, "plans": plans,
             "totals": {"estimate_s": est_sum, "absolute_outage_ceiling_s": cap_sum, "note": "each plan has its own window and its own single-use authorization; the sum is shown, not a combined window"},
             "measured_analogs_s": MEASURED_S,
             "blocked": {"D2-A": "stays blocked until an independent NVFP4 numerical qualification exists; not regenerated, not frozen"},
             "not_authorized": {"B2": "A3's report records only whether B2's problematic-configuration trace is justified", "held plans": "A2, B2, B3, E-B, E-C, E2, D1-D3, D2-A, D2-D3"},
             "stale_until_refrozen": stale_list(REPLACED_V1),
             "note": "plan_sha256_precomputed is computed without reading the host inputs and is not an authorizable identity; the host-frozen plan_sha256 is bound at staging. Re-freeze any plan whose bound input or archive identity changes."}
    outs[IDENTITIES] = json.dumps(ident, indent=1, sort_keys=True) + "\n"
    return outs, ident
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    outs, ident = build()
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        print("differs:", bad) if bad else print("flightcheck frozen outputs are current")
        return 1 if bad else 0
    FROZEN_DIR.mkdir(parents=True, exist_ok=True)
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    for pid, p in ident["plans"].items():
        print(f"{p['order']} {p['gate']:5s} {pid} cap {p['cap_s']} s admission {p['admission_total_s']} s estimate {p['estimate_s']} s ({p['estimate_basis']}) plan {p['plan_sha256_precomputed'][:12]}")
    print(f"total estimate {ident['totals']['estimate_s']} s, absolute ceilings {ident['totals']['absolute_outage_ceiling_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())
