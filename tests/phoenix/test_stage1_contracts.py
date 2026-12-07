"""stage1_contracts.check: the two failure modes of the first Stage 1 package are caught on CPU, and the old host-frozen manifest 7909b9ea is rejected."""
import copy
import json
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import stage1_contracts as sct  # noqa: E402
M = json.loads((ROOT / "results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans.json").read_text())
OLD = ROOT / "results/phoenix/ignition/b6/host-manifests/phoenix-host-frozen-plans.json"
def test_new_manifest_passes():
    assert sct.check(M, ROOT) == []
def test_old_manifest_is_rejected_for_schema_and_admission():
    v = sct.check(json.loads(OLD.read_text()), ROOT)
    text = "\n".join(v)
    assert "estimate_s" in text and "memory" in text and "required_evidence" in text and "window 1: missing" in text and v
def test_window_admission_shortfall_is_caught():
    m = copy.deepcopy(M)
    p, w = m["plans"][0], m["windows"][0]
    w["cap_s"] = int(p["admission_total_s"]) + 210 - 1
    assert any("slack" in x and f"window {w['index']}" in x for x in sct.check(m, ROOT))
def test_limits_are_enforced():
    m = copy.deepcopy(M)
    m["windows"][0]["cap_s"] = 7300
    m["windows"][0]["restoration_reserve_s"] = 100
    m["windows"][0]["start_margin_s"] = 10
    t = "\n".join(sct.check(m, ROOT))
    assert "exceeds 7200" in t and "below 210" in t and "below 30" in t
    m = copy.deepcopy(M)
    m["plans"][0]["memory"] = {"host_mib_max": 49152, "gpu_mib_max": 31744}
    assert any("memory" in x for x in sct.check(m, ROOT))
V5 = json.loads((ROOT / "results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans-v5-superseded.json").read_text())   # holds qualification cells (the v6 W3 plan holds only P cells)
def _mutated(tmp_path, cid, new_argv):
    m = copy.deepcopy(V5)
    p = m["plans"][0]
    spec = yaml.safe_load((ROOT / p["spec_path"]).read_text())
    next(c for c in spec["commands"] if c["id"] == cid)["argv"] = new_argv
    dst = tmp_path / p["spec_path"]
    dst.parent.mkdir(parents=True)
    dst.write_text(yaml.safe_dump(spec, sort_keys=False, width=200))
    for q in m["plans"][1:]:
        d = tmp_path / q["spec_path"]
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text((ROOT / q["spec_path"]).read_text())
    return m
def test_bare_qualification_step_is_caught(tmp_path):
    m = _mutated(tmp_path, "S1-10", ["${FOXFIRE_ENGINE_BIN_U7}", "--greedy"])
    v = sct.check(m, tmp_path)
    assert any("S1-10 has no required FOXFIRE_MEASURE" in x for x in v) and any("required_evidence differs" in x for x in v)
def test_empty_required_evidence_for_a_qualification_plan_is_caught(tmp_path):
    m = _mutated(tmp_path, "S1-10", ["${FOXFIRE_PY}", "tools/wildfire/baseline_harness.py", "run", "--step", "S1-10", "--", "true"])
    for c in (tmp_path / m["plans"][0]["spec_path"],):
        spec = yaml.safe_load(c.read_text())
        for s in spec["commands"]:
            s["argv"] = ["true"]
        c.write_text(yaml.safe_dump(spec, sort_keys=False, width=200))
    m["plans"][0]["required_evidence"] = []
    v = sct.check(m, tmp_path)
    assert any("required-evidence list is empty" in x for x in v)
def test_gate_step_missing_for_a_cell_is_caught(tmp_path):
    m = _mutated(tmp_path, "gate-L4", ["${FOXFIRE_PY}", "tools/wildfire/baseline_harness.py", "run", "--step", "gate-L4", "--", "true"])
    assert any("S1-10 is named by no gate step" in x for x in sct.check(m, tmp_path))
