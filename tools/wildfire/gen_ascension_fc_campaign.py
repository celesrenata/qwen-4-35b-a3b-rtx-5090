#!/usr/bin/env python3
"""FOXFIRE ASCENSION Part E: the FLIGHTCHECK follow-up plans as campaign.py specs with CPU identities (deterministic; CPU only; records no authorization, runs nothing).
  gen_ascension_fc_campaign.py [--check]
Plans (each its own window, run root `wf2fc-<gate>-r1`, cap = admission + 210 s restoration reserve + 30 s start margin rounded up to 100 s, never launched automatically):
  E-A3  wf2-e1a-prefill-32k-v3   the corrected 32K arm: the ten q/lat cells of FLIGHTCHECK E-A with retrieval prompts fitted by the actual Qwen4 encoder (32,679 and 32,684 tokens in a 40,960 context);
                                 the fifteen 32K bench/VRAM/summary cells are inherited from results/flightcheck-ea-r1 and not rerun
  E-B3  wf2-e1b-prefill-128k-v3  the separate 128K arm: five bench cells (nvfp4 KV, 131,072), their VRAM and summary steps, and five 128K retrieval quality cells (130,732 and 130,720 tokens)
Not prepared, by decision (recorded in identities-v3.json `decisions`):
  D1-A  the old-engine BF16 DFlash2 performance plan: redundant with PHOENIX (see DECISIONS); its dependencies are staged with provenance (wildfire2_gates.py stage-d1) and the precondition
        checks the host-frozen Plan C identity, so a later re-preparation needs no further staging repair
  B2    the old-engine NVFP4 trace: its configuration and matched control are derived from the measured A3 cells (B2_DERIVATION); recommended dropped (see DECISIONS)
Writes recipes/foxfire/wildfire/wildfire2/<plan id>.yaml, results/wildfire/wildfire2/flightcheck/ascension/frozen/<gate>-frozen-plans.json (host_frozen false) and
results/wildfire/wildfire2/flightcheck/ascension/identities-v3.json. The FLIGHTCHECK v2 files are history and are never rewritten: identities-v3.json lists every v2 plan whose bound inputs
changed since the base commit as stale_until_refrozen (four of them already executed: their evidence stands; the marker only forbids re-running the old frozen identity)."""
from __future__ import annotations
import argparse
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
import gen_flightcheck_campaign as fcc  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
import gen_wildfire2_e as ge  # noqa: E402
BASE_COMMIT = "58c8b84"
OUT_DIR = ROOT / "results" / "wildfire" / "wildfire2" / "flightcheck" / "ascension"
FROZEN_DIR = OUT_DIR / "frozen"
IDENTITIES = OUT_DIR / "identities-v3.json"
V2_IDENTITIES = "results/wildfire/wildfire2/flightcheck/identities-v2.json"
ORDER = ["E-A3", "E-B3"]
EXECUTED_V2 = {"wf2-a3-repro-config-v2": "7ecba9f352014f4dee99c13c4d461ddddf09008467c14f7ed1344f93eafa217a", "wf2-c-proposal-reconcile-v2": "ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e",
               "wf2-e1a-prefill-32k-v2": "c6f5cfafb10776185dc902bd56c494963db330d190e08b470efb5fe0cf6393f2", "wf2-b1-gridlock-traces-h-config-v2": "fee5145d6bb8c2119a5a662c883824967682034ae6e0c649b52dfebf0e363ef2"}
# B2 (E4): the measured A3 configuration (results/flightcheck-a3-r1/analysis/a3_verdict.json; docs/FLIGHTCHECK_RESULTS.md section 4) and its matched control. Only the KV precision differs.
A3_VERDICT = "results/flightcheck-a3-r1/analysis/a3_verdict.json"
A3_CELLS = {"problematic": "wf2a-g-up-nvfp416k-l1_2", "matched_control": "wf2a-g-up-fp1616k-l1_2", "also_collapses": "wf2a-g-up-nvfp48k-l1_2"}
def b2_derivation() -> dict:
    """B2 (E4): the measured A3 cells (engine UP 91d60ed1, --max-running 6, --prefill 256, --spec 0, levels 1 and 2) read from the A3 analysis; the matched control differs only in the KV precision."""
    v = json.loads((ROOT / A3_VERDICT).read_text())
    def cell(cid: str, kv: str, ctx: int) -> dict:
        t = v["output_tok_s_by_cell_level"][cid]
        return {"cell": cid, "kv": kv, "max_context": ctx, "max_running": 6, "prefill": 256, "spec": 0, "sessions": [1, 2], "r21": round(v["r21_by_cell"][cid], 3),
                "tok_s": {k: round(x, 1) for k, x in t.items()}, "kv_pool_gib_allocated_of_capacity": v["kv_pool_gib_allocated_of_capacity"][cid]}
    return {"source": f"{A3_VERDICT} (sha256 {sha_file(ROOT / A3_VERDICT)}), outcome {v['interpretation_outcome']}", "engine": "UP 91d60ed1 (the A3 engine)",
            "problematic": cell(A3_CELLS["problematic"], "nvfp4", 16384), "matched_control": cell(A3_CELLS["matched_control"], "fp16", 16384),
            "also_collapses": cell(A3_CELLS["also_collapses"], "nvfp4", 8192),
            "confound": "the KV pool differs (0.4 GiB nvfp4, 0.5 GiB fp16): recorded, not removed by a trace",
            "focus": ["packed versus solo verification", "scheduler eligibility", "target invocation counts", "runtime kernel families", "actual critical-path cost"],
            "excluded": "host-synchronization investigations (B1 recorded sync at 93 % of the analyzed interval as diagnostic_only, no removal recommended)"}
def decisions() -> dict:
    return {
    "D1-A": {"recommendation": "redundant: do not prepare the old-engine plan", "prepared": False,
             "why": ["D1-A measures BF16 DFlash2 against direct decode and MTP2 on UPW2, the FLIGHTCHECK engine that is not a promotion candidate; PHOENIX Stage 1 (host manifest 7909b9ea...) qualifies "
                     "the same representation on the candidate U7 engine: S1-02 (stored representation gate on R0D), S1-16 (DFlash2 output correctness), P-03 (stored BF16 DFlash2 decode) and M-09 "
                     "(DFlash2 allocations)",
                     "the useful baseline (BF16 DFlash2 diagnostic median 718.3 tok/s, peak 863.5) already exists; a matched DFlash2/MTP2/direct comparison belongs on the engine that passes Stage 1",
                     "the directive: do not pursue old-engine optimization merely because an experiment was previously planned"],
             "reopen_if": "PHOENIX Stage 1 fails S1-02 or S1-16 on U7 and the owner wants an old-engine BF16 DFlash2 performance baseline; the staged dependencies below then satisfy its precondition",
             "staging_repaired": "results/wildfire/wildfire2/flightcheck/ascension/d1a-stage (genuine verdict bytes, numerical-bf16.json bytes, provenance); host staging re-runs `wildfire2_gates.py stage-d1` "
                                 "against /var/lib/foxfire/runs/wf2fc-c-r1 in the consolidation step"},
    "B2": {"recommendation": "drop the old-engine trace", "prepared": False, "configuration": b2_derivation(),
           "why": ["the mechanism is established from source on the PHOENIX baseline a8c99e07: `kv_has_batch_kernels` (Q4/cli/kv_batch.hpp:10-12) is false for --kv nvfp4, so every served nvfp4 start sets "
                   "`turns` (Q4/serve/verify.cpp:181) and each slot decodes in its own solo window (docs/phoenix/IGNITION_GRIDLOCK_U7_PLAN.md section 1)",
                   "the PHOENIX GRIDLOCK U7 matrix covers the same axes on the candidate engine: KV {fp16, int8, nvfp4} x context {8192, 16384} x sessions {1, 2}, speculation off, --prefill 256, "
                   "--max-running 6, the agent_load conc workload, with the scheduler-event follow-up cell if a 2-session cell collapses",
                   "the NVFP4 batching candidates (#1445 primary recommendation, #1494, #1554) are qualified against exactly this collapse; a trace of the old UPGL engine would describe a path the "
                   "candidate replaces"],
           "reopen_if": "the U7 matrix does not reproduce the nvfp4 collapse while the old engine does (then the old-engine trace is the only evidence of the mechanism)", "authorized": False}}
def defs() -> dict[str, dict]:
    """gate -> {group, src, defn}: the two plans of the v3 cell document."""
    src = ge.doc("v3")
    assert not src["validation_errors"], src["validation_errors"]
    stop = ["a cell with less than 1,024 MiB free VRAM or an allocation failure drops the larger chunks of its context (dropped, never shrunk)"] + gwc.STOP_COMMON
    a = dict(gate="E-A3", id="wf2-e1a-prefill-32k-v3", cells=src["stages"]["E-A"]["cells"], mandatory=True, depends_on=[], h_gate="H-07",
             analog="H-07 long-prompt bench server (158.6 s of 798 s)",
             desc="Corrected 32K arm of the FLIGHTCHECK E-A prefill chunk sweep: the quality and latency cells only (chunks 256 control, 1024, 2048, 4096, 8192) on UPGL, R0, the v2 task server argv "
                  "(40,960 context), with the retrieval prompts fitted by the actual Qwen4 encoder. The 32K bench, VRAM and summary cells are inherited from the FLIGHTCHECK run.",
             control="chunk 256, same engine, server argv and tasks", stop=stop, acceptance=["see prefill_select.py gates: reserve (inherited), quality, P99 ratio 2.0"])
    b = dict(gate="E-B3", id="wf2-e1b-prefill-128k-v3", cells=src["stages"]["E-B"]["cells"], mandatory=False, depends_on=["PHOENIX Stage 1 W2/W3 reports (drop the bench sweep if U7 is the prefill path)"],
             h_gate="H-07", analog="H-07 128K bench server (158.6 s of 798 s; 128K prefill 38.1 s at chunk 256)",
             desc="The separate 128K arm: the chunk sweep at 128K (nvfp4 KV, --max-context 131072, chunks ascending) and a 128K retrieval quality cell per chunk on the bench server's argv.",
             control="chunk 256", stop=stop, acceptance=["as E-A; 128K retrieval graded per chunk"])
    return {"E-A3": dict(group="e", src=src, defn=a), "E-B3": dict(group="e", src=src, defn=b)}
def sha_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def git_blob(path: str) -> bytes | None:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None
def stale_v2() -> dict:
    """Every FLIGHTCHECK v2 plan (identities-v2.json, read from the base commit: history) whose bound input differs in this tree."""
    v2 = json.loads(git_blob(V2_IDENTITIES))
    out = {}
    for pid, p in sorted(v2["plans"].items()):
        changed = sorted(f for f, h in p["bound_inputs"].items() if not (ROOT / f).is_file() or sha_file(ROOT / f) != h)
        out[pid] = {"gate": p["gate"], "executed": pid in EXECUTED_V2, "host_plan_sha256_executed": EXECUTED_V2.get(pid), "changed_inputs": changed,
                    "status": ("superseded_by_v3" if pid == "wf2-e1a-prefill-32k-v2" else "stale_until_refrozen") if changed else "inputs_unchanged", "authorized": False,
                    "marker": "history: executed under its host-frozen identity; its evidence stands, the frozen identity is not re-runnable" if pid in EXECUTED_V2
                              else "do not use: not executed; " + ("not prepared again (decisions.D1-A)" if p["gate"] == "D1-A" else "re-freeze before any authorization")}
    return out
def build() -> tuple[dict[pathlib.Path, str], dict]:
    outs: dict[pathlib.Path, str] = {}
    plans: dict = {}
    for gate, d in defs().items():
        with fcc.patched(d["group"], gate, d["src"], d["defn"]):
            m = gwc.make_group(d["group"], write=False)
            cells = {c["id"]: c for c in d["src"]["cells"]}
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(d["defn"], cells), cells)
        assert len(m["plans"]) == 1 and m["preflight"], gate
        rec, win = m["plans"][0], m["windows"][0]
        text = (f"# FOXFIRE ASCENSION plan {rec['experiment_id']} ({gate}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/wildfire/gen_ascension_fc_campaign.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(text)
        assert cp.spec_canonical_sha256(reloaded) == rec["spec_sha256"], f"{gate}: the rebuilt spec differs from the manifest's"
        outs[ROOT / rec["spec_path"]] = text
        m["ascension"] = {"gate": gate, "order": ORDER.index(gate) + 1, "base_commit": BASE_COMMIT, "auto_launch": False, "inherited_32k": ge.INHERITED_32K if gate == "E-A3" else None,
                          "phoenix_elimination": ge.PHOENIX_ELIMINATION}
        outs[FROZEN_DIR / f"{gate.lower().replace('-', '')}-frozen-plans.json"] = json.dumps(m, indent=1, sort_keys=True) + "\n"
        te_ = rec["time_estimate"]
        plans[rec["experiment_id"]] = {
            "gate": gate, "order": ORDER.index(gate) + 1, "window": 1, "run_root": rec["run_root"], "spec_path": rec["spec_path"], "spec_sha256": rec["spec_sha256"],
            "plan_sha256_precomputed": rec["plan_sha256_precomputed"], "plan_sha256_host_frozen": None, "authorization_step": rec["authorization_step"], "steps": len(rec["steps"]),
            "admission_total_s": rec["admission_total_s"], "restoration_reserve_s": fcc.RESERVE_S, "cap_s": win["cap_s"], "absolute_outage_ceiling_s": win["cap_s"], "cap_rule": win["cap_basis"],
            "estimate_s": te_["estimate_s"], "estimate_basis": te_["estimate_basis"], "cell_est_sum_s": te_["cell_est_sum_s"], "engines": rec["also_uses_engines"],
            "bound_inputs": fcc.bound_inputs(reloaded), "bound_input_count": len(reloaded["inputs"]), "auto_launch": False, "depends_on": rec["depends_on"],
            "preflight_cells_checked": m["preflight"]["preflight"]["cells"]}
    ident = {"schema": "ascension-fc-frozen-identities-v1", "base_commit": BASE_COMMIT, "controller_sha256": sha_file(ROOT / "tools/wildfire/campaign.py"), "order": ORDER, "plans": plans,
             "totals": {"estimate_s": sum(p["estimate_s"] for p in plans.values()), "absolute_outage_ceiling_s": sum(p["cap_s"] for p in plans.values()),
                        "note": "each plan has its own window and its own single-use authorization; the sum is shown, not a combined window"},
             "decisions": decisions(), "flightcheck_v2_plans": stale_v2(),
             "note": "plan_sha256_precomputed is computed without the host inputs and is not an authorizable identity; the host freeze (campaign.py freeze on esnixi, consolidation step) binds plan_sha256."}
    outs[IDENTITIES] = json.dumps(ident, indent=1, sort_keys=True) + "\n"
    return outs, ident
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    outs, ident = build()
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        print("differs:", bad) if bad else print("ascension frozen outputs are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    for pid, p in ident["plans"].items():
        print(f"{p['order']} {p['gate']:5s} {pid} steps {p['steps']} cap {p['cap_s']} s admission {p['admission_total_s']} s estimate {p['estimate_s']} s plan {p['plan_sha256_precomputed'][:12]}")
    print(f"total estimate {ident['totals']['estimate_s']} s, absolute ceilings {ident['totals']['absolute_outage_ceiling_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())
