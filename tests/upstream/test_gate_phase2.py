"""upstream_gate phase 2 (D1-D7) and the D5 numpy mask reference. Ancestor and source-reading checks need the local upstream clone."""
import json
import pathlib
import shutil
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import mask_reference as mr  # noqa: E402
import upstream_gate as ug  # noqa: E402

CLONE = ug.main_clone()
needs_clone = pytest.mark.skipif(not (CLONE / ".git").exists(), reason="upstream clone work/upstream/basalt absent")
STATUSES = ("resolved-cpu", "fix-located", "gpu-cell")


def test_phase2_covers_every_defect_with_cells_and_a_known_status():
    assert set(ug.PHASE2) == {d["id"] for d in ug.DEFECTS}
    for k, v in ug.PHASE2.items():
        assert v["status"] in STATUSES and v["cells"] and v["note"] and v["evidence_class"], k
    assert "reused-slot-ple-1349" in ug.PHASE2["D4-kv-differing-lengths"]["cells"]
    gate_cells = {c["id"] for c in ug.CELLS}
    for k, v in ug.PHASE2.items():
        assert set(v["cells"]) - {"reused-slot-ple-1349"} <= gate_cells, k


def test_resolved_cpu_only_where_a_cpu_test_exists():
    for d in ug.DEFECTS:
        if ug.PHASE2[d["id"]]["status"] == "resolved-cpu":
            assert d["cpu_test"] in ug.CPU_TESTS and d["commits"], d["id"]


@needs_clone
def test_every_fixing_commit_is_in_the_pin_and_the_committed_table_matches():
    t = ug.phase2_table(CLONE)
    assert all(all(r["in_bd262913"].values()) for r in t["defects"])
    committed = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "upstream-gate-phase2.json").read_text())
    assert committed == t


@needs_clone
def test_d5_source_reading_matches_the_numpy_reference_rule():
    f = ug.mask_source_facts(CLONE, ug.ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())["head"])
    assert f["row_hi"] == "r.causal ? row_pos0(r) + t + 1 : (r.pos_dev ? row_pos0(r) + r.hi : r.hi)"
    assert f["row_lo"] == "r.window > 0 ? max(r.min_pos, row_pos0(r) + (r.block ? 0 : t) - r.window + 1) : 0"
    assert f["host_causal"][-1] == "g.causal ? 1 : 0" and f["host_block"][-1] == "g.block && !g.causal ? 1 : 0"
    old = ug.mask_source_facts(CLONE, "53aa09a6")
    assert old["row_hi"] == f["row_hi"] and old["row_lo"] == f["row_lo"] and old["host_causal"][-1] == "0"


@pytest.mark.parametrize("pos0,T,window,min_pos", [(0, 1, 0, 0), (100, 4, 32, 0), (100, 8, 5, 90), (7, 3, 64, 0), (2047, 8, 2048, 0), (500, 6, 100, 450)])
def test_kernel_rule_equals_the_definition_for_causal_rows(pos0, T, window, min_pos):
    n = pos0 + T + 3
    assert np.array_equal(mr.visibility(pos0, T, window, n, min_pos), mr.brute_force(pos0, T, window, n, min_pos))


def test_a_causal_row_never_sees_a_later_row_of_its_window_but_causal_zero_does():
    pos0, T, window = 100, 4, 64
    n = pos0 + T
    causal = mr.visibility(pos0, T, window, n, causal=True)
    assert not np.triu(causal[:, pos0:], 1).any()                       # row t sees nothing after pos0 + t
    leaky = mr.visibility(pos0, T, window, n, causal=False, hi=pos0 + T)   # the host's old causal = 0 with hi = the window's end
    assert leaky[0, pos0 + T - 1] and not causal[0, pos0 + T - 1]


def test_leaked_future_key_changes_the_attention_output():
    rng = np.random.default_rng(0)
    pos0, T, window, d = 40, 4, 32, 8
    n = pos0 + T
    q, k, v = rng.standard_normal((T, d)), rng.standard_normal((n, d)), rng.standard_normal((n, d))
    good = mr.softmax_attend(q, k, v, mr.visibility(pos0, T, window, n))
    bad = mr.softmax_attend(q, k, v, mr.visibility(pos0, T, window, n, causal=False, hi=n))
    assert np.abs(good[-1] - bad[-1]).max() < 1e-12 and np.abs(good[0] - bad[0]).max() > 1e-3   # only the earlier rows are wrong


def test_block_mode_shares_row_zeros_window_and_base_chunk_covers_every_row():
    pos0, T, window = 300, 4, 64
    vis = mr.visibility(pos0, T, window, pos0 + T, block=True, causal=False, hi=pos0 + T)
    assert all((vis[t] == vis[0]).all() for t in range(T))
    base = mr.base_chunk(pos0, window) * mr.CHUNK
    for t in range(T):
        assert min(np.flatnonzero(mr.visibility(pos0, T, window, pos0 + T)[t])) >= base
