#!/usr/bin/env python3
"""PHOENIX Stage 1 REFORGE: the Stage 1 plans as campaign.py specs with immutable identities, built through the certified FLIGHTCHECK generator path (deterministic; CPU only;
records no authorization, runs nothing).
  gen_stage1_reforge.py [--check | --partition-report]
This module describes experimental intent (tools/phoenix/stage1_cells.py: cells, layers, gates) and registers the accepted UP07-R0D engine as engine key U7 for the duration of a build,
exactly as gen_flightcheck_campaign.patched() registers a plan. Everything else is certified code, unmodified: gen_wildfire2_campaign.make_group (spec builder, cli_conformance preflight gate,
admission arithmetic via gen_campaign_f.admission_of, cap_for, manifest assembly), campaign.required_evidence, gen_campaign_f.cell_step (baseline_harness wrapper, FOXFIRE_MEASURE).
Nothing is hand-written: estimate_s, admission_total_s, cap_s, required_evidence and memory come from that code.
Windows: contiguous slices of the topological order (cells, then the gate step of each layer), cut only after a gate step. --partition-report searches every set of cuts for 2, 3 and 4 windows
with the real step lists and prints admission, cap and slack per candidate; the selected partition is the feasible one (each cap <= 7,200 s, sum(cap) <= 17,200 s, and for 3 windows each cap within the owner-approved 6,500/4,900/5,700 s) with the smallest cap spread,
ties to the lowest sum. If no partition is feasible, the report states the minimum required budget and nothing is generated.
Writes recipes/foxfire/phoenix/phoenix-stage1-w<N>-v6.yaml, results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans.json (host_frozen false) and results/phoenix/reforge/identities-v3.json."""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import itertools
import json
import pathlib
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import gen_campaign_f as gfc  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
import preflight  # noqa: E402
import stage1_cells as sc  # noqa: E402
CAMPAIGN_ID = "foxfire-phoenix-stage1-v6"
OUT_DIR = ROOT / "results" / "phoenix" / "reforge"
FROZEN = OUT_DIR / "frozen" / "phoenix-stage1-frozen-plans.json"
IDENTITIES = OUT_DIR / "identities-v3.json"
RECIPES = ROOT / "recipes" / "foxfire" / "phoenix"
MAX_WINDOW_S, COMBINED_CEILING_S, WINDOWS_APPROVED = 7200, 17200, 4
RESERVE_S, START_MARGIN_MIN_S = 210, 30
APPROVED_3_WINDOW_CAPS_S = (6500, 4900, 5700)
FIRST_WINDOW = 3                 # v6 is W3 (P cells, UNQUALIFIED, owner exception): W1 ran as phoenix-stage1-w1-v4, the W1 remainder + W2 as phoenix-stage1-w2-v5
N_WINDOWS = 1   # execute-directive decision 1: the three consecutive windows the owner approved; a 3-window partition must fit each one
def plan_id(n: int) -> str:
    return f"phoenix-stage1-w{n}-v6"
def run_root(n: int) -> str:
    return f"{gcs.HOST_RUNS}/phoenix-s1-w{n}-r6"
def sha_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def closure_sha() -> str:
    return sha_file(ROOT / sc.CLOSURE_MANIFEST)
@contextlib.contextmanager
def registered():
    """Engine key U7, the memory limits and the U7 host variables, for the duration of a build (module state restored afterwards)."""
    manifest = ROOT / sc.CLOSURE_MANIFEST
    if not manifest.is_file():
        raise SystemExit(f"{sc.CLOSURE_MANIFEST} is absent: the accepted B6 engine closure export is required; the generator does not fabricate one")
    saved = (dict(gfc.IDENT["engines"]), dict(gfc.SUFFIX), dict(gfc.CLOSURE), dict(gfc.LABEL), dict(gwc.HOST_VARS), dict(gcs.MEMORY), gcs.MEMORY)
    sfx = "_U7"
    gfc.IDENT["engines"]["U7"] = {"bin_sha256": sc.ENGINE_SHA256, "store_path": sc.ENGINE_STORE, "closure_manifest": sc.CLOSURE_MANIFEST, "closure_manifest_sha256": closure_sha(),
                                  "cli_table": "results/wildfire/cli-options/engine-U7.json", "upstream": "a8c99e072946458da9744423202cb2d3795cefa9"}
    gfc.SUFFIX["U7"], gfc.CLOSURE["U7"] = sfx, sc.CLOSURE_MANIFEST
    gfc.LABEL["U7"] = "UP07-R0D (upstream a8c99e07 + series.up07-r0d), CUDA 13.3, B6 rebuild"
    gwc.HOST_VARS.update({f"FOXFIRE_ENGINE_BIN{sfx}": sc.ENGINE_STORE + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{sfx}": sc.ENGINE_STORE,
                          f"FOXFIRE_CLOSURE_MANIFEST{sfx}": f"{gcs.HOST_REPO}/{sc.CLOSURE_MANIFEST}"})
    gcs.MEMORY = {"host_mib_max": sc.HOST_MIB_MAX, "gpu_mib_max": sc.GPU_MIB_MAX}
    try:
        yield
    finally:
        gfc.IDENT["engines"].clear(); gfc.IDENT["engines"].update(saved[0])
        for d, s in ((gfc.SUFFIX, saved[1]), (gfc.CLOSURE, saved[2]), (gfc.LABEL, saved[3]), (gwc.HOST_VARS, saved[4])):
            d.clear(); d.update(s)
        gcs.MEMORY = saved[6]
def window_items(items: list[tuple[str, str]], n: int, prior: list[tuple[str, str]]) -> tuple[list[dict], dict[str, dict]]:
    """(the ordered cell ids of window n with their o2 cells). Steps: pre-wN, then the slice."""
    cells = sc.all_cells()
    pid = plan_id(n)
    pre = sc.pre_cell(n, pid, [r["run_root"] for r in sc.PRIOR_RUNS], sc.prior_requires(), [r["plan_id"] for r in sc.PRIOR_RUNS])
    body = [cells[v] if k == "cell" else sc.gate_cell(v, pid) for k, v in items]
    allc = [pre] + body
    return allc, {c["id"]: c for c in allc}
def defn_of(n: int, allc: list[dict], items: list[tuple[str, str]]) -> dict:
    launching = [v for k, v in items if k == "cell" and not v.endswith("-repr")]
    gates = [f"gate-{v}" for k, v in items if k == "gate"]
    return dict(gate=f"W{n}", id=plan_id(n), cells=[c["id"] for c in allc], mandatory=True,
                depends_on=[] if n == 1 else [f"pre-w{n} (first step): every earlier window's gate verdicts exist and none is fail; runtime GPU capacity total - 1,024 >= 31,583 MiB"],
                h_gate="H-04", est_basis="cells", analog="Stage 1 step timeouts are hypotheses (no U7 measurement exists); admission uses the full timeouts",
                desc=f"PHOENIX Stage 1 window {n}: U7 (UP07-R0D, bin 8ca94396) cells {', '.join(launching)}; gate steps {', '.join(gates)} validate each layer before the next starts.",
                control="the numerical control flags of the plan (chunk 256, fp16 KV, --spec 2) and the arms named in each cell",
                stop=gwc.STOP_COMMON, acceptance=[f"every gate step exits 0 ({', '.join(gates)}); per-cell thresholds are read from results/phoenix/ignition/stage1-plan.json"])
@contextlib.contextmanager
def patched(n: int, src: dict, defn: dict):
    saved = (gwc.SRC["a"], gwc.GROUPS["a"], gwc.run_root)
    gwc.SRC["a"] = src
    gwc.GROUPS["a"] = dict(saved[1], campaign=CAMPAIGN_ID, title=f"PHOENIX Stage 1 REFORGE window {n}", plans=lambda: [defn], engines=["U7"], packs=["R0", "R0D"])
    gwc.run_root = lambda _g: run_root(n)
    try:
        yield
    finally:
        gwc.SRC["a"], gwc.GROUPS["a"], gwc.run_root = saved
_SLICE: dict = {}
def slice_spec(items: list[tuple[str, str]], lo: int, hi: int, n: int) -> tuple[dict, dict]:
    """(spec, defn) of items[lo:hi] as window n, built with the certified spec builder (cached)."""
    key = (lo, hi, n)
    if key not in _SLICE:
        allc, byid = window_items(items[lo:hi], n, items[:lo])
        defn = defn_of(n, allc, items[lo:hi])
        with patched(n, {"cells": allc}, defn):
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(defn, byid), byid)
        _SLICE[key] = (s, defn)
    return _SLICE[key]
def cuts_available(items: list[tuple[str, str]]) -> list[int]:
    return [i + 1 for i, (k, _) in enumerate(items) if k == "gate"][:-1]
def evaluate(items: list[tuple[str, str]], cuts: tuple[int, ...]) -> dict:
    bounds = [0, *cuts, len(items)]
    rows, ok = [], True
    for n, (lo, hi) in enumerate(zip(bounds, bounds[1:]), FIRST_WINDOW):
        s, _ = slice_spec(items, lo, hi, n)
        est, adm, ports = gfc.admission_of(s)
        need = adm + gfc.reserve_s()
        try:
            cap = gwc.cap_for(adm)
        except ValueError:
            cap, ok = None, False
        rows.append({"window": n, "first": items[lo][1], "last": items[hi - 1][1], "steps": len(s["commands"]), "timeout_sum_s": sum(c["timeout_s"] for c in s["commands"]), "estimate_s": est,
                     "admission_s": adm, "need_s": need, "cap_s": cap, "slack_s": None if cap is None else round(cap - need, 1), "layers": [v for k, v in items[lo:hi] if k == "gate"]})
    caps = [r["cap_s"] for r in rows]
    total = None if None in caps else sum(caps)
    within_approved = ok and all(c <= APPROVED_3_WINDOW_CAPS_S[r["window"] - 1] for c, r in zip(caps, rows))
    feasible = ok and total <= COMBINED_CEILING_S and within_approved
    return {"cuts": list(cuts), "windows": rows, "sum_cap_s": total, "spread_s": None if not ok else max(caps) - min(caps), "feasible": feasible, "within_approved_caps": within_approved,
            "minimum_required_budget_s": sum(r["need_s"] for r in rows)}
def search(items: list[tuple[str, str]], n_windows: int) -> list[dict]:
    return [evaluate(items, c) for c in itertools.combinations(cuts_available(items), n_windows - 1)]
def best(cands: list[dict]) -> dict | None:
    f = [c for c in cands if c["feasible"]]
    return min(f, key=lambda c: (c["spread_s"], c["sum_cap_s"], c["cuts"])) if f else None
def report(items: list[tuple[str, str]]) -> tuple[dict, int]:
    result = {}
    lines = []
    for n in (N_WINDOWS,):
        cands = search(items, n)
        b = best(cands)
        feas = [c for c in cands if c["feasible"]]
        min_need = min((c["minimum_required_budget_s"] for c in cands), default=None)
        min_caps = min((c["sum_cap_s"] for c in cands if c["sum_cap_s"] is not None), default=None)
        result[n] = {"candidates": len(cands), "feasible": len(feas), "best": b, "min_sum_need_s": min_need, "min_sum_cap_s": min_caps}
        lines.append(f"{n} windows: {len(cands)} candidate cut sets, {len(feas)} feasible (each cap <= {MAX_WINDOW_S} s, combined <= {COMBINED_CEILING_S} s{', caps within the approved ' + str(APPROVED_3_WINDOW_CAPS_S) if n == 3 else ''}); lowest combined need {min_need} s, lowest combined cap {min_caps} s")
        shown = sorted([c for c in cands if c["sum_cap_s"] is not None], key=lambda c: (c["sum_cap_s"], c["spread_s"]))[:3] if not b else [b]
        for c in shown:
            lines.append(f"  {'SELECTED' if c is b else 'candidate'} cuts after item {c['cuts']}: combined cap {c['sum_cap_s']} s, spread {c['spread_s']} s, feasible {c['feasible']}")
            for r in c["windows"]:
                lines.append(f"    W{r['window']} {r['first']}..{r['last']} steps {r['steps']} timeouts {r['timeout_sum_s']} s estimate {r['estimate_s']} s admission {r['admission_s']} s "
                             f"+ reserve/margin {r['need_s'] - r['admission_s']} s = {r['need_s']} s -> cap {r['cap_s']} s slack {r['slack_s']} s")
    chosen = result[N_WINDOWS]["best"] or None
    print("\n".join(lines))
    if chosen:
        print(f"SELECTED: {N_WINDOWS} window(s) from slot {FIRST_WINDOW}, caps {[r['cap_s'] for r in chosen['windows']]}, combined {chosen['sum_cap_s']} s (ceiling {COMBINED_CEILING_S} s)")
        return result, 0
    n = result[N_WINDOWS]
    print(f"NO FEASIBLE 3-WINDOW PARTITION: lowest combined cap {n['min_sum_cap_s']} s, lowest combined need {n['min_sum_need_s']} s (window need = admission + 210 s reserve + 30 s margin) "
          f"against the ceiling {COMBINED_CEILING_S} s; no timeout was shortened and no gate dropped")
    return result, 1
def build(selected: dict, items: list[tuple[str, str]]) -> tuple[dict[pathlib.Path, str], dict]:
    bounds = [0, *selected["cuts"], len(items)]
    outs: dict[pathlib.Path, str] = {}
    manifests, plans = [], {}
    for n, (lo, hi) in enumerate(zip(bounds, bounds[1:]), FIRST_WINDOW):
        allc, byid = window_items(items[lo:hi], n, items[:lo])
        defn = defn_of(n, allc, items[lo:hi])
        with patched(n, {"cells": allc}, defn):
            m = gwc.make_group("a", write=False)
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(defn, byid), byid)
        assert len(m["plans"]) == 1 and m["preflight"], n
        rec, win = m["plans"][0], m["windows"][0]
        text = (f"# FOXFIRE PHOENIX Stage 1 REFORGE plan {rec['experiment_id']} (window {n}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/phoenix/gen_stage1_reforge.py through the certified generator. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        assert cp.spec_canonical_sha256(yaml.safe_load(text)) == rec["spec_sha256"], f"window {n}: the rebuilt spec differs from the manifest's"
        rec["spec_path"] = f"recipes/foxfire/phoenix/{rec['experiment_id']}.yaml"
        outs[ROOT / rec["spec_path"]] = text
        rec.update(order=n, window=n, gate=f"W{n}", feat="FOXFIRE-PHOENIX-STAGE1")
        win.update(index=n, gates=[f"W{n}"])
        launching = [v for k, v in items[lo:hi] if k == "cell" and not v.endswith("-repr")]
        assert win["cap_s"] - rec["admission_total_s"] - RESERVE_S >= START_MARGIN_MIN_S and win["cap_s"] <= MAX_WINDOW_S, f"window {n}: admission/cap rule"
        m["phoenix"] = {"window": n, "launching_cells": launching, "gate_steps": [f"gate-{v}" for k, v in items[lo:hi] if k == "gate"], "first_step": f"pre-w{n}"}
        manifests.append(m)
        plans[rec["experiment_id"]] = {"window": n, "run_root": rec["run_root"], "spec_path": rec["spec_path"], "spec_sha256": rec["spec_sha256"], "plan_sha256_precomputed": rec["plan_sha256_precomputed"],
                                       "plan_sha256_host_frozen": None, "authorization_step": rec["authorization_step"], "steps": len(rec["steps"]), "estimate_s": rec["estimate_s"],
                                       "admission_total_s": rec["admission_total_s"], "restoration_reserve_s": RESERVE_S, "start_margin_s": win["start_margin_s"], "cap_s": win["cap_s"],
                                       "launching_cells": launching, "gate_steps": m["phoenix"]["gate_steps"], "required_evidence": len(rec["required_evidence"]), "memory": rec["memory"],
                                       "bound_input_count": len(yaml.safe_load(text)["inputs"])}
    top = dict(manifests[0])
    top.update(campaign_id=CAMPAIGN_ID, title="PHOENIX Stage 1 REFORGE: UP07-R0D qualification, regenerated through the certified FLIGHTCHECK generator", plans=[m["plans"][0] for m in manifests],
               windows=[m["windows"][0] for m in manifests])
    top["cap"] = {"default_s": MAX_WINDOW_S, "used_s": max(w["cap_s"] for w in top["windows"]), "combined_ceiling_s": COMBINED_CEILING_S, "combined_cap_s": sum(w["cap_s"] for w in top["windows"]),
                  "owner_may_change": False, "basis": "one plan per window; each cap_s explicit, validated against MAX_WINDOW 7,200 s; the sum stays within the 17,200 s combined planning ceiling"}
    top["preflight"] = {"windows": [m["preflight"] for m in manifests], "manifest_errors": preflight.check_manifest(top)}
    assert not top["preflight"]["manifest_errors"], top["preflight"]["manifest_errors"]
    top["phoenix"] = {"windows": [m["phoenix"] for m in manifests], "engine": {"key": "U7", "bin_sha256": sc.ENGINE_SHA256, "store_path": sc.ENGINE_STORE, "closure_manifest": sc.CLOSURE_MANIFEST,
                      "closure_manifest_sha256": closure_sha()}, "blocked": {k: {"status": "blocked", "executed": False, "reason": v} for k, v in sc.BLOCKED.items()},
                      "blocked_gates": {k: {"status": "blocked", "executed": True, "verdict": "recorded at best", "reason": v} for k, v in sc.BLOCKED_GATES.items()}, "cell_notes": sc.mode_notes(),
                      "blocked_proposal_evidence": {k: {"status": "blocked", "executed": True, "gating": "loaded representation only", "diagnostic": "draft-log per-window accept counts", "reason": v}
                                                    for k, v in sc.BLOCKED_PROPOSAL_EVIDENCE.items()},
                      "dependency_failed": {k: {"status": "dependency_failed", "executed": False, "reason": v} for k, v in sc._dependency_failed().items()},
                      "prior_runs": sc.PRIOR_RUNS, "required_by_pre": sc.prior_requires(), "prior_failed": sc.PRIOR_FAILED,
                      "unqualified": {c: {"status": "UNQUALIFIED", "owner_exception": sc.OWNER_EXCEPTION, "doc": sc.OWNER_EXCEPTION_DOC} for c in sc.UNQUALIFIED_RUN},
                      "diagnostic_only": {c: {"for": "S1-09", "chunk": v, "forced_ids": sc.DX_IDS, "score_from": sc.DX_SCORE_FROM, "divergence_index": sc.DX_DIVERGE_AT} for c, v in sc.DX_CELLS.items()},
                      "failure_tolerance": "gate steps --record-only; every launching step under stage1_validate.py guard (skips on a not-passed in-plan dependency, kills at step timeout - 15 s, exit 0); gate-final exits 1 on any fail",

                      "supersedes_v5": {"campaign_id": "foxfire-phoenix-stage1-v5", "host_manifest_sha256": "81e47bb769cfe7806779926ee17d00500d0e22678828276c1500da44aa154ef5", "status": "ran (W2 v5, r5); non-executable"},
                      "supersedes_v4": {"campaign_id": "foxfire-phoenix-stage1-v4", "host_manifest_sha256": "362374b690ceaafb6dca5524bf4f0778bc5f029803413defc2a4da0eafd90c9a", "status": "superseded, non-executable",
                                        "why": "W1 v4 ran (r4); v5 runs its remainder and W2 failure-tolerantly"},
                      "supersedes_v3": {"campaign_id": "foxfire-phoenix-stage1-v3", "host_manifest_sha256": "1bc91dd9ce5e1911b8222e49e368970b39be4b30b811305de5cf6330b3683e2d", "status": "superseded, non-executable",
                                        "why": "W1 v3 stopped at gate-L1: S1-04 cut_behaviour has no cut= evidence in the U7 generate path; that gate is now blocked (BLOCKED_GATES), its prompt-id half still gates"},
                      "supersedes": {"campaign_id": "foxfire-phoenix-stage1-v2", "host_manifest_sha256": "4a2492d623b6025568551dd46031543a97b081f40c0fe921849ab3c901d7b33a", "status": "superseded, non-executable",
                                     "why": "W1 attempt 2 stopped at S1-02-repr (proposal-log evidence absent in serve mode) before L1..L3; DFlash2 cells moved to their own layers"},
                      "observation_rows": {k: f"gate-{v}" for k, v in sorted(sc.OBSERVATION_LAYER.items())}, "reading_choices": sc.READING, "partition": {k: v for k, v in selected.items() if k != "windows"} | {"table": selected["windows"]}}
    outs[FROZEN] = json.dumps(top, indent=1, sort_keys=True) + "\n"
    ident = {"schema": "phoenix-stage1-reforge-identities-v3", "campaign_id": CAMPAIGN_ID, "controller_sha256": sha_file(ROOT / "tools/wildfire/campaign.py"),
             "engine": {"key": "U7", "bin_sha256": sc.ENGINE_SHA256, "store_path": sc.ENGINE_STORE, "upstream": "a8c99e072946458da9744423202cb2d3795cefa9", "closure_manifest": sc.CLOSURE_MANIFEST,
                        "closure_manifest_sha256": closure_sha(), "cli_table_sha256": sha_file(ROOT / "results/wildfire/cli-options/engine-U7.json")},
             "packs": {"R0": {"var": "FOXFIRE_PACK", "sha256_prefix": sc.PACK_SHA_PREFIX["R0"]}, "R0D": {"var": "FOXFIRE_PACK_DFLASH2", "sha256_prefix": sc.PACK_SHA_PREFIX["R0D"]}},
             "stage1_plan": {"path": "results/phoenix/ignition/stage1-plan.json", "sha256": sha_file(sc.PLAN_FILE)}, "plans": plans,
             "totals": {"windows": len(plans), "launching_cells": sum(len(p["launching_cells"]) for p in plans.values()), "estimate_s": sum(p["estimate_s"] for p in plans.values()),
                        "absolute_outage_ceiling_s": sum(p["cap_s"] for p in plans.values()), "combined_ceiling_s": COMBINED_CEILING_S},
             "note": "plan_sha256_precomputed is computed without reading the host inputs and is not an authorizable identity; the host-frozen plan_sha256 is bound at staging."}
    outs[IDENTITIES] = json.dumps(ident, indent=1, sort_keys=True) + "\n"
    for rel, text in sc.derived_ids().items():
        outs[ROOT / rel] = text
    return outs, ident
def selected_partition(items: list[tuple[str, str]]) -> dict:
    b = best(search(items, N_WINDOWS))
    if b is None:
        raise SystemExit(f"no feasible {N_WINDOWS}-window partition: run --partition-report for the admission table and the minimum required budget")
    return b
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--partition-report", action="store_true")
    a = ap.parse_args(argv)
    items = sc.items()
    for rel, text in sc.derived_ids().items():                 # deterministic derived workload files the cells name (leading ids of an existing ids file)
        p = ROOT / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    with registered():
        if a.partition_report:
            return report(items)[1]
        outs, ident = build(selected_partition(items), items)
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        print("differs:", bad) if bad else print("phoenix stage1 reforge outputs are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    for pid, p in ident["plans"].items():
        print(f"{p['window']} {pid} cap {p['cap_s']} s admission {p['admission_total_s']} s estimate {p['estimate_s']} s steps {p['steps']} cells {len(p['launching_cells'])} plan {p['plan_sha256_precomputed'][:12]}")
    print(f"combined cap {ident['totals']['absolute_outage_ceiling_s']} s (ceiling {COMBINED_CEILING_S} s)")
    return 0
if __name__ == "__main__":
    sys.exit(main())
