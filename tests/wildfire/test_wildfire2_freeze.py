"""WILDFIRE II section 11: the frozen plan groups A, B, C, D1, D2, E (CPU manifests). One plan per window, an explicit validated cap, exact engine and pack identities, measured-time
estimates beside the worst case, and nothing that references or consumes F-03/F-04, Q or any old authorization. Data only, no GPU."""
import hashlib
import json
import pathlib
import re
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wildfire2_campaign as gw  # noqa: E402
import preflight  # noqa: E402
FROZEN = ROOT / "results/wildfire/wildfire2/frozen"
STAGE = ROOT / "results/wildfire/wildfire2/stage"
GROUPS = ("a", "b", "c", "d1", "d2", "e")
@pytest.fixture(scope="module")
def manifests():
    return {g: json.loads((FROZEN / f"{g}-frozen-plans.json").read_text()) for g in GROUPS}
def test_committed_outputs_match_the_generator():
    assert gw.main(["--check"]) == 0
def test_identities_bind_every_manifest_by_sha256(manifests):
    ident = json.loads((FROZEN / "identities.json").read_text())
    assert set(ident["groups"]) == set(GROUPS)
    for g in GROUPS:
        assert ident["groups"][g]["manifest_sha256"] == hashlib.sha256((FROZEN / f"{g}-frozen-plans.json").read_bytes()).hexdigest()
        assert set(ident["groups"][g]["plans"]) == {p["experiment_id"] for p in manifests[g]["plans"]}
def test_one_plan_per_window_with_an_explicit_validated_max_window(manifests):
    for g, m in manifests.items():
        assert m["host_frozen"] is False and all(p["plan_sha256"] is None for p in m["plans"])
        assert [w["index"] for w in m["windows"]] == [p["window"] for p in m["plans"]] == list(range(1, len(m["plans"]) + 1))
        for w, p in zip(m["windows"], m["plans"]):
            assert w["plans"] == [p["experiment_id"]] and w["cap_s"] == w["total_s"] == w["max_window_s"]
            assert 300 <= w["cap_s"] <= 7200 and w["cap_s"] % 100 == 0
            assert p["admission_total_s"] + w["restoration_reserve_s"] + w["start_margin_s"] <= w["cap_s"]
        assert m["budgets"]["max_window_s"] == 7200
def test_every_plan_has_dependencies_stop_conditions_and_both_estimates(manifests):
    for m in manifests.values():
        for p in m["plans"]:
            t = p["time_estimate"]
            assert isinstance(p["depends_on"], list) and p["stop_conditions"] and p["acceptance"]
            assert 0 < t["estimate_s"] <= t["worst_case_admission_s"] == p["admission_total_s"]
            assert t["campaign_h_gate"] in gw.H_MEASURED and t["estimate_basis"] in ("campaign_h_ratio", "cells")
    assert manifests["a"]["campaign_h_measured"] == {"durations_s": gw.H_MEASURED, "total_used_s": 1065, "total_admitted_s": 10814, "used_over_admitted": 0.0985}
    conditional = {p["experiment_id"] for m in manifests.values() for p in m["plans"] if not p["mandatory"]}
    assert {"wf2-a2-repro-c4-c6-v1", "wf2-a3-repro-config-v1", "wf2-d1-dflash2-bf16-128k-v1", "wf2-d2-dflash2-nvfp4-128k-v1"} <= conditional
    d = {p["experiment_id"]: p for p in manifests["d1"]["plans"] + manifests["d2"]["plans"]}
    assert all("Plan C verdict PROCEED" in " ".join(d[i]["depends_on"]) for i in ("wf2-d1-dflash2-bf16-v1", "wf2-d2-dflash2-nvfp4-v1"))
def test_exact_engine_and_pack_identities(manifests):
    want = {"A": "2a4a5a79", "UP": "91d60ed1", "UP135": "e631ccfc", "UPGL": "19c488ac", "UPW2": "910e21da"}
    for m in manifests.values():
        assert m["identity"]["pack_sha256"].startswith("6dd4272a") and m["identity"]["pack_dflash2_sha256"].startswith("7782d445") and m["identity"]["new_pack"] is None
        for k, e in m["identity"]["engines"].items():
            assert e["bin_sha256"].startswith(want[k]) and e["new_identity"] == (k == "UPW2")
    assert set(manifests["c"]["identity"]["engines"]) == {"UPW2"} and set(manifests["e"]["identity"]["engines"]) == {"UP", "UP135", "UPGL"}
def test_no_held_plan_or_old_authorization_is_referenced(manifests):
    text = json.dumps(manifests) + "".join(p.read_text() for p in (ROOT / "recipes/foxfire/wildfire/wildfire2").glob("*.yaml"))
    for bad in ("f-03-dflash2", "f-04-dflash2", "q-03", "q-04", "f02-verdict", "auth_id", "149abbd6"):
        assert bad not in text, bad
    ids = [p["experiment_id"] for m in manifests.values() for p in m["plans"]]
    assert len(ids) == len(set(ids)) == 15 and all(i.startswith("wf2-") for i in ids)
    assert len({m["windows"][0]["run_root"] for m in manifests.values()}) == len(GROUPS)
def test_stage_templates_gate_on_the_verifier_and_pass_the_cap_explicitly():
    for name in ("wf2-window.sh", "wf2-authorize.sh"):
        t = (STAGE / name).read_text()
        assert preflight.check_window_template_gate(t) == []
        assert not re.search(r"^\s*(export\s+)?MAX_WINDOW=", t, re.M)
        for g in ("A", "B", "C", "D1", "D2", "E"):
            assert f"@MANIFEST_SHA_{g}@" in t
    w = (STAGE / "wf2-window.sh").read_text()
    assert 'exec bash tools/deploy/qwen4-campaign-v2.sh run "$M" "$W" "$CAP" --max-window "$CAP"' in w and re.search(r"^unset MAX_WINDOW", w, re.M)
    assert 'HARD_MAX_WINDOW=7200' in w and '[ "$CAP" -ge 300 ] && [ "$CAP" -le "$HARD_MAX_WINDOW" ]' in w
    assert w.index('[ "$CAP" -ge 300 ]') < w.index("arm gate begin")
