"""FIREBREAK F-05..F-07 cell definitions (CPU): schema, CLI conformance against the real engines' option tables, admission, independence from DFlash2, aggregates."""
import json
import pathlib
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import cli_conformance as cc  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_spec_workloads as gw  # noqa: E402
import o2_cells  # noqa: E402
import task_eval as te  # noqa: E402
DOC = json.loads(gf.OUT.read_text())
CELLS = DOC["cells"]
BY_ID = {c["id"]: c for c in CELLS}
def engines():
    return o2_cells.known_engines() | set(json.loads((ROOT / "results/wildfire/firebreak/identities.json").read_text())["engines"])
def test_all_cells_validate_through_o2_cells():
    assert o2_cells.validate_all(CELLS, engines()) == []
def test_the_committed_file_is_what_the_generator_makes():
    assert gf.main(["--check"]) == 0
def test_no_cell_depends_on_dflash2():
    for c in CELLS:
        text = json.dumps(c)
        assert "dflash2" not in text.lower() and c["engine_key"] in ("UP", "UPDIAG"), c["id"]
        assert "${FOXFIRE_PACK_DFLASH2}" not in text
def server_commands(c):
    a = c["argv"]
    return a[a.index("--") + 1:] if "--" in a else None
def test_every_engine_command_passes_the_cli_conformance_gate():
    n = 0
    for c in CELLS:
        sc = server_commands(c)
        if sc:                                           # a client with the server as its child: the server command after `--`
            assert sc[0] == "${FOXFIRE_ENGINE_BIN_UP}" and sc[1] == "serve"
            assert cc.validate_argv("UP", sc[1:]) == [], c["id"]
            n += 1
        elif c["mode"] in ("generate", "serve"):          # a direct engine command (generate, or --serve fed through stdin)
            assert cc.validate_argv(c["engine_key"], c["argv"]) == [], c["id"]
            n += 1
    assert n == len(CELLS)
def test_no_speculation_references_use_serve_with_spec_zero_and_generate_never_does():
    for c in CELLS:
        sc = server_commands(c)
        if sc and "--spec" in sc and sc[sc.index("--spec") + 1] == "0":
            assert "--drafter" not in sc and "--draft-log" not in sc, c["id"]
        if c["mode"] == "generate":
            assert int(c["argv"][c["argv"].index("--spec") + 1]) >= 2, c["id"]
def test_server_concurrency_is_max_running_and_never_batch():
    for c in CELLS:
        sc = server_commands(c)
        assert "--batch" not in c["argv"]
        if sc:
            want = "6" if c["plan"] == "F-06" else "1"
            assert sc[sc.index("--max-running") + 1] == want, c["id"]
def test_teacher_forced_cells_use_the_stdin_protocol_with_pairs():
    tf = [c for c in CELLS if c.get("kind") == "correctness"]
    assert {c["id"] for c in tf} == {"f07a-tf-up-w1", "f07a-tf-up-w4", "f07a-tf-up-w8"}
    assert {c["spec"] for c in tf} == {"off", "on"}
    for c in tf:
        assert c["stdin"].startswith("GEN 1 temperature=0 score=") and f"ppl_t={c['workload']['verify_window']}" in c["stdin"]
        assert "--ppl-out" in c["argv"] and "--serve" in c["argv"]
        f = json.loads((ROOT / gf.WL / "workloads.json").read_text())["items"]["novel_code-8K-0"]["forced"]
        assert c["teacher_forced_input"]["sha256"] == f["sha256"] and c["teacher_forced_input"]["rows"] == 128
def test_kmid_pair_differs_only_in_the_switch_and_both_run_under_nsys():
    on, off = BY_ID["f07a-kmid-on-updiag"], BY_ID["f07a-kmid-off-updiag"]
    assert on["engine_key"] == off["engine_key"] == "UPDIAG" and "env" not in on and off["env"] == {"BASALT_QWEN4_DIAG_DISABLE": "mid"}
    strip = lambda c: [x.replace("-off-", "-").replace("-on-", "-") for x in c["argv"]]
    assert strip(on) == strip(off)
    assert "--diag-logits" in on["argv"] and on["wrapper"][0] == "${FOXFIRE_NSYS_BIN}" and off["wrapper"][0] == "${FOXFIRE_NSYS_BIN}"
    assert "mkmid_a3b::k_mid > 0" in " ".join(on["assertions"]) and "== 0" in " ".join(off["assertions"])
    assert on["evidence_class"] == "runtime dispatch" and "source_derived_eligibility" in on
def test_prompt_lookup_flag_and_drafter_by_arm():
    for c in CELLS:
        sc = server_commands(c)
        if not sc or c["plan"] not in ("F-05a.1", "F-05a.2", "F-05b.1", "F-05b.2", "F-05c.1", "F-05c.2", "F-06"):
            continue
        arm = c["arm"]
        assert ("--suffix-draft" in sc) == arm.endswith("nolookup"), c["id"]
        assert sc[sc.index("--spec") + 1] == {"s0": "0", "mtp2": "2", "mtp4": "4", "mtp8": "8"}[arm.replace("-nolookup", "")], c["id"]
def test_f05_matrix_arms_and_contexts():
    ids = {c["id"] for c in CELLS if c["feat"] == "FIREBREAK-F-05"}
    for arm in ("s0", "mtp2", "mtp4", "mtp8", "mtp2nl", "mtp8nl"):
        assert f"f05-8k-{arm}-up" in ids and f"f05-32k-{arm}-up" in ids
    assert {i for i in ids if "128k" in i} == {"f05-128k-s0-up", "f05-128k-mtp2-up", "f05-128k-mtp8-up"}
    assert not any("256k" in i for i in ids)
    for c in CELLS:
        if c.get("context") == "128K":
            assert c["kv"] == "nvfp4" and "nvfp4" in server_commands(c)
    assert {u["id"] for u in DOC["unscheduled"]} == {"novel_code-256K-0", "repo_copy-256K-0"}
def test_bench_workload_identity_matches_the_workload_index():
    idx = json.loads((ROOT / gf.WL / "workloads.json").read_text())["items"]
    for c in CELLS:
        if c["feat"] != "FIREBREAK-F-05":
            continue
        w = c["workload"]
        assert len(w["requests"]) == (14 if c["context"] == "8K" else 7)
        for rid in w["requests"]:
            assert w["prompt_ids_sha256"][rid] == idx[rid]["ids_sha256"] and w["prompt_tokens"][rid] == idx[rid]["n_prompt_tokens"] and idx[rid]["label"] == c["context"]
            assert w["max_tokens"][rid] == idx[rid]["max_new"]
        assert c["workload"]["max_context"] >= max(w["prompt_tokens"].values()) + max(w["max_tokens"].values())
def test_copy_heavy_and_novel_never_share_an_aggregate():
    for c in CELLS:
        if c["feat"] == "FIREBREAK-F-05":
            g = c["aggregate_groups"]
            assert set(g["general_coding_score"]) == set(gw.CLASSES) - gw.COPY_HEAVY and set(g["copy_heavy_table"]) == set(gw.COPY_HEAVY)
            assert not set(g["general_coding_score"]) & set(g["copy_heavy_table"])
def test_plans_fit_the_window_admission_and_cover_every_cell_once():
    seen = []
    for p in DOC["plans"]:
        assert p["admission_s"] <= gf.ADMISSION_S and p["admission_s"] == p["steps_worst_s"] + gf.OVERHEAD_S, p["plan"]
        assert p["steps_worst_s"] == sum(BY_ID[i]["worst_s"] for i in p["cells"])
        seen += p["cells"]
    assert sorted(seen) == sorted(BY_ID) and len(seen) == len(CELLS)
def test_a_cell_that_cannot_fit_a_plan_is_refused_not_squeezed():
    big = [{"id": "x", "worst_s": gf.ADMISSION_S}]
    with pytest.raises(ValueError):
        gf.plan_split("F-XX", big)
    parts = gf.plan_split("F-XX", [{"id": str(i), "worst_s": 1000} for i in range(4)])
    assert [len(p["cells"]) for p in parts] == [2, 2] and parts[0]["plan"] == "F-XX.1"
def test_f06_cells_declare_the_sustained_workload():
    for c in CELLS:
        if c["feat"] == "FIREBREAK-F-06":
            a = c["argv"]
            assert a[a.index("--agents") + 1] == "6" and (a[a.index("--warmup") + 1], a[a.index("--measure") + 1], a[a.index("--drain") + 1]) == ("30", "240", "30")
            assert ("--speculative" in a) == (c["workload"]["spec"] >= 2) and "nvfp4" in server_commands(c)
def test_f07b_tasks_exist_and_arms_cover_spec_off_on_and_native_nvfp4_kv():
    tasks = {t["id"] for t in te.all_tasks()}
    arms = {}
    for c in CELLS:
        if c["feat"] == "FIREBREAK-F-07b":
            assert set(c["workload"]["tasks"]) <= tasks
            arms[c["arm"]] = c["kv"]
            assert ("nvfp4" in server_commands(c)) == (c["kv"] == "nvfp4")
    assert arms == {"s0": "fp16", "mtp2": "fp16", "mtp2-kvnvfp4": "nvfp4"}
def test_every_cell_declares_a_workload_and_the_evidence_classes_are_distinguished():
    for c in CELLS:
        assert c["workload"] and c["evidence_class"] in o2_cells.EVIDENCE_CLASSES
    assert {c["evidence_class"] for c in CELLS} == {"qualified performance", "measured numerical correctness", "runtime dispatch"}
def test_protected_files_are_unchanged_since_the_campaign_q_commit():
    r = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "25d361b", "--", "tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-window.sh"],
                       capture_output=True)
    if r.returncode not in (0, 1):
        pytest.skip("commit 25d361b not available")
    assert r.returncode == 0
def test_the_qualification_document_states_the_cell_and_plan_counts():
    text = (ROOT / "docs" / "FIREBREAK_MTP_QUALIFICATION.md").read_text()
    assert f"({len(CELLS)} cells in the `o2_cells.py` schema, validated; {len(DOC['plans'])} plans" in text
