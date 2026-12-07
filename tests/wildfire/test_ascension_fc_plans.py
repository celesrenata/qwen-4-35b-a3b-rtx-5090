"""FOXFIRE ASCENSION Part E: the follow-up plans (E-A3 corrected 32K arm, E-B3 128K arm), their CPU identities, the D1-A and B2 decisions, and the stub certification of both graphs.
CPU only; the plan graphs run through the real controller against the stub engine (which now refuses over-context prompts with HTTP 400)."""
import hashlib
import json
import pathlib
import sys
import pytest
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
from flightcheck.conftest import sandbox as _sandbox  # noqa: E402,F401
import flightcheck.certify as ce  # noqa: E402
import flightcheck.certify_ascension as ca  # noqa: E402
import gen_ascension_fc_campaign as afc  # noqa: E402
import gen_wildfire2_e as ge  # noqa: E402
import preflight as pf  # noqa: E402
ASC = ROOT / "results/wildfire/wildfire2/flightcheck/ascension"
IDENT = json.loads((ASC / "identities-v3.json").read_text())
def test_generators_are_current():
    assert ge.main(["--revision", "v3", "--check"]) == 0
    assert afc.main(["--check"]) == 0
def test_the_two_plans_their_windows_and_ceilings():
    p = IDENT["plans"]
    assert list(sorted(p, key=lambda k: p[k]["order"])) == ["wf2-e1a-prefill-32k-v3", "wf2-e1b-prefill-128k-v3"]
    for pid, x in p.items():
        assert x["cap_s"] >= x["admission_total_s"] + 210 and 300 <= x["cap_s"] <= 7200 and x["cap_s"] % 100 == 0 and x["absolute_outage_ceiling_s"] == x["cap_s"]
        assert x["auto_launch"] is False and x["plan_sha256_host_frozen"] is None and x["run_root"].endswith(("/wf2fc-ea3-r1", "/wf2fc-eb3-r1"))
        for path, sha in x["bound_inputs"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, f"{pid}: {path} changed: regenerate and re-freeze"
        assert (ROOT / x["spec_path"]).is_file()
    assert p["wf2-e1a-prefill-32k-v3"]["steps"] == 11 and p["wf2-e1b-prefill-128k-v3"]["steps"] == 21
def test_the_32k_arm_holds_only_the_corrected_task_cells_and_inherits_the_bench_cells():
    d = ge.doc("v3")
    a = [c for c in d["cells"] if c["stage"] == "E-A"]
    assert {c["kind"] for c in a} == {"quality", "latency"} and len(a) == 10
    assert all("rt-32k-d25" not in c["tasks"] and "rt-32k-d25-v2" in c["tasks"] for c in a)
    assert all("--max-context" in c["argv"] and c["argv"][c["argv"].index("--max-context") + 1] == "40960" for c in a)
    assert len(d["inherited_32k"]["cells"]) == 15 and "flightcheck-ea-r1" in d["inherited_32k"]["source"]
def test_the_128k_arm_quality_cells_use_the_bench_server_of_their_chunk():
    d = ge.doc("v3")
    b = {c["id"]: c for c in d["cells"] if c["stage"] in ("E-B", "E-S")}
    for ch in (256, 1024, 2048, 4096, 8192):
        q, bench = b[f"wf2e-q-128k-c{ch}-upgl"], b[f"wf2e-128k-c{ch}-upgl"]
        srv = lambda c: c["argv"][c["argv"].index("--") + 1:]  # noqa: E731
        assert srv(q) == srv(bench), "the 128K quality cell and the bench cell of one chunk differ only in their requests"
        assert q["tasks"] == ["rt-128k-d25-v3", "rt-128k-d75-v3"]
def test_every_task_cell_declares_the_full_headroom_and_passes_the_repaired_preflight():
    d = ge.doc("v3")
    task = [c for c in d["cells"] if c["kind"] in ("quality", "latency")]
    assert len(task) == 15 and all(c["preflight"]["context_headroom"] == pf.CONTEXT_HEADROOM for c in task)
    try:
        enc = pf.default_encoder()
    except pf.PreflightError:
        pytest.skip("the authoritative Qwen4 encoder is not in this checkout")
    assert pf.check_cells(d["cells"], encoder=enc) == []
def test_d1a_and_b2_decisions_are_recorded_and_neither_plan_is_prepared():
    d = IDENT["decisions"]
    assert d["D1-A"]["prepared"] is False and "redundant" in d["D1-A"]["recommendation"] and d["D1-A"]["reopen_if"]
    assert d["B2"]["prepared"] is False and d["B2"]["authorized"] is False and "drop" in d["B2"]["recommendation"]
    cfg = d["B2"]["configuration"]
    assert cfg["problematic"]["kv"] == "nvfp4" and cfg["matched_control"]["kv"] == "fp16"
    measured = ("cell", "kv", "r21", "tok_s", "kv_pool_gib_allocated_of_capacity")
    same = {k: v for k, v in cfg["problematic"].items() if k not in measured}
    assert same == {k: v for k, v in cfg["matched_control"].items() if k not in measured}, "the control differs from the problematic configuration only in the KV precision"
    assert not list((ROOT / "recipes/foxfire/wildfire/wildfire2").glob("wf2-d1-*-v3.yaml")) and not list((ROOT / "recipes/foxfire/wildfire/wildfire2").glob("wf2-b2-*-v2.yaml"))
def test_b2_configuration_is_the_measured_a3_cells():
    p = ROOT / "results/flightcheck-a3-r1/analysis/a3_verdict.json"
    cfg = IDENT["decisions"]["B2"]["configuration"]
    assert hashlib.sha256(p.read_bytes()).hexdigest() in cfg["source"]
    v = json.loads(p.read_text())
    assert (cfg["problematic"]["r21"], cfg["matched_control"]["r21"], cfg["also_collapses"]["r21"]) == (0.263, 1.546, 0.258)
    assert cfg["problematic"]["tok_s"] == {"1": 312.4, "2": 82.2} and v["interpretation_outcome"] == "nvfp4_kv_at_this_geometry"
def test_the_staged_d1a_dependencies_are_the_genuine_bytes():
    st = ASC / "d1a-stage"
    prov = json.loads((st / "d1-staging-provenance.json").read_text())
    assert hashlib.sha256((st / "wf2c-v2-verdict.json").read_bytes()).hexdigest() == "abaa626b192236d5d25826e86774639099d318519ee87f725e8d7dc518c2f626" == prov["c_verdict"]["source_sha256"]
    assert (st / "numerical-bf16.json").read_bytes() == (ROOT / "results/wildfire/wildfire2/numerical-bf16.json").read_bytes()
    assert prov["c_plan_sha256"] == "ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e"
def test_executed_flightcheck_plans_are_history_and_the_ea_v2_plan_is_superseded():
    v2 = IDENT["flightcheck_v2_plans"]
    assert v2["wf2-e1a-prefill-32k-v2"]["status"] == "superseded_by_v3"
    assert {k for k, v in v2.items() if v["executed"]} == set(afc.EXECUTED_V2) and all(v["authorized"] is False for v in v2.values())
# ---------------------------------------------------------------------------------------------------------------------------------- stub certification
@pytest.fixture
def sb_for(tmp_path):
    made = []
    def make(gate):
        s = ce.sandbox(tmp_path / f"sb{len(made)}", gate)
        made.append(s)
        return s
    yield make
    for s in made:
        s.cleanup()
        assert not s.prod_calls()
@pytest.mark.parametrize("gate", ["E-A3", "E-B3"])
def test_whole_graph_finishes_and_every_task_request_is_answered(sb_for, gate):
    rec = ce.positive(sb_for(gate), gate, None, "ascension")
    assert rec["complete_graph"] and rec["all_steps_zero"], {k: v for k, v in rec["step_exit_codes"].items() if v}
    assert rec["status"] == "evidence_complete" and not rec["missing_evidence"] and not rec["evidence_outputs_missing"] and rec["processes_left"] == [] and rec["production_calls"] == []
    a = ca.analysis(rec["_rr"], gate)
    assert a["ok"], a
def test_recorded_certification_binds_to_the_identities():
    cert = json.loads((ASC / "certification-v3.json").read_text())
    assert cert["all_ok"] is True and cert["negatives_all_caught"] is True and set(cert["plans"]) == set(IDENT["plans"])
    for pid, p in cert["plans"].items():
        assert p["spec_sha256"] == IDENT["plans"][pid]["spec_sha256"] and p["steps_run"] == p["steps_in_spec"] == IDENT["plans"][pid]["steps"]
    assert cert["controller_sha256"] == IDENT["controller_sha256"]
