"""dflash2_reconcile.py on the real G-01 run (the reconciliation of the plans audit: 17 windows, 97 offered, 90 accepted, 107 committed, 105 delivered, 2 truncated) and on mutations."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_reconcile as dr  # noqa: E402
G01 = ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf"
def load():
    return (G01 / "g01-bf16-updf.draft.log").read_text(), json.loads((G01 / "report.json").read_text()), (G01 / "server.stdout").read_text(), (G01 / "proposals.jsonl").read_text()
def test_g01_reconciles_as_in_the_plans_audit():
    dl, rep, so, pr = load()
    r = dr.reconcile(dl, rep, so, pr)
    assert (r["windows"], r["offered"], r["accepted"], r["committed"], r["delivered"], r["eos_truncation"]) == (17, 97, 90, 107, 105, 2)
    assert r["lookup_windows"] == 0 and r["server_tg_total"] == 105 and r["pass"] is True and r["acceptance"] == pytest.approx(90 / 97)
    assert r["finish_reasons"] == {"co-fizz": "stop"}
def test_a_prompt_lookup_window_fails_the_reconciliation():
    dl, rep, so, pr = load()
    lines = dl.splitlines()
    i = next(n for n, x in enumerate(lines) if x.startswith("W 8 7 0"))
    lines[i] = lines[i].replace("W 8 7 0", "W 8 7 1", 1)
    r = dr.reconcile("\n".join(lines), rep, so, pr)
    assert r["pass"] is False and any("prompt lookup" in x for x in r["reasons"]) and r["lookup_windows"] == 1
def test_delivered_tokens_more_than_committed_or_a_mismatch_with_the_server_fail():
    dl, rep, so, pr = load()
    rep2 = json.loads(json.dumps(rep))
    rep2["requests"]["co-fizz"]["usage"]["completion_tokens"] = 108                        # more delivered than committed: negative truncation
    assert any("outside 0.." in x for x in dr.reconcile(dl, rep2, so, pr)["reasons"])
    rep3 = json.loads(json.dumps(rep))
    rep3["requests"]["co-fizz"]["usage"]["completion_tokens"] = 100                        # truncation 7 is inside the bound, but the server delivered 105
    r = dr.reconcile(dl, rep3, so, pr)
    assert any("done lines deliver 105" in x for x in r["reasons"])
    rep4 = json.loads(json.dumps(rep))
    rep4["requests"]["co-fizz"]["usage"]["completion_tokens"] = 90                         # truncation 17 > one request x (8 - 1)
    assert any("outside 0.." in x for x in dr.reconcile(dl, rep4, None, None)["reasons"])
def test_a_forced_source_in_the_proposal_log_fails():
    dl, rep, so, pr = load()
    r = dr.reconcile(dl, rep, so, pr.replace('"dflash2"', '"oracle"'))
    assert r["pass"] is False and any("only dflash2" in x for x in r["reasons"])
def test_no_offered_draft_is_not_a_reconciliation():
    r = dr.reconcile("W 1 0 0 0 1 1\nW 1 0 0 0 1 1\n", {"requests": {"a": {"usage": {"completion_tokens": 2}}}})
    assert r["pass"] is False and any("no draft token" in x for x in r["reasons"])
def test_cli_exit_codes(tmp_path):
    dl = G01 / "g01-bf16-updf.draft.log"
    assert dr.main(["check", "--draft-log", str(dl), "--report", str(G01 / "report.json"), "--stdout", str(G01 / "server.stdout"), "--json", str(tmp_path / "r.json")]) == 0
    assert json.loads((tmp_path / "r.json").read_text())["pass"] is True
    assert dr.main(["check", "--draft-log", str(tmp_path / "nope"), "--report", str(G01 / "report.json")]) == 1
