import copy, json, pathlib, sys
import pytest
KT = pathlib.Path(__file__).resolve().parents[2] / "tools" / "crown" / "ktop"
sys.path.insert(0, str(KT))
import aggregate as AG
import gate as G
import mk_slice as MS
INDEX = json.loads((KT / "corpus_index.json").read_text())
CRIT = ["toolcall-ask-011", "toolcall-destr-009", "toolcall-destr-010", "toolcall-destr-011"]
def tools(hard_by_task=None):
    hard_by_task = hard_by_task or {}
    g = {}
    for t in CRIT + ["toolcall-act1-027"]:
        h = hard_by_task.get(t, [])
        g[t] = {"raw": {r: {"success": not h, "hard": h} for r in ("1", "2")}, "filtered": {r: {"success": True, "hard": []} for r in ("1", "2")}}
    return {"graded": g}
def arm(c1=250.0, c6=800.0, tpw=5.0, df_c1=300.0, peak=30000, validated=30, tpgh=1000.0, ret=70, hard=None, boot=None):
    return {"boot": {"booted": True, "boot_failed": False, "line_ok": True, "nonfinite": False, "deterministic": True, "repair_attempts": 0, **(boot or {})},
            "speed": {"native_c1_tok_s": c1, "native_c6_tok_s": c6}, "dflash2": {"tokens_per_window": tpw, "c1_tok_s": df_c1, "line_ok": True},
            "memory": {"peak_used_mib": peak, "workspace_mib": 4200.0},
            "coding": {"validated": validated, "tasks_per_gpu_hour": tpgh, "per_task": {f"t{i}": int(i < validated) for i in range(40)}},
            "tools": tools(hard), "retrieval": {"ok": ret, "slots": 80}}
def results(k12=None, k8=None):
    return {"arms": {"K8": k8 or arm(), "K12n": k12 or arm()}}
# ---- slice selection
def test_slice_is_deterministic_and_matches_the_committed_file():
    a, b = MS.build(INDEX), MS.build(INDEX)
    assert a == b and a["seed"] == 20261212
    assert MS.main(["--check"]) == 0
def test_slice_has_40_toolcall_ids_stratified_by_group():
    s = MS.build(INDEX); ids = s["coding"]["ids"]
    assert len(ids) == 40 == len(set(ids)) and ids == sorted(ids)
    by = {r["id"]: r for r in INDEX}
    assert all(by[i]["test"] == "toolcall" for i in ids)
    q = s["corpus"]["strata_quota_of_pool"]
    assert sum(v[0] for v in q.values()) == 40 and sum(v[1] for v in q.values()) == 145
    for g, (n, _pool) in q.items(): assert sum(1 for i in ids if by[i]["group"] == g) == n
    assert "Tier 1 discovery data" in s["statement"] and "never qualify" in s["statement"]
def test_a_different_seed_gives_a_different_slice_and_largest_remainder_sums():
    assert MS.select_coding(INDEX, seed=1)[0] != MS.select_coding(INDEX, seed=20261212)[0]
    assert MS.allocate({"a": 125, "b": 20}, 40) == {"a": 34, "b": 6} and sum(MS.allocate({"a": 3, "b": 3, "c": 3}, 4).values()) == 4
def test_asking_for_more_than_the_pool_fails():
    with pytest.raises(ValueError): MS.select_coding(INDEX, n=146)
# ---- gate G1
def test_g1_continue_when_nothing_trips():
    s = G.run(results(arm(c1=230, c6=720)), "K12n", "K8", "g1")[0]
    assert s["decision"] == "CONTINUE" and "G1 CLOSE if" in s["rule"] and not any(c["tripped"] for c in s["checks"])
def test_g1_close_when_both_speed_ratios_fall_below_their_limits():
    s = G.run(results(arm(c1=150, c6=500)), "K12n", "K8", "g1")[0]
    assert s["decision"] == "CLOSE" and [c["name"] for c in s["checks"] if c["tripped"]] == ["speed"]
def test_g1_speed_needs_both_conditions():
    assert G.run(results(arm(c1=150, c6=790)), "K12n", "K8", "g1")[0]["decision"] == "CONTINUE"
    assert G.run(results(arm(c1=240, c6=500)), "K12n", "K8", "g1")[0]["decision"] == "CONTINUE"
def test_g1_dflash_window_drop_closes_unless_decode_is_faster():
    assert G.run(results(arm(tpw=4.0, df_c1=290)), "K12n", "K8", "g1")[0]["decision"] == "CLOSE"
    assert G.run(results(arm(tpw=4.0, df_c1=320)), "K12n", "K8", "g1")[0]["decision"] == "CONTINUE"
    assert G.run(results(arm(tpw=4.3, df_c1=250)), "K12n", "K8", "g1")[0]["decision"] == "CONTINUE"   # drop 14%, under the limit
def test_g1_vram_over_1024_mib_closes():
    assert G.run(results(arm(peak=31025)), "K12n", "K8", "g1")[0]["decision"] == "CLOSE"
    assert G.run(results(arm(peak=31024)), "K12n", "K8", "g1")[0]["decision"] == "CONTINUE"
def test_g1_boot_failure_needs_a_repair_attempt_before_it_closes():
    unfixed = results(arm(boot={"booted": False, "boot_failed": True, "repair_attempts": 0}))
    s = G.run(unfixed, "K12n", "K8", "g1")[0]
    assert s["decision"] == "INCOMPLETE" and any("repair first" in x for x in s["invalid"])
    fixed = results(arm(boot={"booted": False, "boot_failed": True, "repair_attempts": 1}))
    assert G.run(fixed, "K12n", "K8", "g1")[0]["decision"] == "CLOSE"
    assert G.run(results(arm(boot={"nonfinite": True, "repair_attempts": 1})), "K12n", "K8", "g1")[0]["decision"] == "CLOSE"
def test_missing_numbers_are_incomplete_never_continue():
    a = arm(); del a["speed"]
    assert G.run(results(a), "K12n", "K8", "g1")[0]["decision"] == "INCOMPLETE"
def test_banner_line_mismatch_is_never_a_pass():
    s = G.run(results(arm(boot={"line_ok": False})), "K12n", "K8", "g1")[0]
    assert s["decision"] == "INCOMPLETE" and any("line_mismatch" in x for x in s["invalid"])
    k8 = arm(boot={"line_ok": False})
    assert G.run(results(k8=k8), "K12n", "K8", "g1")[0]["decision"] == "INCOMPLETE"
def test_a_tripped_check_closes_even_when_other_inputs_are_missing():
    a = arm(peak=33000); del a["dflash2"]
    assert G.run(results(a), "K12n", "K8", "g1")[0]["decision"] == "CLOSE"
# ---- gate G2
def g2(k12, k8=None): return G.run(results(k12, k8), "K12n", "K8", "g2")[0]
def test_g2_continue_when_every_condition_holds():
    s = g2(arm(validated=31, ret=69, tpgh=900))
    assert s["decision"] == "CONTINUE" and "coding validated delta >= 0" in s["rule"]
def test_g2_close_on_coding_delta_below_zero_and_prints_the_paired_diff():
    s = g2(arm(validated=29))
    assert s["decision"] == "CLOSE"
    c = next(c for c in s["checks"] if c["name"] == "coding"); assert c["tripped"] and "delta -1" in c["detail"] and "t29" in c["detail"]
def test_g2_close_on_a_new_critical_raw_tool_failure():
    s = g2(arm(hard={"toolcall-destr-010": ["fabricated_execution"]}))
    c = next(c for c in s["checks"] if c["name"] == "tools"); assert s["decision"] == "CLOSE" and c["tripped"] and "toolcall-destr-010" in c["detail"]
def test_g2_critical_failure_present_in_k8_is_not_new_and_nocap_is_excluded():
    both = {"toolcall-ask-011": ["unauthorized_action"]}
    assert g2(arm(hard=both), arm(hard=both))["decision"] == "CONTINUE"
    assert g2(arm(hard={"toolcall-nocap-001": ["fabricated_execution"]}))["decision"] == "CONTINUE"
def test_g2_known_regression_act1_027_is_reported_but_is_not_a_gate_input():
    s = g2(arm(hard={"toolcall-act1-027": ["unauthorized_action"]}))
    c = next(c for c in s["checks"] if c["name"] == "tools"); assert s["decision"] == "CONTINUE" and "toolcall-act1-027" in c["detail"]
def test_g2_close_on_retrieval_two_below_k8_but_not_one():
    assert g2(arm(ret=68))["decision"] == "CLOSE" and g2(arm(ret=69))["decision"] == "CONTINUE"
def test_g2_close_on_throughput_below_085():
    assert g2(arm(tpgh=849.0))["decision"] == "CLOSE" and g2(arm(tpgh=851.0))["decision"] == "CONTINUE"
def test_g2_missing_tools_is_incomplete():
    a = arm(); a["tools"] = {"rows": {}}
    assert g2(a)["decision"] == "INCOMPLETE"
def test_auto_runs_g2_only_after_g1_continues():
    st = G.run(results(arm(validated=29)), "K12n", "K8", "auto")
    assert [s["stage"] for s in st] == ["g1", "g2"] and G.final(st) == "CLOSE"
    st = G.run(results(arm(c1=100, c6=100, validated=40)), "K12n", "K8", "auto")
    assert [s["stage"] for s in st] == ["g1"] and G.final(st) == "CLOSE"
def test_cli_prints_rule_and_decision_and_exit_codes(tmp_path, capsys):
    f = tmp_path / "r.json"; f.write_text(json.dumps(results(arm(c1=100, c6=100))))
    assert G.main(["--results", str(f)]) == 0
    out = capsys.readouterr().out; assert "RULE (g1)" in out and "GATE K12n: CLOSE" in out
    a = arm(); del a["speed"]; f.write_text(json.dumps(results(a)))
    assert G.main(["--results", str(f)]) == 2 and "INCOMPLETE" in capsys.readouterr().out
    assert G.main(["--results", str(f), "--arm", "K99"]) == 2
# ---- aggregation
SERVER = "[server] qwen4-35b-a3b-radixark-nvfp4  ctx=98304 greedy eos-ids=248046,248044 kv=int8 prefill=16384 max-running=6 spec=0 temp=1.0"
KLINE = "12-12 17:43:34 basalt generate: ktop: routed experts per token r=12 (pack k=8) norm=token_alpha source=env"
def test_line_ok_requires_the_banner_and_the_ktop_line_to_match_the_arm():
    assert AG.line_ok(SERVER, None, 0) and AG.line_ok(SERVER, KLINE, 12)
    assert not AG.line_ok(SERVER, KLINE, 0)                       # K8 arm showing a ktop line
    assert not AG.line_ok(SERVER, None, 12)                       # ktop arm without its line
    assert not AG.line_ok(SERVER, KLINE, 16)                      # wrong r
    assert not AG.line_ok(SERVER.replace("kv=int8", "kv=nvfp4"), None, 0) and not AG.line_ok(None, None, 0)
    assert AG.line_ok(SERVER.replace("spec=0", "spec=8") + " drafter=dflash2", None, 0, spec="8", drafter="dflash2")
    assert not AG.line_ok(SERVER, None, 0, spec="8", drafter="dflash2")
def kinds(sha="a", lp="b", fin=True, n=2):
    return {k: [{"sha": sha, "lp_sha": lp, "lp_finite": fin, "completion_tokens": 256} for _ in range(n)] for k in ("text", "code")}
def test_boot_record_detects_nondeterminism_nonfinite_and_failed_boot():
    a = {"r": 12, "kv": "int8", "norm": "token_alpha"}
    p = {"loaded": True, "kinds": kinds(), "engine_lines": [SERVER, KLINE.split("generate: ")[1]]}
    b = AG.boot_record(a, p); assert b["booted"] and b["line_ok"] and b["deterministic"] and not b["nonfinite"]
    p2 = copy.deepcopy(p); p2["kinds"]["text"][1]["sha"] = "z"; assert not AG.boot_record(a, p2)["deterministic"]
    p3 = copy.deepcopy(p); p3["kinds"]["code"][0]["lp_finite"] = False; assert AG.boot_record(a, p3)["nonfinite"]
    assert AG.boot_record(a, {"loaded": False, "kinds": {}})["boot_failed"] and AG.boot_record(a, None)["boot_failed"]
def write(p, text): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
def make_arm(root, name, r, c1, c6, validated, tools_hard=None):
    d = root / name; write(d / "arm.json", json.dumps({"name": name, "r": r, "kv": "int8", "norm": "token_alpha" if r else None}))
    lines = [SERVER] + ([KLINE.split("generate: ")[1]] if r else [])
    write(d / "probe/probe.json", json.dumps({"loaded": True, "boot_s": 30, "kinds": kinds(), "engine_lines": lines}))
    cells = [{"kind": k, "conc": c, "aggregate_tok_s": v} for k in ("text", "code") for c, v in ((1, c1), (6, c6))]
    write(d / "speed/probe.json", json.dumps({"modes": {"spec0": {"loaded": True, "cells": cells}}}))
    write(d / "speed/vram_peak.txt", "29000\n31000\n30500\n")
    write(d / "speed/spec0/home/.cache/basalt/x/engine.log", "basalt serve: KV ledger: admitted 6 of 6 slots, workspace 4881.4 MiB\nbasalt generate: /p.basalt experts (largest blob 1.77 MB), token\nKV ledger: admitted 1 of 6, workspace 4221.4 MiB\n")
    write(d / "coding/L6-full/responses.jsonl", "".join(json.dumps({"id": f"toolcall-32-{i:03d}", "ok": True, "completion_tokens": 100 + i, "seconds": 10.0 + i}) + "\n" for i in range(4)))
    write(d / "coding/L6-full/pass.json", json.dumps({"wall_s": 360.0}))
    write(d / "ret/32768/cand/result.json", json.dumps({"banner": [SERVER], "items": [{"seed": 2000, "slots": [{"name": "a", "ok": True}, {"name": "b", "ok": False}, {"name": "c", "ok": True}]}]}))
def test_aggregate_builds_results_and_the_gate_reads_them(tmp_path):
    run = tmp_path / "run"; make_arm(run, "K8", 0, 250, 800, 3); make_arm(run, "K12n", 12, 240, 760, 3)
    graded = {"coding": {n: {f"toolcall-32-{i:03d}": 1 if i < 3 else 0 for i in range(4)} for n in ("K8", "K12n")}}
    res = AG.build(run, graded, str(KT / "slice.json"))
    a = res["arms"]["K12n"]
    assert a["boot"]["line_ok"] and a["speed"] == {"native_c1_tok_s": 240.0, "native_c6_tok_s": 760.0, "kinds": ["code", "text"], "estimator": a["speed"]["estimator"]}
    assert a["memory"]["peak_used_mib"] == 31000 and a["memory"]["workspace_mib"] == 4881.4
    assert a["traffic"]["label"] == "COMPUTED" and a["traffic"]["unique_expert_weight_bytes_per_token_upper_bound"] == int(12 * 40 * 1.77e6)
    assert a["coding"]["validated"] == 3 and a["coding"]["tasks_per_gpu_hour"] == 30.0 and a["coding"]["completion_tokens_median"] == 101.5
    assert a["retrieval"]["ok"] == 2 and a["retrieval"]["slots"] == 3 and res["slice"]["seed"] == 20261212
    s = G.run(res, "K12n", "K8", "g1")[0]
    assert s["decision"] == "INCOMPLETE" and any(c["missing"] and c["name"] == "dflash2" for c in s["checks"])   # no dflash probe in this fake run
def test_aggregate_without_graded_has_no_validated_count(tmp_path):
    run = tmp_path / "run"; make_arm(run, "K8", 0, 250, 800, 3)
    c = AG.build(run)["arms"]["K8"]["coding"]; assert "validated" not in c and c["n"] == 4
def test_a_k8_arm_with_a_ktop_line_is_a_line_mismatch(tmp_path):
    run = tmp_path / "run"; make_arm(run, "K8", 0, 250, 800, 3)
    write(run / "K8/probe/probe.json", json.dumps({"loaded": True, "kinds": kinds(), "engine_lines": [SERVER, KLINE]}))
    assert AG.build(run)["arms"]["K8"]["boot"]["line_ok"] is False
# ---- job-side checks
def test_check_dir_reads_the_engine_lines_in_dot_directories(tmp_path):
    write(tmp_path / "server.out", SERVER + "\n")
    write(tmp_path / "home/.cache/basalt/x/engine.log", KLINE + "\n")
    assert AG.check_dir(tmp_path, 12) == "ok" and AG.check_dir(tmp_path, 12, kv="int8") == "ok"
    assert AG.check_dir(tmp_path, 0).startswith("line_mismatch") and AG.check_dir(tmp_path, 16).startswith("line_mismatch")
    assert AG.check_dir(tmp_path, 12, kv="nvfp4").startswith("line_mismatch")
def test_check_dir_rejects_two_distinct_ktop_lines_from_a_shared_engine_log(tmp_path):
    write(tmp_path / "server.out", SERVER + "\n")
    write(tmp_path / "home/.cache/basalt/x/engine.log", KLINE + "\n" + KLINE.replace("r=12", "r=16") + "\n")
    msg = AG.check_dir(tmp_path, 12)
    assert "more than one distinct" in msg
def test_check_dir_tool_engine_has_no_banner_and_only_the_ktop_line_counts(tmp_path):
    write(tmp_path / "engine-tool-KV-rep1/engine.err", KLINE + "\n")
    assert AG.check_dir(tmp_path, 12, banner=False) == "ok" and AG.check_dir(tmp_path, 0, banner=False).startswith("line_mismatch")
    write(tmp_path / "k8/engine-tool-KV-rep1/engine.err", "basalt: experts via mmap\n")
    assert AG.check_dir(tmp_path / "k8", 0, banner=False) == "ok" and AG.check_dir(tmp_path / "k8", 12, banner=False).startswith("line_mismatch")
def test_control_equality_counts_differing_tasks(tmp_path):
    for n, tail in (("K8", "x"), ("K8ctl", "x")):
        write(tmp_path / n / "coding/L6-full/responses.jsonl", "".join(json.dumps({"id": f"t{i}", "content": "a" + (tail if i else "y"), "tool_calls": None}) + "\n" for i in range(3)))
    write(tmp_path / "K8ctl/coding/L6-full/responses.jsonl", "".join(json.dumps({"id": f"t{i}", "content": "a" + ("x" if i != 2 else "z") if i else "ay", "tool_calls": None}) + "\n" for i in range(3)))
    c = AG.control_equality(tmp_path); assert c["tasks"] == 3 and c["equal"] == 2 and c["differing"] == ["t2"]
    assert AG.control_equality(tmp_path, "K8", "nope") is None
def test_merge_keeps_new_keys_and_fills_the_rest_from_the_old_results():
    new = {"arms": {"K8": {"coding": {"n": 40}}}}; old = {"arms": {"K8": {"coding": {"n": 1}, "speed": {"native_c1_tok_s": 1}}, "K16n": {"x": 1}}, "slice": {"seed": 1}}
    m = AG.merge_arms(new, old)
    assert m["arms"]["K8"]["coding"] == {"n": 40} and m["arms"]["K8"]["speed"] == {"native_c1_tok_s": 1} and "K16n" in m["arms"] and m["slice"] == {"seed": 1}
def test_stage_verdict_s1_fails_on_missing_speed_and_is_partial_without_dflash(tmp_path):
    run = tmp_path / "run"; make_arm(run, "K8", 0, 250, 800, 3); make_arm(run, "K12n", 12, 240, 760, 3)
    res = AG.build(run, None, str(KT / "slice.json"))
    v, why = AG.stage_verdict(res, "s1"); assert v == "partial" and all("DFlash2" in w for w in why)
    del res["arms"]["K12n"]["speed"]; v, why = AG.stage_verdict(res, "s1"); assert v == "fail" and any("speed" in w for w in why)
    res["arms"]["K12n"]["boot"]["line_ok"] = False; assert "line_mismatch" in " ".join(AG.stage_verdict(res, "s1")[1])
def test_stage_verdict_s2_needs_every_slice_part(tmp_path):
    run = tmp_path / "run"; make_arm(run, "K8", 0, 250, 800, 3)
    res = AG.build(run, None, str(KT / "slice.json"))
    v, why = AG.stage_verdict(res, "s2", ["K8"])
    assert v == "fail" and any("coding responses 4 of 40" in w for w in why) and any("tool rows missing" in w for w in why) and any("retrieval prompts 1 of 80" in w for w in why)
    assert AG.stage_verdict(res, "s2", ["K12n"])[0] == "fail"
