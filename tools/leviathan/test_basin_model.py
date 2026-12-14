"""CROWN CR-07 memory model tests, on RECORDED engine data (tools/leviathan/data/basin_probes.json: the engine's own 'expert cache auto' lines and
'load: kv slot' bytes from esnixi boots). pytest tools/leviathan/test_basin_model.py"""
import json, pathlib, subprocess, sys, tempfile
import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import basin_model as bm

MODEL = bm.load()
PROBES = json.load(open(HERE / "data" / "basin_probes.json"))["rows"]
MIB = 1 << 20
CRATE = [r for r in PROBES if r["engine"].startswith("crown-mem")]   # crown-mem engine boots (gpuq 20261211-091408-crown-mem-r3-boots-*)
FITTED = [r for r in PROBES if r.get("fit", True)]                     # every row the model is fitted on (lv01 boots included: the accounting is the same code)


def sessions(n, ctx=262144, hot=20480):
    return [(ctx, hot)] * n


def row(job_part, **kw):
    hit = [r for r in PROBES if job_part in r["job"] and all(r.get(k) == v for k, v in kw.items())]
    assert hit, job_part
    return hit[0]


# ---- the regression this model exists for
def test_old_two_point_model_under_predicts_32_dflash2():
    """LV-01's pre-flight (437 MiB + 37 MiB/slot fitted at 2 and 16 slots, 10,702 MiB free with zero slots, 600 MiB margin) said 32x256K DFlash2 fits;
    the engine's boot (gpuq 20261210-210218-lv01d-d08-32x256k) gave 9,729 expert slots."""
    slot = 66200000 + 330 * 262144 + 20480 * 5811
    free_pred = 10702 - (32 * slot / MIB + 437 + 37 * 32)
    assert free_pred >= 600, "the old model predicted this configuration feasible"
    d08 = row("d08-32x256k")
    assert d08["expert_slots"] == 9729


def test_32x256k_dflash2_predicted_infeasible_at_9729_slots():
    p = bm.predict(MODEL, sessions(32), "dflash8")
    assert not p["feasible"]
    assert p["expert_slots_pred"] < 10240
    assert abs(p["expert_slots_pred"] - 9729) <= 250, p   # the engine's own count; the fit error is tens of MiB, a slot is 1.69 MiB
    assert p["graph_mib"] == bm.GRAPH_MIB_PER_COUNT * 76   # the window rows hit kVerifyMaxT = 256: 64 + (256 - 64) // 16 counts


def test_28x256k_dflash2_feasible():
    p = bm.predict(MODEL, sessions(28), "dflash8")
    assert p["feasible"] and p["expert_slots_pred"] == 10240, p


def test_36x256k_native_feasible():
    p = bm.predict(MODEL, sessions(36), "native")
    assert p["feasible"] and p["expert_slots_pred"] == 10240, p


def test_36x256k_dflash2_infeasible_by_accounting():
    """gpuq 20261210-210218-lv01d-d15-36x256k was refused by accounting"""
    assert not bm.predict(MODEL, sessions(36), "dflash8")["feasible"]


# ---- the model against everything recorded
@pytest.mark.parametrize("r", PROBES, ids=lambda r: f"{r['job'][:40]}-{len(r['ctx_list'])}x{max(r['ctx_list'])}-{r['spec']}")
def test_recorded_probe_expert_slots_and_feasibility(r):
    """feasible exactly when the engine kept every expert at that boot (within the model's margin band)"""
    p = bm.predict(MODEL, [(c, r["kv_resident"]) for c in r["ctx_list"]], r["spec"], r["indexer"], r["reserve_mib"])
    if r["expert_slots"] >= 10240:
        assert p["expert_slots_pred"] >= 10240 or p["surplus_mib"] > -150, p   # a boot with a small surplus may be a few slots short in the model
    else:
        assert not p["feasible"], p


def test_fit_error_on_crown_boots():
    assert len(CRATE) == 22
    for e in bm.residuals(MODEL, CRATE):
        assert abs(e["free_err_mib"]) <= 60, e   # single-session native boots sit up to ~50 MiB off the batch fit
        assert abs(e["late_first_err_mib"]) <= 25, e
    for e in bm.residuals(MODEL, FITTED):   # older lv01 boots: the first 12-10 engine sat up to ~60 MiB lower
        assert abs(e["free_err_mib"]) <= 80 and abs(e["late_first_err_mib"]) <= 25, e


def test_slot_bytes_match_the_engine_lines():
    for r in PROBES:
        for c, b in zip(r["ctx_list"], r["slot_bytes"]):
            hot = r["kv_resident"]
            assert abs(bm.slot_bytes(MODEL, c, hot, r["indexer"]) - b) <= 3e-4 * b, (r["job"], c, b)


def test_representations_extend():
    """the indexer and K/V terms are lookups: a new representation is data, not code"""
    m = json.loads(json.dumps(MODEL))
    m["representations"]["indexer"]["fp4"] = {"bytes_per_token": 170}
    m["representations"]["kv"]["nvfp4_wide"] = {"layers": 10, "bytes_per_cell_layer": 720, "hot_meta_bytes_per_cell": 51}
    a = bm.slot_bytes(m, 262144, 20480, "fp8"); b = bm.slot_bytes(m, 262144, 20480, "fp4")
    assert a - b == (330 - 170) * 262144
    assert bm.slot_bytes(m, 262144, 20480, "fp8", "nvfp4_wide") - a == 20480 * 10 * (720 - 576)


# ---- --kv-resident auto (the Python port of serve/kv_auto.hpp)
def test_auto_picks():
    assert bm.kv_auto_pick(4, 8)[0] == 81920
    assert bm.kv_auto_pick(28, 8)[0] == 20480
    pick, floor = bm.kv_auto_pick(28, 10)
    assert pick is None and floor == 20560     # a 10-row window needs 5,140 blocks: refused at 20,480, never overflowed


# ---- host accounting
def test_host_committed_vs_ceiling():
    full = bm.host(MODEL, [262144] * 4)
    assert full["pinned_kv_bytes"] == 4 * 262144 * 10 * 576
    pooled = bm.host(MODEL, [262144] * 4, committed=[32768] * 4, pool_mib=16384)
    assert pooled["committed_tokens"] == 4 * (32768 + MODEL["terms"]["host"]["window_slack_tokens"])
    assert pooled["pinned_kv_bytes"] < full["pinned_kv_bytes"] and pooled["pool_fits"]
    assert not bm.host(MODEL, [1048576] * 12, pool_mib=16384)["pool_fits"]    # 12 x 1M committed in full is 67.5 GiB


def test_host_mixed_lengths():
    h = bm.host(MODEL, [262144] * 16 + [1048576] * 4)
    assert h["committed_tokens"] == 16 * 262144 + 4 * 1048576


def test_mixed_ceilings_predict():
    p = bm.predict(MODEL, [(262144, 20480)] * 16 + [(1048576, 20480)] * 4, "native")
    q = bm.predict(MODEL, sessions(20), "native")
    assert p["slots_mib"] > q["slots_mib"]      # the 1M slots' indexer rows cost more


# ---- the harness pre-flight uses it
@pytest.mark.skipif(not pathlib.Path("/proc/meminfo").exists(), reason="the pre-flight reads /proc/meminfo")
def test_capacity_preflight_refuses_32x256k_dflash2():
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([sys.executable, str(HERE / "basin_capacity.py"), "--engine", "/nonexistent", "--serve-py", "/x", "--pack", "/x", "--prof", "/x", "--out", d,
                            "--sessions", "32", "--ctx", "262144", "--spec", "dflash8", "--kv-resident", "20480", "--model", str(HERE / "data_gpu_model.json")],
                           capture_output=True, text=True)
        res = json.load(open(pathlib.Path(d) / "result.json"))
    assert r.returncode == 3 and res["status"] == "infeasible_by_accounting"
    assert res["preflight"]["gpu"]["feasible"] is False and res["preflight"]["gpu"]["expert_slots_pred"] < 10240
