"""COMBUSTION Campaign R: the committed manifest and specs are what the generator produces, the window semantics are the owner's cap, and the real
controller runs the plans in priority order with stub engines (CPU only; nothing here marks a model-quality field as passed)."""
import json
import os
import pathlib
import sys
import time
import yaml
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tests" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_campaign_r as gr  # noqa: E402
from test_campaign_rehearsal import authorize, consumed, controller, rig, runtime, FakeClock  # noqa: E402,F401
M = json.loads((REPO / "results/wildfire/campaign-r/frozen-plans.json").read_text())
SPECS = {p["experiment_id"]: yaml.safe_load((REPO / p["spec_path"]).read_text()) for p in M["plans"]}


def test_committed_manifest_equals_generated(tmp_path):
    fresh = gr.make(out_dir=tmp_path)
    assert json.loads(json.dumps(fresh, sort_keys=True)) == M
    for p in M["plans"]:
        assert (tmp_path / pathlib.Path(p["spec_path"]).name).read_text() == (REPO / p["spec_path"]).read_text()


def test_one_window_with_the_owner_cap_and_priority_order():
    (w,) = M["windows"]
    assert w["total_s"] == w["max_outage_s"] == 1800 and w["plans"] == [p["experiment_id"] for p in M["plans"]]
    ids = w["plans"]
    assert ids[:6] == ["cr-01-kv-nvfp4-smoke", "cr-02-rollback-smoke", "cr-03-baseline", "cr-04-prefill-c256", "cr-04-prefill-c1024", "cr-05-nsys"]
    assert ids[-1] == "cr-06-prefill-c8192"                       # conditional cell last: nothing is scheduled after an allocation failure
    assert all(p["engine_role"] == "control" and p["plan_sha256"] is None for p in M["plans"])
    assert M["host"]["nvidia_driver"] == "620.85.02" and M["host"]["booted_nixos_generation"] == 487


def test_worst_cases_follow_the_stated_model_and_fit_the_window_individually():
    for p in M["plans"]:
        assert p["estimate_s"] == sum(p["step_timeouts_s"].values()) + gr.FREEZE_S + gr.RELEASE_S
        assert p["estimate_s"] <= 1800 - M["budgets"]["overhead_s"], p["experiment_id"]


def test_expected_schedule_reaches_the_nsys_plan():
    t, started = 6.0, []
    for p in M["plans"]:
        if 1800 - t - M["budgets"]["restore_s"] - M["budgets"]["kill_grace_s"] < p["estimate_s"]:
            break
        started.append(p["experiment_id"])
        t += p["expected_s"]
    assert "cr-05-nsys" in started and t < 1800


def test_sweep_prompts_are_at_least_three_chunks_and_flags_match_the_cell():
    chunks = set()
    for eid, s in SPECS.items():
        for c in s["commands"]:
            a = c["argv"]
            assert "18081" not in " ".join(a) and c["hermetic_env"]
            if not c["id"].startswith("pf_"):
                continue
            chunk = int(a[a.index("--prefill") + 1])
            n = c["id"].split("_")[1]
            assert c["id"] == f"pf_{n}_c{chunk}" and f"coding_{n}.txt" in a[a.index("--tokens-file") + 1]
            assert gr.PROMPT_TOKENS[n] >= 3 * chunk and "--eos-ids" not in a and "--stats" in a
            assert int(a[a.index("--max-context") + 1]) >= gr.PROMPT_TOKENS[n] + 32
            chunks.add(chunk)
    assert chunks == {256, 512, 1024, 2048, 4096, 8192}


def test_nsys_plan_traces_both_prompt_expert_paths():
    s = SPECS["cr-05-nsys"]
    cells = {c["id"]: c["argv"] for c in s["commands"]}
    assert cells["nsys_prefill_16K_c256"][cells["nsys_prefill_16K_c256"].index("--prefill") + 1] == "256"
    assert cells["nsys_prefill_16K_c1024"][cells["nsys_prefill_16K_c1024"].index("--prefill") + 1] == "1024"
    assert all("--cuda-graph-trace=node" in a for k, a in cells.items() if k.startswith("nsys_") and k != "nsys_version")


def test_rehearsal_runs_campaign_r_in_order_and_defers_when_time_is_short(rig):
    m = gr.make(out_dir=rig["root"] / "recipes/foxfire/wildfire/campaign-r")
    m["host_frozen"] = True
    for p in m["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(rig["root"], p), rig["root"], os.environ).plan_sha256
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    authorize(rig, m)
    # 800 s before the restore budget: every plan up to cr-05-nsys (worst case 810 s) fits on its own, cr-05 does not
    deadline = time.time() + M["budgets"]["restore_s"] + M["budgets"]["kill_grace_s"] + 800
    c = controller(rig, m, deadline=deadline)
    code = c.run()
    recs = {r["experiment_id"]: r for r in c.records}
    ids = [p["experiment_id"] for p in m["plans"]]
    k = ids.index("cr-05-nsys")
    assert [recs[i]["status"] for i in ids[:k]] == ["evidence_complete"] * k, {i: recs[i] for i in ids[:k]}
    assert recs["cr-05-nsys"]["status"] == "not_started" and "insufficient time" in recs["cr-05-nsys"]["reason"]
    assert all(recs[i]["status"] == "not_started" for i in ids[k:]), "nothing is launched after the first plan that does not fit"
    assert not any((rig["run_root"] / f"executor-{i}").exists() for i in ids[k:])
    assert code == cp.EXIT_NO_TIME and consumed(rig) == ids[:k]


def test_foreign_gpu_process_at_start_ends_the_window_before_any_plan(rig):
    m = gr.make(out_dir=rig["root"] / "recipes/foxfire/wildfire/campaign-r")
    m["host_frozen"] = True
    for p in m["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(rig["root"], p), rig["root"], os.environ).plan_sha256
    authorize(rig, m)
    for pids in ([382548], None):                     # a desktop client's context; a failed nvidia-smi query
        c = controller(rig, m, rt=runtime(gpu_pids=lambda pids=pids: pids))
        assert c.run() == cp.EXIT_FATAL and c.fatal.startswith("gpu_not_exclusive")
        assert all(r["status"] == "not_started" for r in c.records) and len(c.records) == len(m["plans"])
    assert consumed(rig) == [] and not list(rig["run_root"].glob("executor-*"))


def test_smi_falls_back_to_the_system_profile_when_not_on_path(monkeypatch):
    monkeypatch.delenv("FL_NVIDIA_SMI", raising=False)
    monkeypatch.delenv("NVIDIA_SMI", raising=False)
    monkeypatch.setenv("PATH", "/nonexistent")
    assert cp.smi() == "/run/current-system/sw/bin/nvidia-smi"


def _frozen_r(rig):
    m = gr.make(out_dir=rig["root"] / "recipes/foxfire/wildfire/campaign-r")
    m["host_frozen"] = True
    for p in m["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(rig["root"], p), rig["root"], os.environ).plan_sha256
    return m


def test_allocation_and_numerical_failures_are_read_from_the_failed_step_stderr(rig):
    m = _frozen_r(rig)
    c = controller(rig, m)
    plan = next(p for p in m["plans"] if p["experiment_id"] == "cr-06-prefill-c8192")
    err = rig["run_root"] / "cr-06-prefill-c8192" / "pf_32K_c8192.stderr"
    err.parent.mkdir(parents=True)
    assert c.abort_reason(plan, ["pf_32K_c8192"]) is None                       # no stderr file: not an abort
    err.write_text("prefill workspace 9.1 GiB\nCUDA error: out of memory (cudaErrorMemoryAllocation)\n")
    status, why = c.abort_reason(plan, ["pf_32K_c8192"])
    assert status == "allocation_failure" and "out of memory" in why and status in cp.FATAL
    err.write_text("layer 12 logits non-finite at position 4031\n")
    assert c.abort_reason(plan, ["pf_32K_c8192"])[0] == "numerical_failure"
    err.write_text("decode 2.1 nanoseconds per finite element\n")
    assert c.abort_reason(plan, ["pf_32K_c8192"]) is None


def test_an_allocation_failure_ends_the_window(rig, monkeypatch):
    m = _frozen_r(rig)
    m["plans"] = m["plans"][:2]
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    authorize(rig, m)
    c = controller(rig, m)
    monkeypatch.setattr(c, "abort_reason", lambda plan, failed: ("allocation_failure", "stub"))
    (rig["engines"]["control"].parent / "GENFAIL").write_text("x")
    assert c.run() == cp.EXIT_FATAL and c.records[0]["status"] == "allocation_failure"
    assert c.records[1]["status"] == "not_started" and consumed(rig) == [m["plans"][0]["experiment_id"]]
