"""OVERDRIVE Campaign O: the committed manifest, specs and stage scripts are what the generator produces, the core plans fit the 2,700 s cap with the controller's
full-budget admission and restoration reserve, cells are independently identified with controls, and the real controller runs the plans with stub engines
(CPU only; nothing here marks a model-quality field as passed and no window script runs)."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import yaml
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tests" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_campaign_o as go  # noqa: E402
from test_campaign_rehearsal import STUB_BASALT, _exe, authorize, consumed, controller, free, rig, runtime  # noqa: E402,F401
import test_campaign_rehearsal as tcr  # noqa: E402
M = json.loads((REPO / "results/wildfire/campaign-o/frozen-plans.json").read_text())
SPECS = {p["experiment_id"]: yaml.safe_load((REPO / p["spec_path"]).read_text()) for p in M["plans"]}
IDS = [p["experiment_id"] for p in M["plans"]]
STUB_NCU = """#!{py}
import os, sys
a = sys.argv[1:]
if a == ["--version"]:
    print("NVIDIA Nsight Compute stub"); sys.exit(0)
out = a[a.index("-o") + 1]
open(out + ".ncu-rep", "w").write("stub")
i = next(k for k, x in enumerate(a) if x.endswith("/bin/basalt"))
os.execv(a[i], a[i:])
"""
def argv_of(plan_id, step):
    return next(c["argv"] for c in SPECS[plan_id]["commands"] if c["id"] == step)
def test_committed_manifest_specs_and_stage_scripts_equal_generated(tmp_path):
    fresh = go.make(out_dir=tmp_path)
    assert json.loads(json.dumps(fresh, sort_keys=True)) == M
    for p in M["plans"]:
        assert (tmp_path / pathlib.Path(p["spec_path"]).name).read_text() == (REPO / p["spec_path"]).read_text()
    for name, text in go.stage_scripts().items():
        assert (REPO / "results/wildfire/campaign-o/stage" / name).read_text() == text
def test_one_window_at_the_cap_core_first_o06_omitted():
    (w,) = M["windows"]
    assert w["total_s"] == w["max_outage_s"] == go.CAP_S == 2700 and w["plans"] == IDS
    assert IDS[:4] == list(go.CORE) and [p["priority"] for p in M["plans"]] == ["core"] * 4 + ["deferrable"] * 3
    assert all(p["engine_role"] == "control" and p["plan_sha256"] is None and len(p["plan_sha256_precomputed"]) == 64 for p in M["plans"])
    assert any(o["id"] == "O-06" for o in M["omitted"]) and not any("o-06" in i for i in IDS)
    assert M["identity"]["pack_sha256"].startswith("6dd4272a")
    assert {k: v["bin_sha256"][:8] for k, v in M["identity"]["engines"].items()} == {"A": "2a4a5a79", "B": "86a4db34", "GW": "717facad", "UP": "91d60ed1"}
def test_core_worst_cases_fit_with_the_controllers_full_budget_admission_and_reserve():
    b = M["budgets"]
    reserve = b["restore_s"] + b["kill_grace_s"]
    total = 0.0
    for p in M["plans"]:
        assert p["estimate_s"] == sum(p["step_timeouts_s"].values()) + go.FREEZE_S + go.RELEASE_S
        monitor = 2 * 1.0 + cp.GPU_QUERY_TIMEOUT_S + cp.SPAWN_SLACK_S + cp.PORT_TIMEOUT_S * len(p["ports"])
        adm = p["estimate_s"] + cp.EXEC_ALLOWANCE_S + b["kill_grace_s"] + b["gpu_free_s"] + monitor
        assert adm == pytest.approx(p["admission_total_s"])
        assert adm + reserve + go.START_MARGIN_S <= go.CAP_S, p["experiment_id"]         # every plan fits the window alone
        if p["priority"] == "core":
            total += adm
    assert total + reserve + go.START_MARGIN_S <= go.CAP_S                               # O-01..O-04 together, each at its full worst case
    assert M["windows"][0]["core_slack_s"] == pytest.approx(go.CAP_S - total - reserve - go.START_MARGIN_S) and M["windows"][0]["core_slack_s"] >= 30
def test_controller_and_window_scripts_are_unchanged_from_campaign_r():
    base = "174cb7e"
    for path in ("tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-window.sh", "tools/wildfire/partition.py"):
        old = subprocess.run(["git", "show", f"{base}:{path}"], cwd=REPO, capture_output=True)
        if old.returncode:
            pytest.skip("base commit not available")
        assert hashlib.sha256(old.stdout).hexdigest() == hashlib.sha256((REPO / path).read_bytes()).hexdigest(), path
def test_every_cell_names_its_engine_and_candidates_are_never_combined_with_cuda135():
    uses = {}
    for pid, s in SPECS.items():
        names = set()
        for c in s["commands"]:
            a = " ".join(c["argv"])
            for key in go.ENGINES_O:
                if go.binvar(key) in a:
                    names.add(key)
        uses[pid] = names
        declared = {k for k in go.ENGINES_O if k != "A" and all(v in s["variables"] for v in go.engine_vars(k))}
        assert names - {"A"} == declared, pid
    assert uses["o-01-cuda133-vs-135-abba"] == {"A", "B"}
    assert uses["o-07-candidate-smoke"] == {"A", "GW", "UP"}
    assert not any("B" in u and u & {"GW", "UP"} for u in uses.values())
def test_abba_order_with_identical_flags_per_workload():
    s = SPECS["o-01-cuda133-vs-135-abba"]
    order = [c["id"] for c in s["commands"] if not c["id"].startswith("version")]
    assert order == [f"{t}_{l}" for t in ("dec8K", "pf32K") for l in ("A1", "B1", "B2", "A2")]
    for t in ("dec8K", "pf32K"):
        flags = []
        for l, arm in go.ABBA:
            a = argv_of("o-01-cuda133-vs-135-abba", f"{t}_{l}")
            assert a[a.index("--model") - 1] == go.binvar(arm)
            flags.append(a[a.index("--model"):])
        assert all(f == flags[0] for f in flags), "pack, prompt ids, KV, chunk, spec, sampling, context and length must be identical across arms"
    a = argv_of("o-01-cuda133-vs-135-abba", "pf32K_A1")
    assert a[a.index("--prefill") + 1] == "4096" and "--eos-ids" not in a and "--greedy" in a and a[a.index("--kv") + 1] == "fp16"
def test_correctness_cells_precede_other_cells_and_controls_precede_candidates():
    steps = SPECS["o-07-candidate-smoke"]["commands"]
    ids = [c["id"] for c in steps]
    assert ids.index("corr_ctrl_8K_c256") < ids.index("corr_up_8K_c256") and ids.index("corr_ctrl_8K_c1024") < ids.index("corr_gw_8K_c1024")
    assert max(ids.index(i) for i in ids if i.startswith("corr_")) < min(ids.index(i) for i in ids if i.startswith("nsys_"))
    assert not any(c["kind"] == "concurrency" for p in M["plans"] for c in p["cells"])
    assert any(o["id"] == "O-07/concurrency" for o in M["omitted"])
    last = SPECS["o-08-prefill-qualification"]["commands"][-1]["id"]
    assert last == "kv_nvfp4_65536" and IDS[-1] == "o-08-prefill-qualification"                # an allocation failure ends the window: nothing after it
def test_ncu_plans_probe_first_and_use_the_minimum_documented_options():
    for pid, steps in (("o-03-ncu-hc8", ["ncu_probe", "ncu_hc8"]), ("o-04-ncu-decode-kernels", ["ncu_decode"])):
        ids = [c["id"] for c in SPECS[pid]["commands"]]
        assert ids[0] == "version_A" and ids[1:] == steps
        for st in steps:
            a = argv_of(pid, st)
            assert a[a.index("--replay-mode") + 1] == "kernel" and a[a.index("--clock-control") + 1] == "none" and a[a.index("--cache-control") + 1] == "all"
            assert a[a.index("--kernel-name") + 1].startswith("regex:") and "${FOXFIRE_NCU_BIN}" in a
            assert a.index("${FOXFIRE_NCU_BIN}") < a.index(go.binvar("A"))
    probe = argv_of("o-03-ncu-hc8", "ncu_probe")
    assert probe[probe.index("--launch-count") + 1] == "1" and probe[probe.index("--metrics") + 1] == "gpu__time_duration.sum"
    full = argv_of("o-03-ncu-hc8", "ncu_hc8")
    assert "hc8_(down|up|norm)_kernel" in full[full.index("--kernel-name") + 1] and "--section" in full and "dram__bytes_op_read.sum" in " ".join(full)
    assert "coding_8K.txt" in " ".join(full) and full[full.index("--max-new") + 1] == "64"
    assert "UNMEASURED" in go.__doc__ and "FL_USER=root" in SPECS["o-03-ncu-hc8"]["description"]
def test_spectre_plan_has_the_true_no_speculation_reference_and_matched_serve_control():
    s = SPECS["o-02-spectre-controls"]
    ids = [c["id"] for c in s["commands"]]
    assert {"sp-g-default", "sp-g-lookup-off", "sp-s-off", "sp-s-on"} <= set(ids)
    off = argv_of("o-02-spectre-controls", "sp-s-off")
    assert off[off.index("--spec") + 1] == "0" and "--draft-log" in off
    assert M["plans"][1]["ports"] == [18190] and "FOXFIRE_SERVE_PY" in s["variables"]
def test_stage_scripts_bind_identities_and_run_as_root_without_touching_the_window_script():
    st = REPO / "results/wildfire/campaign-o/stage"
    win, auth = (st / "co-window.sh").read_text(), (st / "co-authorize.sh").read_text()
    for t in (win, auth):
        assert "@HOST_MANIFEST_SHA@" in t and "stage script identities are not bound" in t
        for v in M["identity"]["engines"].values():
            assert v["bin_sha256"] in t and v["out"] in t
        assert "6dd4272a" in t and hashlib.sha256((REPO / "tools/wildfire/campaign.py").read_bytes()).hexdigest() in t
        assert subprocess.run(["bash", "-n", "-c", t], capture_output=True).returncode == 0
    assert "export FL_USER=root FL_SANDBOX=1" in win and "run \"$M\" 1 2700" in win and "FL_USER" not in auth
    assert "record_authorization" in auth and "record_authorization" not in win
    assert not [l for l in win.splitlines() if "qwen4-window.sh" in l and not l.startswith("#")], "the window script is only ever read"
def _prepare(rig, monkeypatch):
    tmp = rig["tmp"]
    for key in ("GW", "UP"):
        eng = tmp / f"role-{key}" / "engine"
        _exe(eng / "bin" / "basalt", STUB_BASALT.format(py=sys.executable))
        (eng / "serve_stub.py").write_text(tcr.fl.STUB_SERVER)
        (tmp / f"closure-{key}.txt").write_text(f"closure of {key}\n")
        sfx = go.ENGINES_O[key][0]
        for var, val in ((f"FOXFIRE_ENGINE_BIN{sfx}", eng / "bin" / "basalt"), (f"FOXFIRE_ENGINE_ROOT{sfx}", eng), (f"FOXFIRE_CLOSURE_MANIFEST{sfx}", tmp / f"closure-{key}.txt")):
            monkeypatch.setenv(var, str(val))
    ncu = tmp / "ncu-root"
    _exe(ncu / "bin" / "ncu", STUB_NCU.format(py=sys.executable))
    monkeypatch.setenv("FOXFIRE_NCU_BIN", str(ncu / "bin" / "ncu"))
    monkeypatch.setenv("FOXFIRE_NCU_ROOT", str(ncu))
    m = go.make(out_dir=rig["root"] / "recipes/foxfire/wildfire/campaign-o")
    m["host_frozen"] = True
    for p in m["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(rig["root"], p), rig["root"], os.environ).plan_sha256
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    return m
def test_rehearsal_runs_campaign_o_through_the_real_controller_with_stub_engines(rig, monkeypatch):
    if not free(18190):
        pytest.skip("port in use")
    m = _prepare(rig, monkeypatch)
    authorize(rig, m)
    c = controller(rig, m)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert {i: r["status"] for i, r in recs.items()} == {i: "evidence_complete" for i in IDS}, {i: r for i, r in recs.items() if r["status"] != "evidence_complete"}
    assert code == 0 and consumed(rig) == IDS
    out = rig["run_root"] / "executor-o-03-ncu-hc8" / "ncu_hc8.ncu-rep"
    assert out.exists() or (rig["run_root"] / "o-03-ncu-hc8" / "ncu_hc8.ncu-rep").exists()
def test_rehearsal_defers_deferrable_plans_when_only_the_core_fits(rig, monkeypatch):
    if not free(18190):
        pytest.skip("port in use")
    m = _prepare(rig, monkeypatch)
    authorize(rig, m)
    # stub plans finish in seconds, so time left only shrinks: room for the largest core plan but not for the first deferrable one (O-05)
    room = max(p["admission_total_s"] for p in m["plans"][:4]) + 3
    assert room < m["plans"][4]["admission_total_s"] - 3
    deadline = time.time() + m["budgets"]["restore_s"] + m["budgets"]["kill_grace_s"] + room
    c = controller(rig, m, deadline=deadline)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    assert [recs[i]["status"] for i in IDS[:4]] == ["evidence_complete"] * 4, {i: recs[i] for i in IDS[:4]}
    assert recs[IDS[4]]["status"] == "not_started" and "insufficient time" in recs[IDS[4]]["reason"], recs[IDS[4]]
    assert all(recs[i]["status"] == "not_started" for i in IDS[4:]), "nothing is launched after the first plan that does not fit"
    assert code == cp.EXIT_NO_TIME and consumed(rig) == IDS[:4]
    assert not any((rig["run_root"] / f"executor-{i}").exists() for i in IDS[4:])
def test_owner_request_is_generated_from_the_manifest_and_names_the_root_decision():
    import gen_owner_request as gor
    mp = REPO / "results/wildfire/campaign-o/frozen-plans.json"
    doc = (REPO / "docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md").read_text()
    assert doc == gor.render_o(M, hashlib.sha256(mp.read_bytes()).hexdigest())
    assert subprocess.run([sys.executable, str(REPO / "tools/wildfire/gen_owner_request.py"), "--campaign", "o", "--check"]).returncode == 0
    assert "Root-unit decision" in doc and "FL_USER=root" in doc and "2,700 s" in doc
    for p in M["plans"]:
        assert f"`{p['experiment_id']}`" in doc and p["plan_sha256_precomputed"][:16] in doc
