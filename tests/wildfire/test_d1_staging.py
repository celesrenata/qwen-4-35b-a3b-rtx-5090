"""FOXFIRE ASCENSION Part E1: staging of the D1-A dependencies (tools/wildfire/wildfire2_gates.py stage-d1 and precondition --provenance).
The defect (FLIGHTCHECK D1-A, skipped): the genuine Plan C v2 PROCEED existed in the run root (`/var/lib/foxfire/runs/wf2fc-c-r1/wf2c-verdict/verdict.json`, sha256 abaa626b...), but the copy to
`/var/lib/foxfire/stage/wf2c-v2-verdict.json` was a manual step that never happened, and the operator looked for the BF16 numerical qualification in the stage directory although the gate reads it
from the frozen tree. The precondition also accepted any file whose `plan` field names the plan id, so a hand-written `proceed` would have passed: it never checked that the staged verdict is the
bytes the controller's run of the host-frozen Plan C (sha256 ead0dc6e...) wrote. The tests run the pulled real evidence when it is present and synthetic copies otherwise."""
import hashlib
import json
import pathlib
import shutil
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import wildfire2_gates as w2g  # noqa: E402
RAW = ROOT / "results" / "flightcheck-c-r1" / "raw"
HOST_RR = "/var/lib/foxfire/runs/wf2fc-c-r1"
C_PLAN = "wf2-c-proposal-reconcile-v2"
C_SHA = "ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e"
NUM = ROOT / "results" / "wildfire" / "wildfire2" / "numerical-bf16.json"
def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def synthetic(tmp: pathlib.Path, verdict="proceed", plan=C_PLAN, ran_sha=C_SHA, status="evidence_complete") -> dict:
    rr = tmp / "run"
    (rr / "wf2c-requests").mkdir(parents=True)
    (rr / "wf2c-verdict").mkdir()
    (rr / "wf2c-requests" / "requests.json").write_text('{"pass": true}\n')
    v = {"schema": w2g.C_SCHEMA, "gate": "WF2-C", "plan": plan, "verdict": verdict, "reasons": [],
         "evidence_sha256": {f"{HOST_RR}/wf2c-requests/requests.json": sha(rr / "wf2c-requests" / "requests.json")}}
    (rr / "wf2c-verdict" / "verdict.json").write_text(json.dumps(v, indent=1, sort_keys=True) + "\n")
    (tmp / "campaign-result.json").write_text(json.dumps({"plans": [{"experiment_id": C_PLAN, "plan_sha256": ran_sha, "status": status, "child_rc": 0}]}))
    (tmp / "host-frozen.json").write_text(json.dumps({"host_frozen": True, "plans": [{"experiment_id": C_PLAN, "plan_sha256": C_SHA, "run_root": HOST_RR}]}))
    return {"run_root": rr, "campaign_result": tmp / "campaign-result.json", "host_frozen": tmp / "host-frozen.json"}
def stage(src: dict, out: pathlib.Path, numerical=NUM, c_plan=C_PLAN):
    return w2g.stage_d1(src["run_root"], HOST_RR, src["campaign_result"], src["host_frozen"], c_plan, numerical, ROOT, out)
def real() -> dict:
    if not (RAW / "run" / "wf2c-verdict" / "verdict.json").is_file():
        pytest.skip("FLIGHTCHECK Plan C raw evidence is not in this checkout")
    return {"run_root": RAW / "run", "campaign_result": RAW / "run" / "campaign-result.json", "host_frozen": RAW / "stage" / "fc-c-host-frozen-plans.json"}
# ---------------------------------------------------------------------------------------------------------------------------------- the genuine verdict
def test_the_genuine_plan_c_verdict_is_staged_byte_for_byte_with_its_provenance(tmp_path):
    ok, why, prov = stage(real(), tmp_path / "stage")
    assert ok, why
    assert sha(tmp_path / "stage" / w2g.STAGED_C) == "abaa626b192236d5d25826e86774639099d318519ee87f725e8d7dc518c2f626" == prov["c_verdict"]["source_sha256"]
    assert prov["c_plan_sha256"] == C_SHA and prov["c_plan"] == C_PLAN and len(prov["c_verdict"]["evidence_sha256_verified"]) == 4
    assert sha(tmp_path / "stage" / w2g.STAGED_N) == sha(NUM)
def test_the_precondition_accepts_the_staged_copies_with_the_host_frozen_plan_identity(tmp_path):
    stage(real(), tmp_path / "stage")
    d = tmp_path / "stage"
    ok, why = w2g.precondition(d / w2g.STAGED_C, d / w2g.STAGED_N, "bf16", C_PLAN, d / w2g.STAGED_PROV, C_SHA)
    assert ok, why
    assert w2g.main(["precondition", "--c-verdict", str(d / w2g.STAGED_C), "--numerical", str(d / w2g.STAGED_N), "--weights", "bf16", "--c-plan", C_PLAN,
                     "--provenance", str(d / w2g.STAGED_PROV), "--c-plan-sha256", C_SHA]) == 0
def test_a_hand_written_proceed_naming_the_plan_is_refused_by_the_provenance_check(tmp_path):
    stage(real(), tmp_path / "stage")
    d = tmp_path / "stage"
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps({"schema": w2g.C_SCHEMA, "plan": C_PLAN, "verdict": "proceed", "reasons": []}))
    assert w2g.precondition(forged, d / w2g.STAGED_N, "bf16", C_PLAN)[0] is True, "without provenance the old check accepts it (the FLIGHTCHECK gap)"
    ok, why = w2g.precondition(forged, d / w2g.STAGED_N, "bf16", C_PLAN, d / w2g.STAGED_PROV, C_SHA)
    assert not ok and any("not the staged copy" in w for w in why)
def test_a_wrong_plan_identity_is_refused(tmp_path):
    stage(real(), tmp_path / "stage")
    d = tmp_path / "stage"
    ok, why = w2g.precondition(d / w2g.STAGED_C, d / w2g.STAGED_N, "bf16", C_PLAN, d / w2g.STAGED_PROV, "9d3ebbc02c3b813c16ce1ba7d22cf1d447a141751098878c7420558bb3d5051d")
    assert not ok and any("host-frozen Plan C identity" in w for w in why)
    ok, why = w2g.precondition(d / w2g.STAGED_C, d / w2g.STAGED_N, "bf16", C_PLAN, None, C_SHA)
    assert not ok and any("no staging provenance" in w for w in why)
# ---------------------------------------------------------------------------------------------------------------------------------- refusals: a PROCEED is never manufactured
def test_a_stop_verdict_is_not_staged(tmp_path):
    ok, why, _ = stage(synthetic(tmp_path, verdict="stop"), tmp_path / "stage")
    assert not ok and any("never manufactured" in w for w in why) and not (tmp_path / "stage").exists()
def test_a_verdict_of_another_plan_is_not_staged(tmp_path):
    ok, why, _ = stage(synthetic(tmp_path, plan="wf2-c-proposal-reconcile-v1"), tmp_path / "stage")
    assert not ok and any("names plan" in w for w in why)
def test_a_verdict_from_a_run_of_another_plan_identity_is_not_staged(tmp_path):
    ok, why, _ = stage(synthetic(tmp_path, ran_sha="0" * 64), tmp_path / "stage")
    assert not ok and any("is not the host-frozen plan" in w for w in why)
def test_an_incomplete_controller_run_is_not_staged(tmp_path):
    ok, why, _ = stage(synthetic(tmp_path, status="experimental_failure"), tmp_path / "stage")
    assert not ok and any("not evidence_complete" in w for w in why)
def test_tampered_verdict_evidence_is_not_staged(tmp_path):
    src = synthetic(tmp_path)
    (src["run_root"] / "wf2c-requests" / "requests.json").write_text('{"pass": false}\n')
    ok, why, _ = stage(src, tmp_path / "stage")
    assert not ok and any("the verdict recorded" in w for w in why)
def test_the_offline_replay_is_not_a_verdict(tmp_path):
    src = synthetic(tmp_path)
    off = ROOT / "results" / "wildfire" / "wildfire2" / "flightcheck" / "c-replay-v3.json"
    shutil.copy(off, src["run_root"] / "wf2c-verdict" / "verdict.json")
    ok, why, _ = stage(src, tmp_path / "stage")
    assert not ok and any("schema" in w for w in why)
def test_a_numerical_file_for_other_weights_or_with_changed_evidence_is_not_staged(tmp_path):
    n = json.loads(NUM.read_text())
    bad = tmp_path / "n.json"
    bad.write_text(json.dumps(dict(n, weights="nvfp4")))
    assert not stage(synthetic(tmp_path), tmp_path / "s1", numerical=bad)[0]
    bad.write_text(json.dumps(dict(n, evidence_sha256={k: "0" * 64 for k in n["evidence_sha256"]})))
    ok, why, _ = stage(synthetic(tmp_path / "b"), tmp_path / "s2", numerical=bad)
    assert not ok and any("numerical evidence" in w for w in why)
def test_staging_is_append_only(tmp_path):
    src = synthetic(tmp_path)
    assert stage(src, tmp_path / "stage")[0]
    ok, why, _ = stage(src, tmp_path / "stage")
    assert not ok and any("append-only" in w for w in why)
