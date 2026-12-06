"""FOXFIRE pre-freeze certification (tools/wildfire/preflight.py): CTX_SLACK derivation, the context rule with a counting encoder, runtime dependencies,
evidence provenance, the plan-to-window manifest check, the restoration helper, and the gate wiring in cli_conformance. CPU only."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import cli_conformance as cc  # noqa: E402
import preflight as pf  # noqa: E402
class Count:
    """A stand-in encoder: a fixed count per request (the real one is exercised when work/ is present)."""
    def __init__(self, n):
        self.n = n
    def count(self, messages, tools=None):
        return self.n
def src_tree(tmp_path, n=8, anchor=8):
    (tmp_path / "src/program/serve").mkdir(parents=True)
    (tmp_path / pf.SLACK_FILE).write_text(f"x\n    if (ctx < {n} || n > ctx - {n} || want > ctx - {n} - n) {{\n")
    (tmp_path / pf.SLACK_ANCHOR_FILE).write_text(f"return grown <= n || (ctx >= {anchor} && grown <= ctx - {anchor} && want <= ctx - {anchor} - grown);\n")
    return {"t": {"root": tmp_path, "rev": None, "label": "test tree"}}
def test_ctx_slack_is_derived_from_the_source_line(tmp_path):
    d = pf.derive_ctx_slack("t", src_tree(tmp_path, 8))
    assert d["value"] == 8 and d["line"] == 2 and len(d["sha256"]) == 64 and d["anchor"].endswith(":1")
def test_ctx_slack_refuses_a_missing_or_inconsistent_source(tmp_path):
    with pytest.raises(pf.PreflightError, match="not readable"):
        pf.derive_ctx_slack("t", {"t": {"root": tmp_path, "rev": None, "label": "empty"}})
    with pytest.raises(pf.PreflightError, match="does not agree"):
        pf.derive_ctx_slack("t", src_tree(tmp_path / "a", 8, 16))
    (tmp_path / "b").mkdir()
    s = src_tree(tmp_path / "b", 12, 12)
    assert pf.derive_ctx_slack("t", s)["value"] == 12          # a changed reserve is followed, never assumed to be 8
def test_the_committed_record_matches_both_pinned_sources_when_present():
    rec = pf.load_slack_record()
    assert {n: d["value"] for n, d in rec["derivations"].items()} == {"pin": 8, "upstream": 8}
    for name in pf.SOURCES:
        try:
            live = pf.derive_ctx_slack(name)
        except pf.PreflightError:
            pytest.skip(f"{name} source absent")
        assert live["sha256"] == rec["derivations"][name]["sha256"] and live["line"] == rec["derivations"][name]["line"]
    assert pf.ctx_slack("UP") == 8 and pf.ctx_slack("A") == 8
def req(n_new=512, label=None, declared=None):
    return {"id": "r", "messages": [{"role": "user", "content": "x"}], "max_new": n_new, "label": label, "declared": declared}
def test_context_rule_is_prompt_plus_max_new_plus_slack():
    assert pf.context_errors(req(), 8192, 8, Count(7672)) == []
    e = pf.context_errors(req(), 8192, 8, Count(7673))
    assert len(e) == 1 and "7673 prompt tokens + 512 max_new + CTX_SLACK 8 = 8193 > 8192 (by 1)" in e[0]
    assert any("declared prompt tokens 7000" in x for x in pf.context_errors(req(declared=7000), 8192, 8, Count(7600)))
    assert any("labelled 32K" in x for x in pf.context_errors(req(64, "32K"), 131072, 8, Count(64781)))
    assert pf.context_errors({"id": "ids", "n_ids": 8184, "max_new": 0, "label": None, "declared": None}, 8192, 8, None) == []
def serve_cell(extra=(), arm="mtp2", agents=None, mr="6", cid="c1"):
    argv = ["${FOXFIRE_PY}", "tools/wildfire/agent_load.py", "--", "${FOXFIRE_ENGINE_BIN_UP}", "serve", "${FOXFIRE_PACK}", "--port", "18190", "--max-context", "16384",
            "--spec", "0" if arm == "s0" else "2", "--max-running", mr] + list(extra)
    w = {"concurrency": agents} if agents else {}
    return {"id": cid, "engine_key": "UP", "mode": "serve", "argv": argv, "arm": arm, "workload": w}
def test_runtime_rules():
    assert pf.runtime_errors(serve_cell()) == []
    assert any("--no-capture without --no-pool" in e for e in pf.runtime_errors(serve_cell(["--no-capture"])))
    assert pf.runtime_errors(serve_cell(["--no-capture", "--no-pool"])) == []
    assert any("need --max-running >= 6" in e for e in pf.runtime_errors(serve_cell(agents=6, mr="2")))
    gen = {"id": "g", "engine_key": "UP", "mode": "generate", "arm": "s0", "argv": ["--model", "${FOXFIRE_PACK}", "--spec", "2", "--max-new", "8"], "workload": {}}
    assert any("serve --spec 0" in e for e in pf.runtime_errors(gen))
    assert pf.runtime_errors(serve_cell(arm="s0")) == []
    df = {"id": "d", "engine_key": "UP", "mode": "generate", "argv": ["--model", "${FOXFIRE_PACK}", "--spec", "8", "--drafter", "dflash2"], "workload": {}}
    errs = pf.runtime_errors(df)
    assert any("--dflash2-weights" in e for e in errs) and any("never drafts" in e for e in errs)
    assert any("Nsight Compute" in e for e in pf.runtime_errors({"id": "n", "argv": ["${FOXFIRE_NCU_BIN}", "--x"], "engine_key": "A"}))
def test_evidence_rules_on_declarations():
    c = dict(serve_cell(), kind="gridlock-decode", workload={"inline_requests": [{"id": "x", "messages": [], "max_new": 4}]})
    errs = pf.evidence_errors([c])
    assert any("decode rate source" in e for e in errs) and any("output token counting" in e for e in errs) and any("EOS" in e for e in errs)
    c["preflight"] = {"decode_rate_source": "server_done_lines", "output_tokens": "server_done_tg", "eos": "stop_or_length", "evidence": ["${FOXFIRE_RUN_ROOT}/c1/report.json"]}
    assert pf.evidence_errors([c]) == []
    c["preflight"]["evidence"] = ["/tmp/elsewhere.json"]
    assert any("outside the cell's run directory" in e for e in pf.evidence_errors([c]))
    cap = {"id": "cap", "kind": "feature-capture", "argv": []}
    assert any("diagnostic_only" in e for e in pf.evidence_errors([cap]))
def test_check_cells_uses_the_encoder_and_the_cell_context():
    c = dict(serve_cell(), kind="gridlock-decode", workload={"inline_requests": [{"id": "x", "messages": [{"role": "user", "content": "hi"}], "max_new": 512}]},
             preflight={"decode_rate_source": "server_done_lines", "output_tokens": "server_done_tg", "eos": "stop_or_length", "evidence": ["${RUN}/r.json"]})
    assert pf.check_cells([c], Count(15864), 8) == []
    assert any("(by 1)" in e for e in pf.check_cells([c], Count(15865), 8))
def manifest(**over):
    m = {"plans": [{"id": "p1", "window": 1, "admission_total_s": 1000, "authorization_step": "gpu:p1"}, {"id": "p2", "window": 2, "admission_total_s": 2500, "authorization_step": "gpu:p2"}],
         "windows": [{"index": 1, "plans": ["p1"], "cap_s": 2700}, {"index": 2, "plans": ["p2"], "cap_s": 2700}], "budgets": {"restore_s": 180}}
    m.update(over)
    return m
def test_manifest_window_assignment_authorization_and_restoration_budget():
    errs = pf.check_manifest(manifest())
    assert errs == ["window 2: admission 2500 s + restoration reserve 210 s > cap 2700 s"]
    m = manifest()
    m["plans"][1]["admission_total_s"] = 2000
    assert pf.check_manifest(m) == []
    m["windows"][0]["plans"].append("p2")
    assert any("assigned to 2 windows" in e for e in pf.check_manifest(m)) and any("says window 2, listed in window 1" in e for e in pf.check_manifest(m))
    m = manifest(budgets={})
    m["plans"][1]["admission_total_s"] = 10
    m["plans"][0]["authorization_step"] = "gpu:shared"
    errs = pf.check_manifest(m)
    assert any("single-use gpu:p1" in e for e in errs) and any("restore_s missing" in e for e in errs)
def test_campaign_f_manifest_passes_the_window_check():
    m = json.loads((ROOT / "results/wildfire/campaign-f/frozen-plans.json").read_text())
    assert pf.check_manifest(m) == []
def test_restoration_helper_lifecycle():
    good = ('until grep -q "^LAUNCHED" $LOG; do sleep 5; done\nwhile [ -e /run/qwen4-window/armed ]; do sleep 15; done\n# independent restoration\n'
            'systemctl is-active inkling2-rtx.service\nls -l /proc/$M/fd | grep -q 5090.lock\nnvidia-smi --query-compute-apps=pid\ngrep -q inkling2-rtx.service /proc/$p/cgroup\n'
            'curl /v1/models\ncurl /v1/chat/completions\npgrep -fa basalt\n[ -e /run/qwen4-window/armed ]\n[ "$ID" = "d1d79869788401f4" ] || ok=0\n'
            '  arm)\n bash snapshot "$SNAPOUT"\n nohup bash arm-loop\n ev arm-record\n;;\n  check-armed)\n;;\nVERIFIED RESTORE_FAILED REFUSED_NO_EVIDENCE DISARMED\nev verdict --out X\n')
    assert pf.check_restoration_helper(good) == []
    assert any("LAUNCHED" in e for e in pf.check_restoration_helper(good.replace('until grep -q "^LAUNCHED" $LOG; do sleep 5; done\n', "")))
    assert any("chat completion" in e for e in pf.check_restoration_helper(good.replace("/v1/chat/completions", "")))
    swapped = "# independent restoration\n" + good.replace("# independent restoration\n", "")
    assert any("before the launch/end waits" in e for e in pf.check_restoration_helper(swapped))
    assert any("no `arm` mode" in e for e in pf.check_restoration_helper(good.replace("  arm)", "  nothing)")))
    assert any("no `check-armed` mode" in e for e in pf.check_restoration_helper(good.replace("check-armed)", "other)")))
    assert any("only then write the arm record" in e for e in pf.check_restoration_helper(good.replace("nohup bash arm-loop\n ev arm-record", "ev arm-record\n nohup bash arm-loop")))
    assert any("verdict REFUSED_NO_EVIDENCE" in e for e in pf.check_restoration_helper(good.replace("REFUSED_NO_EVIDENCE", "")))
    assert any("machine-readable verdict file" in e for e in pf.check_restoration_helper(good.replace("verdict --out", "")))
def test_invocation_errors_combine_flags_driver_and_runtime_rules():
    inv = {"plan": "p", "step": "s", "key": "UP", "argv": ["serve", "${FOXFIRE_PACK}", "--port", "18190", "--spec", "0", "--no-capture"], "driver": None}
    errs = pf.invocation_errors(inv)
    assert any("--no-capture without --no-pool" in e for e in errs)
def test_gate_runs_preflight_when_cells_are_given():
    bad = dict(serve_cell(["--no-capture"]), kind="x")
    with pytest.raises(cc.ConformanceError, match="--no-capture without --no-pool"):
        cc.gate({}, {}, {"engines": {}}, preflight_cells=[bad])
    rep = cc.gate({}, {}, {"engines": {}}, preflight_cells=[serve_cell()])
    assert rep["preflight"]["cells"] == 1 and "engine-log-lines" in rep["preflight"]["gpu_only_contracts"]
    with pytest.raises(cc.ConformanceError, match="restoration reserve"):
        cc.gate({}, {}, {"engines": {}}, manifest=manifest())
    assert "preflight" not in cc.gate({}, {}, {"engines": {}})            # the frozen campaigns' call is unchanged
def test_gpu_only_contracts_each_name_a_gate_cell():
    assert all(g["gate_cell"] and g["contract"] for g in pf.GPU_ONLY_CONTRACTS)
@pytest.mark.skipif(not pf.encoder_available(), reason="authoritative encoder absent")
def test_the_real_encoder_reproduces_the_campaign_f_server_counts():
    import task_eval as te
    enc = pf.default_encoder()
    assert enc.count(te.messages(te.task_by_id("co-fizz"))) == 84                 # Campaign F window 1: `[server] s1 done pp=84`
    assert enc.count(te.messages(te.task_by_id("rt-32k-d25"))) == 64781           # the F-07b 400
