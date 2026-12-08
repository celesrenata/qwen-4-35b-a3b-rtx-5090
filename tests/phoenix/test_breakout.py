"""Targeted CPU tests of the FOXFIRE BREAKOUT changes (no GPU, no engine): the driver's `add:` operation and per-run stage dumps, the client throughput record, the prefix-reuse scenarios, the cell
table, the validator's record semantics and the generator's currency. The orchestration end to end is tests/phoenix/breakout_certify.py (stub certification)."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("tools/phoenix", "tools/wildfire"):
    sys.path.insert(0, str(ROOT / d))
import breakout_cells as bc  # noqa: E402
import breakout_validate as bv  # noqa: E402
import breakout_drive as drive  # noqa: E402
import spec_bench_client_v2 as sbc  # noqa: E402
from server_regress import breakout as scn  # noqa: E402
from server_regress import scenarios as base_scn  # noqa: E402
from server_regress.client import Reply  # noqa: E402


def test_apply_ops_add_is_a_value_less_switch_and_idempotent():
    base = ["--prefill", "1024", "--kv", "fp16"]
    out = drive.apply_ops(base, "set:--prefill=256;add:--diag-fixed-experts")
    assert out == ["--prefill", "256", "--kv", "fp16", "--diag-fixed-experts"]
    assert drive.apply_ops(out, "add:--diag-fixed-experts") == out


def test_generate_gives_every_run_its_own_dump_files(tmp_path):
    eng = tmp_path / "eng.py"
    eng.write_text("import sys\na=sys.argv\nopen(a[a.index('--dump-routing')+1],'w').write(' '.join(a))\nprint('prompt : 1 2\\noutput : 3')\n")
    ids = tmp_path / "ids.txt"
    ids.write_text("1,2\n")
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(ROOT / "tools/phoenix/breakout_drive.py"), "generate", "--cell-id", "T", "--out", str(out), "--ids-file", str(ids), "--runs", "2",
                        "--variant", "c2:set:--prefill=2", "--", sys.executable, str(eng), "--tokens-file", "x", "--prefill", "1", "--dump-routing", "/nonexistent/x.bin"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    doc = json.loads((out / "runs.json").read_text())
    assert [x["dumps"]["dump-routing"] for x in doc["runs"]] == ["ids.base.r1.dump-routing.bin", "ids.base.r2.dump-routing.bin", "ids.c2.r1.dump-routing.bin", "ids.c2.r2.dump-routing.bin"]
    assert all((out / x["dumps"]["dump-routing"]).is_file() for x in doc["runs"])


def test_throughput_record_keeps_four_quantities_apart():
    done = {"generated": 512, "decode_tok_s": 400.0, "ttft_s": 1.0, "prefill_s": 0.9, "cached": 0, "prompt": 1000, "end": "stop"}
    rec = {"elapsed_s": 2.5, "completion_tokens": 512, "prompt_tokens": 1000, "done_matched": True, "done": done, "decode_tok_s": 900.0, "decode_tok_s_basis": "client_event_span_usage_tokens_uncorrected",
           "finish_reason": "stop"}
    t = sbc.throughput_record(rec)
    assert (t["generated_tokens"], t["generated_source"], t["request_wall_s"], t["server_decode_tok_s"]) == (512, "server_done_line", 2.5, 400.0)
    assert t["reconciled_decode_tok_s"] == pytest.approx(512 / 1.5)           # client wall minus the server's first-token time, not the server's own rate
    assert t["client_decode_tok_s_uncorrected"] == 900.0 and t["canonical_basis"] == "server_decode_interval"
    assert "agrees" in t["reconciliation"] or "DISAGREES" in t["reconciliation"]
    none = sbc.throughput_record({"elapsed_s": 2.5, "completion_tokens": 512})
    assert none["server_decode_tok_s"] is None and none["reconciled_decode_tok_s"] is None and none["generated_source"] == "usage_completion_tokens"


class FakeClient:
    """A chat server whose cache reports `cached` tokens for every request after the first that shares the system prompt."""
    def __init__(self, sys_tokens, cached_for_new_chat, report=True):
        self.sys_tokens, self.cached_new, self.report, self.calls = sys_tokens, cached_for_new_chat, report, []
    def tokenize(self, text):
        return list(range(max(1, len(text) // 20)))
    def chat(self, msgs, max_tokens, effort="none", seed=1):
        n_hist = (len(msgs) - 2) // 2
        first = not self.calls
        self.calls.append(len(msgs))
        cached = None if not self.report else (0 if first else (self.sys_tokens if n_hist == 0 else self.sys_tokens + 40 * n_hist))
        if n_hist == 0 and not first and self.report:
            cached = self.cached_new
        return Reply(status=200, text=f"answer {len(self.calls)}", finish_reason="stop", prompt_tokens=self.sys_tokens + 20 * len(msgs), completion_tokens=8, cached_tokens=cached)


def run_prefix(n, client):
    ctx = base_scn.Ctx(client, settle_s=0)
    scn.PARK_IDLE_S, saved = 0.0, scn.PARK_IDLE_S
    try:
        scn.prefix_reuse(ctx, n)
    finally:
        scn.PARK_IDLE_S = saved
    return ctx


def test_prefix_reuse_separates_the_four_quantities():
    ctx = run_prefix(4096, FakeClient(4096, cached_for_new_chat=4096))
    ok = {a["name"]: a["ok"] for a in ctx.assertions}
    assert set(ok) == {"api-cached-tokens-reported-4096", "prefix-is-long-enough-4096", "same-conversation-continuation-4096", "cross-conversation-shared-prefix-4096"} and all(ok.values())
    assert ctx.notes["parked_restoration_4096"]["reading"].startswith("recorded, not asserted")      # parked restoration is never an assertion (issue 1402)
    assert ctx.notes["mismatches_informational"]


def test_prefix_reuse_cross_conversation_failure_is_its_own_assertion_and_missing_reporting_is_separate():
    ctx = run_prefix(4096, FakeClient(4096, cached_for_new_chat=0))
    bad = [a["name"] for a in ctx.assertions if not a["ok"]]
    assert bad == ["cross-conversation-shared-prefix-4096"]
    ctx = run_prefix(8192, FakeClient(8192, cached_for_new_chat=8192, report=False))
    assert "api-cached-tokens-reported-8192" in [a["name"] for a in ctx.assertions if not a["ok"]]


def test_solo_reference_run_asserts_nothing_and_skips_the_idle_wait():
    ctx = base_scn.Ctx(FakeClient(4096, 4096), solo=True, settle_s=0)
    scn.prefix_reuse(ctx, 4096)
    assert ctx.assertions == [] and len(ctx.records) == 5


def test_breakout_scenarios_do_not_change_the_base_table():
    assert set(scn.SCENARIOS) - set(base_scn.SCENARIOS) == {"prefix-reuse-4k", "prefix-reuse-8k"} and not {"prefix-reuse-4k", "prefix-reuse-8k"} & set(base_scn.SCENARIOS)
def test_cell_table_has_no_hardcoded_chunk_and_every_cell_names_its_question():
    cells = bc.build()
    sweep = cells["BO-PF-32K"]
    ops = {v.split(":", 1)[0]: v.split(":", 1)[1] for v in [w for w in sweep["wrapper"] if "set:--prefill=" in w]}
    assert sorted(int(o.split("=")[1]) for o in ops.values()) == [1024, 2048, 4096, 8192, 16384]
    assert sweep["workload"]["flags"][sweep["workload"]["flags"].index("--prefill") + 1] == "256"                 # the control arm, one of the six sizes, not a fixed server setting
    for cid, c in cells.items():
        if c["kind"] in ("breakout-gridlock", "breakout-regress"):
            assert "--prefill" not in c["argv"], cid           # no hardcoded chunk in any server: the engine default applies unless a cell sweeps it
        assert c["workload"]["decisive_question"].endswith("?") and c["workload"]["purpose"], cid
        assert all(o.startswith("${FOXFIRE_RUN_ROOT}/") for o in c["outputs"]), cid
    assert sorted(c["engine_key"] for c in cells.values() if c["kind"] == "breakout-gridlock" and "ba-" in c["id"]) == ["BA", "BA", "BA"]
    assert cells["BO-MS-hw"]["engine_key"] == "HW" and "--indexer-fp8" in cells["BO-MS-hw"]["argv"]
    assert "--indexer-fp8" not in cells["BO-MS-u7"]["argv"]


def test_conditional_cells_are_guarded_by_the_promise_verdict_and_128k_by_the_32k_cell():
    cells = bc.build()
    for cid in ("BO-GL-ba-nvfp4-n4", "BO-GL-ba-nvfp4-n6"):
        a = cells[cid]["argv"]
        assert a[a.index("--requires") + 1] == "BO-GL-promise"
    w = cells["BO-PF-128K"]["wrapper"]
    assert w[w.index("--requires") + 1] == "BO-PF-32K" and cells["BO-PF-128K"]["workload"]["layer"] != cells["BO-PF-32K"]["workload"]["layer"]    # the earlier layer's gate writes the verdict


def test_pair_row_names_the_earliest_divergent_stage(tmp_path):
    root = tmp_path / "run"
    (root / "C").mkdir(parents=True)
    def stage_files(stem, residual):
        d = {}
        for k, body in (("dump-routing", b"r" * 64), ("dump-residual", residual), ("dump-mixed", residual + b"m")):
            (root / "C" / f"{stem}.{k}.bin").write_bytes(body)
            d[k] = {"file": f"{stem}.{k}.bin", "bytes": len(body), "sha256": bv.sv.sha256_file(root / "C" / f"{stem}.{k}.bin")}
        return {"stem": stem, "output_ids": [1, 2, 3], "dumps": d}
    c = bv.sv.Ctx(str(root), "P", "C")
    same = bv.pair_row(c, stage_files("a", b"x" * 64), stage_files("b", b"x" * 64))
    assert same["earliest_divergent_stage"].startswith("none")
    diff = bv.pair_row(c, stage_files("a", b"x" * 64), stage_files("b2", b"y" * 64))
    assert diff["earliest_divergent_stage"] == "dump-residual" and diff["dumps"]["dump-residual"]["differing_4byte_words"] == 16
    b = stage_files("b3", b"x" * 64)
    b["output_ids"] = [1, 2, 9]
    assert bv.pair_row(c, stage_files("a", b"x" * 64), b)["earliest_divergent_stage"] == "output_ids"


def test_validator_fails_a_cell_that_did_not_run_and_never_passes(tmp_path):
    class A:
        engine = []
    doc = bv.validate_cell(str(tmp_path), "foxfire-breakout-w1-v1", "BO-09-ab", A())
    assert doc["verdict"] == "fail" and any("no guard.json" in p for p in doc["problems"]) and doc["qualification"]["status"] == "UNQUALIFIED"
    (tmp_path / "BO-09-ab").mkdir()
    (tmp_path / "BO-09-ab" / "dependency_failed.json").write_text(json.dumps({"cell": "BO-09-ab", "not_passed": {"x": "fail"}}))
    assert bv.validate_cell(str(tmp_path), "foxfire-breakout-w1-v1", "BO-09-ab", A())["verdict"] == "dependency_failed"


def test_capacity_uses_only_measured_slopes_and_the_stage1_card_constants(tmp_path):
    g = tmp_path / "gates"
    g.mkdir()
    def verdict(cid, main, draft):
        fit = {"nvfp4": {"main_bytes": {"status": "fit", "marginal": main}, "draft_bytes": {"status": "fit", "marginal": draft}}}
        (g / f"{cid}.verdict.json").write_text(json.dumps({"measured": {"allocation_fit": fit}}))
    verdict("BO-MS-u7", 5000.0, 700.0)
    verdict("BO-MS-hw", 4000.0, 700.0)
    verdict("BO-MS-hw-fp32", 5000.0, 700.0)
    cap = bv.capacity(str(tmp_path), "P")
    u, h = cap["by_indexer"]["fp32_indexer_u7"], cap["by_indexer"]["fp8_indexer_hawkeye2"]
    assert cap["by_indexer"]["fp32_indexer_hawkeye2"]["pool_positions"] == u["pool_positions"] and "PROJECTED" in cap["basis"] and cap["pool_probe"]["status"] == "unavailable"
    free, fixed = cap["free_after_reserve_bytes"], cap["fixed_terms_bytes"]
    assert free == (11066 - 1024) * 2**20 and u["pool_positions"] == int((free - fixed) // 5700) and h["pool_positions"] == int((free - fixed) // 4700)
    assert h["per_agent_context_positions"] > u["per_agent_context_positions"] and u["per_agent_context_positions"] == u["pool_positions"] // 6
    (g / "BO-MS-hw.verdict.json").unlink()
    assert bv.capacity(str(tmp_path), "P")["by_indexer"]["fp8_indexer_hawkeye2"]["status"] == "unavailable"


def test_hawkeye2_cells_compare_indexers_on_one_binary_and_probe_the_pool():
    cells = bc.build()
    hw, f32, pool = cells["BO-MS-hw"], cells["BO-MS-hw-fp32"], cells["BO-MS-hw-pool"]
    assert hw["engine_key"] == f32["engine_key"] == pool["engine_key"] == "HW" and bc.ENGINES["HW"]["bin_sha256"].startswith("dda21214")
    assert "--indexer-fp8" in hw["argv"] and "--indexer-fp8" not in f32["argv"] and "--indexer-fp8" not in cells["BO-MS-u7"]["argv"]
    assert hw["breakout"]["variants"] == f32["breakout"]["variants"] == ["base", "x32k", "x64k", "x128k"] and f32["breakout"]["indexer"] == "fp32"
    assert pool["breakout"]["pool_probe"] and "--max-running" in pool["argv"] and "--indexer-fp8" not in pool["argv"] and any("add:--indexer-fp8" in w for w in pool["wrapper"]) and not any("del:" in w for w in pool["wrapper"])
    assert bc.WINDOWS[2] == ["C", "D", "E", "B2"] and "BO-PF-128K" in [i for i, c in cells.items() if c["workload"]["layer"] == "B2"]
def test_every_gate_step_outlasts_the_measured_gate_b_and_w2_keeps_its_cap():
    assert bc.GATE_NSYS_S >= 4 * 42 and bc.GATE_S >= 30 and bc.SMALL_S >= 30       # W1's gate-B needed 42.5 s on esnixi and was killed at the frozen 10 s
    for layer in ("A", "B", "B2", "C", "D", "E"):
        want = bc.GATE_NSYS_S if layer in bc.NSYS_LAYERS else bc.GATE_S
        assert bc.gate_cell(layer, "foxfire-breakout-w2-v1", [i for i, c in bc.build().items() if c["workload"]["layer"] == layer])["worst_s"] == want
    assert bc.final_cell("P", ["BO-PF-32K"])["worst_s"] == bc.SMALL_S and bc.import_cell("P")["worst_s"] == bc.SMALL_S
    ident = json.loads((ROOT / "results/phoenix/breakout/identities.json").read_text())
    p2 = ident["plans"]["foxfire-breakout-w2-v1"]
    assert p2["cap_s"] == 6000 and p2["cap_s"] - p2["admission_total_s"] - p2["restoration_reserve_s"] >= 30
    assert "BO-GL-ba-nvfp4-n4" not in p2["launching_cells"] and {"BO-MS-hw-fp32", "BO-MS-hw-pool", "BO-PF-128K"} <= set(p2["launching_cells"])
def test_import_prior_copies_a_recorded_verdict_with_provenance_and_refuses_any_mismatch(tmp_path):
    src = ROOT / bc.PRIOR_SRC
    base = ["import-prior", "--run-root", str(tmp_path / "w2"), "--plan-id", "foxfire-breakout-w2-v1", "--cell", "BO-PF-32K", "--source", str(src), "--source-sha256", bc.PRIOR_SHA256,
            "--prior-run-root", bc.PRIOR_RUN_ROOT, "--prior-plan-id", bc.PRIOR_PLAN_ID, "--engine-sha256", bc.ENGINES["U7"]["bin_sha256"]]
    assert bv.main(base) == 0
    d = json.loads((tmp_path / "w2" / "gates" / "BO-PF-32K.verdict.json").read_text())
    assert d["verdict"] == "recorded" and d["run_root"] == str(tmp_path / "w2") and d["plan_id"] == "foxfire-breakout-w2-v1" and not d["problems"]
    assert d["imported_from"]["run_root"] == bc.PRIOR_RUN_ROOT and d["imported_from"]["source_sha256"] == bc.PRIOR_SHA256
    bad = base[:]
    bad[bad.index("--source-sha256") + 1] = "0" * 64
    bad[bad.index("--run-root") + 1] = str(tmp_path / "w2bad")
    assert bv.main(bad) == 0
    d2 = json.loads((tmp_path / "w2bad" / "gates" / "BO-PF-32K.verdict.json").read_text())
    assert d2["verdict"] == "fail" and any("sha256" in p for p in d2["problems"])
def test_pool_record_reports_per_slot_overhead_per_indexer_and_never_infers():
    def rec(v, idx, mr, main, draft=1000):
        return {"variant": v, "indexer": idx, "effective_flags": {"--max-running": str(mr), "--max-context": "16384"}, "kv_alloc": {"main_bytes": main, "draft_bytes": draft, "verify_bytes": None, "expert_cache_slots": 10, "expert_cache_bytes": 5}, "alloc_lines": []}
    m = {}
    bv.pool_record([rec("base", "fp8", 1, 1000), rec("mr2", "fp8", 2, 1600), rec("mr4", "fp8", 4, 2800), rec("fp32-mr4", "fp32", 4, 9000)], m)
    assert m["per_slot_overhead_bytes"]["fp8"] == {"slots2": {"main_bytes": 600.0, "draft_bytes": 0.0, "verify_bytes": None, "expert_cache_bytes": 0.0},
                                                    "slots4": {"main_bytes": 600.0, "draft_bytes": 0.0, "verify_bytes": None, "expert_cache_bytes": 0.0}}
    assert isinstance(m["per_slot_overhead_bytes"]["fp32"], str) and "not decoded concurrently" in m["reading"]
def test_generated_outputs_are_current():
    r = subprocess.run([sys.executable, str(ROOT / "tools/phoenix/gen_breakout.py"), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
