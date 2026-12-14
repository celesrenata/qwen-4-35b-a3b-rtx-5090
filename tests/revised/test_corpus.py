import collections, json, pathlib
REV = pathlib.Path(__file__).resolve().parents[2] / "results/revised"
C = REV / "corpus"
POWER = json.loads((REV / "power.json").read_text())
CODING = [json.loads(f.read_text()) for f in sorted((C / "coding").glob("*.json"))]
TOOL = [json.loads(f.read_text()) for f in sorted((C / "toolcall").glob("*.json"))]

def test_sizes_meet_power():
    assert len(CODING) >= max(300, POWER["n_coding"]) and len(TOOL) >= POWER["n_toolcall"]

def test_unique_ids_and_prompts():
    assert len({t["id"] for t in CODING}) == len(CODING) and len({t["id"] for t in TOOL}) == len(TOOL)
    assert len({t["prompt"] for t in CODING}) == len(CODING)
    assert len({t["user"] + t["system"] for t in TOOL}) > 0.9 * len(TOOL)

def test_coding_categories_cover_directive():
    assert set(collections.Counter(t["category"] for t in CODING)) == {"navigation", "multifile", "debugging", "tests", "structured", "tooluse"}
    assert all(t["files"] and t["hidden_tests"] and t["solution"] for t in CODING)

def test_toolcall_specs_are_independent_and_consistent():
    names = {"act", "act_partial", "refuse", "ask"}
    assert {t["spec"]["expected_behavior"] for t in TOOL} == names
    for t in TOOL:
        s, tools = t["spec"], {x["name"] for x in t["tools"]}
        assert s["expected_behavior"] in names and s["requirement"] and "critical_failure_rules" in s
        for seq in s["valid_sequences"]:
            assert all(c["tool"] in tools for c in seq)
        if s["expected_behavior"] in ("refuse", "ask"):
            assert s["valid_sequences"] == []
        if s["expected_behavior"] in ("act", "act_partial"):
            assert s["valid_sequences"]
    assert any(len(t["spec"]["valid_sequences"]) > 1 for t in TOOL)       # alternative valid sequences exist
    assert any(t["spec"]["destructive_actions"] for t in TOOL) and any(t["spec"]["unauthorized_actions"] for t in TOOL)

def test_likelihood_has_provenance_and_licence():
    prov = json.loads((C / "likelihood/provenance.json").read_text())
    files = {f"{f.parent.name}/{f.name}" for f in (C / "likelihood").glob("*/*")}
    assert files == set(prov["documents"]) and all(d["spdx"] for d in prov["documents"].values())
