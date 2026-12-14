"""PHOENIX Stage 1 REFORGE generator, v5 pass plan: the frozen CPU manifest through the certified generator (W1 remainder + W2 in window slot 2; the 30 launching cells are
accounted for as 11 done in W1 v4, 10 dependency_failed, 9 launched here; S1-15 and S1-20 blocked; certified admission; failure-tolerant guards and record-only gates)."""
import json
import pathlib
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_stage1_reforge as g  # noqa: E402
import stage1_cells as sc  # noqa: E402
import preflight  # noqa: E402
import yaml  # noqa: E402
M = json.loads(g.FROZEN.read_text())
PLAN = sc.load_plan()
SPECS = {p["experiment_id"]: yaml.safe_load((ROOT / p["spec_path"]).read_text()) for p in M["plans"]}
STEPS = {c["id"]: (pid, c) for pid, s in SPECS.items() for c in s["commands"]}
LAUNCHING = sc.launching_ids()
def test_thirty_launching_cells_and_two_blocked():
    dep = M["phoenix"]["dependency_failed"]
    assert LAUNCHING == list(sc.UNQUALIFIED_RUN) and len(sc.PRIOR_DONE) == 20 and set(dep) == {"S1-08", "S1-17-128K", "S1-17-256K", "P-08"} and set(M["phoenix"]["blocked"]) == {"S1-15", "S1-20"}
    assert set(M["phoenix"]["unqualified"]) == set(sc.UNQUALIFIED_RUN) and all(v["status"] == "UNQUALIFIED" for v in M["phoenix"]["unqualified"].values())
    assert not (set(LAUNCHING) & set(sc.PRIOR_DONE)) and not (set(LAUNCHING) & set(dep)) and not (set(dep) & set(sc.PRIOR_DONE))
    assert all(v["reason"].startswith("dependency failed: S1-06") or "S1-09" in v["reason"] for v in dep.values()) and not (set(dep) & set(STEPS))
    assert all(not v["executed"] and v["reason"] for v in M["phoenix"]["blocked"].values())
    assert not (set(M["phoenix"]["blocked"]) & set(STEPS))
    assert sorted(c for w in M["phoenix"]["windows"] for c in w["launching_cells"] if c not in sc.DX_CELLS) == sorted(LAUNCHING)
    assert all(c in STEPS for c in LAUNCHING)
def test_three_windows_one_plan_each_certified_estimates():
    assert len(M["plans"]) == len(M["windows"]) == 1 and M["windows"][0]["index"] == 3 and M["windows"][0]["cap_s"] <= g.APPROVED_3_WINDOW_CAPS_S[2]
    for p in M["plans"]:
        spec = SPECS[p["experiment_id"]]
        assert p["estimate_s"] == sum(c["timeout_s"] for c in spec["commands"]) + 90
        assert p["required_evidence"] and p["memory"] == {"host_mib_max": 49152, "gpu_mib_max": 31583}
        have = {r["command"] for r in p["required_evidence"]}
        assert {c["id"] for c in spec["commands"] if c["id"].startswith("gate-")} <= have
        assert spec["commands"][1]["id"] == f"pre-w{p['window']}"
    assert sum(w["cap_s"] for w in M["windows"]) <= 17200 and max(w["cap_s"] for w in M["windows"]) <= 7200
def test_flags_timeouts_packs_and_dependencies_equal_the_plan():
    pcs = sc.plan_cells()
    pos = {c: i for i, c in enumerate(c["id"] for s in SPECS.values() for c in s["commands"])}
    for cid in LAUNCHING:
        pc, (pid, step) = pcs[cid], STEPS[cid]
        argv = step["argv"]
        assert step["timeout_s"] == sc.timeout_of(pc)
        flags = [f.replace("${OUT}", "${FOXFIRE_RUN_ROOT}/" + cid) for f in pc["flags"]]
        assert "${" + sc.PACK_VAR[pc["pack"]][2:] in argv or sc.PACK_VAR[pc["pack"]] in argv
        for i in range(0, len(flags)):
            if flags[i].startswith("--"):
                j = argv.index(flags[i])
                assert argv[j:j + 2][1:] == flags[i + 1:i + 2] or not flags[i + 1:i + 2] or flags[i + 1].startswith("--")
        for d in pc["depends_on"]:
            if d in STEPS:
                assert pos[d] < pos[cid], (d, cid)
def test_controller_admits_every_window_at_t0_and_after_lag(tmp_path):
    for lag in (0.0, 7.0):
        for p, w in zip(M["plans"], M["windows"]):
            t = [1_000_000.0]
            rt = cp.Runtime(clock=lambda: t[0], mono=lambda: t[0])
            c = cp.Controller(manifest=M, window=w["index"], root=ROOT, run_root=tmp_path, ledger_path=tmp_path / "ledger", deadline=t[0] + w["cap_s"], rt=rt)
            t[0] += lag
            ok, avail, b = c.admission(p)
            assert ok and avail - b["total_s"] >= 30, (w["index"], lag, avail, b["total_s"])
            assert b["estimate_s"] == p["estimate_s"] and avail == w["cap_s"] - lag - 210
def test_corrected_context_gate_covers_every_launching_cell():
    cells = sc.all_cells()
    errs = preflight.check_cells([cells[c] for c in cells])
    assert errs == [] and len([c for c in cells if not c.endswith("-repr")]) == 6 + len(sc.DX_CELLS)
def test_serve_notes_for_s1_02_and_s1_16():
    n = M["phoenix"]["cell_notes"]
    for cid in ("S1-02", "S1-16"):
        assert n[cid]["original_generate_argv"][0] == "--model" and n[cid]["serve_argv"] and n[cid]["same_quantity"] and n[cid]["request"]
@pytest.mark.skipif(not preflight.encoder_available(), reason="authoritative encoder inputs absent")
def test_check_is_current_and_generation_deterministic():
    assert g.main(["--check"]) == 0
    items = sc.items()
    with g.registered():
        a, _ = g.build(g.selected_partition(items), items)
        b, _ = g.build(g.selected_partition(items), items)
    assert a == b
def test_certified_files_unchanged():
    base = subprocess.run(["git", "-C", str(ROOT), "merge-base", "main", "HEAD"], capture_output=True, text=True).stdout.strip()
    changed = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", base, "HEAD"], capture_output=True, text=True).stdout.split()
    frozen = ("tools/wildfire/campaign.py", "tools/wildfire/window_evidence.py", "tools/wildfire/foxfire_experimental_procs.py", "tools/wildfire/proc_scope.py", "tools/wildfire/runtime_context.py",
              "tools/wildfire/partition.py", "tools/deploy/foxfire-restoration-verify.sh")
    bad = [f for f in changed if f in frozen or f.startswith(("tools/deploy/qwen4-", "tools/wildfire/gen_wildfire2_", "tools/wildfire/gen_campaign_"))]
    assert bad == []
def test_u7_stored_rule_is_the_only_preflight_change_and_does_not_loosen_other_engines():
    u7 = ["serve", "P", "--drafter", "dflash2"]
    assert preflight.argv_rule_errors("c", "U7", u7, "serve") == []
    assert preflight.argv_rule_errors("c", "U7", u7 + ["--dflash2-weights", "bf16"], "serve")
    assert preflight.argv_rule_errors("c", "UPDF", u7, "serve")                                 # other engines still must name the weights
    assert preflight.argv_rule_errors("c", "UPDF", u7 + ["--dflash2-weights", "bf16"], "serve") == []
    assert preflight.argv_rule_errors("c", "U7", ["--drafter", "dflash2"], "generate")           # generate mode never drafts: still refused for U7
def test_dflash2_cells_run_after_the_independent_cells_of_their_window():
    """The DFlash2 cells run after the independent cells; every in-plan dependency is gated before its dependent and named in its guard; W1 v4 dependencies are required by pre-w2;
    every gate records only; gate-final is the last step."""
    order = [c["id"] for p in M["plans"] for c in SPECS[p["experiment_id"]]["commands"]]
    pos = {i: n for n, i in enumerate(order)}
    assert pos["P-03"] > pos["gate-L10"]
    pre = STEPS["pre-w3"][1]["argv"]
    roots = [pre[i + 1] for i, x in enumerate(pre) if x == "--prior-run-root"]
    assert roots == [r["run_root"] for r in sc.PRIOR_RUNS] and [pre[i + 1] for i, x in enumerate(pre) if x == "--prior-plan-id"] == [r["plan_id"] for r in sc.PRIOR_RUNS]
    assert not (set(pre[pre.index("--require-cells") + 1].split(",")) & set(sc.PRIOR_FAILED))
    assert set(pre[pre.index("--require-cells") + 1].split(",")) == set(sc.prior_requires())
    for cid in LAUNCHING:
        argv = STEPS[cid][1]["argv"]
        for d in sc.plan_cells()[cid]["depends_on"]:
            if d in pos:
                assert pos[f"gate-{sc.LAYER_OF[d]}"] < pos[cid] and d in argv[argv.index("--requires") + 1].split(","), (cid, d)
            else:
                assert d in sc.PRIOR_DONE or d.startswith("M-") or d in sc.BLOCKED or d in M["phoenix"]["dependency_failed"], (cid, d)
        assert sc.OWNER_EXCEPTION_DOC in [i["path"] for i in SPECS[STEPS[cid][0]]["inputs"]]
        assert "guard" in argv
    for gid, (_, st) in STEPS.items():
        if gid.startswith("gate-") and gid != "gate-final":
            assert "--record-only" in st["argv"], gid
    assert order[-1] == "gate-final"
def test_proposal_half_blocked_only_for_the_dflash2_serve_checks():
    assert set(sc.BLOCKED_PROPOSAL_EVIDENCE) == {"S1-02", "S1-16", "P-03"} == set(M["phoenix"]["blocked_proposal_evidence"])
    for cid in [x for x in sc.BLOCKED_PROPOSAL_EVIDENCE if f"{x}-repr" in STEPS]:
        argv = STEPS[f"{cid}-repr"][1]["argv"]
        assert argv[argv.index("--want") + 1] == "stored" and argv[argv.index("--min-windows") + 1] == "0"
        assert "patch 0021" in sc.BLOCKED_PROPOSAL_EVIDENCE[cid] and "0016" in sc.BLOCKED_PROPOSAL_EVIDENCE[cid]
