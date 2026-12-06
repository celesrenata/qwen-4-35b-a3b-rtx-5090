"""h_evidence.py: the H-01 verdict, the fail-closed labels of later instrumented cells and the H-08 numeric criterion (synthetic cell directories; no GPU)."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import h_evidence as he  # noqa: E402
import test_sched_events as tse  # noqa: E402
DONE = "[server] s{n} done  pp=50/0c 0.2s  tg=512 {r}t/s  ttft=0.2s  end=length\n"
def arm(d: pathlib.Path, rate: float, tokens="a b", events=True, mask=tse.MASK_ALL, dropped=0, with_events_file=True):
    d.mkdir(parents=True)
    (d / "outputs.json").write_text(json.dumps({"t1": tokens}))
    (d / "server.stdout").write_text("".join(DONE.format(n=i, r=rate) for i in range(1, 4)))
    if events and with_events_file:
        recs = [{"ev": "begin", "mask": mask, "ring": 1, "clock": "CLOCK_MONOTONIC"}, {"ev": "end", "dropped": dropped, "mask": mask}]
        (d / "sched.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
def h01_dirs(tmp, host_rate=100.0, host_tokens="a b", expert_tokens="a b"):
    arm(tmp / "h01-off-mtp2-upgl", 100.0, events=False)
    arm(tmp / "h01-host-mtp2-upgl", host_rate, host_tokens)
    arm(tmp / "h01-expert-mtp2-upgl", 100.0, expert_tokens, mask=128)
def verdict(tmp):
    out = tmp / "v" / "verdict.json"
    assert he.main(["h01-verdict", "--root", str(tmp), "--out", str(out)]) == 0
    return json.loads(out.read_text())
def test_h01_passes_when_both_arms_are_equal_and_within_the_floor(tmp_path):
    h01_dirs(tmp_path)
    v = verdict(tmp_path)
    assert v["instrumented_throughput_qualified"] is True and v["host"]["ratio"] == 1.0 and v["reasons"] == []
def test_h01_fails_on_a_throughput_drop_a_token_difference_or_missing_arms(tmp_path):
    h01_dirs(tmp_path, host_rate=90.0)
    v = verdict(tmp_path)
    assert v["instrumented_throughput_qualified"] is False and v["host"]["checks"]["throughput_within_limit"] is False
    t2 = tmp_path / "b"
    h01_dirs(t2, expert_tokens="a c")
    assert verdict(t2)["instrumented_throughput_qualified"] is False
    t3 = tmp_path / "c"
    t3.mkdir()
    v = verdict(t3)
    assert v["instrumented_throughput_qualified"] is False and v["reasons"]
def test_h01_fails_when_the_events_file_dropped_records(tmp_path):
    h01_dirs(tmp_path)
    arm(tmp_path / "h01-host-mtp2-upgl2", 100.0, dropped=5)
    (tmp_path / "h01-host-mtp2-upgl").rename(tmp_path / "old")
    (tmp_path / "h01-host-mtp2-upgl2").rename(tmp_path / "h01-host-mtp2-upgl")
    assert verdict(tmp_path)["instrumented_throughput_qualified"] is False
def labels(tmp, verdict_doc, cells):
    vp = tmp / "verdict.json"
    if verdict_doc is not None:
        vp.write_text(json.dumps(verdict_doc))
    out = tmp / "labels.json"
    args = ["classify", "--verdict", str(vp), "--root", str(tmp), "--plan", "H-04", "--out", str(out)]
    for c in cells:
        args += ["--cell", c]
    assert he.main(args) == 0
    return json.loads(out.read_text())["cells"]
def test_an_h01_failure_makes_every_instrumented_cell_diagnostic_but_not_the_off_cell(tmp_path):
    for c in ("off", "host", "ctl", "ex"):
        arm(tmp_path / c, 100.0, events=False)
    cells = ["off:off", "host:host", "ctl:ctl", "ex:expert"]
    ok = labels(tmp_path, {"instrumented_throughput_qualified": True}, cells)
    assert (ok["off"]["label"], ok["host"]["label"], ok["ctl"]["label"], ok["ex"]["label"]) == ("qualified", "qualified", "qualified", "diagnostic_only")
    bad = labels(tmp_path, {"instrumented_throughput_qualified": False, "reasons": ["host-side arm failed"]}, cells)
    assert (bad["off"]["label"], bad["host"]["label"], bad["ctl"]["label"]) == ("qualified", "diagnostic_only", "diagnostic_only") and "H-01 failed" in bad["host"]["reasons"][0]
def test_a_missing_or_unreadable_verdict_fails_closed(tmp_path):
    arm(tmp_path / "host", 100.0, events=False)
    assert labels(tmp_path, None, ["host:host"])["host"]["label"] == "diagnostic_only"
    (tmp_path / "verdict.json").write_text("not json")
    assert labels(tmp_path, None, ["host:host"])["host"]["label"] == "diagnostic_only"
    assert labels(tmp_path, {"instrumented_throughput_qualified": "yes"}, ["host:host"])["host"]["label"] == "diagnostic_only"      # only the boolean true qualifies
def test_trace_labels_need_the_rate_ratio_the_clean_shutdown_and_h01(tmp_path):
    arm(tmp_path / "ctl", 100.0, events=False)
    for name, rate in (("fast", 90.0), ("slow", 50.0)):
        arm(tmp_path / name, rate, events=False)
        (tmp_path / name / "report.json").write_text(json.dumps({"server_stop": {"returncode": 0, "killed_after_grace": False}}))
        (tmp_path / name / "server.stdout").write_text((tmp_path / name / "server.stdout").read_text() + "[server] stopped\n")
    v = {"instrumented_throughput_qualified": True}
    c = labels(tmp_path, v, ["fast:trace:ctl", "slow:trace:ctl"])
    assert c["fast"]["label"] == "qualified" and c["slow"]["label"] == "diagnostic_only"
    assert c["fast"]["kind"] == "trace" and "ratio" in json.dumps(c["slow"]["profiling"])
    out = labels(tmp_path, {"instrumented_throughput_qualified": False}, ["fast:trace:ctl"])
    assert out["fast"]["label"] == "diagnostic_only"
def test_node_level_cells_are_diagnostic_by_declaration_even_with_a_clean_ratio(tmp_path):
    arm(tmp_path / "ctl", 100.0, events=False)
    arm(tmp_path / "n", 99.0, events=False)
    c = labels(tmp_path, {"instrumented_throughput_qualified": True}, ["n:node:ctl"])["n"]
    assert c["label"] == "diagnostic_only" and c["overhead"]["ratio"] == pytest.approx(0.99)
def report(tmp, cid, level, aggs, overlap=0.9):
    d = tmp / cid
    d.mkdir(parents=True, exist_ok=True)
    (d / "report.json").write_text(json.dumps({"bursts": [{"level": level, "aggregate_tok_s_in_saturation_window": a, "accounting_version": 2, "overlap": overlap, "server_decode_tok_s_per_request": [a / level] * level} for a in aggs]}))
def h08(tmp, a1, a2, a4, a6, overlap=0.9, ok=True, aggs_n=3):
    for cid, lv, a in (("c1", 1, a1), ("c2", 2, a2), ("c4", 4, a4), ("c6", 6, a6)):
        report(tmp, cid, lv, [a] * aggs_n, overlap)
    (tmp / "verdict.json").write_text(json.dumps({"instrumented_throughput_qualified": ok}))
    out = tmp / "cmp.json"
    assert he.main(["h08-compare", "--verdict", str(tmp / "verdict.json"), "--root", str(tmp), "--arm", "s0:c6:c1,c2,c4", "--out", str(out)]) == 0
    return json.loads(out.read_text())["arms"]["s0"]
@pytest.mark.parametrize("a6,verdict_", [(85.0, "plateau_confirmed"), (80.0, "plateau_confirmed"), (110.0, "plateau_contradicted_scaling"), (60.0, "plateau_contradicted_decline"), (95.0, "inconclusive")])
def test_h08_criterion_against_the_lower_levels(tmp_path, a6, verdict_):
    d = h08(tmp_path, 300.0, 82.0, 85.0, a6)
    assert d["verdict"] == verdict_ and d["label"] == ("qualified" if verdict_ != "inconclusive" else "diagnostic_only")
    assert d["ratio_6_over_4"] == pytest.approx(a6 / 85.0) and d["levels"]["1"]["aggregate_tok_s"] == 300.0
def test_h08_needs_a_plateau_at_four_overlap_and_two_bursts_and_h01(tmp_path):
    assert h08(tmp_path, 300.0, 50.0, 85.0, 85.0)["verdict"] == "inconclusive"                      # 4 over 2 = 1.7: no plateau at 4 to confirm
    assert h08(tmp_path / "a", 300.0, 82.0, 85.0, 85.0, overlap=0.5)["verdict"] == "inconclusive"   # overlap below 0.80
    assert h08(tmp_path / "b", 300.0, 82.0, 85.0, 85.0, aggs_n=1)["verdict"] == "inconclusive"      # one burst
    assert h08(tmp_path / "c", 300.0, 82.0, 85.0, 85.0, ok=False)["label"] == "diagnostic_only"
