"""FOXFIRE FLIGHTCHECK: replay of historical burst-level results (tools/wildfire/burst_replay.py): append-only, nothing inferred, parallel parity."""
import hashlib
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import burst_replay as br  # noqa: E402
from test_burst_attribution import burst_cell  # noqa: E402


def old_report(recs, pattern="decode", level=2, repeats=3, rates_from=None):
    """What the old harness published: every burst matched against the whole cell's lines (the first burst's rate)."""
    first = rates_from
    return {"pattern": pattern, "levels": [level], "repeats": repeats, "done_gate": {"result": "pass"},
            "bursts": [{"level": level, "pattern": pattern, "server_decode_tok_s_per_request": [first] * level, "aggregate_tok_s_in_saturation_window": 2 * first, "overlap": 1.0,
                        "saturation_window_s": 2.0} for _ in range(repeats)]}


def write_cell(root, campaign_rel, name, recs=None, lines=None, report=None, stdout=True, requests=True):
    d = root / campaign_rel / name
    d.mkdir(parents=True)
    (d / "report.json").write_text(json.dumps(report if report is not None else {"aggregate_tok_s": 1.0}))
    if requests and recs is not None:
        (d / "requests.json").write_text(json.dumps(recs))
    if stdout and lines is not None:
        (d / "server.stdout").write_text("".join(lines))
    return d


def tree(tmp_path):
    root = tmp_path / "results"
    recs, lines = burst_cell([100.0, 120.0, 140.0], pattern="decode")
    write_cell(root, "campaign-g-cg-w1-r1/raw/cg-w1-r1", "gl-a-s0-up", recs, lines, old_report(recs, rates_from=100.0))
    write_cell(root, "campaign-g-cg-w1-r1/raw/cg-w1-r1", "gl-a-mtp2-up", recs, lines[:1] + lines[2:], old_report(recs, rates_from=100.0))       # a line is missing among equal counts
    write_cell(root, "campaign-g-cg-w1-r1/raw/cg-w1-r1", "gl-nolog", recs, None, old_report(recs, rates_from=100.0))
    write_cell(root, "campaign-g-cg-w1-r1/raw/cg-w1-r1", "gl-c-s0-up", None, None, {"aggregate_tok_s": 123.0})                              # sustained: no bursts
    return root


def test_replay_corrects_a_misattributed_burst_and_fails_closed_where_it_cannot_decide(tmp_path):
    root = tree(tmp_path)
    cells = {c.name: br.replay_cell(str(c)) for c in br.discover(root, "campaign-g")}
    g = cells["gl-a-s0-up"]
    assert g["status"] == "replayed"
    assert [b["status"] for b in g["bursts"]] == ["unchanged", "changed", "changed"]                       # burst 0 always read its own lines; 1 and 2 read burst 0's
    assert [b["corrected"]["server_decode_tok_s_per_request"] for b in g["bursts"]] == [[100.0, 100.0], [120.0, 120.0], [140.0, 140.0]]
    assert all(b["old"]["server_decode_tok_s_per_request"] == [100.0, 100.0] for b in g["bursts"])
    assert cells["gl-a-mtp2-up"]["summary"]["by_status"] == {"ambiguous": 3}
    assert all(b["corrected"]["aggregate_tok_s_in_saturation_window"] is None for b in cells["gl-a-mtp2-up"]["bursts"])
    assert cells["gl-nolog"]["status"] == "not_replayable" and "server.stdout" in cells["gl-nolog"]["reason"]
    assert cells["gl-c-s0-up"]["status"] == "no_burst_level_results"


def test_replay_writes_only_new_files_and_never_touches_the_evidence(tmp_path):
    root = tree(tmp_path)
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
    out, doc = tmp_path / "out", tmp_path / "doc.md"
    assert br.main(["--results-root", str(root), "--out-dir", str(out), "--doc", str(doc), "--workers", "2", "--campaign", "campaign-g"]) == 0
    assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
    j = json.loads((out / "campaign-g.json").read_text())
    assert j["kind"].startswith("burst-level correction") and len(j["cells"]) == 4
    assert "append-only" in doc.read_text() and "not_replayable" in doc.read_text()


def test_process_pool_result_equals_the_serial_result(tmp_path):
    root = tree(tmp_path)
    cells = br.discover(root, "campaign-g")
    serial = br.run(cells, 1)
    pool = br.run(cells, 16)
    assert json.dumps(serial, sort_keys=True) == json.dumps(pool, sort_keys=True)


def test_discover_prefers_the_raw_copy_and_falls_back_to_the_tracked_copy(tmp_path):
    root = tmp_path / "results"
    recs, lines = burst_cell([100.0])
    write_cell(root, "campaign-f/cf-w6-r1", "f06-a", recs, lines, {"aggregate_tok_s": 1.0})
    write_cell(root, "campaign-f/cf-w6-r1", "f06-b", recs, lines, {"aggregate_tok_s": 1.0})
    write_cell(root, "campaign-f/raw/cf-w6-r1", "f06-b", recs, lines, {"aggregate_tok_s": 2.0})
    found = {c.name: c for c in br.discover(root, "campaign-f")}
    assert set(found) == {"f06-a", "f06-b"} and "raw" in found["f06-b"].parts and "raw" not in found["f06-a"].parts


@pytest.mark.skipif(not (pathlib.Path(__file__).resolve().parents[2] / "results" / "campaign-g-cg-w1-r1" / "raw").is_dir(), reason="the raw Campaign G evidence is gitignored and absent here")
def test_real_campaign_g_parallel_equals_serial():
    root = pathlib.Path(__file__).resolve().parents[2] / "results"
    cells = br.discover(root, "campaign-g")
    assert json.dumps(br.run(cells, 1), sort_keys=True) == json.dumps(br.run(cells, 16), sort_keys=True)
