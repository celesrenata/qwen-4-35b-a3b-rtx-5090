"""Stage 1 plan generator: determinism, ordering, gating, thresholds as data, no engine or FLIGHTCHECK access. Slope arithmetic."""
import ast
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import gen_stage1_plan as g  # noqa: E402
import memory_slopes as ms  # noqa: E402

PLAN = g.build_plan(ROOT)
CELLS = PLAN["cells"]
BY_ID = {c["id"]: c for c in CELLS}
IDX = {c["id"]: i for i, c in enumerate(CELLS)}


def test_deterministic_and_hash_recorded(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for o in (a, b):
        assert g.main(["--root", str(ROOT), "--out", str(o)]) == 0
    assert hashlib.sha256(a.read_bytes()).hexdigest() == hashlib.sha256(b.read_bytes()).hexdigest()
    plan = json.loads(a.read_text())
    h = plan.pop("plan_sha256")
    assert hashlib.sha256(g.canonical(plan)).hexdigest() == h


def test_cli_twice_identical(tmp_path):
    outs = []
    for i in range(2):
        o = tmp_path / f"p{i}.json"
        subprocess.run([sys.executable, str(ROOT / "tools/phoenix/gen_stage1_plan.py"), "--root", str(ROOT), "--out", str(o)], check=True, capture_output=True)
        outs.append(hashlib.sha256(o.read_bytes()).hexdigest())
    assert outs[0] == outs[1]


def test_ids_unique_and_dependencies_precede():
    assert len(IDX) == len(CELLS)
    for c in CELLS:
        for d in c["depends_on"]:
            assert d in IDX and IDX[d] < IDX[c["id"]], (c["id"], d)


def test_every_cell_has_threshold_or_observe_only_and_stop():
    stops = {s["id"] for s in PLAN["stop_rules"]}
    for c in CELLS:
        assert c["threshold"] in PLAN["thresholds"], c["id"]
        assert c["stop"] in stops
        k = PLAN["thresholds"][c["threshold"]]["kind"]
        assert k in ("exact", "bound", "observe_only")
        if k == "bound":
            t = PLAN["thresholds"][c["threshold"]]
            assert t["written_before_run"] and 0 < t["noise_max"] < t["suspect_max"]


def test_stop_rules_cover_plan_section_8_and_vram_guard():
    ids = [s["id"] for s in PLAN["stop_rules"]]
    assert ids[:7] == [f"SR{i}" for i in range(1, 8)] and "SRV" in ids
    assert PLAN["constraints"]["free_vram_guard"]["reserve_mib"] == 1024


def test_no_performance_cell_precedes_a_numerical_cell():
    num = [IDX[c["id"]] for c in CELLS if c["group"] == "numerical"]
    perf = [c for c in CELLS if c["group"] == "performance"]
    assert perf and all(IDX[p["id"]] > max(num) for p in perf)
    live = {c["id"] for c in CELLS if c["group"] == "numerical" and c["status"] != "blocked"}
    for p in perf:
        assert live <= set(p["depends_on"])
        assert p["label"] == "smoke" and p["threshold"] == "smoke"


def test_128k_256k_gated_on_all_shorter_cases():
    for label in ("128K", "256K"):
        c = BY_ID[f"S1-17-{label}"]
        shorter = {x["id"] for x in CELLS[:IDX[c["id"]]] if x["group"] == "numerical"}
        assert shorter <= set(c["depends_on"])
    assert set(BY_ID["S1-17-128K"]["depends_on"]) <= set(BY_ID["S1-17-256K"]["depends_on"])
    for label in ("8K", "16K", "32K", "64K"):
        assert f"S1-17-{label}" in BY_ID


def test_required_gates_present_and_synthetic_needles_never_promote():
    text = " ".join(c["title"].lower() for c in CELLS)
    for word in ("load", "expert residency", "token identity", "short deterministic", "forced-score", "batched", "width", "gdn", "slot reuse", "prefix-cache",
                 "trailing-instruction", "tool definitions", "multi-pass", "speculative verification", "dflash2 output"):
        assert word in text, word
    assert BY_ID["S1-18"]["promotes"] is False
    assert BY_ID["S1-20"]["status"] == "blocked" and BY_ID["S1-20"]["blocked_reason"]
    assert "--spec-corrupt" in BY_ID["S1-15"]["flags"] and BY_ID["S1-15"]["min_prompts"] >= 100


def test_memory_items_and_forbidden_six_by_256k():
    mem = [c for c in CELLS if c["group"] == "memory"]
    assert len(mem) == 11 and all(c["threshold"] == "observe" for c in mem)
    for c in CELLS:
        assert not (c.get("sessions") == 6 and c.get("context_tokens") == 262144)
        if "--max-running" in c["flags"]:
            assert int(c["flags"][c["flags"].index("--max-running") + 1]) < 6
    assert PLAN["constraints"]["forbidden"] == {"sessions": 6, "context_per_session": 262144, "reason": PLAN["constraints"]["forbidden"]["reason"]}


def test_chunk_16384_only_separate_cell_and_control_is_256():
    for c in CELLS:
        if "--prefill" in c["flags"]:
            v = c["flags"][c["flags"].index("--prefill") + 1]
            assert v == "256" or c["id"] == "S1-09" or c["id"] == "P-08", c["id"]
    assert BY_ID["P-08"]["never_replaces"]


def test_throughput_basis_and_no_first_token_denominator():
    for c in CELLS:
        if c["group"] == "performance":
            assert c["accounting"] == {"tool": "tools/wildfire/throughput_accounting.py", "basis": "server_decode_interval"}
    blob = json.dumps(PLAN).lower().replace("-", "_").replace(" ", "_")
    for bad in ("first_visible", "first_token", "ttft", "client_decode"):
        assert bad not in blob


def test_cuda_133_only_and_r0_packs_unmodified():
    assert PLAN["engine"]["cuda"] == "13.3" and "cuda135" not in json.dumps(PLAN["engine"])
    assert all(p["modified"] is False for p in PLAN["packs"].values())
    assert all(c["pack"] in PLAN["packs"] for c in CELLS)


def test_no_flightcheck_path_or_gpu_call_in_plan_and_generator():
    blob = json.dumps(PLAN)
    assert "flightcheck-wt" not in blob and "authorization" in PLAN
    src = (ROOT / "tools/phoenix/gen_stage1_plan.py").read_text()
    imported = {n.names[0].name.split(".")[0] for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) and getattr(n, "names", None)}
    imported |= {n.module.split(".")[0] for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    assert not imported & {"subprocess", "socket", "os", "ctypes", "torch", "cupy", "pynvml"}
    assert "flightcheck-wt" not in src


def test_memory_slopes_reproduce_doc_arithmetic():
    r = ms.compute()
    assert r["slope_per_position_bytes"]["baseline_total"] == 8004 and r["slope_per_position_bytes"]["measured_total"] == 8015
    assert r["pool_positions"]["measured_slope"] == 1314285 and r["pool_positions"]["baseline_slope"] == 1316091
    assert r["pool_positions"]["after_row_D_fixed_terms"] == 1211854
    assert r["demand_positions"] == 1572864
    assert r["cumulative_required_mib"]["D_granule_bound"] == 12801.7 and r["deficit_mib"]["D_granule_bound"] == 2755.7
    assert r["deficit_gib_range"] == [2.34, 2.69]
    assert r["hawkeye_fp8_indexer_saving_mib"] == 1425.0
