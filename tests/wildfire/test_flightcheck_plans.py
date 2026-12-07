"""FOXFIRE FLIGHTCHECK part 3: the five repaired plans (A3, C, E-A, B1, D1-A), their generators, identities and the analysis tools they added. CPU only; nothing here starts an engine."""
import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import a3_geometry as ag  # noqa: E402
import gen_flightcheck_campaign as fcc  # noqa: E402
import gen_wildfire2_a as ga  # noqa: E402
import gen_wildfire2_b as gb  # noqa: E402
import gen_wildfire2_c as gc  # noqa: E402
import gen_wildfire2_d as gd  # noqa: E402
import gen_wildfire2_e as ge  # noqa: E402
import wildfire2_gates as w2g  # noqa: E402

IDENT = json.loads((ROOT / "results/wildfire/wildfire2/flightcheck/identities-v2.json").read_text())


def cells(doc):
    return {c["id"]: c for c in doc["cells"]}


# ---------------------------------------------------------------------------------------------------------------------------------- generators: v1 stays the frozen data, v2 is committed and current
@pytest.mark.parametrize("mod,args", [(ga, []), (gb, []), (gc, []), (gd, []), (ga, ["--revision", "v2"]), (gb, ["--revision", "v2"]), (gc, ["--revision", "v2"]), (gd, ["--revision", "v2"]), (ge, ["--revision", "v2"])])
def test_generator_check_passes(mod, args):
    assert mod.main(args + ["--check"]) == 0


HISTORY_COMMIT = "58c8b84"          # main at the start of ASCENSION Part E: the FLIGHTCHECK v2 frozen files as executed (A3, C, E-A, B1) are history from here on
def _blob(path: str) -> bytes:
    import subprocess
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{HISTORY_COMMIT}:{path}"], check=True, capture_output=True).stdout
def test_freeze_generator_outputs_are_history_and_the_v2_ea_plan_no_longer_passes_preflight():
    """ASCENSION E2: the v2 outputs are not regenerated (four of the five plans ran under them); rebuilding them now stops at the repaired preflight, which refuses the E-A q/lat cells' 64.8K prompts."""
    for rel in ["results/wildfire/wildfire2/flightcheck/identities-v2.json"] + [f"results/wildfire/wildfire2/flightcheck/frozen/{g}-frozen-plans.json" for g in ("a3", "c", "ea", "b1", "d1a")]:
        assert (ROOT / rel).read_bytes() == _blob(rel), f"{rel} was rewritten: FLIGHTCHECK v2 identities are history"
    import cli_conformance as cc
    with pytest.raises(cc.ConformanceError, match=r"wf2e-lat-c256-upgl: rt-32k-d25: over context: 64781 prompt tokens"):
        fcc.build()


def test_d_generator_revision_is_reset_after_the_freeze_generator_ran():
    fcc.defs()
    assert gd.REV == "v1" and gd.pid("D1") == "wf2-d1-dflash2-bf16-v1"


# ---------------------------------------------------------------------------------------------------------------------------------- A3
def test_a3_has_the_two_splits_and_the_fresh_reproduction_and_nothing_else_varies():
    d = ga.doc("v2")
    a3 = [c for c in d["cells"] if c.get("stage") == "A3" and c["mode"] == "serve"]
    assert [c["id"] for c in a3] == ["wf2a-g-up-nvfp48k-l1_2", "wf2a-g-up-fp1616k-l1_2", "wf2a-g-up-nvfp416k-l1_2"]
    assert [(c["kv"], c["workload"]["max_context"]) for c in a3] == [("nvfp4", 8192), ("fp16", 16384), ("nvfp4", 16384)]

    def server(c):
        a = c["argv"]
        sv = a[a.index("--") + 1:]
        return [x for i, x in enumerate(sv) if not (i and sv[i - 1] in ("--kv", "--max-context"))]
    assert len({json.dumps(server(c)) for c in a3}) == 1, "engine binary, --spec, --prefill, --max-running and reserve are identical in the three cells"
    assert all(c["engine_key"] == "UP" and c["workload"]["pattern"] == "decode" and c["workload"]["levels"] == [1, 2] and c["workload"]["repeats"] == 3 for c in a3)
    assert all(c["env"] == {} for c in a3)
    assert all("a3" in c for c in a3), "every A3 cell declares the fields it records (configured, occupied, active sequences, scheduler geometry)"


def test_a3_v1_data_is_untouched_and_a1_a2_are_identical_in_v2():
    v1, v2 = ga.doc("v1"), ga.doc("v2")
    assert [c["id"] for c in v1["cells"] if c.get("stage") == "A3"] == ["wf2a-g-up-nvfp48k-l1_2", "wf2a-g-up-fp1616k-l1_2"]
    assert [c for c in v1["cells"] if c.get("stage") in ("A1", "A2")] == [c for c in v2["cells"] if c.get("stage") in ("A1", "A2")]
    r1, r2 = v1["rules"], v2["rules"]
    assert all(r1[k] == r2[k] for k in ("scales", "collapses", "between", "actual_overlap", "metric")), "thresholds and overlap-validity criteria are preserved"
    assert "occupied context" in r2["R4"] and "not as an NVFP4 defect" in r2["R4"] and "never an authorization" in r2["R4"]


def geo(kv, ctx, r1, r2, valid2=True, active=2, occ=562, alloc=0.5):
    lv = {"1": {"output_tok_s": r1, "valid": True}, "2": {"output_tok_s": r2 if valid2 else None, "valid": valid2}}
    r21 = r2 / r1 if valid2 else None
    verdict = "overlap_invalid" if r21 is None else ("scales" if r21 >= 1.3 else ("collapses" if r21 < 0.6 else "unresolved"))
    return {"evidence": "present", "configured": {"kv": kv, "max_context": ctx, "kv_allocated_gib": alloc, "slot_count": 6}, "occupied": {"max_occupied_positions": occ, "max_active_sequences": active},
            "scaling": {"levels": lv, "r21": r21, "verdict": verdict}}


@pytest.mark.parametrize("kv8,ctx16,repro,outcome,b2", [
    ((300, 80), (300, 460), (300, 82), "nvfp4_kv_at_this_geometry", True),
    ((300, 460), (300, 80), (300, 82), "context_allocation", True),
    ((300, 80), (300, 80), (300, 82), "both_axes", True),
    ((300, 460), (300, 460), (300, 82), "interaction", True),
    ((300, 80), (300, 460), (300, 460), "collapse_not_reproduced", False),
])
def test_a3_reading_never_blames_nvfp4_and_never_authorizes_b2(kv8, ctx16, repro, outcome, b2):
    cells_ = {"a": geo("nvfp4", 8192, *kv8), "b": geo("fp16", 16384, *ctx16), "c": geo("nvfp4", 16384, *repro)}
    i = ag.interpret(cells_)
    assert i["outcome"] == outcome and i["b2_trace"]["justified"] is b2 and i["b2_trace"]["authorized"] is False
    assert any("not a finding that NVFP4 numerics or kernels are defective" in n for n in i["notes"])


def test_a3_invalid_overlap_decides_nothing():
    i = ag.interpret({"a": geo("nvfp4", 8192, 300, 80, valid2=False), "b": geo("fp16", 16384, 300, 460), "c": geo("nvfp4", 16384, 300, 82)})
    assert i["outcome"] == "unresolved" and any("diagnostic_only" in n for n in i["notes"])


def test_a3_thresholds_match_plan_a_and_the_references_match_the_recorded_evidence():
    assert (ag.SCALES, ag.COLLAPSES, ag.ACTIVE_MIN) == (1.30, 0.60, 0.95)
    g = ga.EXISTING["G x UP (nvfp4, 16384)"]["output_tok_s"]
    ref = ag.REFERENCES["Campaign G: G x UP, nvfp4 KV, 16384"]
    assert (ref["output_tok_s"]["1"], ref["output_tok_s"]["2"]) == (g["1"], g["2"])


def test_a3_reference_geometry_equals_the_historical_campaign_g_evidence():
    root = ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1"
    if not (root / "gl-a-s0-up" / "server.stdout").is_file():
        pytest.skip("Campaign G raw evidence is not in this checkout")
    c = ag.analyze_cell(root, "gl-a-s0-up")
    ref = ag.REFERENCES["Campaign G: G x UP, nvfp4 KV, 16384"]
    assert (c["configured"]["kv"], c["configured"]["max_context"]) == ("nvfp4", 16384)
    assert c["configured"]["kv_allocated_gib"] == ref["configured"]["kv_allocated_gib"] and c["configured"]["kv_capacity_gib"] == ref["configured"]["kv_capacity_gib"]
    assert c["occupied"]["max_occupied_positions"] == ref["occupied"]["max_occupied_positions"] and c["occupied"]["max_active_sequences"] == ref["occupied"]["max_active_sequences"]
    assert round(c["scaling"]["r21"], 2) == ref["r21"] and c["scaling"]["verdict"] == "collapses", "the historical collapse is read with the unchanged thresholds"


def test_a3_geometry_reads_the_real_a1_evidence_for_configured_and_occupied_context():
    root = ROOT / "results/wildfire2-a1-r1/raw/run"
    if not root.is_dir():
        pytest.skip("A1 raw evidence is not in this checkout")
    c = ag.analyze_cell(root, "wf2a-g-up-fp168k-l1_2")
    assert c["configured"]["max_context"] == 8192 and c["configured"]["slot_count"] == 6 and c["configured"]["kv_allocated_gib"] == 0.5
    assert c["occupied"]["prompt_tokens_client"] == [50] == c["occupied"]["prompt_tokens_server"] and c["occupied"]["max_occupied_positions"] == 562
    assert c["occupied"]["occupied_share_of_configured_context"] < 0.07 and c["occupied"]["max_active_sequences"] == 2
    assert 1.5 < c["scaling"]["r21"] < 1.6 and c["scaling"]["verdict"] == "scales"


# ---------------------------------------------------------------------------------------------------------------------------------- B1
def test_b1_v2_adds_the_instrumentation_disabled_control_and_keeps_the_enabled_arm():
    d = gb.doc("v2")
    b1 = [c for c in d["cells"] if c.get("group") == "B1"]
    ids = [c["id"] for c in b1]
    assert ids[:4] == ["wf2b-b1-off-s0-l1-upgl", "wf2b-b1-ctl-s0-l1-upgl", "wf2b-b1-graph-s0-l1-upgl", "wf2b-b1-node-s0-l1-upgl"]
    off, ctl = cells(d)["wf2b-b1-off-s0-l1-upgl"], cells(d)["wf2b-b1-ctl-s0-l1-upgl"]
    assert off["env"].get("BASALT_QWEN4_SCHED_EVENTS") is None and not any(k.startswith("BASALT_QWEN4_SCHED") or k.endswith("REASONS") for k in off["env"]), "instrumentation disabled"
    assert "BASALT_QWEN4_SCHED_EVENTS" in ctl["env"], "the matched instrumentation-enabled arm is retained"
    assert off["workload"]["spec"] == ctl["workload"]["spec"] == 0 and off["workload"]["levels"] == ctl["workload"]["levels"] and off["workload"]["repeats"] == ctl["workload"]["repeats"]
    assert off["profiling_role"]["role"] == "uninstrumented_control" and not any(c["id"].startswith("wf2b-b1-off-mtp2") for c in b1)
    for lv in (1, 2):
        for arm in ("s0", "mtp2"):
            assert f"wf2b-b1-graph-{arm}-l{lv}-upgl" in ids and f"wf2b-b1-node-{arm}-l{lv}-upgl" in ids and f"wf2b-b1-enum-{arm}-l{lv}-upgl" in ids
    assert ids.index("wf2b-b1-labels") < ids.index("wf2b-b1-enum-s0-l1-upgl")
    assert ":off" in " ".join(cells(d)["wf2b-b1-labels"]["argv"])
    assert "B2" in d["b2"] or "not authorized" in d["b2"]


def test_b1_v2_does_not_touch_b2_b3_or_v1():
    v1, v2 = gb.doc("v1"), gb.doc("v2")
    assert [c for c in v1["cells"] if c["group"] in ("B2", "B3")] == [c for c in v2["cells"] if c["group"] in ("B2", "B3")]
    assert not any("-off-" in c["id"] or "-enum-" in c["id"] for c in v1["cells"])


# ---------------------------------------------------------------------------------------------------------------------------------- C and D1-A
def test_c_v2_is_the_same_cells_plus_the_verdict_step():
    v1, v2 = gc.doc("v1"), gc.doc("v2")
    assert [c["id"] for c in v2["cells"]][:-1] == [c["id"] for c in v1["cells"]] and v2["cells"][-1]["id"] == "wf2c-verdict"
    assert [c for c in v2["cells"][:-1]] == v1["cells"], "no cell of the rerun changed: the smallest rerun, R0D unchanged"
    argv = v2["cells"][-1]["argv"]
    assert "write-c-verdict" in argv and argv[argv.index("--plan") + 1] == "wf2-c-proposal-reconcile-v2"
    assert v2["engine"]["bin_sha256"].startswith("910e21da") and "R0D 7782d445" in v2["pack"]


def test_d1a_v2_requires_the_c_v2_verdict_by_plan_and_has_context_derived_vram_paths():
    gd.set_revision("v2")
    try:
        d = gd.doc("D1")
    finally:
        gd.set_revision("v1")
    assert d["plan_id"] == "wf2-d1-dflash2-bf16-v2" and d["launch"].startswith("held conditional")
    pre = cells(d)["wf2d1-precondition"]["argv"]
    assert pre[pre.index("--c-verdict") + 1] == "/var/lib/foxfire/stage/wf2c-v2-verdict.json" and pre[pre.index("--c-plan") + 1] == "wf2-c-proposal-reconcile-v2"
    assert pre[pre.index("--numerical") + 1] == "results/wildfire/wildfire2/numerical-bf16.json"
    vr = [c for c in d["cells"] if c["id"].endswith("-vram")]
    assert vr and all("--home" not in c["argv"] and c["argv"][c["argv"].index("--gpu-jsonl") + 1].startswith("${FOXFIRE_RUN_ROOT}/wf2-d1-dflash2-bf16-v2/") for c in vr if "-128k-" not in c["id"])
    assert all("/wf2-d1-dflash2-bf16-128k-v2/" in c["argv"][c["argv"].index("--gpu-jsonl") + 1] for c in vr if "-128k-" in c["id"]), "D3 steps are written by the 128K plan's own id"
    assert not any("bf16-v1" in json.dumps(c) for c in d["cells"] if c["id"].startswith("wf2d1-") and "-vram" in c["id"])


def test_gates_bind_the_verdict_to_its_plan(tmp_path):
    n = tmp_path / "n.json"
    n.write_text(json.dumps({"schema": w2g.N_SCHEMA, "weights": "bf16", "verdict": "proceed"}))
    c = tmp_path / "c.json"
    base = {"schema": w2g.C_SCHEMA, "gate": "WF2-C", "verdict": "proceed", "reasons": []}
    c.write_text(json.dumps({**base, "plan": "wf2-c-proposal-reconcile-v2"}))
    assert w2g.precondition(c, n, "bf16", "wf2-c-proposal-reconcile-v2")[0] is True
    c.write_text(json.dumps({**base, "plan": "wf2-c-proposal-reconcile-v1"}))
    ok, why = w2g.precondition(c, n, "bf16", "wf2-c-proposal-reconcile-v2")
    assert ok is False and "foreign verdict is not accepted" in why[0] or "not accepted" in why[0]
    c.write_text(json.dumps(base))
    assert w2g.precondition(c, n, "bf16", "wf2-c-proposal-reconcile-v2")[0] is False, "a verdict that names no plan is refused when a plan is required"
    assert w2g.precondition(c, n, "bf16")[0] is True, "v1 behaviour is unchanged when no plan is required"


# ---------------------------------------------------------------------------------------------------------------------------------- identities
def test_identities_order_windows_and_conditions():
    assert IDENT["order"] == ["A3", "C", "E-A", "B1", "D1-A"]
    plans = IDENT["plans"]
    assert [p["gate"] for p in sorted(plans.values(), key=lambda p: p["order"])] == IDENT["order"]
    assert all(pid.endswith("-v2") for pid in plans) and "D2-A" not in {p["gate"] for p in plans.values()} and "D2-A" in IDENT["blocked"]
    for pid, p in plans.items():
        assert p["cap_s"] >= p["admission_total_s"] + p["restoration_reserve_s"] and p["restoration_reserve_s"] == 210 and 300 <= p["cap_s"] <= 7200 and p["cap_s"] % 100 == 0
        assert p["window"] == 1 and p["auto_launch"] is False and p["run_root"].endswith("-r1") and "/wf2fc-" in p["run_root"] and p["absolute_outage_ceiling_s"] == p["cap_s"]
        assert p["plan_sha256_host_frozen"] is None and len(p["plan_sha256_precomputed"]) == 64 and len(p["spec_sha256"]) == 64
    assert plans["wf2-d1-dflash2-bf16-v2"]["conditional"] and not any(p["conditional"] for k, p in plans.items() if k != "wf2-d1-dflash2-bf16-v2")
    assert len({p["run_root"] for p in plans.values()}) == 5 and not any("/wf2a-r1" in p["run_root"] or p["run_root"].endswith(("/wf2c-r1", "/wf2e-r1", "/wf2b-r1", "/wf2d1-r1")) for p in plans.values())
    assert IDENT["totals"]["absolute_outage_ceiling_s"] == sum(p["cap_s"] for p in plans.values())
    assert IDENT["controller_sha256"].startswith("d37f3add") and hashlib.sha256((ROOT / "tools/wildfire/campaign.py").read_bytes()).hexdigest() == IDENT["controller_sha256"]


def test_identities_bound_inputs_are_the_files_of_this_tree_and_change_detection_works():
    """The v2 bound inputs are the files of the history commit; a file changed since then marks the plan stale in the ASCENSION identities (identities-v3.json `flightcheck_v2_plans`)."""
    v3 = json.loads((ROOT / "results/wildfire/wildfire2/flightcheck/ascension/identities-v3.json").read_text())["flightcheck_v2_plans"]
    for pid, p in IDENT["plans"].items():
        assert p["bound_inputs"], pid
        changed = []
        for path, sha in p["bound_inputs"].items():
            assert hashlib.sha256(_blob(path)).hexdigest() == sha, f"{pid}: {path} differs from the history commit's file"
            if not (ROOT / path).is_file() or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != sha:
                changed.append(path)
        assert v3[pid]["changed_inputs"] == sorted(changed) and (v3[pid]["status"] != "inputs_unchanged") == bool(changed), pid
    d1 = IDENT["plans"]["wf2-d1-dflash2-bf16-v2"]["bound_inputs"]
    assert "results/wildfire/wildfire2/numerical-bf16.json" in d1 and "tools/wildfire/wildfire2_gates.py" in d1 and "tools/wildfire/dflash2_reconcile.py" in d1
    c = IDENT["plans"]["wf2-c-proposal-reconcile-v2"]["bound_inputs"]
    assert "tools/wildfire/dflash2_reconcile.py" in c, "the reconciler repair is a bound input of Plan C: any further change re-freezes it"


def test_stale_and_superseded_plans_are_marked_and_none_is_authorized():
    st = IDENT["stale_until_refrozen"]
    assert {k for k, v in st.items() if v["status"] == "superseded_by_v2"} == fcc.REPLACED_V1
    for k, v in st.items():
        assert v["authorized"] is False and v["frozen_here"] is False and v["marker"].startswith("do not use")
    assert st["wf2-d2-dflash2-nvfp4-v1"]["status"] in ("stale_until_refrozen", "inputs_unchanged")
    assert st["wf2-a1-repro-c1-c2-v1"]["status"] == "stale_until_refrozen" and "tools/wildfire/agent_load.py" in st["wf2-a1-repro-c1-c2-v1"]["changed_inputs"]


def test_v1_frozen_files_are_not_rewritten():
    assert (ROOT / "results/wildfire/wildfire2/frozen/identities.json").is_file() and "wf2-a3-repro-config-v1" in json.loads((ROOT / "results/wildfire/wildfire2/frozen/identities.json").read_text())["groups"]["a"]["plans"]
    assert not list((ROOT / "results/wildfire/wildfire2/frozen").glob("*v2*"))
    for pid in IDENT["plans"]:
        assert (ROOT / "recipes/foxfire/wildfire/wildfire2" / f"{pid}.yaml").is_file()
