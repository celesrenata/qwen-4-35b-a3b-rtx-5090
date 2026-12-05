"""The CLI conformance gate (tools/wildfire/cli_conformance.py) and the plan-cell repairs (tools/wildfire/cq_cell_fixes.py) after the Campaign Q window 1 failure (cq-w1-r1).
CPU only: nothing executes an engine. The option tables under results/wildfire/cli-options come from `strings` of the engines on esnixi (read only), the C++ of the pin and of
upstream, and each store path's serve/config.py."""
import json
import pathlib
import subprocess
import sys
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import cli_conformance as cc  # noqa: E402
import cq_cell_fixes as fixes  # noqa: E402
import gen_campaign_q as gq  # noqa: E402
IDENT = json.loads((REPO / "results/wildfire/overdrive2/identities.json").read_text())
REV = {v: k for k, v in gq.SUFFIX.items()}
DEFECTIVE = json.loads((REPO / "tests/wildfire/fixtures/cq-w1-r1-defective-invocations.json").read_text())["invocations"]
M = json.loads((REPO / "results/wildfire/campaign-q/frozen-plans.json").read_text())
def _specs():
    import yaml
    return {p["experiment_id"]: yaml.safe_load((REPO / p["spec_path"]).read_text()) for p in M["plans"] + M["reserve_plans"]}
def test_every_table_is_for_the_binary_of_identities_json_and_has_the_server_and_engine_sets():
    for key, e in IDENT["engines"].items():
        if not cc.table_path(key).is_file():
            assert key == "UPCPU"                                        # a CPU-test build that is not on esnixi
            continue
        t = cc.load_table(key)
        assert t["bin_sha256"] == e["bin_sha256"] and t["store_path"] == e["store_path"] and t["server_flags"] and "--max-running" in t["server_flags"]
        assert {"--spec", "--prefill", "--model", "--serve", "--ppl-out", "--tokens-file"} <= set(t["engine_flags"])
def test_the_upstream_server_has_max_running_and_neither_server_nor_engine_has_batch():
    t = cc.load_table("UP")
    assert "--batch" not in t["server_flags"] and "--batch" not in t["engine_flags"] and t["server_flags"]["--max-running"] == "value"
    assert "--drafter" in t["engine_flags"] and "--drafter" not in cc.load_table("A")["engine_flags"]          # the pin has no --drafter
def test_the_gate_rejects_every_defective_invocation_of_the_cq_w1_r1_plans():
    assert len(DEFECTIVE) >= 28 and {d["plan"].split("-")[1] for d in DEFECTIVE} >= {"01", "02", "03", "04", "05b", "07"}
    for d in DEFECTIVE:
        errs = cc.validate_argv(d["key"], d["argv"]) + cc.driver_errors(d["step"], d)
        assert errs, (d["plan"], d["step"])
def test_defect_1_generate_spec_0_and_missing_spec_are_refused_serve_takes_0():
    base = ["--model", "${FOXFIRE_PACK}", "--tokens-file", "x.txt", "--max-context", "8192", "--kv", "fp16", "--prefill", "256", "--greedy", "--gpu", "0"]
    assert any("--spec T (T >= 2" in e for e in cc.validate_argv("UP", base + ["--spec", "0"]))
    assert any("--spec T (T >= 2" in e for e in cc.validate_argv("UP", base + ["--spec", "1"]))
    assert cc.validate_argv("UP", base + ["--spec", "2"]) == []
    assert cc.validate_argv("UP", base + ["--drafter", "mtp"]) == []                       # a drafter sets spec 8
    assert any("needs --spec" in e for e in cc.validate_argv("UP", base))
    assert cc.validate_argv("UP", ["--serve", "--model", "${FOXFIRE_PACK}", "--spec", "0", "--prefill", "256"]) == []
    assert cc.validate_argv("UP", ["serve", "${FOXFIRE_PACK}", "--python", "py", "--spec", "0", "--prefill", "256", "--max-running", "2"]) == []
def test_defect_2_batch_is_unknown_and_max_running_is_checked():
    srv = ["serve", "${FOXFIRE_PACK}", "--python", "py", "--port", "18190", "--spec", "2", "--prefill", "256"]
    errs = cc.validate_argv("UP", srv + ["--batch", "6"])
    assert errs == ["serve: unknown flag --batch"]
    assert cc.validate_argv("UP", srv + ["--max-running", "6"]) == []
    assert cc.validate_argv("UP", srv + ["--max-running", "0"]) and cc.validate_argv("UP", srv + ["--max-running", "65"]) and cc.validate_argv("UP", srv + ["--max-running"])
    assert cc.validate_argv("A", ["--serve", "--batch", "2", "--prefill", "256"]) == []     # the pin's engine does have --batch: tables are per engine
def test_unknown_flags_missing_values_and_bad_prefill_are_errors():
    assert cc.validate_argv("UP", ["--serve", "--no-such-flag"]) == ["engine: unknown flag --no-such-flag"]
    assert cc.validate_argv("UP", ["--serve", "--prefill"]) and cc.validate_argv("UP", ["--serve", "--prefill", "0"]) and cc.validate_argv("UP", ["--serve", "--prefill", "auto:32768"]) == []
    assert cc.validate_argv("UP", ["--version"]) == [] and cc.validate_argv("UP", ["--serve", "--spec", "x"])
    assert cc.validate_argv("UP", ["serve", "--port", "1"]) and cc.validate_argv("UP", ["serve", "m", "stray"])
def test_defect_3_a_serve_stdin_step_without_the_empty_output_guards_is_rejected():
    inv = {"driver": ["${FOXFIRE_PY}", "tools/wildfire/serve_stdin.py", "--out-dir", "r", "--timeout", "80"], "argv": ["--serve", "--ppl-out", "r/rows.tsv"]}
    assert len(cc.driver_errors("s", inv)) == 2
    good = {"driver": inv["driver"] + ["--require-done", "--require-file", "r/rows.tsv"], "argv": inv["argv"]}
    assert cc.driver_errors("s", good) == []
    free = {"driver": inv["driver"] + ["--require-done"], "argv": ["--serve", "--spec", "0"]}
    assert any("--require-ids" in e for e in cc.driver_errors("s", free)) and cc.driver_errors("s", {"driver": free["driver"] + ["--require-ids", "128"], "argv": free["argv"]}) == []
def test_the_generated_plans_conform_and_every_serve_stdin_step_guards_its_output():
    specs = _specs()
    errors, report = cc.check_plans(specs, REV, IDENT)
    assert errors == [] and report["commands_checked"] == M["cli_conformance"]["commands_checked"] and report["tables"] == M["cli_conformance"]["tables"]
    assert len(report["not_checked_other_programs"]) == 5                       # the four ncu replay programs and the expert benchmark are not basalt binaries
    driven = [(pid, i) for pid, s in specs.items() for i in cc.engine_invocations(s, REV) if i["driver"]]
    assert {i["step"] for pid, i in driven if pid.startswith("q-01")} >= {"gen-up-c256-s0", "tf-a-c256-t1", "tf-up-c256-t1", "tf-up-c256-t4", "tf-updiag-nohc-c256-t1"}
    assert all("--require-done" in i["driver"] for _, i in driven)
def test_no_generate_step_of_any_plan_has_spec_below_2_and_no_server_step_has_batch():
    for pid, s in _specs().items():
        for inv in cc.engine_invocations(s, REV):
            if inv["key"] and inv["argv"] and inv["argv"][0] not in ("serve", "--serve", "--version"):
                assert "--spec" in inv["argv"] and int(inv["argv"][inv["argv"].index("--spec") + 1]) >= 2, (pid, inv["step"])
            assert "--batch" not in inv["argv"], (pid, inv["step"])
def test_the_freeze_fails_on_an_unknown_flag_before_anything_is_written(tmp_path):
    specs = _specs()
    bad = json.loads(json.dumps(specs["q-03-longctx-speculation-8k-v2"]))
    step = next(c for c in bad["commands"] if c["id"] == "spec-srv-long-8k-d2-up")
    step["argv"] += ["--batch", "2"]
    with pytest.raises(cc.ConformanceError, match="unknown flag --batch"):
        cc.gate({"q-03": bad}, REV, IDENT)
    with pytest.raises(cc.ConformanceError, match="table of UP is for binary"):
        cc.gate({"q-03": specs["q-03-longctx-speculation-8k-v2"]}, REV, {"engines": {k: {**v, "bin_sha256": "0" * 64} for k, v in IDENT["engines"].items()}})
    r = subprocess.run([sys.executable, str(REPO / "tools/wildfire/cli_conformance.py"), "check"], capture_output=True, text=True)
    assert r.returncode == 0 and "0 error(s)" in r.stdout
def test_server_options_parse_the_argparse_statically_and_source_arity_reads_the_cpp(tmp_path):
    cfg = ('import argparse\nap = argparse.ArgumentParser()\nap.add_argument("--port", type=int)\nap.add_argument("--debug", action="store_true")\n'
           'ap.add_argument("--kv-pool", action=argparse.BooleanOptionalAction, default=True)\nap.add_argument("--max-running", type=int)\n')
    assert cc.server_options(cfg) == {"--port": "value", "--debug": "switch", "--kv-pool": "switch", "--no-kv-pool": "switch", "--max-running": "value"}
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "f.cpp").write_text('else if (a == "--spec") o.spec = std::atoi(args.next("--spec"));\nelse if (a == "--greedy") o.greedy = true;\n')
    assert cc.source_arity(tmp_path) == {"--spec": "value", "--greedy": "switch"}
    acc, only = cc.engine_flags({"--spec", "--serve"}, {"--spec", "--in"}, {"--spec": "value", "--serve": "switch", "--absent": "value"})
    assert acc["--spec"] == "value" and acc["--serve"] == "switch" and "--absent" not in acc and only == ["--in"]
def test_cell_repair_decisions_cover_every_scheduled_generate_cell_the_engine_refuses():
    scheduled = {c for d in gq.PLAN_DEFS for c in d["cells"]}
    assert not [c for c in scheduled if fixes.needs_repair(gq.CELLS[c])]
    assert {r["cell"] for r in gq.GENERATOR_DECISIONS} == {"gen-up-c256-s0", "df2-r0d-s0-coding8K-up", "pq-alloc-auto-up", "kvf6-ids-up", "kvf6-ids-upf6-unset", "kvf6-ids-upf6-off",
                                                           "kvf6-ids-upf6-k", "kvf6-ids-upf6-v", "kvf6-ids-upf6-kv"}
    assert {r["cell"]: r["decision"] for r in M["generator_decisions"]} == {r["cell"]: r["decision"] for r in gq.GENERATOR_DECISIONS}
    for cid, n in (("gen-up-c256-s0", 128), ("df2-r0d-s0-coding8K-up", 256)):          # no speculation is the point: the engine's server protocol with --spec 0
        c = gq.CELLS[cid]
        assert c["mode"] == "serve" and c["argv"][0] == "--serve" and c["argv"][c["argv"].index("--spec") + 1] == "0" and "--tokens-file" not in c["argv"]
        assert c["stdin_feed"]["require_ids"] == n == c["workload"]["max_tokens"] and c["workload"]["prompt_tokens"] > 7000 and c["workload"]["spec"] == 0
    for cid in ("pq-alloc-auto-up", "kvf6-ids-up", "kvf6-ids-upf6-kv"):
        a = gq.CELLS[cid]["argv"]
        assert a[a.index("--spec") + 1] == "2" and a[a.index("--drafter") + 1] == "mtp"
def test_a_scheduled_generate_cell_without_a_decision_raises():
    cell = json.loads(json.dumps(gq.CELLS["gen-up-c256-s0"]))
    cell.update(id="gen-new-cell", mode="generate", argv=["--model", "m", "--tokens-file", "x", "--spec", "0", "--max-new", "4"])
    assert fixes.needs_repair(cell)
    with pytest.raises(ValueError, match="no decision"):
        fixes.fix_cell(cell, set(), lambda ids: "", lambda a: {})
