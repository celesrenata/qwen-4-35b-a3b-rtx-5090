"""Runtime evidence gates (Campaign G PART 4), GRIDLOCK per-concurrency analysis (PART 5) and the Inkling documents (PART 6). CPU only, synthetic artifacts.
A gate is pass / fail / inconclusive from the contract's own artifact: command success, evidence_complete and present files are never a pass."""
import hashlib
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import agent_load as al  # noqa: E402
import dflash2_repr_check as rc  # noqa: E402
import gridlock_report as gr  # noqa: E402
import runtime_gates as rg  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import test_dflash2_precision as tp  # noqa: E402
MANIFEST = ROOT / "results" / "wildfire" / "gridlock" / "frozen-plans.json"
# ---------------------------------------------------------------- frozen identities are untouched
def test_frozen_plan_identities_are_unchanged():
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == "4e9b202fef1cc3faf2ac31227820f200a54e7369a6e0c2cfed6c4f6aee7e7604"
# ---------------------------------------------------------------- engine-log-lines, proposal-log-in-serve, no-pool-residency (serve-check)
G02 = dict(tp.PROV, cell="g02-dump-short-updf", home="/var/lib/foxfire/runs/g02-dump-short-updf/home")
def g02_logs(text=tp.F_LOG, resident=False):
    out = tp.cell_stdout(G02["home"])
    if not resident:                                                    # the real Campaign F stdout carries the line; the cell under test must be shown without it
        out = "\n".join(l for l in out.splitlines() if "every expert is resident" not in l) + "\n"
    return out, tp.cell_logs(text, G02["home"])
def test_no_pool_cell_without_the_resident_line_fails():
    out, logs = g02_logs()
    v, why, facts = rc.serve_check(out, logs, "bf16", G02, tp.proposals())
    assert v == "mismatch" and facts["residency"]["line_found"] is False and any("every expert is resident" in w for w in why)
    assert rc.gate_result(v, facts) == "fail"
def test_no_pool_cell_with_the_resident_line_passes_and_other_cells_are_not_asked():
    out, logs = g02_logs(tp.F_LOG + "device-planned MoE tail is off: every expert is resident\n")
    v, _, facts = rc.serve_check(out, logs, "bf16", G02, tp.proposals())
    assert v == "pass" and facts["residency"]["line_found"] is True and rc.gate_result(v, facts) == "pass"
    out, logs = g02_logs(tp.F_LOG + "every expert is resident\nprefill: 12 rows on the CPU 3\n")
    v, why, facts = rc.serve_check(out, logs, "bf16", G02, tp.proposals())
    assert v == "mismatch" and facts["residency"]["cpu_pool_rows"] == [3] and any("CPU pool" in w for w in why)
    v, _, facts = rc.serve_check(tp.cell_stdout(), tp.cell_logs(), "bf16", tp.PROV, tp.proposals())
    assert v == "pass" and "residency" not in facts                       # a pooled cell (G-01) is not required to be resident
def test_absent_evidence_is_inconclusive_not_fail_and_not_pass():
    v, _, facts = rc.serve_check(tp.cell_stdout(), {}, "bf16", tp.PROV, tp.proposals())
    assert v == "mismatch" and rc.gate_result(v, facts) == "inconclusive"
    v, _, facts = rc.serve_check(tp.cell_stdout(), tp.cell_logs(), "bf16", tp.PROV, None)
    assert rc.gate_result(v, facts) == "inconclusive"                    # initialisation alone: no proposal log
    v, _, facts = rc.serve_check("no engine log line here\n", tp.cell_logs(), "bf16", tp.PROV, tp.proposals())
    assert rc.gate_result(v, facts) == "inconclusive"
    v, _, facts = rc.serve_check(tp.cell_stdout(), tp.cell_logs(), "bf16", tp.PROV, tp.proposals(source="mtp"))
    assert rc.gate_result(v, facts) == "fail"                            # evidence present and contradicting
def test_cli_writes_the_gate_and_exits_nonzero_unless_pass(tmp_path):
    home = tmp_path / "home"
    d = home / ".cache" / "basalt" / "x"
    d.mkdir(parents=True)
    (d / "engine.log").write_text(tp.F_LOG)
    so = tmp_path / "server.stdout"
    so.write_text(tp.F_STDOUT.replace("/var/lib/foxfire/runs/cf-w1-r1/home", str(home)))
    prov = tmp_path / "prov.json"
    prov.write_text(json.dumps({"cell": tmp_path.name, "home": str(home)}))
    out = tmp_path / "repr.json"
    args = ["serve-check", "--stdout", str(so), "--home", str(home), "--want", "bf16", "--provenance", str(prov), "--json", str(out)]
    assert rc.main(args) == rc.EXIT_MISMATCH                              # no proposal log: initialisation is not proof
    assert json.loads(out.read_text())["gate"] == "inconclusive"
def repr_doc(**kw):
    base = {"verdict": "pass", "gate": "pass", "reasons": [], "facts": {"load_lines": 1, "engine_log": "/h/.cache/basalt/a/engine.log",
            "proposals": {"dflash2_windows": 4, "verified": 4, "malformed": 0}, "residency": {"line_found": True}}}
    base.update(kw)
    return base
def test_engine_log_and_proposal_gates():
    assert rg.gate_engine_log_lines(repr_doc())["result"] == "pass"
    assert rg.gate_engine_log_lines(None)["result"] == "inconclusive"
    assert rg.gate_engine_log_lines(repr_doc(verdict="mismatch", reasons=["stale"]))["result"] == "fail"
    assert rg.gate_proposal_log(repr_doc())["result"] == "pass"
    assert rg.gate_proposal_log(None)["result"] == "inconclusive"
    doc = repr_doc()
    doc["facts"]["proposals"] = None
    assert rg.gate_proposal_log(doc)["result"] == "inconclusive"
    doc["facts"]["proposals"] = {"dflash2_windows": 5, "verified": 1, "malformed": 0}
    g = rg.gate_proposal_log(doc)
    assert g["result"] == "fail" and "verifier consumption" in g["reasons"][0]          # proposals generated but not consumed
def test_residency_gate():
    assert rg.gate_no_pool_residency(repr_doc())["result"] == "pass"
    doc = repr_doc()
    doc["facts"]["residency"] = {"line_found": False}
    assert rg.gate_no_pool_residency(doc)["result"] == "fail"
    doc["facts"].pop("residency")
    assert rg.gate_no_pool_residency(doc)["result"] == "inconclusive"
# ---------------------------------------------------------------- server-done-line and token accounting
def rec(key, prompt=100, comp=50, ok=True):
    return {"key": key, "ok": ok, "t_end": 1.0, "prompt_tokens": prompt, "completion_tokens": comp}
def dn(prompt=100, gen=50):
    return {"prompt": prompt, "generated": gen, "cached": 0, "prefill_s": .1, "ttft_s": .2, "decode_tok_s": 80.0}
def test_done_gate_agent_load():
    assert al.done_gate([rec("a")], [dn()], True, True)["result"] == "pass"
    assert al.done_gate([rec("a")], [dn(gen=49)], True, True)["result"] == "fail"       # server delivered a different token count than usage
    assert al.done_gate([rec("a"), rec("b")], [dn()], True, True)["result"] == "fail"   # a request without its line
    assert al.done_gate([rec("a")], [], True, True, "[server] engine log: x\n")["result"] == "fail"   # a real server that printed no done line
    assert al.done_gate([rec("a")], [], True, True, "")["result"] == "inconclusive"                  # a stand-in server: no [server] lines at all
    assert al.done_gate([rec("a")], [], True, False)["result"] == "inconclusive"        # stdout not collected
    assert al.done_gate([], [dn()], True, True)["result"] == "inconclusive"
    assert al.done_gate([rec("a")], [], False, False)["result"] == "not_applicable"
def test_done_gate_spec_bench_client():
    ok = {"id": "x", "counts_valid": True, "done_matched": True}
    srv = "[server] s0 done pp=1/0c ...\n"
    assert sbc.done_gate([ok], True, srv)["result"] == "pass"
    assert sbc.done_gate([ok, dict(ok, id="y", done_matched=False)], True, srv)["result"] == "fail"
    assert sbc.done_gate([ok, dict(ok, id="y", done_matched=False)], True, "")["result"] == "inconclusive"
    assert sbc.done_gate([ok], True, None)["result"] == "inconclusive" and sbc.done_gate([ok], False, None)["result"] == "not_applicable"
def test_gate_reads_the_report_and_never_a_missing_gate_as_pass():
    assert rg.gate_server_done_line({"done_gate": {"result": "pass", "reasons": []}})["result"] == "pass"
    assert rg.gate_server_done_line({"done_gate": {"result": "fail", "reasons": ["x"]}})["result"] == "fail"
    assert rg.gate_server_done_line({"bursts": []})["result"] == "inconclusive"
    assert rg.gate_server_done_line(None)["result"] == "inconclusive"
    assert rg.gate_server_done_line({"done_gate": {"result": "not_applicable", "reasons": []}})["result"] == "inconclusive"
# ---------------------------------------------------------------- ctx-allocation
def bench(*sizes, status=200):
    return {"requests": [{"id": f"r{i}", "counts_valid": status == 200, "status": status, "prompt_tokens": p, "completion_tokens": c} for i, (p, c) in enumerate(sizes)]}
def test_ctx_gate():
    assert rg.gate_ctx_allocation(bench((120000, 600)), 131072)["result"] == "pass"
    g = rg.gate_ctx_allocation(bench((8000, 600)), 131072)
    assert g["result"] == "inconclusive" and g["proven_positions"] == 8600           # a healthy small request proves a lower bound only
    assert rg.gate_ctx_allocation(bench((120000, 600), status=500), 131072)["result"] == "fail"
    assert rg.gate_ctx_allocation(bench((120000, 600)), 131072, "CUDA_ERROR_OUT_OF_MEMORY")["result"] == "fail"
    assert rg.gate_ctx_allocation(None, 131072)["result"] == "inconclusive"
# ---------------------------------------------------------------- nsys-overhead
def burst_report(rate, pattern="decode", level=6, done="pass"):
    return {"done_gate": {"result": done}, "bursts": [{"pattern": pattern, "level": level, "server_decode_tok_s_per_request": [rate] * 6}]}
def test_nsys_overhead_limit_is_ten_percent_of_the_untraced_reference():
    ref = burst_report(100.0)
    assert rg.gate_nsys_overhead(burst_report(91.0), ref, "decode", 6)["result"] == "pass"          # +9.9 % inter-token time
    g = rg.gate_nsys_overhead(burst_report(90.0), ref, "decode", 6)
    assert g["result"] == "fail" and g["overhead"] > 0.10                                         # +11.1 %
    assert rg.gate_nsys_overhead(burst_report(100.0), None, "decode", 6)["result"] == "inconclusive"
    assert rg.gate_nsys_overhead(burst_report(100.0), ref, "arrival", 6)["result"] == "inconclusive"  # no matching pattern: never a different cell
    assert rg.gate_nsys_overhead(burst_report(100.0), burst_report(100.0, done="fail"), "decode", 6)["result"] == "inconclusive"
# ---------------------------------------------------------------- plan evaluation and the controller
def spec_of(eid):
    import yaml
    m = json.loads(MANIFEST.read_text())
    p = next(x for x in m["plans"] if x["experiment_id"] == eid)
    return p, yaml.safe_load((ROOT / p["spec_path"]).read_text())
def test_plan_gates_cover_every_contract_across_the_frozen_plans():
    seen = {}
    m = json.loads(MANIFEST.read_text())
    for p in m["plans"]:
        _, spec = spec_of(p["experiment_id"])
        for g in rg.plan_gates(spec, "/nonexistent"):
            seen.setdefault(g["gate"], set()).add(p["experiment_id"])
            assert g["result"] == "inconclusive", "no artifact exists: absent evidence is inconclusive, never a pass"
    assert set(seen) == set(rg.GATES)
    assert seen["nsys-overhead"] == {"gl-t-trace-v1"} and "g-02-first-draft-capture-v1" in seen["no-pool-residency"]
    assert "gl-m128k-mtp-v1" in seen["ctx-allocation"] and seen["engine-log-lines"] == {"g-01-loader-verification-v1", "g-02-first-draft-capture-v1"}
def test_plan_gates_read_the_frozen_artifact_paths(tmp_path):
    _, spec = spec_of("g-01-loader-verification-v1")
    for cell in ("g01-bf16-updf-repr", "g01-nvfp4-updf-repr"):
        (tmp_path / cell).mkdir()
        (tmp_path / cell / "repr.json").write_text(json.dumps(repr_doc()))
    gates = rg.plan_gates(spec, str(tmp_path))
    assert {(g["cell"], g["gate"], g["result"]) for g in gates} == {(c, k, "pass") for c in ("g01-bf16-updf-repr", "g01-nvfp4-updf-repr") for k in ("engine-log-lines", "proposal-log-in-serve")}
    assert rg.verdict_of(gates)["result"] == "pass"
    bad = repr_doc(verdict="mismatch", reasons=["stale log"])
    (tmp_path / "g01-nvfp4-updf-repr" / "repr.json").write_text(json.dumps(bad))
    v = rg.verdict_of(rg.plan_gates(spec, str(tmp_path)))
    assert v["result"] == "fail" and "engine-log-lines@g01-nvfp4-updf-repr" in v["failed"]
def test_verdict_rules():
    f = {"gate": "server-done-line", "cell": "c", "result": "fail"}
    assert rg.verdict_of([f]) == {"result": "fail", "failed": ["server-done-line@c"], "inconclusive": [], "stop_window": True}
    assert rg.verdict_of([{"gate": "engine-log-lines", "cell": "c", "result": "fail"}])["stop_window"] is False
    pend = {"gate": "nsys-overhead", "cell": "t", "result": "inconclusive", "pending_reference": True}
    opt = {"gate": "ctx-allocation", "cell": "c", "result": "inconclusive", "required": False}
    assert rg.verdict_of([pend, opt])["result"] == "pass"                                  # reported, not blocking
def test_evidence_complete_is_not_accepted_as_proof_the_experiment_occurred(tmp_path):
    plan, spec = spec_of("g-01-loader-verification-v1")
    ec = {"status": "evidence_complete"}
    r = rg.apply_to_record(spec, str(tmp_path), ec)                                         # every FOXFIRE_MEASURE line "present", no gate artifact
    assert r["status"] == "gate_inconclusive" and "engine-log-lines" in r["reason"] and ec["status"] == "evidence_complete"
    for cell in ("g01-bf16-updf-repr", "g01-nvfp4-updf-repr"):
        (tmp_path / cell).mkdir()
        (tmp_path / cell / "repr.json").write_text(json.dumps(repr_doc(verdict="mismatch", reasons=["no proposals consumed"])))
    r = rg.apply_to_record(spec, str(tmp_path), ec)
    assert r["status"] == "gate_failed" and r["gate_verdict"]["stop_window"] is False
    for cell in ("g01-bf16-updf-repr", "g01-nvfp4-updf-repr"):
        (tmp_path / cell / "repr.json").write_text(json.dumps(repr_doc()))
    r = rg.apply_to_record(spec, str(tmp_path), ec)
    assert r["status"] == "evidence_complete" and r["gate_verdict"]["result"] == "pass"
    assert rg.apply_to_record(spec, str(tmp_path), {"status": "failed"}) == {"status": "failed"}
def test_plans_without_gate_artifacts_keep_their_statuses(tmp_path):
    spec = {"commands": [{"id": "v", "argv": ["/bin/basalt", "--version"]}, {"id": "s", "argv": ["py", "tools/firstlight/fl_step.py", "--step", "s"]}]}
    assert rg.plan_gates(spec, str(tmp_path)) == [] and rg.verdict_of([])["result"] == "pass"
# ---------------------------------------------------------------- GRIDLOCK per-concurrency analysis
def burst_reqs(pattern, level, n_bursts, dur, ttft, comp=100):
    out = []
    for b in range(n_bursts):
        t0 = b * 100.0
        for i in range(level):
            out.append({"pattern": pattern, "level": level, "burst": b, "agent": i, "key": f"{pattern}:L{level}:{b}:{i}", "ok": True, "t_submit": t0, "t_end": t0 + dur,
                        "stamps": [t0 + ttft, t0 + ttft + 0.1], "completion_tokens": comp, "prompt_tokens": 50})
    return out
def test_scaling_efficiency_wall_and_decode_active_are_reported_separately():
    reqs = burst_reqs("decode", 1, 2, 10.0, 1.0) + burst_reqs("decode", 4, 2, 10.0, 3.0)
    doc = gr.analyze_cell(reqs, {"bursts": []})
    r1, r4 = doc["patterns"]["decode"]["levels"][1], doc["patterns"]["decode"]["levels"][4]
    assert r1["output_tok_per_wall_s"] == pytest.approx(10.0) and r4["output_tok_per_wall_s"] == pytest.approx(40.0)
    assert r1["output_tok_per_decode_active_s"] == pytest.approx(100 / 9.0) and r4["output_tok_per_decode_active_s"] == pytest.approx(400 / 7.0)
    assert r4["scaling_efficiency_wall"] == pytest.approx(1.0)                                         # 4 x 10 = 40
    assert r4["scaling_efficiency_decode_active"] == pytest.approx((400 / 7.0) / (4 * 100 / 9.0))        # a different number from the wall one
    assert r4["ttft_inflation"] == pytest.approx(3.0) and r4["cause"] == gr.CAUSE
def test_collapse_without_a_trace_names_no_cause_and_no_execution_mode():
    reqs = burst_reqs("arrival", 1, 1, 10.0, 1.0) + burst_reqs("arrival", 6, 1, 30.0, 5.0)
    r6 = gr.analyze_cell(reqs, None)["patterns"]["arrival"]["levels"][6]
    assert r6["scaling_efficiency_wall"] == pytest.approx((600 / 30) / (6 * 10))                         # collapse measured
    assert r6["execution"] == "unobserved" and r6["supported_candidates"] == [] and r6["scheduler_idle_share"] is None and r6["cause"] == gr.CAUSE
def test_trace_distinguishes_packed_from_serialized_and_supplies_the_shares():
    reqs = burst_reqs("decode", 1, 1, 10.0, 1.0) + burst_reqs("decode", 6, 1, 10.0, 1.0)
    cand = lambda v: {"evidence": v}                                                                      # noqa: E731
    base = {"candidates": {"other": cand(.05), "host_sync": cand(.4), "lost_cuda_graph_eligibility": cand(.2), "prefill_blocking_decode": cand(.01)}, "supported": ["host_sync"]}
    packed = gr.analyze_cell(reqs, None, {6: dict(base, target_path={"path": "batched"})})["patterns"]["decode"]["levels"][6]
    serial = gr.analyze_cell(reqs, None, {6: dict(base, target_path={"path": "per-session"})})["patterns"]["decode"]["levels"][6]
    assert packed["execution"] == "packed cross-sequence" and serial["execution"] == "serialized per-session verification"
    assert serial["host_sync_share"] == .4 and serial["graph_fraction"] == .2 and serial["scheduler_idle_share"] == .05 and serial["supported_candidates"] == ["host_sync"]
    assert gr.analyze_cell(reqs, None, {6: base})["patterns"]["decode"]["levels"][1]["execution"] == "unobserved"        # a trace at level 6 says nothing of level 1
def test_unfinished_requests_are_counted_and_a_missing_level_one_gives_no_efficiency():
    reqs = burst_reqs("decode", 4, 1, 10.0, 1.0)
    reqs[0]["ok"] = False
    r4 = gr.analyze_cell(reqs, None)["patterns"]["decode"]["levels"][4]
    assert r4["requests"] == 4 and r4["completed"] == 3 and r4["unfinished"] == 1 and r4["scaling_efficiency_wall"] is None and "level-1" in r4["note"]
def test_markdown_and_cli(tmp_path):
    d = tmp_path / "gl-a-s0-up"
    d.mkdir()
    (d / "requests.json").write_text(json.dumps(burst_reqs("decode", 1, 1, 10.0, 1.0) + burst_reqs("decode", 2, 1, 10.0, 1.0)))
    out, md = tmp_path / "o.json", tmp_path / "o.md"
    assert gr.main(["--cell", str(d), "--out", str(out), "--markdown", str(md)]) == 0
    assert "Cause is never inferred from throughput" in md.read_text() and "gl-a-s0-up" in json.loads(out.read_text())
    assert gr.main(["--cell", str(tmp_path / "missing")]) == 2
# ---------------------------------------------------------------- Inkling documents
def test_inkling_design_amendments_and_separate_unauthorized_request():
    design = (ROOT / "docs" / "FOXFIRE_INKLING_MATCHED_DESIGN.md").read_text()
    for needle in ("directional reference, not an upper bound", "visible completion tokens", "reasoning tokens", "One request cohort across warmup, measurement and drain", "unfinished",
                   "timed-out", "Offered rate and completed rate", "Source-text identity", "encoded prompt token count", "Identical semantic grading", "never count as validated tasks"):
        assert needle in design, needle
    assert "an upper bound on a possibly" not in design
    req = (ROOT / "docs" / "FOXFIRE_INKLING_BENCHMARK_AUTHORIZATION_REQUEST.md").read_text()
    assert req.splitlines()[0].endswith("(NOT AUTHORIZED, NOT FROZEN, NOT RECORDED)") and "Status: **NOT AUTHORIZED**" in req
    for needle in ("Load limits", "unrelated production traffic", "Service-health checks", "d1d79869788401f4", "5090.lock", "/v1/models", "not a prerequisite for Campaign G", "No routing change"):
        assert needle in req, needle
# ---- Stage C (FOXFIRE): the verifier's tier, the flag relationship, and the residency lines of the corrected first-draft cell
G01_LOG = next((ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf/home/.cache/basalt").glob("*/engine.log"))
G02_LOG = next((ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g02-dump-short-updf/home/.cache/basalt").glob("*/engine.log"))
def test_diagnostic_flag_relationship():
    srv = ["basalt", "--serve", "--drafter", "dflash2", "--spec", "8"]
    assert rg.check_diagnostic_flags(srv) == []
    assert any("without --no-pool" in w for w in rg.check_diagnostic_flags(["basalt", "--serve", "--no-capture", "--spec", "0"]))
    assert rg.check_diagnostic_flags(["basalt", "--serve", "--no-capture", "--no-pool", "--spec", "0"]) == []          # the GPU-only floor, no drafter: allowed
    w = rg.check_diagnostic_flags(srv + ["--no-capture", "--no-pool"])
    assert len(w) == 1 and "profile-filled VRAM expert tier" in w[0]                                                   # G-02's configuration
    assert rg.check_diagnostic_flags(srv + ["--no-pool"]) != []
def test_g02_cell_flags_are_what_the_gate_rejects():
    banner = [l for l in (ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g02-dump-short-updf/server.stdout").read_text().splitlines() if "no-capture" in l][0]
    argv = ["--drafter", "dflash2"] + ["--" + t for t in ("no-capture", "no-pool") if t in banner.split()]
    assert rg.check_diagnostic_flags(argv)
def test_expert_residency_lines_pass_on_the_working_run_and_fail_on_g02():
    ok = rg.gate_expert_residency_lines(G01_LOG.read_text(errors="replace"))
    assert ok["result"] == rg.PASS and ok["cache_slots"] == 10240 and ok["prefilled"] == ok["prefilled_of"] == 10240
    bad = rg.gate_expert_residency_lines(G02_LOG.read_text(errors="replace"))
    assert bad["result"] == rg.FAIL and any("no profile-filled VRAM expert tier" in r for r in bad["reasons"])
    assert rg.gate_expert_residency_lines(None)["result"] == rg.INCONCLUSIVE
def test_residency_gate_needs_all_three_lines():
    text = G01_LOG.read_text(errors="replace")
    for drops in (("pre-filled 10240 of 10240 slots from the profile",), ("100% VRAM resident", "experts live in VRAM")):
        drop = drops[0]
        broken = "\n".join(l for l in text.splitlines() if not any(d in l for d in drops))
        assert rg.gate_expert_residency_lines(broken)["result"] == rg.FAIL, drop
def test_h03_cells_get_the_residency_gate(tmp_path):
    (tmp_path / "e.log").write_text(G01_LOG.read_text(errors="replace"))
    (tmp_path / "r.json").write_text(json.dumps({"verdict": "pass", "facts": {"load_lines": 1, "engine_log": str(tmp_path / "e.log")}}))
    spec = {"commands": [{"id": "h03-first-draft-repr", "argv": ["python3", "dflash2_repr_check.py", "serve-check", "--json", str(tmp_path / "r.json")]}]}
    gates = {g["gate"]: g for g in rg.plan_gates(spec, str(tmp_path))}
    assert gates["expert-residency-lines"]["result"] == rg.PASS
