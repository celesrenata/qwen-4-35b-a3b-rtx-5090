"""Campaign H targeted re-freeze (owner directive): the evidence gaps of the plans audit are closed by frozen steps and cells, the plan order follows the owner's priorities, the worst case
fits the absolute 11,200 s ceiling with the independent 210 s reserve, the trace interval sits inside the burst train, and the outstanding F-03/F-04/Q authorizations cannot be consumed by Campaign H."""
import json
import pathlib
import re
import sys
import pytest
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools"))
import gen_campaign_h as gh  # noqa: E402
import gen_gridlock_cells_h as ghc  # noqa: E402
M = json.loads((ROOT / "results/wildfire/gridlock-h/frozen-plans.json").read_text())
CELLS = {c["id"]: c for cs in gh.BY_PLAN.values() for c in cs}
def plan_cells(gate):
    return [CELLS[c] for c in next(p for p in M["plans"] if p["gate"] == gate)["steps"] if c in CELLS]
def flag(argv, name):
    return argv[argv.index(name) + 1]
def test_the_h01_engine_identity_text_names_upgl_everywhere():
    text = json.dumps(list(CELLS.values()))
    assert "UP 91d60ed1" not in text
    for c in plan_cells("H-01"):
        if c["mode"] == "serve":
            assert c["controls"]["engine_identity"].startswith("UPGL 19c488ac")
def test_plan_order_and_the_one_to_two_transition_before_four_sessions():
    assert [p["gate"] for p in M["plans"]] == ["H-01", "H-02", "H-03", "H-04", "H-05", "H-06", "H-07", "H-08"]
    for gate in ("H-04", "H-05"):
        ids = [c["id"] for c in plan_cells(gate)]
        first = {L: min(i for i, x in enumerate(ids) if f"-l{L}-" in x) for L in (1, 2, 4)}
        assert first[1] < first[2] < first[4], gate
        assert ids[-1].endswith("-labels")                                                              # the label step reads the whole plan
def test_h04_h05_trace_matrix_covers_levels_1_2_4_with_matched_controls_and_both_trace_passes():
    for q, tag, node in (("h04", "s0", (1, 2)), ("h05", "mtp2", (1, 2, 4))):
        for L in (1, 2, 4):
            ctl, gr = CELLS[f"{q}-ctl-{tag}-l{L}-upgl"], CELLS[f"{q}-trace-{tag}-l{L}-upgl"]
            assert ctl["workload"]["levels"] == gr["workload"]["levels"] == [L] and ctl["workload"]["spec"] == (0 if tag == "s0" else 2)
            assert ctl["profiling_role"]["pair"] == gr["id"] and gr["trace"]["graph_trace"] == "graph" and "nsys" not in " ".join(ctl["argv"][:ctl["argv"].index("--")] if "--" in ctl["argv"] else ctl["argv"])
            assert (f"{q}-node-{tag}-l{L}-upgl" in CELLS) == (L in node)
        for v in ("off", "host", "expert"):
            assert CELLS[f"{q}-conc-{tag}-{v}-upgl"]["workload"]["levels"] == [1, 2, 4]
def test_every_trace_interval_is_warm_bounded_and_inside_the_burst_train():
    """Campaign G's measured burst times (the generator's BURST_MEASURED_S): ready at about 10 s, the first burst 8.5 s slower, then one burst plus the 2 s gap per repeat. The interval must start after the
    first burst's initialisation and end at least 20 s before the burst train does."""
    n = 0
    for c in CELLS.values():
        t = c.get("trace")
        if not t:
            continue
        n += 1
        L = c["workload"]["levels"][0]
        arm = "s0" if c["workload"]["spec"] == 0 else "mtp2"
        end = ghc.SERVER_READY_S + ghc.FIRST_BURST_EXTRA_S + c["workload"]["repeats"] * (ghc.BURST_MEASURED_S[arm][L] + 2)
        assert t["delay_s"] >= ghc.SERVER_READY_S + ghc.FIRST_BURST_EXTRA_S + 10 and t["delay_s"] + t["duration_s"] + 20 <= end, (c["id"], t["delay_s"], end)
        assert 0 < t["duration_s"] <= 60 and t["domains"] == "cuda only"
    assert n == 11
def test_burst_bounds_are_at_least_1_75_times_what_campaign_g_measured():
    for arm in ("s0", "mtp2"):
        for L in (1, 2, 4, 6):
            assert ghc.burst_bound_s(arm, L) >= 1.75 * ghc.BURST_MEASURED_S[arm][L]
    for c in CELLS.values():
        if c.get("workload", {}).get("pattern") == "conc":
            arm = "s0" if c["workload"]["spec"] == 0 else "mtp2"
            r = c["workload"]["repeats"]
            need = sum(ghc.BURST_MEASURED_S[arm][L] * r + 2 * r for L in c["workload"]["levels"]) + ghc.FIRST_BURST_EXTRA_S + ghc.SERVER_READY_S
            assert c["worst_s"] >= need * 1.3, c["id"]
def test_node_level_cells_are_diagnostic_by_declaration_and_graph_level_ones_follow_the_080_rule():
    for c in CELLS.values():
        if c.get("trace", {}).get("graph_trace") == "node":
            assert "diagnostic_only by declaration" in c["trace"]["label_rule"] and c["profiling_role"]["declared_label"] == "diagnostic_only"
        elif c.get("trace"):
            assert "0.80" in c["trace"]["label_rule"]
def test_h02_reconciles_the_run_and_h03_measures_vram_from_the_files_the_cells_write():
    s = {c["id"]: c for c in plan_cells("H-02")}
    srv, rec = s["h02-natural-gate-upgl"], s["h02-natural-gate-upgl-reconcile"]
    assert flag(rec["argv"], "--draft-log") == flag(srv["argv"], "--draft-log") and flag(rec["argv"], "--report").endswith("/h02-natural-gate-upgl/report.json")
    assert "--suffix-draft" in srv["argv"] and flag(srv["argv"], "--suffix-draft") == "0" and rec["mode"] == "cpu" and rec["engine_key"] == "UPGL"
    h3 = {c["id"]: c for c in plan_cells("H-03")}
    vram = h3["h03-first-draft-upgl-vram"]
    spec = yaml.safe_load((ROOT / next(p for p in M["plans"] if p["gate"] == "H-03")["spec_path"]).read_text())
    step = next(x for x in spec["commands"] if x["id"] == "h03-first-draft-upgl")
    assert flag(vram["argv"], "--gpu-jsonl") in step["outputs"]                                          # the sampler's file is a declared output of the server step
    assert flag(vram["argv"], "--home") == "${FOXFIRE_RUN_ROOT}/h03-first-draft-upgl/home" and h3["h03-first-draft-upgl"]["env"]["HOME"].endswith("/home")
def test_h01_verdict_is_last_and_later_plans_read_the_same_file():
    ids = [c["id"] for c in plan_cells("H-01")]
    assert ids[-1] == "h01-verdict"
    verdict = flag(CELLS["h01-verdict"]["argv"], "--out")
    for cid in ("h04-labels", "h05-labels", "h08-compare"):
        assert flag(CELLS[cid]["argv"], "--verdict") == verdict
def test_h08_has_the_numeric_criterion_in_the_plan_and_the_cell():
    d = next(p for p in M["plans"] if p["gate"] == "H-08")
    text = json.dumps(d["acceptance"]) + json.dumps(CELLS["h08-compare"]["assertions"])
    assert "0.90 <= aggregate(6)/aggregate(4) <= 1.10" in text and "plateau_contradicted_scaling" in text
    for arm, q, tag in (("s0", "h04", "s0"), ("mtp2", "h05", "mtp2")):
        spec = next(x for x in CELLS["h08-compare"]["argv"] if str(x).startswith(f"{arm}:h08-conc6-{arm}-host-upgl:"))
        assert spec.split(":")[2] == ",".join(f"{q}-ctl-{tag}-l{L}-upgl" for L in (1, 2, 4))
def test_worst_case_fits_the_absolute_ceiling_with_the_independent_reserve():
    w = M["windows"][0]
    adm = sum(p["admission_total_s"] for p in M["plans"])
    assert w["cap_s"] == 11200 and adm + 210 + 30 == w["core_worst_case_admission_s"] <= 11200 and w["core_slack_s"] >= 0
    assert M["budgets"]["restore_s"] + M["budgets"]["kill_grace_s"] == 210 == w["restoration_reserve_s"]
    assert w["expected_s"] + 210 < w["core_worst_case_admission_s"]
def test_no_engine_change_and_no_new_flake_input():
    assert {c["engine_key"] for c in CELLS.values()} == {"UPGL"} and M["identity"]["engines"]["UPGL"]["bin_sha256"] == "19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca"
    assert M["identity"]["pack_sha256"].startswith("6dd4272a") and M["identity"]["pack_dflash2_sha256"].startswith("7782d445")
HOST_LEDGER = ROOT / ".agents/tasks/foxfire-h-preflight/ledger-copies/host-20261206T073053Z.md"
def test_outstanding_f_and_q_authorizations_are_not_consumable_by_campaign_h():
    import foxfire_env  # noqa: F401
    from foxfire_quantize import ledger
    entries = ledger.read_entries(HOST_LEDGER)
    consumed = {e.get("authorization_id") for e in entries if e.get("kind") == "consumption"}
    out = [e for e in entries if e.get("kind") == "authorization" and e.get("auth_id") not in consumed]
    steps = {e["step"] for e in out}
    assert {"gpu:f-03-dflash2-bf16-v1", "gpu:f-04-dflash2-nvfp4-v1", "gpu:q-03-longctx-speculation-8k", "gpu:q-04-multisequence-state-cache"} <= steps
    mine = {p["experiment_id"] for p in M["plans"]}
    assert not any(e["experiment_id"] in mine or e["step"].startswith("gpu:h-") for e in out)                    # nothing outstanding is a Campaign H authorization
    plan_hashes = {p["plan_sha256_precomputed"] for p in M["plans"]}
    assert not any(e["plan_sha256"] in plan_hashes for e in out)
    for p in M["plans"]:
        with pytest.raises(ledger.AuthorizationRequiredError):                                                   # the controller's lookup finds none for any Campaign H plan
            ledger.require_scoped_authorization(p["authorization_step"], p["experiment_id"], p["plan_sha256_precomputed"], HOST_LEDGER)
    for name in ("ch-authorize.sh", "ch-window.sh"):
        t = (ROOT / "results/wildfire/campaign-h/stage" / name).read_text()
        assert not re.search(r"f-0[34]|q-0[34]|q2-", t)                                                          # the stage scripts name no held or superseded plan
    t = (ROOT / "results/wildfire/campaign-h/stage/ch-authorize.sh").read_text()
    assert 'for p in [p for p in m["plans"] if p["window"] == int(sys.argv[3])]' in t                          # only the manifest's plans get an authorization
    assert all(p["gate"].startswith("H-") for p in M["plans"]) and len(M["plans"]) == 8
