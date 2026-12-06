"""FOXFIRE Campaign H (CPU only): the committed recipes, manifest, identities and sha256 files are what the generator produces; every plan passes the pre-freeze gate; the eight plans share
the one derived-cap window (owner decision: outages do not matter); no DFlash 2 performance cell exists; instrumentation variables appear only on engine UPGL; the controller stays frozen; the ledger is append-only."""
import json
import math
import pathlib
import subprocess
import sys
import yaml
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import gen_campaign_h as gh  # noqa: E402
import preflight as pf  # noqa: E402
M = json.loads((REPO / "results/wildfire/gridlock-h/frozen-plans.json").read_text())
PLANS = M["plans"]
CELLS = [c for cs in gh.BY_PLAN.values() for c in cs]
IDS = ["h-01-instrumentation-validation-v1", "h-02-dflash2-natural-gate-v1", "h-03-first-draft-capture-v1", "h-04-concurrency-s0-v1", "h-05-concurrency-mtp2-v1",
       "h-06-mtp-8k-corrected-v1", "h-07-mtp-128k-corrected-v1", "h-08-level6-confirmation-v1"]
def test_committed_outputs_equal_the_generator():
    assert gh.main(["--check"]) == 0
def test_eight_independent_single_use_plans_in_priority_order():
    assert [p["experiment_id"] for p in PLANS] == IDS
    assert len({p["spec_sha256"] for p in PLANS}) == 8 and len({p["plan_sha256_precomputed"] for p in PLANS}) == 8
    for p in PLANS:
        assert p["authorization_step"] == f"gpu:{p['experiment_id']}" and p["single_use"] is True and p["independent"] is True and p["plan_sha256"] is None and p["window"] == 1
        spec = yaml.safe_load((REPO / p["spec_path"]).read_text())
        assert spec["id"] == p["experiment_id"] and spec["authorization_step"] == p["authorization_step"]
def test_one_window_under_the_owners_absolute_ceiling_that_fits_every_plan_and_the_reserve():
    assert len(M["windows"]) == 1
    w = M["windows"][0]
    adm = sum(p["admission_total_s"] for p in PLANS)
    assert w["plans"] == IDS and w["cap_s"] == w["total_s"] == w["max_outage_s"] == M["cap"]["used_s"] == gh.window_cap(adm) == gh.OWNER_CEILING_S == 11200
    assert w["core_worst_case_admission_s"] == round(adm + 240, 1) <= 11200 and w["core_slack_s"] == round(11200 - adm - 240, 1) > 0
    with pytest.raises(ValueError):
        gh.window_cap(11000)                                  # 11,000 + 240 > 11,200: the generator refuses to raise the ceiling
    assert M["budgets"]["reserve_s"] == 210 and w["restoration_reserve_s"] == 210 and w["start_margin_s"] == 30
    assert pf.check_manifest(M) == []
    assert any(d["id"] == "single-window" for d in M["decisions"])
def test_every_cell_certifies_and_the_gpu_only_contracts_are_listed():
    assert M["preflight"]["preflight"]["manifest"] is True and M["preflight"]["preflight"]["cells"] > 0
    assert pf.check_cells(CELLS) == []
    assert set(M["campaign_h_gates"]) == {"expert-residency-lines", "decode-overlap"}
def test_engine_upgl_is_the_only_engine_with_instrumentation_variables_and_is_identified():
    assert {c["engine_key"] for c in CELLS} == {"UPGL"}
    ids = M["identity"]["engines"]
    assert ids["UPGL"]["bin_sha256"] == "19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca" and ids["UPGL"]["requested"] is True
    assert M["host_vars"]["FOXFIRE_ENGINE_BIN_UPGL"].endswith("-basalt-qwen4-upstream-gridlock-0.6.2/bin/basalt")
    for c in CELLS:
        if any(k.startswith("BASALT_QWEN4_SCHED") for k in c.get("env") or {}):
            assert c["engine_key"] == "UPGL"
def test_no_dflash2_performance_cell_and_no_forced_proposals():
    for c in CELLS:
        w = c.get("workload") or {}
        assert not (w.get("drafter") == "dflash2" and c["kind"] in ("spec-benchmark", "agent-load", "gridlock-concurrency", "gridlock-trace")), c["id"]
        assert not any(f in c["argv"] for f in ("--spec-oracle", "--spec-corrupt")), c["id"]
    assert "HELD" in M["dflash2_performance_window"]
def test_h03_is_explicit_about_the_expert_cache_and_keeps_capture_and_pool_on():
    c = next(c for c in CELLS if c["id"] == "h03-first-draft-upgl")
    a = c["argv"]
    assert a[a.index("--expert-cache") + 1] == "10240" and a[a.index("--max-context") + 1] == "4096" and "--no-capture" not in a and "--no-pool" not in a
    assert c["env"]["BASALT_QWEN4_DFLASH2_DUMP_DRAFTS"] == "4"
def test_concurrency_cells_are_matched_and_every_profiled_cell_has_an_identical_control():
    conc = [c for c in CELLS if (c.get("workload") or {}).get("pattern") == "conc" and c["plan"] in ("H-04", "H-05")]
    assert {c["workload"]["kv"] for c in conc} == {"fp16"} and {c["workload"]["max_context"] for c in conc} == {8192}
    assert {tuple(c["workload"]["levels"]) for c in conc if "-conc-" in c["id"]} == {(1, 2, 4)}
    profiled = [c for c in conc if (c.get("profiling_role") or {}).get("role") == "profiled"]
    assert len(profiled) == 11                                                                       # per arm: graph-level at 1, 2, 4 (6) + node-level at s0 1, 2 and mtp2 1, 2, 4 (5)
    for tr in profiled:
        ctl = next(c for c in CELLS if c["id"] == tr["profiling_role"]["pair"])
        assert all(tr["workload"][k] == ctl["workload"][k] for k in ("pattern", "levels", "repeats", "seed", "spec", "kv", "max_context", "max_running")), tr["id"]
        assert tr["env"].keys() - {"HOME", "XDG_CACHE_HOME"} == ctl["env"].keys() - {"HOME", "XDG_CACHE_HOME"} and "BASALT_QWEN4_SCHED_EVENTS" in tr["env"]       # same host-side instrumentation
        assert tr["profiling_role"]["overhead_limit_ratio"] == 0.80 and not any("ncu" == x for x in tr["argv"])
        node = "--cuda-graph-trace=node" in tr["argv"]
        assert node != ("--cuda-graph-trace=graph" in tr["argv"]) and (tr["profiling_role"].get("declared_label") == "diagnostic_only") == node
    l6 = [c for c in CELLS if c["plan"] == "H-08" and c["mode"] == "serve"]
    assert {tuple(c["workload"]["levels"]) for c in l6} == {(6,)} and M["plans"][-1]["gate"] == "H-08"
def test_s0_8k_and_128k_are_not_rerun_but_the_precision_pair_is_added():
    ids = {c["id"] for c in CELLS}
    assert "h06-8k-s0-nvfp4-upgl" in ids and "h06-8k-mtp2-nvfp4-upgl" in ids and "h06-8k-mtp2-fp16-upgl" in ids and "h07-128k-mtp2-nvfp4-upgl" in ids
    assert not any(i.startswith(("h06-8k-s0-fp16", "h07-128k-s0")) for i in ids)
def test_the_frozen_controller_wrapper_and_window_script_are_untouched():
    for path, want in (("tools/wildfire/campaign.py", "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5"),
                       ("tools/deploy/qwen4-campaign.sh", "df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791")):
        import hashlib
        assert hashlib.sha256((REPO / path).read_bytes()).hexdigest() == want
def test_the_ledger_at_the_base_commit_is_a_byte_prefix_of_the_current_ledger():
    cur = (REPO / "docs/QUANTIZATION_EXECUTION_LEDGER.md").read_bytes()
    base = subprocess.run(["git", "-C", str(REPO), "show", f"{gh.LEDGER_BASE}:docs/QUANTIZATION_EXECUTION_LEDGER.md"], check=True, capture_output=True).stdout
    assert cur.startswith(base) and M["ledger_untouched"]["bytes"] == len(base)
def test_the_window_script_passes_the_manifest_cap_to_the_wrapper():
    t = (REPO / "results/wildfire/campaign-h/stage/ch-window.sh").read_text()
    cap = M["windows"][0]["cap_s"]
    assert f'run "$M" "$W" {cap}' in t and f"T0 + {cap:,} s" in t and 'case "$W" in 1) ;;' in t
