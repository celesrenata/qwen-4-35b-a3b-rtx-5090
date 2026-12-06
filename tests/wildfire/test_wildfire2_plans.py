"""Plans C (proposal-accounting rerun) and D1/D2 (DFlash2 performance qualification): identity, preconditions, matched arms, independence from the held F-03/F-04. Data only, no GPU."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wildfire2_c as gc  # noqa: E402
import gen_wildfire2_d as gd  # noqa: E402
import wildfire2_engine as w2e  # noqa: E402
import wildfire2_gates as wg  # noqa: E402
def flag(argv, name):
    return argv[argv.index(name) + 1]
def server_argv(c):
    return c["argv"][c["argv"].index("--") + 1:]
@pytest.fixture(scope="module")
def plan_c():
    return gc.doc()
@pytest.fixture(scope="module", params=["D1", "D2"])
def plan_d(request):
    return gd.doc(request.param)
def test_committed_plan_files_match_their_generators():
    assert gc.main(["--check"]) == 0 and gd.main(["--check"]) == 0
def test_the_new_engine_is_a_new_identity_beside_the_old_ones():
    ident = json.loads((ROOT / "results/wildfire/wildfire2/engine-upw2-identity.json").read_text())
    old = json.loads((ROOT / "results/wildfire/gridlock/engine-upgl-identity.json").read_text())
    assert ident["engine_key"] == "UPW2" and ident["bin_sha256"] != old["bin_sha256"] and ident["store_path"] != old["store_path"]
    assert ident["base_engine"] == "UPGL" and ident["build"]["exit"] == 0 and ident["cpu_tests"]["build_exit"] == 0 and "106" in ident["cpu_tests"]["ctest"]
    assert ident["series"] == "patches/basalt/series.upstream-wildfire2" and "gpu" not in ident["built_on"].lower().replace("no gpu", "")
    series = (ROOT / "patches/basalt/series.upstream-wildfire2").read_text().split("\n")
    gridlock = (ROOT / "patches/basalt/series.upstream-gridlock").read_text().split("\n")
    assert [x for x in series if x.startswith("00")][:-1] == [x for x in gridlock if x.startswith("00")] and series[-2].startswith("0019-")
    assert (ROOT / "patches/basalt/0019-qwen4exp-proposal-identities.patch").is_file()
def test_plan_c_is_the_smallest_rerun_with_both_pass_cases_and_an_instrumentation_off_arm(plan_c):
    cs = {c["id"]: c for c in plan_c["cells"]}
    servers = [c for c in plan_c["cells"] if c["mode"] == "serve"]
    assert [c["id"] for c in servers] == ["wf2c-ids-on-upw2", "wf2c-ids-off-upw2"]
    assert all(c["engine_key"] == "UPW2" for c in servers)
    on, off = cs["wf2c-ids-on-upw2"], cs["wf2c-ids-off-upw2"]
    assert on["env"]["BASALT_QWEN4_PROPOSAL_IDS"] == "1" and "BASALT_QWEN4_PROPOSAL_IDS" not in off["env"]
    assert on["workload"]["tasks"] == off["workload"]["tasks"] == ["co-fizz", "co-merge", "co-wordfreq"]
    assert on["workload"]["dflash2_weights"] == "bf16" and on["workload"]["prompt_lookup"] is False and on["workload"]["forced_proposals"] is False
    assert [x.replace("ids-on", "ids-X") for x in server_argv(on)] == [x.replace("ids-off", "ids-X") for x in server_argv(off)]      # the two arms differ in nothing but the log paths
    a = " ".join(on["argv"] + off["argv"])
    assert not any(f in a for f in ("--spec-oracle", "--spec-corrupt", "--no-capture", "--no-pool", "BASALT_QWEN4_SCHED"))
    assert all(server_argv(c)[2] == server_argv(on)[2] for c in servers)                                                          # the same pack variable in both arms
    assert cs["wf2c-requests"]["argv"][1:3] == ["tools/wildfire/dflash2_reconcile.py", "requests"] and cs["wf2c-compare"]["argv"][2] == "compare"
    assert plan_c["validation_errors"] == [] and plan_c["budget_s"] <= 7200 and plan_c["budget_s"] % 300 == 0
    assert "R0D 7782d445 (not rebuilt" in plan_c["pack"]
def test_plan_c_provenance_is_bound_to_the_upw2_binary(plan_c):
    for c in plan_c["cells"]:
        if c["id"].endswith("-prov"):
            assert w2e.IDENT["bin_sha256"] in c["argv"] and "UPGL" not in " ".join(c["argv"]).replace("FOXFIRE_ENGINE_ROOT_UPW2", "")
def test_d1_and_d2_are_separate_successors_that_never_touch_the_held_plans():
    d1, d2 = gd.doc("D1"), gd.doc("D2")
    assert d1["plan_id"] != d2["plan_id"] and d1["plan_id"] not in ("f-03-dflash2-bf16-v1", "f-04-dflash2-nvfp4-v1")
    assert not ({c["id"] for c in d1["cells"]} & {c["id"] for c in d2["cells"]})
    for d in (d1, d2):
        text = json.dumps(d["cells"])
        assert "f-03-dflash2" not in text and "f-04-dflash2" not in text and "f02-verdict" not in text and d["successor_of"]["authorization_consumed"] is False
        assert d["validation_errors"] == []
    held = (ROOT / "tools/wildfire/gen_campaign_f.py").read_text()
    assert '"F-03": "f-03-dflash2-bf16-v1"' in held and '"F-04": "f-04-dflash2-nvfp4-v1"' in held
def test_each_plan_carries_its_own_matched_arms_at_8k_and_32k(plan_d):
    cs = {c["id"]: c for c in plan_d["cells"]}
    p = plan_d["plan"].lower()
    for label in ("8k", "32k"):
        arms = {a: cs[f"wf2{p}-{label}-{a}"] for a in ("direct", "direct-ctl", "mtp2", "dflash2")}
        assert {a: flag(server_argv(c), "--spec") for a, c in arms.items()} == {"direct": "0", "direct-ctl": "0", "mtp2": "2", "dflash2": "8"}
        assert flag(server_argv(arms["mtp2"]), "--drafter") == "mtp" and flag(server_argv(arms["dflash2"]), "--drafter") == "dflash2"
        assert flag(server_argv(arms["dflash2"]), "--suffix-draft") == "0"
        base = [x for x in server_argv(arms["direct"]) if x not in ("--spec", "0")]
        for a, c in arms.items():
            env_ok = c["env"] == {} if a != "dflash2" else set(c["env"]) == {"HOME", "XDG_CACHE_HOME", "BASALT_QWEN4_PROPOSAL_LOG"}      # isolated HOME + log-only proposal log for the loader check
            assert env_ok and c["engine_key"] == "UPW2" and c["workload"]["requests"] == arms["direct"]["workload"]["requests"]
            assert flag(server_argv(c), "--max-context") == flag(server_argv(arms["direct"]), "--max-context") and flag(server_argv(c), "--kv") == flag(server_argv(arms["direct"]), "--kv")
        classes = {r.rsplit("-", 2)[0] for r in arms["direct"]["workload"]["requests"]}
        assert classes == {"novel_code", "multi_file_edit", "debugging", "tool_selection", "structured_json", "reasoning", "repo_copy"}
    assert plan_d["workloads"]["copy_heavy_reported_separately"] == ["repo_copy"]
def test_the_dflash2_weight_flag_is_the_plans_own(plan_d):
    w = plan_d["weights"]
    for c in plan_d["cells"]:
        if c["mode"] == "serve" and c["arm"] == "dflash2":
            assert flag(server_argv(c), "--dflash2-weights") == w and c["workload"]["dflash2_weights"] == w
def test_all_eight_task_categories_are_covered(plan_d):
    ids = plan_d["workloads"]["graded_tasks"]
    assert any(i.startswith("st-") for i in ids) and any(i.startswith("co-") for i in ids) and sum(1 for i in ids if i.startswith("rt-")) == 4
    assert sum(1 for i in ids if i.startswith("tc-")) == 3
    assert set(plan_d["workloads"]["novel_classes"]) == {"novel_code", "multi_file_edit", "debugging", "tool_selection", "structured_json", "reasoning"}
def test_the_first_cell_is_the_precondition_and_d2_refuses_until_its_numerical_qualification_exists(tmp_path, plan_d):
    first = plan_d["cells"][0]
    assert first["id"] == f"wf2{plan_d['plan'].lower()}-precondition" and first["argv"][1:3] == ["tools/wildfire/wildfire2_gates.py", "precondition"]
    num = ROOT / plan_d["preconditions"]["numerical_qualification"]
    assert plan_d["preconditions"]["numerical_exists_now"] is num.is_file()
    cv = tmp_path / "c.json"
    cv.write_text(json.dumps({"schema": wg.C_SCHEMA, "verdict": "proceed", "reasons": []}))
    rc = wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", plan_d["weights"]])
    assert rc == (0 if plan_d["plan"] == "D1" else 5)
def test_the_precondition_refuses_every_unmet_condition(tmp_path):
    num = ROOT / "results/wildfire/wildfire2/numerical-bf16.json"
    cv = tmp_path / "c.json"
    assert wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", "bf16"]) == 5                       # no Plan C verdict
    cv.write_text(json.dumps({"schema": wg.C_SCHEMA, "verdict": "stop", "reasons": ["x"]}))
    assert wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", "bf16"]) == 5                       # Plan C stopped
    cv.write_text(json.dumps({"schema": wg.C_SCHEMA, "verdict": "proceed", "reasons": []}))
    assert wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", "nvfp4"]) == 5                      # the BF16 qualification does not cover NVFP4
    assert wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", "bf16"]) == 0
    cv.write_text(json.dumps({"schema": "foxfire-f02-verdict-v1", "verdict": "proceed", "reasons": []}))
    assert wg.main(["precondition", "--c-verdict", str(cv), "--numerical", str(num), "--weights", "bf16"]) == 5                       # an F-02 verdict is not a Plan C verdict
def test_c_verdict_requires_v2_reconciliation_and_drafter_equality(tmp_path):
    ok_req, ok_cmp, rep = {"mode": "v2", "pass": True}, {"pass": True}, {"verdict": "pass", "want": "bf16"}
    assert wg.decide_c(ok_req, ok_cmp, [rep])[0] == "proceed"
    assert wg.decide_c({"mode": "legacy", "pass": False, "reasons": ["no ids"]}, ok_cmp, [rep])[0] == "stop"
    assert wg.decide_c(ok_req, {"pass": False}, [rep])[0] == "stop"
    assert wg.decide_c(ok_req, ok_cmp, [])[0] == "stop" and wg.decide_c(ok_req, ok_cmp, [{"verdict": "fail", "want": "bf16"}])[0] == "stop"
def test_numerical_qualification_needs_a_complete_replay_without_divergence():
    assert wg.decide_numerical({"status": "complete", "earliest_divergence": None, "calls": [{}]})[0] == "proceed"
    assert wg.decide_numerical({"status": "partial", "earliest_divergence": None, "calls": [{}]})[0] == "stop"
    assert wg.decide_numerical({"status": "complete", "earliest_divergence": "fc", "calls": [{}]})[0] == "stop"
    q = json.loads((ROOT / "results/wildfire/wildfire2/numerical-bf16.json").read_text())
    assert q["weights"] == "bf16" and q["verdict"] == "proceed" and "arithmetic replay only" in q["scope"]
def test_128k_runs_only_behind_the_shorter_context_gate(plan_d):
    d3 = plan_d["stages"]["D3"]
    assert d3["optional"] is True and d3["cells"][0].endswith("-d3-gate")
    cs = {c["id"]: c for c in plan_d["cells"]}
    assert cs[d3["cells"][0]]["argv"][2] == "d3-gate"
    for i in d3["cells"][1:]:
        if cs[i]["mode"] == "serve":
            assert cs[i]["context"] == "128K" and flag(server_argv(cs[i]), "--max-context") == "131072"
    assert all(cs[i].get("context") != "128K" for i in plan_d["stages"]["D-A"]["cells"])
def test_d3_gate_requires_equivalent_verdicts_and_clean_benches():
    good = {"requests": [{"counts_valid": True, "done_matched": True}], "server_stop": {"returncode": 0, "killed_after_grace": False}}
    assert wg.d3_gate([{"verdict": "equivalent"}], [good]) == []
    assert wg.d3_gate([{"verdict": "divergent"}], [good])
    assert wg.d3_gate([{"verdict": "equivalent"}], [dict(good, server_stop={"returncode": 1})])
    assert wg.d3_gate([{"verdict": "equivalent"}], [{"requests": [{"counts_valid": False, "done_matched": True}], "server_stop": good["server_stop"]}])
    assert wg.d3_gate([], [])
def test_budgets_fit_the_window_cap_and_each_plan_names_its_measures(plan_d):
    assert all(s["budget_s"] <= 7200 and s["budget_s"] % 300 == 0 for s in plan_d["stages"].values())
    assert set(plan_d["measures"]) >= {"natural_acceptance", "committed_tokens_per_round", "full_round_cost", "throughput", "latency", "task_quality", "vram", "speculative_correctness"}
    assert "never the client event-span rate" in plan_d["measures"]["throughput"] and "not arithmetic replay" in plan_d["measures"]["speculative_correctness"]
