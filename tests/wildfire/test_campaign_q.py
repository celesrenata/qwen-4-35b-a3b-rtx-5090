"""OVERDRIVE Campaign Q: the committed manifest, specs, stage scripts and owner request are what the generator produces, the requested plans fit two windows of the
2,700 s cap with the controller's full-budget admission and restoration reserve, cells are independently identified with controls and workload identity, every plan
opens its profiler use with a fail-fast probe, every engine and pack is bound to results/wildfire/overdrive2/identities.json, and the real controller runs the plans with
stub engines (CPU only; nothing here marks a model-quality field as passed and no window script runs)."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import yaml
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tests" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_campaign_q as gq  # noqa: E402
import o2_cells  # noqa: E402
from test_campaign_rehearsal import STUB_BASALT, _exe, authorize, consumed, controller, free, rig, runtime  # noqa: E402,F401
M = json.loads((REPO / "results/wildfire/campaign-q/frozen-plans.json").read_text())
PLANS = M["plans"] + M["reserve_plans"]
SPECS = {p["experiment_id"]: yaml.safe_load((REPO / p["spec_path"]).read_text()) for p in PLANS}
IDS = [p["experiment_id"] for p in M["plans"]]
IDENT = json.loads((REPO / "results/wildfire/overdrive2/identities.json").read_text())
# The stub engines refuse what the real engine refuses (cq-w1-r1: the old stubs accepted any flag, so --spec 0 in generate mode and --batch passed the rehearsal):
# the first lines of every stub call cli_conformance.validate_argv(<engine key>, argv), which reads the committed option tables of the real binaries.
GUARD = """sys.path.insert(0, %r)
import cli_conformance as _cc
_errs = _cc.validate_argv(%r, a)
if _errs:
    print("stub engine refuses its command line (the real engine would): " + "; ".join(_errs), file=sys.stderr); sys.exit(2)
"""
SERVE_BRANCH = """if "--serve" in a:        # the engine's stdin protocol as tools/wildfire/serve_stdin.py drives it: one GEN line, DONE, then QUIT; end of input cancels the request
    import select
    buf = b""
    while b"\\n" not in buf:
        chunk = os.read(0, 65536)
        if not chunk:
            sys.exit(0)
        buf += chunk
    line = buf.split(b"\\n", 1)[0].decode()
    time.sleep(0.2)
    eof = False
    while select.select([0], [], [], 0)[0]:
        chunk = os.read(0, 65536)
        if not chunk:
            eof = True
            break
        buf += chunk
    if not line.startswith("GEN "):
        print("ERR stub: bad protocol"); sys.exit(0)
    n = int(line.split()[1])
    if "--ppl-out" in a:
        out = a[a.index("--ppl-out") + 1]
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w").write("" if eof else "stub rows\\n")
    elif not eof:
        for i in range(n):
            print("T", 1000 + i, flush=True)
    print("DONE", 0 if eof else n, 5, 1.0, 1.0, "cancel" if eof else "length", 0, 0, 0, flush=True)
    while not eof and b"QUIT" not in buf:
        chunk = os.read(0, 65536)
        if not chunk:
            break
        buf += chunk
    sys.exit(0)
"""
TOOLS = str(REPO / "tools" / "wildfire")
STUB_Q = STUB_BASALT.replace('if a and a[0] == "serve":', SERVE_BRANCH + 'if a and a[0] == "serve":', 1).replace("import os, sys\n", "import os, sys, time\n", 1)
def stub_q(key):
    """The stub engine of engine `key` with the guard of the real option tables."""
    return STUB_Q.replace("a = sys.argv[1:]\n", "a = sys.argv[1:]\n" + GUARD % (TOOLS, key), 1)
SERVE_STUB = """import sys
sys.path.insert(0, {tests!r})
import stub_server
a = sys.argv[1:]
args = ["--port", a[a.index("--port") + 1]]
if "--spec" in a and int(a[a.index("--spec") + 1]) > 0:
    args.append("--spec")
if "--draft-log" in a:
    args += ["--draft-log", a[a.index("--draft-log") + 1]]
sys.exit(stub_server.main(args))
"""
PROFILER_STUB = """#!{py}
import os, sys
a = sys.argv[1:]
if a == ["--version"]:
    print("stub profiler"); sys.exit(0)
out = a[a.index("-o") + 1]
for ext in {exts}:
    open(out + ext, "w").write("stub")
for i, x in enumerate(a):
    if x.startswith("/") and os.path.isfile(x) and os.access(x, os.X_OK):
        os.execv(x, a[i:])
sys.exit(4)
"""
BENCH_STUB = "#!{py}\nimport sys\nsys.exit(0)\n"
def argv_of(plan_id, step):
    return next(c["argv"] for c in SPECS[plan_id]["commands"] if c["id"] == step)
def test_committed_manifest_specs_stage_scripts_and_request_equal_generated(tmp_path):
    fresh = gq.make(out_dir=tmp_path)
    assert json.loads(json.dumps(fresh, sort_keys=True)) == M
    for p in PLANS:
        assert (tmp_path / pathlib.Path(p["spec_path"]).name).read_text().split("\n", 2)[2] == (REPO / p["spec_path"]).read_text().split("\n", 2)[2]
    for name, text in gq.stage_scripts(fresh).items():
        assert (REPO / "results/wildfire/campaign-q/stage" / name).read_text() == text
    mp = REPO / "results/wildfire/campaign-q/frozen-plans.json"
    assert (REPO / "docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md").read_text() == gq.render_request(M, hashlib.sha256(mp.read_bytes()).hexdigest(), gq.load_staged())
    assert mp.read_text() == json.dumps(fresh, indent=1, sort_keys=True) + "\n"
    assert sorted(p.name for p in (REPO / "recipes/foxfire/wildfire/campaign-q").glob("*.yaml")) == sorted(pathlib.Path(p["spec_path"]).name for p in PLANS)
def test_two_windows_each_fit_the_cap_and_every_plan_is_in_priority_order():
    assert [w["index"] for w in M["windows"]] == [1, 2] and all(w["total_s"] == w["max_outage_s"] == gq.CAP_S == 2700 for w in M["windows"])
    order = [p["experiment_id"] for p in PLANS]
    assert order == [d["id"] for d in gq.PLAN_DEFS]
    assert order[:4] == ["q-01-upstream-correctness-v2", "q-02-dflash2-v2", "q-03-longctx-speculation-8k-v2", "q-04-multisequence-state-cache-v2"]
    assert order[4:] == ["q-05-upstream-cuda133-vs-135-v2", "q-05b-prefill-quality-v2", "q-06-kv-allocation-components-v2", "q-07-four-over-six-numerical-v2", "q-08a-ncu-graph-probe-v2",
                         "q-08b-ncu-eager-probe-v2", "q-08c-ncu-kernel-replay-v2", "q-09-expert-e2e-benchmark-v2"]
    assert [p["window"] for p in M["plans"]] == [1, 1, 2, 2] and all(not p["requested"] and p["window"] is None for p in M["reserve_plans"])
    assert all(p["plan_sha256"] is None and len(p["plan_sha256_precomputed"]) == 64 for p in PLANS)
    # correctness plans come before every performance-only plan; the deferrable/reserve plans are never ahead of a requested one
    assert [p["priority"] for p in M["plans"]] == ["core"] * 4 and {p["priority"] for p in M["reserve_plans"]} == {"reserve"}
def test_requested_windows_and_every_reserve_plan_fit_with_the_controllers_full_budget_admission_and_reserve():
    b = M["budgets"]
    reserve = b["restore_s"] + b["kill_grace_s"]
    for p in PLANS:
        assert p["estimate_s"] == sum(p["step_timeouts_s"].values()) + gq.FREEZE_S + gq.RELEASE_S
        monitor = 2 * 1.0 + cp.GPU_QUERY_TIMEOUT_S + cp.SPAWN_SLACK_S + cp.PORT_TIMEOUT_S * len(p["ports"])
        adm = p["estimate_s"] + cp.EXEC_ALLOWANCE_S + b["kill_grace_s"] + b["gpu_free_s"] + monitor
        assert adm == pytest.approx(p["admission_total_s"])
        assert adm + reserve + gq.START_MARGIN_S <= gq.CAP_S, p["experiment_id"]               # each plan fits a window alone
    for w in M["windows"]:
        total = sum(p["admission_total_s"] for p in M["plans"] if p["window"] == w["index"])
        assert total + reserve + gq.START_MARGIN_S <= gq.CAP_S, w                                  # the window's plans together, each at its full worst case
        assert w["core_worst_case_admission_s"] == pytest.approx(total + reserve + gq.START_MARGIN_S) and w["core_slack_s"] >= 30
    # the fill is strictly in order: the first reserve plan genuinely did not fit the window it was tried against, and nothing after it was promoted
    first = M["reserve_plans"][0]
    w2 = next(w for w in M["windows"] if w["index"] == 2)
    assert w2["core_worst_case_admission_s"] + first["admission_total_s"] > gq.CAP_S
def test_controller_window_script_and_campaign_o_outputs_are_unchanged():
    for base, paths in (("174cb7e", ("tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-window.sh", "tools/wildfire/partition.py")),
                        ("427b198", ("tools/wildfire/campaign.py", "tools/deploy/qwen4-window.sh", "tools/wildfire/gen_campaign_o.py", "docs/QUANTIZATION_EXECUTION_LEDGER.md",
                                     "results/wildfire/campaign-o/frozen-plans.json", "results/wildfire/campaign-o/stage/co-window.sh", "results/wildfire/campaign-o/stage/co-authorize.sh",
                                     "patches/basalt/series", "flake.lock"))):
        for path in paths:
            old = subprocess.run(["git", "show", f"{base}:{path}"], cwd=REPO, capture_output=True)
            if old.returncode:
                pytest.skip("base commit not available")
            if path == "docs/QUANTIZATION_EXECUTION_LEDGER.md":            # append-only: the authorizations recorded since the base only ever add entries
                assert (REPO / path).read_bytes().startswith(old.stdout), "the ledger was rewritten, not appended to"
                continue
            assert hashlib.sha256(old.stdout).hexdigest() == hashlib.sha256((REPO / path).read_bytes()).hexdigest(), path
    assert not list((REPO / "recipes/foxfire/wildfire/campaign-o").glob("q-*")) and not list((REPO / "recipes/foxfire/wildfire/campaign-q").glob("o-*"))
def test_every_cell_is_independently_identified_with_evidence_class_assertions_controls_and_workload():
    all_cells = {c["id"]: c for c in o2_cells.load_all()}
    for p in PLANS:
        assert p["control"].strip() and p["acceptance"] and all(a.strip() for a in p["acceptance"]), p["experiment_id"]
        steps = {c["id"]: c for c in SPECS[p["experiment_id"]]["commands"]}
        assert list(steps) == p["steps"] and [c["step"] for c in p["cells"]] == p["steps"]
        for r in p["cells"]:
            if r.get("cell") is None:
                assert r["kind"] == "version" and r["step"].startswith("version_")
                continue
            cell = gq.CELLS[r["cell"]]
            assert r["engine"] in IDENT["engines"] and r["evidence_class"] in o2_cells.EVIDENCE_CLASSES and r["assertions"] and r["acceptance"] is not None
            assert r["workload"], f"{r['cell']}: no workload identity"
            assert r["timeout_s"] == cell["worst_s"] == steps[r["step"]]["timeout_s"], "the step limit is the cell's own worst case"
            if r["comparison"]:
                assert set(r["controls"]) == set(o2_cells.CONTROL_KEYS) and all(v.strip() for v in r["controls"].values())
            assert r["cell"] in all_cells or r["cell"].startswith("q04-")
    assert o2_cells.validate_all([c for c in gq.CELLS.values()], set(IDENT["engines"])) == []
    ids = [r["cell"] for p in PLANS for r in p["cells"] if r.get("cell")]
    assert len(ids) == len(set(ids)), "a cell is in one plan only"
def test_workload_identity_is_declared_for_every_performance_cell_and_matches_the_files():
    from server_regress.workload import hash_ids
    for p in PLANS:
        for r in p["cells"]:
            if r.get("evidence_class") == "qualified performance":
                w = r["workload"]
                assert w.get("prompt_ids_sha256") or w.get("scenarios") or w.get("routing_file") or w.get("harness"), (r["cell"], w)
                if r["mode"] == "generate":
                    assert {"prompt_ids_sha256", "prompt_tokens", "max_tokens", "spec"} <= set(w), (r["cell"], w)
    gen = next(r for p in PLANS for r in p["cells"] if r.get("cell") == "gen-up-c256-s0")
    ids = [int(x) for x in (REPO / "results/wildfire/ids/coding_8K.txt").read_text().replace(",", " ").split()]
    assert gen["workload"]["prompt_ids_sha256"] == hash_ids(ids) and gen["workload"]["prompt_tokens"] == len(ids) == 7663 and gen["workload"]["max_tokens"] == 128
    tf = next(r for p in PLANS for r in p["cells"] if r.get("cell") == "tf-up-c256-t4")
    forced = REPO / tf["workload"]["forced_ids_file"]
    assert hashlib.sha256(forced.read_bytes()).hexdigest() == tf["workload"]["forced_ids_sha256"] and tf["workload"]["ppl_t"] == 4 and tf["workload"]["score_from"] == 7662
    long = next(r for p in PLANS for r in p["cells"] if r.get("cell") == "spec-srv-long-8k-d2-up")
    assert long["workload"]["spec"] == 2 and long["workload"]["prompt_lookup"] is True
    # an unrelated 33-token prompt would be rejected by the same declaration (the O-02 substitution)
    from server_regress.workload import check_workload
    assert check_workload({"prompt_tokens_min": 7000}, {"prompt_tokens": 33})["status"] == "invalid_workload"
def test_engines_and_packs_are_bound_to_identities_json_and_each_cell_names_its_engine():
    eng = M["identity"]["engines"]
    assert set(eng) == {k for k in IDENT["engines"] if k not in ("B", "GW", "UPCPU")}
    for k, v in eng.items():
        assert v["out"] == IDENT["engines"][k]["store_path"] and v["bin_sha256"] == IDENT["engines"][k]["bin_sha256"]
        assert (REPO / v["closure_manifest"]).exists() and v["out"] in (REPO / v["closure_manifest"]).read_text(), k
        assert M["host_vars"]["FOXFIRE_ENGINE_BIN" + v["variable_suffix"]] == v["out"] + "/bin/basalt" if k != "A" else True
    assert M["identity"]["pack_sha256"] == IDENT["pack"]["r0"]["sha256"] and M["identity"]["pack_dflash2_sha256"] == IDENT["pack"]["r0_dflash2"]["sha256"]
    assert IDENT["engines"]["UP135"]["nar_hash"] in (REPO / eng["UP135"]["closure_manifest"]).read_text()
    for pid, s in SPECS.items():
        used = set()
        for c in s["commands"]:
            a = " ".join(c["argv"])
            for k in gq.SUFFIX:
                if gq.binvar(k) in a or ("${FOXFIRE_ENGINE_ROOT" + gq.SUFFIX[k] + "}" in a and k != "A"):
                    used.add(k)
        declared = {k for k in gq.SUFFIX if k != "A" and all(v in s["variables"] for v in gq.engine_vars(k))}
        assert used - {"A"} <= declared and declared <= (used | {r["engine"] for p in PLANS if p["experiment_id"] == pid for r in p["cells"] if r["engine"]}), pid
        packs = {v for v in s["variables"] if v.startswith("FOXFIRE_PACK")}
        assert "FOXFIRE_PACK" in packs
        for c in s["commands"]:
            if "${FOXFIRE_PACK_DFLASH2}" in c["argv"]:
                assert pid == "q-02-dflash2-v2" and "FOXFIRE_PACK_DFLASH2" in packs
    # BF16 and NVFP4 DFlash2 arms load the identical R0D pack; the R0 control is the only arm that loads R0
    q2 = SPECS["q-02-dflash2-v2"]
    r0d = {c["id"] for c in q2["commands"] if "${FOXFIRE_PACK_DFLASH2}" in c["argv"]}
    assert {"df2-r0d-d8-coding8K-up", "df2-r0d-d8w4-coding8K-up", "df2-r0d-mtp2-coding8K-up", "df2-r0d-s0-coding8K-up"} <= r0d and "df2-r0-mtp2-coding8K-up" not in r0d
    assert all("--drafter" in argv_of("q-02-dflash2-v2", i) for i in ("df2-r0d-mtp2-coding8K-up", "df2-r0-mtp2-coding8K-up")) and argv_of("q-02-dflash2-v2", "df2-r0-mtp2-coding8K-up")[argv_of("q-02-dflash2-v2", "df2-r0-mtp2-coding8K-up").index("--drafter") + 1] == "mtp"
def test_candidates_are_never_combined_in_one_cell_and_unset_switch_cells_exist():
    for p in PLANS:
        for r in p["cells"]:
            if r.get("cell") and r["engine"] == "UPDIAG":
                env = gq.CELLS[r["cell"]].get("env") or {}
                assert set(env) <= {"BASALT_QWEN4_DIAG_DISABLE"}
    envs = {r["cell"]: (gq.CELLS[r["cell"]].get("env") or {}).get("BASALT_QWEN4_DIAG_DISABLE") for r in M["plans"][0]["cells"] if r.get("cell") and r["engine"] == "UPDIAG"}
    assert envs["tf-updiag-nohc-c256-t1"] == "hc" and envs["tf-updiag-nomid-c256-t1"] == "mid" and envs["tf-updiag-nohcmid-c256-t1"] == "hc,mid" and envs["gen-updiag-unset-c256-s2"] is None
    steps = [r["cell"] for r in M["plans"][0]["cells"] if r.get("cell")]
    assert steps.index("tf-updiag-nohc-c256-t1") < steps.index("tf-updiag-nohcmid-c256-t1") and steps.index("tf-updiag-nomid-c256-t1") < steps.index("tf-updiag-nohcmid-c256-t1")
def test_correctness_runs_first_controls_precede_candidates_and_serve_references_precede_their_runs():
    steps = [r["cell"] for r in M["plans"][0]["cells"] if r.get("cell")]
    assert steps[:2] == ["gen-up-c256-s0", "gen-up-c256-s2"]                                         # decide numerics versus speculation before anything else
    assert steps.index("tf-a-c256-t1") < steps.index("tf-up-c256-t1") < steps.index("tf-up-c256-t4")
    q2 = [r["cell"] for r in M["plans"][1]["cells"] if r.get("cell")]
    assert [c for c in q2 if c.startswith("df2-tf")] == q2[:2], "teacher-forced DFlash2 rows before the performance arms"
    for p in PLANS:
        done = set()
        for r in p["cells"]:
            if r.get("reference_cell") and r["mode"] == "serve":
                assert r["reference_cell"] in done, (p["experiment_id"], r["cell"])
            done.add(r.get("cell"))
    for p in M["plans"]:
        assert p["cells"][0]["kind"] == "version" and (p["cells"][0]["engine"] == "A" or "A" not in {r["engine"] for r in p["cells"]}), "a version step opens every plan, the control's first"
def test_no_step_uses_a_profiler_without_a_fail_fast_probe_first():
    seen = 0
    for p in PLANS:
        first = None
        for r in p["cells"]:
            prof = r.get("profiler")
            argv = argv_of(p["experiment_id"], r["step"])
            assert bool(prof) == bool({"${FOXFIRE_NCU_BIN}", "${FOXFIRE_NSYS_BIN}"} & set(argv)), r["step"]
            if prof:
                seen += 1
                first = first or r
                assert first["profiler"]["fail_fast_probe"] and first["timeout_s"] <= gq.PROBE_MAX_S, (p["experiment_id"], first["step"])
                if prof["tool"] == "ncu":
                    assert prof["launch_count"] is not None and prof["launch_count"] <= 3, r["step"]
                    assert "--replay-mode" in argv and argv[argv.index("--clock-control") + 1] == "none", "no change of GPU clocks"
                else:
                    assert prof["duration_s"] is not None and prof["duration_s"] <= 60, r["step"]
    assert seen == 7                                                                                  # graph probe, eager count, eager probe, four replay programs
    assert not any("ncu" in (r.get("profiler") or {}).get("tool", "") for p in M["plans"] for r in p["cells"]), "no requested plan profiles with Nsight Compute"
    assert not any("FL_USER" in " ".join(c["argv"]) for s in SPECS.values() for c in s["commands"])
    assert [p["experiment_id"] for p in M["reserve_plans"] if any(r.get("profiler") for r in p["cells"])] == ["q-08a-ncu-graph-probe-v2", "q-08b-ncu-eager-probe-v2", "q-08c-ncu-kernel-replay-v2"]
def test_requested_plans_keep_the_pack_read_only_the_ports_free_and_the_run_roots_distinct():
    assert M["windows"][0]["run_root"] != M["windows"][1]["run_root"] and {p["run_root"] for p in M["plans"] if p["window"] == 1} == {M["windows"][0]["run_root"]}
    assert all(p["ports"] == [18190] for p in M["plans"][2:]) and all(not p["ports"] for p in M["plans"][:2])
    for s in SPECS.values():
        assert s["write_prefixes"] == ["${FOXFIRE_RUN_ROOT}"]
        for c in s["commands"]:
            assert not any(a.startswith("--out") and "FOXFIRE_PACK" in a for a in c["argv"])
def test_stage_scripts_bind_identities_and_never_touch_the_window_script_or_the_unit_user():
    st = REPO / "results/wildfire/campaign-q/stage"
    win, auth = (st / "cq2-window.sh").read_text(), (st / "cq2-authorize.sh").read_text()
    for t in (win, auth):
        assert "@HOST_MANIFEST_SHA@" in t and "stage script identities are not bound" in t
        for k, v in M["identity"]["engines"].items():
            assert (v["bin_sha256"] in t and v["out"] in t) == v["requested"], k
        assert M["identity"]["pack_sha256"][:8] in t and M["identity"]["pack_dflash2_sha256"][:8] in t and str(M["identity"]["pack_dflash2_bytes"]) in t
        assert hashlib.sha256((REPO / "tools/wildfire/campaign.py").read_bytes()).hexdigest() in t
        assert subprocess.run(["bash", "-n", "-c", t], capture_output=True).returncode == 0
    assert "FL_USER" not in win and "export FL_SANDBOX=1" in win and 'run "$M" "$W" 2700' in win and "case \"$W\" in 1|2)" in win
    assert "record_authorization" in auth and "record_authorization" not in win and "cq2-host-frozen-plans.json" in auth
    assert not [ln for ln in win.splitlines() if "qwen4-window.sh" in ln and not ln.startswith("#")]
    assert {k for k, v in M["identity"]["engines"].items() if v["requested"]} == {"A", "UP", "UPDIAG"}
def test_owner_request_names_the_root_masking_question_the_windows_and_every_placeholder():
    doc = (REPO / "docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md").read_text()
    staged = gq.load_staged()
    assert ("NOT AUTHORIZED, NOT RECORDED, HOST-FROZEN" if staged else "NOT AUTHORIZED, NOT RECORDED, NOT HOST-FROZEN") in doc
    assert "isolated privileged profiling" in doc and "b09c5dd9" in doc and "2,700 s" in doc
    for p in PLANS:
        assert f"`{p['experiment_id']}`" in doc and p["plan_sha256_precomputed"][:16] in doc
    if staged:   # after the host freeze every placeholder is filled with a host value
        assert "filled at staging" not in doc and staged["archive_sha256"] in doc and staged["tree_digest"] in doc and staged["host_manifest_sha256"] in doc
        assert all(h in doc for h in staged["host_plan_sha256"].values()) and set(staged["host_plan_sha256"]) == {p["experiment_id"] for p in M["plans"]}
        assert all(n in doc for n in staged["engine_nar"].values()) and staged["pack_dflash2_sha256_on_host"] == M["identity"]["pack_dflash2_sha256"]
    else:
        assert doc.count("filled at staging") >= 4
    for k, v in M["identity"]["engines"].items():
        assert v["bin_sha256"][:8] in doc and v["out"] in doc
    assert "Reserve plans" in doc and "not requested" in doc.lower() or "NOT requested" in doc
def test_status_doc_has_every_identity_the_skipped_tests_and_the_not_reached_list():
    doc = (REPO / "docs/OVERDRIVE_CPU_PHASE2_STATUS.md").read_text()
    for k, v in IDENT["engines"].items():
        assert v["store_path"] in doc and v["bin_sha256"] in doc, k
        nar = v.get("nar_hash") or (gq.load_staged() or {}).get("engine_nar", {}).get(k)
        assert nar in doc if nar else "not staged (CPU test build" in doc
    assert IDENT["pack"]["r0"]["sha256"] in doc and IDENT["pack"]["r0_dflash2"]["sha256"] in doc
    for name in ("test_decode_output", "test_f6_contract", "test_leak_check", "test_modelopt_adapter", "test_prompt_parity"):
        assert name in doc
    assert "Unresolved correctness dependency" in doc and "Not reached, with reasons" in doc and "Patch 0009" in doc
    for p in PLANS:
        assert f"`{p['experiment_id']}`" in doc and p["plan_sha256_precomputed"][:16] in doc
def test_closure_manifests_of_every_engine_have_the_store_path_and_the_builders_nar_hash_format():
    for k, v in M["identity"]["engines"].items():
        lines = (REPO / v["closure_manifest"]).read_text().splitlines()
        assert lines and all(re.match(r"^sha256-[A-Za-z0-9+/]{43}= \d+ /nix/store/[0-9a-z]{32}-\S+$", ln) for ln in lines), k
        assert lines == sorted(lines, key=lambda ln: (ln.split(" ", 2)[0], ln.split(" ", 2)[2])) and len({ln.split(" ", 2)[2] for ln in lines}) == len(lines)
# ------------------------------------------------------------------ rehearsal with stub engines through the real controller
def _prepare(rig, monkeypatch, plans, windows):
    tmp, root = rig["tmp"], rig["root"]
    shutil.copytree(REPO / "results/wildfire/overdrive2", root / "results/wildfire/overdrive2", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "results/wildfire/upstream").mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "results/wildfire/upstream/gate-cells.json", root / "results/wildfire/upstream/gate-cells.json")
    tests = str(REPO / "tests" / "wildfire")
    replay = sorted({a.rsplit("/", 1)[1] for p in plans for c in SPECS[p["experiment_id"]]["commands"] for a in c["argv"] if "/bin/ncu_replay_" in a})
    for key, sfx in gq.SUFFIX.items():
        if key in ("A", "B", "GW"):
            continue
        eng = tmp / f"role-{key}" / "engine"
        _exe(eng / "bin" / "basalt", stub_q(key).format(py=sys.executable))
        for name in replay if key == "NCUREPLAY" else []:
            _exe(eng / "bin" / name, BENCH_STUB.format(py=sys.executable))
        _exe(eng / "bin" / "qwen4exp_expert_e2e_bench", BENCH_STUB.format(py=sys.executable))
        (eng / "serve_stub.py").write_text(SERVE_STUB.format(tests=tests))
        (tmp / f"closure-{key}.txt").write_text(f"closure of {key}\n")
        for var, val in ((f"FOXFIRE_ENGINE_BIN{sfx}", eng / "bin" / "basalt"), (f"FOXFIRE_ENGINE_ROOT{sfx}", eng), (f"FOXFIRE_CLOSURE_MANIFEST{sfx}", tmp / f"closure-{key}.txt")):
            monkeypatch.setenv(var, str(val))
    ctrl = tmp / "role-control" / "engine"
    _exe(ctrl / "bin" / "basalt", stub_q("A").format(py=sys.executable))
    (ctrl / "serve_stub.py").write_text(SERVE_STUB.format(tests=tests))
    monkeypatch.setenv("FOXFIRE_ENGINE_BIN", str(ctrl / "bin" / "basalt"))
    monkeypatch.setenv("FOXFIRE_ENGINE_ROOT", str(ctrl))
    monkeypatch.setenv("FOXFIRE_E2E_BIN", str(tmp / "role-E2E" / "engine" / "bin" / "qwen4exp_expert_e2e_bench"))
    (tmp / "pack-dflash2.basalt").write_bytes(b"pack d")
    monkeypatch.setenv("FOXFIRE_PACK_DFLASH2", str(tmp / "pack-dflash2.basalt"))
    ncu, nsys = tmp / "ncu-root", tmp / "nsys-root2"
    _exe(ncu / "bin" / "ncu", PROFILER_STUB.format(py=sys.executable, exts=[".ncu-rep"]))
    _exe(nsys / "bin" / "nsys", PROFILER_STUB.format(py=sys.executable, exts=[".nsys-rep", ".sqlite"]))
    for var, val in (("FOXFIRE_NCU_BIN", ncu / "bin" / "ncu"), ("FOXFIRE_NCU_ROOT", ncu), ("FOXFIRE_NSYS_BIN", nsys / "bin" / "nsys"), ("FOXFIRE_NSYS_ROOT", nsys)):
        monkeypatch.setenv(var, str(val))
    out = root / "recipes/foxfire/wildfire/campaign-q"
    m = gq.make(out_dir=out)
    m = json.loads(json.dumps(m))
    chosen = [p for p in (m["plans"] + m["reserve_plans"]) if p["experiment_id"] in {x["experiment_id"] for x in plans}]
    m["host_frozen"] = True
    m["plans"], m["reserve_plans"] = chosen, []
    for p in chosen:
        p["window"] = windows[p["experiment_id"]]
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(root, p), root, os.environ).plan_sha256
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    return m
def _skip_if_busy():
    if not free(18190):
        pytest.skip("port in use")
def test_rehearsal_runs_window_one_through_the_real_controller_with_stub_engines(rig, monkeypatch):
    _skip_if_busy()
    plans = M["plans"][:2]
    m = _prepare(rig, monkeypatch, plans, {p["experiment_id"]: 1 for p in plans})
    authorize(rig, m)
    c = controller(rig, m, window=1)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert {i: r["status"] for i, r in recs.items()} == {p["experiment_id"]: "evidence_complete" for p in plans}, {i: r for i, r in recs.items() if r["status"] != "evidence_complete"}
    assert code == 0 and consumed(rig) == [p["experiment_id"] for p in plans]
    cell = rig["run_root"] / "tf-up-c256-t4"
    assert (cell / "tf-up-c256-t4.ppl.tsv").exists() and json.loads((cell / "serve_stdin.json").read_text())["returncode"] == 0
def test_rehearsal_runs_window_two_server_plans_with_the_stub_server_and_the_fresh_reference(rig, monkeypatch):
    _skip_if_busy()
    plans = M["plans"][2:]
    m = _prepare(rig, monkeypatch, plans, {p["experiment_id"]: 2 for p in plans})
    authorize(rig, m)
    c = controller(rig, m, window=2)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert {i: r["status"] for i, r in recs.items()} == {p["experiment_id"]: "evidence_complete" for p in plans}, {i: r for i, r in recs.items() if r["status"] != "evidence_complete"}
    assert code == 0 and consumed(rig) == [p["experiment_id"] for p in plans]
    assert (rig["run_root"] / "q04-srv-ref-UP" / "reference.json").exists() and (rig["run_root"] / "q04-six-sessions" / "MANIFEST.sha256").exists()
def test_rehearsal_defers_the_second_plan_of_window_two_when_only_the_first_fits(rig, monkeypatch):
    _skip_if_busy()
    plans = M["plans"][2:]
    m = _prepare(rig, monkeypatch, plans, {p["experiment_id"]: 2 for p in plans})
    authorize(rig, m)
    first, second = m["plans"]
    room = first["admission_total_s"] + 3
    assert room < second["admission_total_s"]
    deadline = time.time() + m["budgets"]["restore_s"] + m["budgets"]["kill_grace_s"] + room
    c = controller(rig, m, deadline=deadline, window=2)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert recs[first["experiment_id"]]["status"] == "evidence_complete", recs[first["experiment_id"]]
    assert recs[second["experiment_id"]]["status"] == "not_started" and "insufficient time" in recs[second["experiment_id"]]["reason"], recs[second["experiment_id"]]
    assert code == cp.EXIT_NO_TIME and consumed(rig) == [first["experiment_id"]]
    assert not (rig["run_root"] / f"executor-{second['experiment_id']}").exists()
def test_rehearsal_runs_the_reserve_plans_including_the_profiler_chain_with_stub_engines(rig, monkeypatch):
    _skip_if_busy()
    plans = M["reserve_plans"]
    m = _prepare(rig, monkeypatch, plans, {p["experiment_id"]: 1 for p in plans})
    authorize(rig, m)
    c = controller(rig, m, window=1)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert {i: r["status"] for i, r in recs.items()} == {p["experiment_id"]: "evidence_complete" for p in plans}, {i: r for i, r in recs.items() if r["status"] != "evidence_complete"}
    assert code == 0 and (rig["run_root"] / "o2-ncu-graph-probe" / "graph_probe.ncu-rep").exists()
def test_stub_engines_refuse_unknown_flags_and_generate_spec_below_2_from_the_real_option_tables(tmp_path):
    """Defect 4 of cq-w1-r1: the old stubs accepted any flag. The stubs now call the validator that reads the committed option tables of the real binaries."""
    exe = tmp_path / "basalt"
    _exe(exe, stub_q("UP").format(py=sys.executable))
    gen = ["--model", "m", "--tokens-file", "ids.txt", "--max-context", "8192", "--kv", "fp16", "--prefill", "256", "--greedy", "--gpu", "0", "--max-new", "3"]
    def run(*a):
        return subprocess.run([str(exe), *a], capture_output=True, text=True, input="")
    assert run("--version").returncode == 0 and run(*gen, "--spec", "2").returncode == 0
    for bad in (gen + ["--spec", "0"], gen + ["--spec", "2", "--no-such-flag"], ["serve", "m", "--python", "p", "--spec", "0", "--prefill", "256", "--batch", "2"]):
        r = run(*bad)
        assert r.returncode == 2 and "refuses its command line" in r.stderr, bad
    assert "--spec T (T >= 2" in run(*gen, "--spec", "0").stderr and "unknown flag --batch" in run("serve", "m", "--spec", "0", "--batch", "2").stderr
