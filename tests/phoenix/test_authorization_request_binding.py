"""Binds docs/PHOENIX_AUTHORIZATION_REQUEST.md to the frozen manifests (CPU only). Today's manifests are the CPU/dry ones; the host-frozen manifest, once it exists at
results/phoenix/ignition/b6/host-frozen-plans.json, is checked for exactly the same hashes plus the authorizable plan_sha256 of every window."""
import hashlib
import json
import pathlib
import re
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/phoenix"))
import gen_b6_windows as gb  # noqa: E402
B6 = ROOT / gb.OUT_DIR
DOC = ROOT / gb.DOC
HOST = B6 / "host-frozen-plans.json"
pytestmark = pytest.mark.skipif(not (B6 / "b6-windows.json").is_file() or not DOC.is_file(), reason="B6 package not generated")
HEX = r"`([0-9a-f]{64})`"
def doc_text() -> str:
    return DOC.read_text()
def load(p):
    return json.loads(pathlib.Path(p).read_text())
def sha(p) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def labelled(label: str) -> list[str]:
    return re.findall(r"^- " + re.escape(label) + r": " + HEX + r"$", doc_text(), re.M)
def test_doc_is_marked_not_authorized_and_records_nothing():
    t = doc_text()
    assert t.splitlines()[0] == "# PHOENIX authorization request (NOT AUTHORIZED)"
    assert "**Status: NOT AUTHORIZED.**" in t and "authorizations_recorded_or_consumed" in t
    assert "Authorization signature per window: OPEN" in t and "Maintenance ceiling the owner accepts: OPEN" in t
    assert load(B6 / "b6-windows.json")["authorizations_recorded_or_consumed"] == 0
def test_doc_hashes_equal_the_frozen_manifests():
    ident, man = load(B6 / "b6-windows.json"), load(B6 / "b6-frozen-plans.json")
    body = {k: v for k, v in ident.items() if k != "identity_sha256"}
    assert hashlib.sha256(gb.canonical(body)).hexdigest() == ident["identity_sha256"]
    assert labelled("B6 identity sha256 (`b6-windows.json`, canonical JSON without this field)") == [ident["identity_sha256"]]
    assert labelled("Stage 1 plan sha256") == [ident["stage1_plan"]["plan_sha256"]]
    assert labelled("Stage 1 plan file sha256") == [ident["stage1_plan"]["file_sha256"] == sha(ROOT / gb.ga.PLAN_FILE) and ident["stage1_plan"]["file_sha256"]]
    assert labelled("campaign.py controller sha256") == [ident["controller"]["sha256"]] == [ident["controller"]["pinned_sha256"]] == [sha(ROOT / "tools/wildfire/campaign.py")]
    s1 = load(ROOT / gb.S1_AUTH)
    assert labelled("Stage 1 authorization manifest sha256 (`stage1-authorization-manifest.json`)") == [s1["manifest_sha256"]]
    for p in man["plans"]:
        w = p["window"]
        assert labelled(f"W{w} spec sha256") == [p["spec_sha256"]]
        spec = pathlib.Path(ROOT / p["spec_path"])
        assert ident["specs"][spec.name] == hashlib.sha256(spec.read_bytes()).hexdigest()
    assert len(man["plans"]) == len(ident["windows"]) == 3
    for e in s1["engines"] + s1["packs"]:
        assert (e.get("bin_sha256") or e["sha256"]) in doc_text()
def test_doc_is_the_rendering_of_the_manifests():
    assert doc_text() == gb.render_doc(ROOT, load(B6 / "b6-windows.json"), load(B6 / "b6-frozen-plans.json"))
def test_budget_is_within_b6_limits():
    ident = load(B6 / "b6-windows.json")
    assert ident["b6_limits"] == gb.B6
    assert all(w["cap_s"] <= 7200 and w["admission_s"] + 210 + 30 <= w["cap_s"] and w["restoration_reserve_s"] == 210 for w in ident["windows"])
    assert sum(w["cap_s"] for w in ident["windows"]) == ident["outage"]["absolute_ceiling_total_s"] <= 16400
    assert ident["outage"]["expected_total_s"] == 8430
def test_pending_host_plan_hashes_unless_host_frozen():
    man = load(B6 / "b6-frozen-plans.json")
    if not HOST.is_file():
        assert man["host_frozen"] is False
        assert all(p["plan_sha256"] is None for p in man["plans"])
        assert doc_text().count("host-frozen plan sha256: PENDING") == len(man["plans"])
        return
    host = load(HOST)
    assert host["host_frozen"] is True
    for p, h in zip(man["plans"], host["plans"]):
        assert p["spec_sha256"] == h["spec_sha256"] and h["plan_sha256"] and labelled(f"W{h['window']} host-frozen plan sha256") == [h["plan_sha256"]]
def test_priorities_and_gates_recorded():
    ident = load(B6 / "b6-windows.json")
    order = ident["order"]
    assert order.index("S1-01") < order.index("S1-05") < order.index("S1-17-8K") < order.index("S1-12") < order.index("S1-07") < order.index("S1-16") < order.index("P-01")
    assert order.index("S1-17-128K") > order.index("S1-16")
    assert ident["a3_reduction"]["applied"] is False and ident["s1_20"]["waived"] is False and ident["combined_1554_1445"] is False
    assert ident["batch_a_gate"]["launching_commands_in_these_windows"] == 0

def test_doc_binds_saved_host_manifests():
    hm = B6 / "host-manifests"
    if not HOST.is_file():
        pytest.skip("no host freeze")
    files = sorted(hm.iterdir())
    assert len(files) == 6
    assert labelled("host-manifest phoenix-host-frozen-plans.json sha256") == [sha(HOST)] == [sha(hm / "phoenix-host-frozen-plans.json")]
    for f in files:
        assert labelled(f"host-manifest {f.name} sha256") == [sha(f)]
    host = load(HOST)
    for h in host["plans"]:
        body = load(hm / f"plan-body-{h['experiment_id']}.json")
        assert hashlib.sha256(gb.canonical(body)).hexdigest() == h["plan_sha256"]
        assert re.search(rf"^{h['experiment_id']} {h['plan_sha256']}$", (hm / "phoenix-freeze.log").read_text(), re.M)
