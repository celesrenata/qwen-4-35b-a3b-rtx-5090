"""hc_reference: the float64 contract, the 8-bit copy rule, and (when the local pack is present) bit-equality with the stored hc8 section."""
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import hc_reference as hr  # noqa: E402


def bf16(a):
    """float32 -> bf16 (truncating, as a test input only) as uint16."""
    return (np.asarray(a, dtype=np.float32).view(np.uint32) >> 16).astype(np.uint16)


def naive_read(R, w_norm, Wd, Wu, Wi, hc, eps, bo, inj_prev):
    """The same contract with plain loops, one token at a time."""
    T, _, n = R.shape
    lr = Wd.shape[0]
    res = {"lo": [], "mixed": [], "inject": []}
    for t in range(T):
        Rp = [[R[t][c][i] + (bo[t][i] * 2.0 / (1.0 + math.exp(-inj_prev[t][c] / hc)) if bo is not None else 0.0) for i in range(n)] for c in range(hc)]
        rs = [1.0 / math.sqrt(sum(v * v for v in Rp[c]) / n + eps) for c in range(hc)]
        xn = [Rp[c][i] * w_norm[c * n + i] * rs[c] for c in range(hc) for i in range(n)]
        lo = []
        for k in range(lr):
            z = sum(Wd[k][j] * xn[j] for j in range(hc * n)) / hc
            lo.append(z / (1.0 + math.exp(-z)))
        res["lo"].append(lo)
        res["inject"].append([sum(Wi[c][j] * xn[j] for j in range(hc * n)) for c in range(hc)])
        mixed = []
        for d in range(n):
            m = 0.0
            for c in range(hc):
                u = sum(Wu[c * n + d][k] * lo[k] for k in range(lr))
                m += xn[c * n + d] / (1.0 + math.exp(-u))
            mixed.append(m / hc)
        res["mixed"].append(mixed)
    return {k: np.array(v) for k, v in res.items()}


def small(seed=1, T=3, hc=2, n=32, lr=8):
    g = np.random.default_rng(seed)
    return dict(R=g.standard_normal((T, hc, n)), w_norm=g.uniform(0.5, 1.5, hc * n), Wd=g.standard_normal((lr, hc * n)) * 0.1,
                Wu=g.standard_normal((hc * n, lr)) * 0.3, Wi=g.standard_normal((hc, hc * n)) * 0.1, hc=hc, eps=1e-6,
                bo=g.standard_normal((T, n)), inj=g.standard_normal((T, hc)))


def test_vectorized_contract_equals_plain_loops():
    s = small()
    a = hr.read_ref(s["R"], s["w_norm"], s["Wd"], s["Wu"], s["Wi"], s["hc"], s["eps"], s["bo"], s["inj"])
    b = naive_read(s["R"], s["w_norm"], s["Wd"], s["Wu"], s["Wi"], s["hc"], s["eps"], s["bo"], s["inj"])
    for k in ("lo", "inject", "mixed"):
        assert np.allclose(a[k], b[k], rtol=1e-12, atol=1e-12), k


def test_token_results_do_not_depend_on_window_width():
    s = small(T=4)
    full = hr.read_ref(s["R"], s["w_norm"], s["Wd"], s["Wu"], s["Wi"], s["hc"], s["eps"], s["bo"], s["inj"])
    for t in range(4):
        one = hr.read_ref(s["R"][t:t + 1], s["w_norm"], s["Wd"], s["Wu"], s["Wi"], s["hc"], s["eps"], s["bo"][t:t + 1], s["inj"][t:t + 1])
        assert np.array_equal(full["mixed"][t], one["mixed"][0]) or np.allclose(full["mixed"][t], one["mixed"][0], rtol=1e-13, atol=1e-13)


def test_no_apply_leaves_the_residual_unchanged():
    s = small()
    a = hr.read_ref(s["R"], s["w_norm"], s["Wd"], s["Wu"], None, s["hc"], s["eps"])
    assert np.array_equal(a["R"], s["R"]) and "inject" not in a            # the output head has no inject matrix


def test_8bit_rule_bounds_and_zero_group():
    g = np.random.default_rng(3)
    w = g.standard_normal((5, 64)).astype(np.float32)
    w[2, 32:] = 0.0                                                         # an all-zero group
    q, h = hr.quantize8(bf16(w))
    assert q.dtype == np.int8 and h.dtype == np.float16 and q.shape == (5, 64) and h.shape == (5, 2)
    assert np.abs(q.astype(int)).max() <= 127
    assert not q[2, 32:].any() and float(h[2, 1]) == 0.0
    d = hr.dequant8(q, h)
    ref = hr.bf16_to_f32(bf16(w)).astype(np.float64)
    step = np.repeat(h.astype(np.float32).astype(np.float64), 32, axis=1)
    assert (np.abs(d - ref) <= step * 0.5 + 1e-12).all()                    # round to nearest: at most half a step
    assert np.abs(d - ref).max() > 0                                        # the copy is lossy
    with pytest.raises(ValueError):
        hr.quantize8(bf16(np.zeros((2, 33), dtype=np.float32)))


def _pack():
    cands = [os.environ.get("HC_PACK")]
    for base in (ROOT, *ROOT.parents):
        cands.append(str(base / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"))
    try:
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        cands.append(str((ROOT / common).resolve().parent / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"))
    except Exception:
        pass
    return next((c for c in cands if c and pathlib.Path(c).is_file()), None)


@pytest.mark.skipif(_pack() is None, reason="local R0 pack work/packs/qwen4-radixark-nvfp4-text.basalt not present")
def test_stored_hc8_copies_equal_the_rule_on_real_tensors():
    r = hr.check(_pack(), [0, 39], tokens=2)
    assert r["all_copies_bit_equal"]
    assert len(r["cells"]) == 5
    for cell in r["cells"]:
        assert cell["contract_error_8bit_vs_bf16"]["mixed"]["rel_l2"] < 0.05      # 8-bit copy error is a percent-level, not an order of magnitude
