"""results/wildfire/state.json: fixed statuses, known dependencies, every evidence path exists."""
import copy
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import state  # noqa: E402


def test_committed_state_is_sound():
    assert state.validate() == []


def test_doc_lists_every_workstream():
    doc = (ROOT / "docs" / "WILDFIRE_STATE.md").read_text()
    for name in state.load()["workstreams"]:
        assert name in doc


def _write(tmp_path, mutate):
    s = copy.deepcopy(state.load())
    mutate(s)
    p = tmp_path / "state.json"
    p.write_text(json.dumps(s))
    return p


def test_bad_status_unknown_dependency_and_missing_evidence_are_reported(tmp_path):
    p = _write(tmp_path, lambda s: s["workstreams"]["WS-A"].update(status="done", depends_on=["WS-Z"], evidence=["nope/missing.txt"]))
    problems = "\n".join(state.validate(p))
    assert "status 'done'" in problems and "unknown dependency 'WS-Z'" in problems and "evidence path missing: nope/missing.txt" in problems


def test_cycle_and_blocker_without_workstream_are_reported(tmp_path):
    index = {}
    def mutate(s):
        index["n"] = len(s["blockers"])           # recorded blockers come first; the malformed one is appended after them
        s["workstreams"]["WS-A"]["depends_on"] = ["WS-B"]
        s["workstreams"]["WS-B"]["depends_on"] = ["WS-A"]
        s["blockers"].append({"what": "x"})
    problems = "\n".join(state.validate(_write(tmp_path, mutate)))
    assert "dependency cycle" in problems and f"blockers[{index['n']}]" in problems
