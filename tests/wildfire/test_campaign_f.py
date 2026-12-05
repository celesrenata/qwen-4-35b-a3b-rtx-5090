"""FIREBREAK Campaign F (CPU only): the committed manifest, plans, stage scripts and owner request are what the generator produces; every plan passes the CLI conformance gate;
gates are independent identities, diagnosis (F-01, F-02) never shares a window with DFlash2 performance (F-03, F-04) or MTP (F-05..F-07); every window fits the unchanged
controller's 2,700 s cap with full-budget admission; the superseded v1 authorizations stay unusable and the ledger is append-only; the real controller runs windows 1 and 2
with stub engines (nothing here marks a model-quality field as passed and no window script runs)."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import yaml
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tests" / "wildfire"))
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import dflash2_repr_check as rc  # noqa: E402
import f_gates  # noqa: E402
import gen_campaign_f as gf  # noqa: E402
import o2_cells  # noqa: E402
from test_campaign_q import GUARD, SERVE_BRANCH, TOOLS  # noqa: E402
from test_campaign_rehearsal import STUB_BASALT, _exe, authorize, consumed, controller, free, rig, runtime  # noqa: E402,F401
M = json.loads((REPO / "results/wildfire/campaign-f/frozen-plans.json").read_text())
PLANS = M["plans"]
SPECS = {p["experiment_id"]: yaml.safe_load((REPO / p["spec_path"]).read_text()) for p in PLANS}
BY_GATE = {p["gate"]: p for p in PLANS}
BASE = "25d361b"
FREEZE = "b87b441"          # the commit that froze results/wildfire/campaign-f/frozen-plans.json; Campaign F ran after it (f945ad3) and appended to the ledger
LEDGER = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
def git_show(path, rev=BASE):
    r = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=REPO, capture_output=True)
    if r.returncode:
        pytest.skip("base commit not available")
    return r.stdout
def argv_of(pid, step):
    return next(c["argv"] for c in SPECS[pid]["commands"] if c["id"] == step)
def engine_args(argv):
    """(engine key suffix, words after the binary) of a step, whether the engine is the step itself or the child of a client."""
    for i, a in enumerate(argv):
        if re.match(r"^\$\{FOXFIRE_ENGINE_BIN(_[A-Z0-9]+)?\}$", a) and argv[i + 1:i + 2] != ["--version"]:
            return a, argv[i + 1:]
    return None, []
def test_committed_manifest_specs_stage_scripts_and_request_equal_generated(tmp_path):
    fresh = gf.make(out_dir=tmp_path)
    # ledger_untouched records the ledger at the freeze; the generator reads the ledger as it is now (append-only, grown by the Campaign F windows), so that one
    # field is compared with the freeze-commit ledger and with the current one separately; every other byte of the manifest must still be regenerated exactly
    frozen_ledger = git_show(LEDGER, FREEZE)
    now = (REPO / LEDGER).read_bytes()
    assert M["ledger_untouched"]["sha256"] == hashlib.sha256(frozen_ledger).hexdigest() and M["ledger_untouched"]["bytes"] == len(frozen_ledger)
    assert fresh["ledger_untouched"]["sha256"] == hashlib.sha256(now).hexdigest() and fresh["ledger_untouched"]["bytes"] == len(now) and now.startswith(frozen_ledger)
    assert fresh["ledger_untouched"]["note"] == M["ledger_untouched"]["note"]
    fresh = dict(fresh, ledger_untouched=M["ledger_untouched"])
    assert json.loads(json.dumps(fresh, sort_keys=True)) == M
    for p in PLANS:
        assert (tmp_path / pathlib.Path(p["spec_path"]).name).read_text().split("\n", 2)[2] == (REPO / p["spec_path"]).read_text().split("\n", 2)[2]
    for name, text in gf.stage_scripts(fresh).items():
        assert (REPO / "results/wildfire/campaign-f/stage" / name).read_text() == text
    mp = REPO / "results/wildfire/campaign-f/frozen-plans.json"
    assert mp.read_text() == json.dumps(fresh, indent=1, sort_keys=True) + "\n"
    assert (REPO / "docs/FIREBREAK_CAMPAIGN_F_OWNER_REQUEST.md").read_text() == gf.render_request(M, hashlib.sha256(mp.read_bytes()).hexdigest(), gf.load_staged())
    assert sorted(p.name for p in (REPO / "recipes/foxfire/wildfire/campaign-f").glob("*.yaml")) == sorted(pathlib.Path(p["spec_path"]).name for p in PLANS)
def test_every_gate_is_its_own_identity_with_a_distinct_id_authorization_step_and_hash():
    assert list(BY_GATE) == ["F-01", "F-02", "F-03", "F-04", "F-05a", "F-05b", "F-05c", "F-06", "F-07a", "F-07b"]
    assert [p["experiment_id"] for p in PLANS] == list(gf.PID.values())
    for key in ("experiment_id", "authorization_step", "plan_sha256_precomputed", "spec_sha256"):
        assert len({p[key] for p in PLANS}) == len(PLANS), key
    assert all(p["authorization_step"] == f"gpu:{p['experiment_id']}" and p["independent"] and p["plan_sha256"] is None for p in PLANS)
    assert all(re.match(r"^f-0\d[abc]?-.*-v1$", p["experiment_id"]) for p in PLANS)
    assert {p["window"]: p["run_root"] for p in PLANS} == {w["index"]: f"/var/lib/foxfire/runs/cf-w{w['index']}-r1" for w in M["windows"]}
def test_diagnosis_is_separate_from_performance_and_dflash2_performance_depends_on_the_f02_verdict():
    groups = {}
    for p in PLANS:
        groups.setdefault(p["window"], set()).add(p["group"])
    assert all(len(g) == 1 for g in groups.values()), "no window mixes diagnosis, DFlash2 performance and MTP plans"
    assert [p["group"] for p in PLANS[:2]] == ["diagnosis"] * 2 and {p["group"] for p in PLANS[2:4]} == {"dflash2-performance"} and {p["group"] for p in PLANS[4:]} == {"mtp"}
    assert BY_GATE["F-01"]["window"] == BY_GATE["F-02"]["window"] == 1 and BY_GATE["F-03"]["window"] == BY_GATE["F-04"]["window"] == 2 and min(p["window"] for p in PLANS[4:]) == 3
    assert BY_GATE["F-03"]["depends_on"] == BY_GATE["F-04"]["depends_on"] == "F-02 verdict" and all(p["depends_on"] is None for g, p in BY_GATE.items() if g not in ("F-03", "F-04"))
    for g in ("F-03", "F-04"):
        steps = BY_GATE[g]["steps"]
        assert steps[1].endswith("-precondition") and steps[0].startswith("version_")
        a = argv_of(BY_GATE[g]["experiment_id"], steps[1])
        assert a[a.index("--") + 1:][:1] != ["--"] and "f_gates.py" in " ".join(a) and "precondition" in a and a[a.index("--verdict") + 1] == f_gates.VERDICT_PATH
    for g in ("F-01", "F-02", "F-05a", "F-05b", "F-05c", "F-06", "F-07a", "F-07b"):
        assert not any("precondition" in s for s in BY_GATE[g]["steps"])
    assert all("dflash2" not in json.dumps(SPECS[BY_GATE[g]["experiment_id"]]).lower() for g in ("F-05a", "F-05b", "F-05c", "F-06", "F-07a", "F-07b")), "MTP plans do not depend on DFlash2"
def test_every_window_fits_the_unchanged_controller_cap_with_full_budget_admission_reserve_and_margin():
    b = M["budgets"]
    reserve = b["restore_s"] + b["kill_grace_s"] + gf.START_MARGIN_S
    for p in PLANS:
        assert p["estimate_s"] == sum(p["step_timeouts_s"].values()) + gf.FREEZE_S + gf.RELEASE_S
        monitor = 2 * 1.0 + cp.GPU_QUERY_TIMEOUT_S + cp.SPAWN_SLACK_S + cp.PORT_TIMEOUT_S * len(p["ports"])
        adm = p["estimate_s"] + cp.EXEC_ALLOWANCE_S + b["kill_grace_s"] + b["gpu_free_s"] + monitor
        assert adm == pytest.approx(p["admission_total_s"]) and adm + reserve <= gf.CAP_S, p["experiment_id"]
    for w in M["windows"]:
        total = sum(p["admission_total_s"] for p in PLANS if p["window"] == w["index"])
        assert total + reserve <= gf.CAP_S == w["total_s"] == w["max_outage_s"] == 2700 and w["core_slack_s"] >= 30
        assert w["core_worst_case_admission_s"] == pytest.approx(total + reserve)
    assert [w["index"] for w in M["windows"]] == list(range(1, len(M["windows"]) + 1)) and M["reserve_plans"] == []
def test_window_count_is_optimal_for_the_plan_sizes_within_each_group():
    """First-fit equals the minimum number of windows: brute force over all assignments of each group's plans (at most 6 plans)."""
    import itertools
    reserve = M["budgets"]["restore_s"] + M["budgets"]["kill_grace_s"] + gf.START_MARGIN_S
    for g in gf.GROUPS:
        sizes = [p["admission_total_s"] for p in PLANS if p["group"] == g]
        used = len({p["window"] for p in PLANS if p["group"] == g})
        for n in range(1, used):
            ok = any(all(sum(s for s, a in zip(sizes, assign) if a == k) + reserve <= gf.CAP_S for k in range(n) if any(a == k for a in assign))
                     for assign in itertools.product(range(n), repeat=len(sizes)))
            assert not ok, f"group {g} fits {n} windows but the generator used {used}"
def test_controller_wrapper_window_script_and_campaign_q_outputs_are_unchanged_and_the_ledger_is_append_only():
    for path in ("tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-window.sh", "tools/wildfire/gen_campaign_q.py", "tools/wildfire/gen_dflash2_cells.py",
                 "results/wildfire/overdrive2/identities.json", "results/wildfire/campaign-q/frozen-plans.json", "results/wildfire/campaign-q/stage/cq2-window.sh"):
        assert hashlib.sha256(git_show(path)).hexdigest() == hashlib.sha256((REPO / path).read_bytes()).hexdigest(), path
    assert hashlib.sha256((REPO / "tools/wildfire/campaign.py").read_bytes()).hexdigest().startswith("d37f3add")
    assert hashlib.sha256((REPO / "tools/deploy/qwen4-campaign.sh").read_bytes()).hexdigest().startswith("df6313e7")
    old = git_show("docs/QUANTIZATION_EXECUTION_LEDGER.md")
    now = (REPO / "docs/QUANTIZATION_EXECUTION_LEDGER.md").read_bytes()
    assert now.startswith(old), "the ledger was rewritten, not appended to"
    frozen = git_show(LEDGER, FREEZE)
    assert M["ledger_untouched"]["sha256"] == hashlib.sha256(frozen).hexdigest() and M["ledger_untouched"]["bytes"] == len(frozen)
    assert frozen.startswith(old) and now.startswith(frozen), "the ledger at the freeze is a byte prefix of the current ledger (append-only since the freeze)"
    assert not list((REPO / "recipes/foxfire/wildfire/campaign-q").glob("f-*"))
def test_superseded_v1_authorizations_stay_unusable_and_no_f_plan_matches_any_ledger_authorization(tmp_path):
    from foxfire_quantize import ledger
    entries = ledger.read_entries(REPO / "docs/QUANTIZATION_EXECUTION_LEDGER.md")
    auths = [e for e in entries if e.get("kind") == "authorization"]
    v1 = [e for e in auths if str(e.get("auth_id", "")).startswith(("aa1a64b5", "d70391e4"))]
    assert {e["auth_id"][:8] for e in v1} == {"aa1a64b5", "d70391e4"}
    cons = [e for e in entries if e.get("kind") == "consumption"]
    used = {e.get(k) for e in cons for k in ("auth_id", "authorization", "authorization_id")}
    assert not any(e["auth_id"] in used for e in v1), "the superseded authorizations were never consumed and bind no runnable plan"
    frozen_path = tmp_path / "ledger-at-freeze.md"
    frozen_path.write_bytes(git_show(LEDGER, FREEZE))
    frozen_ids = {json.dumps(e, sort_keys=True) for e in ledger.read_entries(frozen_path)}
    n_frozen = len(ledger.read_entries(frozen_path))
    assert [json.dumps(e, sort_keys=True) for e in entries[:n_frozen]] == [json.dumps(e, sort_keys=True) for e in ledger.read_entries(frozen_path)]
    f_ids = {p["experiment_id"] for p in PLANS}
    for p in PLANS:
        for i, e in enumerate(entries):
            if e.get("kind") != "authorization":
                continue
            matches = e.get("experiment_id") == p["experiment_id"] or e.get("step") == p["authorization_step"] or e.get("plan_sha256") in (p["plan_sha256_precomputed"], p["spec_sha256"])
            if not matches:
                continue
            # an authorization matching an F plan exists only because Campaign F ran: it must be recorded after the freeze, bind that plan exactly, and be used at most once
            assert i >= n_frozen and json.dumps(e, sort_keys=True) not in frozen_ids, (p["experiment_id"], e["auth_id"], "recorded before the freeze")
            assert e["experiment_id"] == p["experiment_id"] and e["step"] == p["authorization_step"] and e.get("single_use") is True, (p["experiment_id"], e["auth_id"])
            assert sum(1 for c in cons if c.get("authorization_id") == e["auth_id"]) <= 1, (p["experiment_id"], e["auth_id"], "consumed more than once")
    assert all(e.get("experiment_id") not in f_ids for e in entries[:n_frozen] if e.get("kind") == "authorization")
    assert M["superseded_v1_authorizations"]["ids"] == ["aa1a64b5", "d70391e4"]
def test_every_plan_passes_the_cli_conformance_gate_and_the_engine_rules_in_the_facts():
    specs = {p["experiment_id"]: SPECS[p["experiment_id"]] for p in PLANS}
    assert cc.check_plans(specs, {v: k for k, v in gf.SUFFIX.items()}, gf.IDENT)[0] == []
    assert cc.main(["check", "--plans", str(REPO / "recipes/foxfire/wildfire/campaign-f")]) == 0
    assert M["cli_conformance"]["commands_checked"] >= 40
    for pid, s in SPECS.items():
        for c in s["commands"]:
            a = c["argv"]
            assert "--batch" not in a, "server concurrency is --max-running"
            b, words = engine_args(a)
            if b is None:
                continue
            if words and words[0] != "serve" and "--serve" not in words:         # generate mode refuses --spec < 2
                assert int(words[words.index("--spec") + 1]) >= 2, c["id"]
            if "serve" in words[:1] and words[words.index("--spec") + 1] == "0":    # a no-speculation reference is serve with --spec 0 and loads no drafter
                assert "--drafter" not in words and "--draft-log" not in words, c["id"]
            if "--ppl-out" in words:                                                 # teacher-forced steps go through serve_stdin with the guards
                assert "tools/wildfire/serve_stdin.py" in a and "--require-done" in a and "--require-file" in a, c["id"]
        assert all(c["timeout_s"] > 0 for c in s["commands"])
    assert any(w[words_i] == "0" for p in PLANS for c in SPECS[p["experiment_id"]]["commands"] for w in [engine_args(c["argv"])[1]] if "--spec" in w for words_i in [w.index("--spec") + 1])
def test_every_dflash2_step_names_its_precision_explicitly_is_followed_by_a_repr_check_and_runs_in_serve_mode():
    n = 0
    for p in PLANS:
        steps = SPECS[p["experiment_id"]]["commands"]
        for i, c in enumerate(steps):
            b, words = engine_args(c["argv"])
            if b is None or "--drafter" not in words or words[words.index("--drafter") + 1] != "dflash2":
                continue
            n += 1
            assert words.count("--dflash2-weights") == 1 and words[words.index("--dflash2-weights") + 1] in ("bf16", "nvfp4"), c["id"]
            want = words[words.index("--dflash2-weights") + 1]
            assert words[0] == "serve", "the generate loop never drafts with the block drafter"
            nxt = steps[i + 1]
            assert nxt["id"] == c["id"] + "-repr" and nxt["argv"][nxt["argv"].index("--want") + 1] == want and "dflash2_repr_check.py" in " ".join(nxt["argv"]) and "updf" in nxt["argv"]
            assert b == "${FOXFIRE_ENGINE_BIN_UPDF}" and "${FOXFIRE_PACK_DFLASH2}" in c["argv"]
    assert n == 7                                  # F-01 x2, F-02 x3, F-03 x1, F-04 x1
    assert rc.check_cells({"cells": [{"id": x, "argv": engine_args(c["argv"])[1], "mode": "serve"} for p in PLANS for x, c in [(c["id"], c) for c in SPECS[p["experiment_id"]]["commands"]]]}) == []
def test_f02_captures_features_with_the_dump_proposal_log_and_no_capture_and_never_measures_performance():
    p = SPECS[BY_GATE["F-02"]["experiment_id"]]
    cells = [c for c in p["commands"] if c["id"].startswith("f02-dump") and not c["id"].endswith("-repr")]
    assert len(cells) == 3
    for c in cells:
        words = engine_args(c["argv"])[1]
        assert "--no-capture" in words and "--suffix-draft" in words and words[words.index("--suffix-draft") + 1] == "0"
        assert {"BASALT_QWEN4_PROPOSAL_LOG", "BASALT_QWEN4_DFLASH2_DUMP", "BASALT_QWEN4_DFLASH2_DUMP_DRAFTS"} <= set(c["env"])
        assert c["env"]["BASALT_QWEN4_DFLASH2_DUMP"].startswith("${FOXFIRE_RUN_ROOT}/" + c["id"] + "/") and "--mkdir" in c["argv"]
    assert [engine_args(c["argv"])[1][engine_args(c["argv"])[1].index("--prefill") + 1] for c in cells] == ["256", "256", "1024"]
    d = M["decisions"]
    assert next(x for x in d if x["id"] == "feature-dump-cell")["evidence"].count("no reference implementation") == 1
def test_decisions_trim_and_omissions_are_recorded_and_the_novel_workloads_exclude_copy_for_dflash2():
    for g in ("F-03", "F-04"):
        for r in BY_GATE[g]["cells"]:
            items = (r["workload"] or {}).get("requests")
            if items:
                assert all(not i.startswith("repo_copy") for i in items) and len(items) == 6
    ids = {r["cell"] for p in PLANS for r in p["cells"] if r.get("cell")}
    assert len(ids) == sum(len([r for r in p["cells"] if r.get("cell")]) for p in PLANS)
    assert {x["id"] for x in M["omitted"]} >= {"dflash2/depth-sweep", "f-cells/256K"}
    assert {x["id"] for x in M["decisions"]} >= {"feature-dump-cell", "window-count", "f03-f04-guard", "matrix-trim"}
def test_every_cell_has_assertions_acceptance_controls_workload_identity_and_a_known_engine():
    ident = set(gf.IDENT["engines"])
    for p in PLANS:
        assert p["control"].strip() and p["acceptance"]
        steps = {c["id"]: c for c in SPECS[p["experiment_id"]]["commands"]}
        assert list(steps) == p["steps"] and p["cells"][0]["kind"] == "version"
        for r in p["cells"]:
            if r.get("cell") is None:
                continue
            assert r["engine"] in ident and r["evidence_class"] in o2_cells.EVIDENCE_CLASSES and r["assertions"] and r["timeout_s"] == gf.CELLS[r["cell"]]["worst_s"] == steps[r["step"]]["timeout_s"]
            if r["mode"] != "cpu":
                assert r["workload"], r["cell"]
            if r["comparison"]:
                assert set(r["controls"]) >= set(o2_cells.CONTROL_KEYS) and all(v.strip() for v in r["controls"].values())
def test_engines_and_packs_are_bound_to_identities_and_the_updf_candidate_has_sm120_evidence_and_no_new_pack():
    eng = M["identity"]["engines"]
    assert set(eng) == {"A", "UP", "UPDIAG", "UPDF"} and M["identity"]["new_pack"] is None
    fb = json.loads((REPO / "results/wildfire/firebreak/identities.json").read_text())["engines"]["UPDF"]
    for k, v in eng.items():
        assert v["out"] == gf.IDENT["engines"][k]["store_path"] and v["bin_sha256"] == gf.IDENT["engines"][k]["bin_sha256"]
        assert (REPO / v["closure_manifest"]).exists() and v["out"] in (REPO / v["closure_manifest"]).read_text()
    assert eng["UPDF"]["out"] == fb["store_path"] and eng["UPDF"]["bin_sha256"] == fb["bin_sha256"] and fb["nar_hash"] in (REPO / fb["closure_manifest"]).read_text()
    assert fb["sass_evidence"]["sm_120"] >= 1 and fb["sass_evidence"]["equal_to_UP"] is True and fb["sass_evidence"]["cubins"] == 104
    lines = (REPO / fb["sass_evidence"]["cubin_sha256_list"]).read_text()
    assert hashlib.sha256(lines.encode()).hexdigest() == fb["sass_evidence"]["cubin_sha256_list_sha256"]
    assert M["identity"]["pack_sha256"] == gf.IDENT["pack"]["r0"]["sha256"] and M["identity"]["pack_dflash2_sha256"] == gf.IDENT["pack"]["r0_dflash2"]["sha256"]
    for s in SPECS.values():
        assert s["write_prefixes"] == ["${FOXFIRE_RUN_ROOT}"] and not any("FL_USER" in " ".join(c["argv"]) for c in s["commands"])
        assert {"FOXFIRE_ENGINE_BIN_UPDF", "FOXFIRE_ENGINE_BIN_UP"} & set(s["variables"]) or "FOXFIRE_ENGINE_BIN_UPDIAG" in s["variables"]
def test_no_plan_uses_ncu_and_the_only_profiler_is_nsys_in_f07a_with_a_bounded_duration():
    for p in PLANS:
        text = json.dumps(SPECS[p["experiment_id"]])
        assert "FOXFIRE_NCU_BIN" not in text
        assert ("FOXFIRE_NSYS_BIN" in text) == (p["gate"] == "F-07a")
    durations = [int(a.split("=")[1]) for c in SPECS[BY_GATE["F-07a"]["experiment_id"]]["commands"] for a in c["argv"] if a.startswith("--duration=")]
    assert durations and max(durations) <= 150
def test_stage_scripts_bind_identities_per_window_and_never_touch_the_window_script():
    st = REPO / "results/wildfire/campaign-f/stage"
    win, auth = (st / "cf-window.sh").read_text(), (st / "cf-authorize.sh").read_text()
    n = len(M["windows"])
    for t in (win, auth):
        assert "@HOST_MANIFEST_SHA@" in t and "stage script identities are not bound" in t
        for k, v in M["identity"]["engines"].items():
            assert v["bin_sha256"] in t and v["out"] in t, k
        assert M["identity"]["pack_sha256"][:8] in t and M["identity"]["pack_dflash2_sha256"][:8] in t and str(M["identity"]["pack_dflash2_bytes"]) in t
        assert hashlib.sha256((REPO / "tools/wildfire/campaign.py").read_bytes()).hexdigest() in t
        assert subprocess.run(["bash", "-n", "-c", t], capture_output=True).returncode == 0
        assert "|".join(str(i) for i in range(1, n + 1)) in t
    assert "record_authorization" in auth and "p[\"window\"] == int(sys.argv[3])" in auth and "record_authorization" not in win and "cf-host-frozen-plans.json" in auth
    assert "export FL_SANDBOX=1" in win and "FL_USER" not in win and f'run "$M" "$W" {gf.CAP_S}' in win
    assert not [ln for ln in win.splitlines() if "qwen4-window.sh" in ln and not ln.startswith("#")]
def test_owner_request_lists_every_gate_with_its_commands_and_every_placeholder():
    doc = (REPO / "docs/FIREBREAK_CAMPAIGN_F_OWNER_REQUEST.md").read_text()
    staged = gf.load_staged()
    assert ("NOT AUTHORIZED, NOT RECORDED, HOST-FROZEN" if staged else "NOT AUTHORIZED, NOT RECORDED, NOT HOST-FROZEN") in doc and "2,700 s" in doc
    for p in PLANS:
        assert f"`{p['experiment_id']}`" in doc and p["gate"] in doc
        for s in p["steps"]:
            assert f"`{s}`" in doc, s
    assert f_gates.VERDICT_PATH in doc and "aa1a64b5" in doc and "d70391e4" in doc and "Not authorized" in doc
    if staged:
        assert "filled at staging" not in doc and staged["archive_sha256"] in doc and staged["tree_digest"] in doc and staged["host_manifest_sha256"] in doc
        assert all(h in doc for h in staged["host_plan_sha256"].values()) and set(staged["host_plan_sha256"]) == {p["experiment_id"] for p in PLANS}
        assert all(n in doc for n in staged["engine_nar"].values())
    else:
        assert doc.count("filled at staging") >= 3
def test_flake_additions_are_new_outputs_only_and_every_new_candidate_build_uses_fast_jobs():
    old = git_show("flake.nix").decode().splitlines()
    new = (REPO / "flake.nix").read_text().splitlines()
    import difflib
    removed = [ln for ln in difflib.unified_diff(old, new, lineterm="", n=0) if ln.startswith("-") and not ln.startswith("---")]
    assert removed == [], "an existing flake line changed"
    added = [ln for ln in new if ln not in old]
    mk = [i for i, ln in enumerate(new) if ln not in old and "mk {" in ln]
    assert mk and all("jobs = fastJobs;" in " ".join(new[i:i + 6]) for i in mk)
    assert any("basalt-upstream-dflash2" in ln for ln in added)
def test_f_gates_same_outputs_verdict_and_precondition(tmp_path):
    assert f_gates.same_outputs({"a": "x"}, {"a": "x"}) == (True, [])
    assert not f_gates.same_outputs({"a": "x"}, {"a": "y"})[0] and not f_gates.same_outputs({"a": ""}, {"a": ""})[0] and not f_gates.same_outputs({"a": "x"}, {"b": "x"})[0]
    pa = {"classification": "sound", "evidence": {"windows": 9}, "counters": {"violations": []}}
    ok = {"want": "bf16", "verdict": "pass"}
    assert f_gates.decide(pa, [ok]) == ("proceed", [])
    for bad_pa, bad_rc in ((dict(pa, classification="proposal_defect"), ok), (dict(pa, evidence={"windows": 2}), ok), (pa, {"want": "bf16", "verdict": "mismatch"}),
                           (dict(pa, counters={"violations": ["x"]}), ok), (pa, None)):
        v, why = f_gates.decide(bad_pa, [bad_rc] if bad_rc else [])
        assert v == "stop" and why
    (tmp_path / "pa.json").write_text(json.dumps(pa))
    (tmp_path / "r.json").write_text(json.dumps(ok))
    v = tmp_path / "verdict.json"
    assert f_gates.main(["precondition", "--verdict", str(v)]) == 5, "an absent verdict refuses"
    assert f_gates.main(["write-verdict", "--analysis", str(tmp_path / "pa.json"), "--repr", str(tmp_path / "r.json"), "--out", str(v)]) == 0
    assert f_gates.main(["precondition", "--verdict", str(v)]) == 0
    d = json.loads(v.read_text())
    d["verdict"] = "stop"
    v.write_text(json.dumps(d))
    assert f_gates.main(["precondition", "--verdict", str(v)]) == 5
    v.write_text("not json")
    assert f_gates.main(["precondition", "--verdict", str(v)]) == 5 and f_gates.main(["bogus"]) == 2
def test_repr_check_reads_the_server_stdout_through_also(tmp_path):
    line = ("dflash2: weights requested=bf16 loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=790326352 device_weight_bytes=790326352\n"
            "dflash2: dispatch big=bf16 small=bf16 selector=bf16\n")
    (tmp_path / "e").write_text("nothing here\n")
    (tmp_path / "o").write_text(line)
    assert rc.main(["check", "--stderr", str(tmp_path / "e"), "--want", "bf16"]) == 5
    assert rc.main(["check", "--stderr", str(tmp_path / "e"), "--also", str(tmp_path / "o"), "--want", "bf16", "--json", str(tmp_path / "j.json")]) == 0
    assert json.loads((tmp_path / "j.json").read_text())["verdict"] == "pass"
    assert rc.main(["check", "--stderr", str(tmp_path / "e"), "--also", str(tmp_path / "o"), "--want", "nvfp4"]) == 5
    assert rc.main(["check", "--stderr", str(tmp_path / "e"), "--also", str(tmp_path / "missing"), "--want", "bf16"]) == 2
# ------------------------------------------------------------------ rehearsal with stub engines through the real controller
STUB_F = STUB_BASALT.replace('if a and a[0] == "serve":', SERVE_BRANCH + 'if a and a[0] == "serve":', 1).replace("import os, sys\n", "import os, sys, time\n", 1)
def stub_f(key):
    """The stub engine of key `key` with the guard of the real option tables; a `serve` with --dflash2-weights logs the loaded-representation lines the UPDF patch prints (stderr)."""
    s = STUB_F.replace("a = sys.argv[1:]\n", "a = sys.argv[1:]\n" + GUARD % (TOOLS, key), 1)
    return s.replace('if a and a[0] == "serve":\n', 'if a and a[0] == "serve":\n    _w = a[a.index("--dflash2-weights") + 1] if "--dflash2-weights" in a else None\n'
                     '    if _w:\n        _b, _s = ("bf16", "bf16") if _w == "bf16" else ("nvfp4", "q8")\n'
                     '        print("dflash2: weights requested=%s loaded=%s big=%s small=%s tensors bf16=%d q8=%d nvfp4=%d section_bytes=790326352 device_weight_bytes=790326352" % '
                     '(_w, _w, _b, _s, 81 if _w == "bf16" else 46, 0 if _w == "bf16" else 11, 0 if _w == "bf16" else 35), file=sys.stderr, flush=True)\n'
                     '        print("dflash2: dispatch big=%s small=%s selector=bf16" % (_b, _s), file=sys.stderr, flush=True)\n', 1)
SERVE_STUB = """import signal, sys, time
sys.path.insert(0, {tests!r})
from chat_stub import ChatStub
a = sys.argv[1:]
stub = ChatStub(port=int(a[a.index("--port") + 1]))
stub.start()
def stop(*_):
    stub.stop()
    sys.exit(0)
signal.signal(signal.SIGINT, stop)
while True:
    time.sleep(0.2)
"""
def _prepare(rig, monkeypatch, gates, verdict=None):
    tmp, root = rig["tmp"], rig["root"]
    shutil.copytree(REPO / "results/wildfire/firebreak", root / "results/wildfire/firebreak", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO / "results/wildfire/cli-options", root / "results/wildfire/cli-options")
    shutil.copytree(REPO / "results/wildfire/overdrive2", root / "results/wildfire/overdrive2", ignore=shutil.ignore_patterns("__pycache__"))
    tests = str(REPO / "tests" / "wildfire")
    for key, sfx in gf.SUFFIX.items():
        if key == "A":
            continue
        eng = tmp / f"role-{key}" / "engine"
        _exe(eng / "bin" / "basalt", stub_f(key).format(py=sys.executable))
        (eng / "serve_stub.py").write_text(SERVE_STUB.format(tests=tests))
        (tmp / f"closure-{key}.txt").write_text(f"closure of {key}\n")
        for var, val in ((f"FOXFIRE_ENGINE_BIN{sfx}", eng / "bin" / "basalt"), (f"FOXFIRE_ENGINE_ROOT{sfx}", eng), (f"FOXFIRE_CLOSURE_MANIFEST{sfx}", tmp / f"closure-{key}.txt")):
            monkeypatch.setenv(var, str(val))
    (tmp / "pack-dflash2.basalt").write_bytes(b"pack d")
    monkeypatch.setenv("FOXFIRE_PACK_DFLASH2", str(tmp / "pack-dflash2.basalt"))
    m = json.loads(json.dumps(gf.make(out_dir=root / "recipes/foxfire/wildfire/campaign-f")))
    m["host_frozen"] = True
    m["plans"] = [p for p in m["plans"] if p["gate"] in gates]
    for p in m["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(root, p), root, os.environ).plan_sha256
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    return m
def _busy():
    if not free(18190):
        pytest.skip("port in use")
def test_rehearsal_runs_the_diagnosis_window_through_the_real_controller_with_stub_engines(rig, monkeypatch):
    _busy()
    m = _prepare(rig, monkeypatch, {"F-01", "F-02"})
    authorize(rig, m)
    c = controller(rig, m, window=1)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert {i: r["status"] for i, r in recs.items()} == {p["experiment_id"]: "evidence_complete" for p in m["plans"]}, {i: r for i, r in recs.items() if r["status"] != "evidence_complete"}
    assert code == 0 and consumed(rig) == [p["experiment_id"] for p in m["plans"]]
    run = rig["run_root"]
    assert json.loads((run / "f01-bf16-updf-repr" / "repr.json").read_text())["verdict"] == "pass" and json.loads((run / "f01-nvfp4-updf-repr" / "repr.json").read_text())["verdict"] == "pass"
    assert (run / "f01-eq-up" / "outputs.json").exists() and (run / "f02-dump-8k-updf" / "bench.json").exists()
def test_rehearsal_refuses_dflash2_performance_without_the_f02_verdict_and_never_starts_a_server(rig, monkeypatch):
    _busy()
    m = _prepare(rig, monkeypatch, {"F-03", "F-04"})
    authorize(rig, m)
    c = controller(rig, m, window=2)
    c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert all(r["status"] == "failed" and r["failed_commands"] == [p["steps"][1]] for p, r in zip(m["plans"], recs.values())), recs
    for p in m["plans"]:
        assert not any((rig["run_root"] / s).exists() for s in p["steps"][2:] if not s.endswith("-repr")), "a cell started although the precondition failed"
    assert "REFUSED" in (rig["run_root"] / m["plans"][0]["experiment_id"] / f"{m['plans'][0]['steps'][1]}.stdout").read_text()
