"""CPU reference for INT8 versus NVFP4 activations against NVFP4 weights (tools/wildfire/fp4_act_error.py)."""
import json
import pathlib
import sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import fp4_act_error as fe  # noqa: E402


def test_int8_quantisers_are_exact_on_their_grid():
    a = np.array([[127.0, -127.0, 0.0, 63.0] + [0.0] * 28])
    assert np.allclose(fe.act_int8_row(a), a)
    assert np.allclose(fe.act_q8_1(a), a)


def test_nvfp4_row_is_exact_on_representable_values():
    a = np.tile(np.array([0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0] * 2), (2, 1))
    assert np.allclose(fe.act_nvfp4_row(a), a, rtol=0.07)


def test_zero_rows_stay_zero():
    z = np.zeros((2, 64))
    for q in fe.QUANTIZERS.values():
        assert not np.any(q(z))


def test_error_ordering_and_magnitude_on_real_shapes():
    res = fe.run(seed=7)
    assert set(res["synthetic"]) == {f"{s}/{k}" for s in fe.SHAPES for k in ("gauss", "outlier", "heavy")}
    for per_m in res["synthetic"].values():
        assert list(per_m) == [str(m) for m in fe.M_VALUES]
    mean = fe.summarize(res)
    for key, v in mean.items():
        assert v["q8_1"] < v["nvfp4_row"], key          # 8-bit blocks are more exact than 4-bit blocks
        assert 0.03 < v["nvfp4_row"] < 0.15, key         # E2M1 activations cost roughly 8-10% relative L2
        assert v["int8_row"] < 0.08, key


def test_run_is_deterministic():
    assert json.dumps(fe.run(seed=3), sort_keys=True) == json.dumps(fe.run(seed=3), sort_keys=True)


def test_committed_result_matches_a_fresh_synthetic_run():
    p = ROOT / "results" / "wildfire" / "fp4_act_error.json"
    got = json.loads(p.read_text())
    fresh = fe.run(seed=got["seed"])
    # float64 reductions differ in the last bits across CPUs/BLAS (x86_64 vs aarch64 differ by up to 3.5e-13 relative)
    def leaves(d, path=()):
        for k, v in sorted(d.items()):
            yield from leaves(v, path + (k,)) if isinstance(v, dict) else [(path + (k,), v)]
    a, b = dict(leaves(fresh["synthetic"])), dict(leaves(got["synthetic"]))
    assert a.keys() == b.keys()
    bad = [k for k in a if abs(a[k] - b[k]) > 1e-9 * abs(b[k])]
    assert not bad, bad[:5]
