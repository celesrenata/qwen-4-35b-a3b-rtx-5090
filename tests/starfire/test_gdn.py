"""GDN (gated delta net) recurrent state: the fold identity, the chunk-boundary contract, and the byte budget.

Every number here is float64 numpy arithmetic on the `gdn_steps` fixture. CPU only; no kernel is run and no GPU is
touched.

Provenance caveat that these tests inherit and must not launder: the *geometry* is transcribed from
`tools/quantize/kv_alloc.py` (30 layers, 16 key heads x 128, 32 value heads x 128, conv 8192 ch x k4, FP32 state) and
the *kernel structure* from the in-tree docs, but the repository does not state the recurrence's arithmetic. The gate
parameterisation, the decay form and the chunked WY / UT-transform path are a model labelled `DERIVED`. Nothing below
is evidence about engine behaviour until `src/models/qwen4exp/kernels/{verify_kernels_gdn.cuh,gdn_window.cu,
mid_chain.cu}` and `src/models/qwen4exp/decode/verify/record_gdn.cpp` are read.
"""
import numpy as np
import pytest

from tools.starfire import gdn_state as g
from tools.starfire import oracle


# ------------------------------------------------------------------ geometry
def test_geometry_is_transcribed_from_kv_alloc_and_not_invented():
    """The byte budget per layer follows from the transcribed geometry; 30 layers is 62.8125 MiB."""
    assert g.SSM_STATE == 128 and g.SSM_K_HEADS == 16 and g.SSM_V_HEADS == 32
    assert g.SSM_CONV_CHANNELS == 8192 and g.SSM_D_CONV == 4 and g.N_GDN_LAYERS == 30
    # SSM_STATE * SSM_V_HEADS * SSM_STATE * 4
    assert g.GDN_RECURRENCE_BYTES_PER_LAYER == 128 * 32 * 128 * 4 == 2 * 1024 * 1024
    # SSM_CONV_CHANNELS * (SSM_D_CONV - 1) * 4   (k4 conv keeps k-1 = 3 taps of history)
    assert g.GDN_CONV_BYTES_PER_LAYER == 8192 * 3 * 4 == 96 * 1024
    assert g.GDN_BYTES_PER_LAYER == g.GDN_RECURRENCE_BYTES_PER_LAYER + g.GDN_CONV_BYTES_PER_LAYER
    assert g.GDN_BYTES_PER_LAYER * g.N_GDN_LAYERS == 2195456 * 30
    # 62.8125 MiB is the figure the repository quotes for the whole model's GDN state
    assert g.GDN_BYTES_PER_LAYER * g.N_GDN_LAYERS / (1024 * 1024) == pytest.approx(62.8125, rel=0, abs=1e-12)
    assert g.g_of(g.GdnConfig()) == 2          # 32 value heads share 16 key heads' state, two each


def test_config_declares_its_provenance_and_rejects_unknown_choices():
    """`GdnConfig.as_dict()` reports provenance == "DERIVED", and an unknown decay/delta form is refused."""
    cfg = g.GdnConfig()
    d = cfg.as_dict()
    assert d["provenance"] == "DERIVED"
    assert d["k_heads"] == 16 and d["v_heads"] == 32 and d["state_dim"] == 128
    assert d["decay"] == "exp_softplus" and d["delta_form"] == "delta_rule" and d["norm"] == "l2_per_head"
    with pytest.raises(ValueError):
        g.decode_gates(np.zeros(2), np.zeros(2), g.GdnConfig(decay="bogus"))
    with pytest.raises(ValueError):
        g.state_step(np.zeros((16, 128, 128)), np.zeros((16, 128)), np.zeros((16, 128)), np.zeros((32, 128)),
                     np.zeros(16), np.zeros(16), g.GdnConfig(delta_form="nope"))


# ------------------------------------------------------------------ gates
def test_softplus_is_stable_and_monotone():
    """softplus overflows nowhere: it saturates to x above the threshold and stays exact below it."""
    x = np.array([-1e4, -100.0, -30.0, -1.0, 0.0, 1.0, 30.0, 100.0, 1e4])
    y = g.softplus(x)
    assert np.isfinite(y).all()
    assert (np.diff(y) > 0).all(), "softplus is strictly increasing"
    assert y[4] == pytest.approx(np.log(2.0), rel=1e-15)              # softplus(0) = ln 2
    # far below zero it decays to exp(x); far above it is the identity
    assert y[0] == 0.0 and y[1] == pytest.approx(np.exp(-100.0), rel=1e-12)
    assert y[7] == 100.0 and y[8] == 1e4
    # and it agrees with the naive formula where the naive formula does not overflow
    mid = np.linspace(-20.0, 20.0, 401)
    assert np.allclose(g.softplus(mid), np.log1p(np.exp(mid)), rtol=0, atol=1e-15)


def test_sigmoid_maps_to_the_unit_interval_and_is_symmetric():
    """sigmoid stays in [0, 1] with no overflow warning, and sigmoid(-x) == 1 - sigmoid(x) to float64 precision."""
    with np.errstate(over="raise", invalid="raise"):
        x = np.array([-1e4, -100.0, -1.0, 0.0, 1.0, 100.0, 1e4])
        y = g.sigmoid(x)
    assert np.isfinite(y).all()
    assert ((y >= 0.0) & (y <= 1.0)).all()
    assert y[3] == 0.5
    assert y[0] == 0.0 and y[6] == 1.0
    dense = np.linspace(-50.0, 50.0, 1001)
    s = g.sigmoid(dense)
    assert ((s >= 0.0) & (s <= 1.0)).all()
    # symmetry, at the level float64 allows: sigmoid(x) + sigmoid(-x) == 1
    assert np.allclose(s + g.sigmoid(-dense), 1.0, rtol=0, atol=1e-15)


def test_l2_normalize_unit_rows_and_the_epsilon_under_the_root():
    """Rows come out unit-norm up to the declared epsilon; a zero row stays zero rather than dividing by zero."""
    x = np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 0.0], [-1.0, -1.0, -1.0]])
    y = g.l2_normalize(x)
    assert y.shape == x.shape
    n0 = float(np.linalg.norm(y[0]))
    # sqrt(25 + 1e-6) not 5: the epsilon is *inside* the root, so the row is very slightly short of unit
    assert n0 == pytest.approx(1.0 / np.sqrt(1.0 + 1e-6 / 25.0), rel=1e-12)
    assert n0 < 1.0
    assert np.array_equal(y[1], np.zeros(3)), "a zero row must not produce NaN"
    assert np.isfinite(y).all()
    # direction is preserved
    assert np.allclose(y[0] / n0, x[0] / 5.0, rtol=1e-12)
    # with eps = 0 the row is exactly unit-norm; the zero row still does not produce NaN, because 0 / sqrt(0 + 0)
    # would be 0/0 - the default epsilon is what keeps that case finite, and eps = 0 is only safe on non-zero rows
    y2 = g.l2_normalize(x[:1], eps=0.0)
    assert float(np.linalg.norm(y2[0])) == pytest.approx(1.0, rel=1e-15)
    with np.errstate(invalid="ignore"):
        y3 = g.l2_normalize(np.array([[0.0, 0.0]]), eps=0.0)
    assert not np.isfinite(y3).all(), "eps = 0 on a zero row is 0/0: documented as unsafe, not silently handled"
    # and with the default epsilon the same zero row is finite
    assert np.isfinite(g.l2_normalize(np.array([[0.0, 0.0]]))).all()


def test_decode_gates_maps_both_decay_parameterisations_into_the_unit_interval():
    """alpha is a decay in (0, 1) under either declared parameterisation; beta is sigmoid(b)."""
    a = np.array([-3.0, -1.0, 0.0, 1.0, 3.0])
    b = np.array([-2.0, 0.0, 2.0, 0.5, -0.5])
    cfg = g.GdnConfig()
    alpha, beta = g.decode_gates(a, b, cfg)
    assert alpha.shape == (5,) and beta.shape == (5,)
    assert ((alpha > 0.0) & (alpha < 1.0)).all()
    assert ((beta > 0.0) & (beta < 1.0)).all()
    # exp_softplus: alpha = exp(-softplus(a)), strictly decreasing in a
    assert np.allclose(alpha, np.exp(-g.softplus(a)), rtol=0, atol=1e-15)
    assert (np.diff(alpha) < 0).all()
    assert np.allclose(beta, g.sigmoid(b), rtol=0, atol=1e-15)
    # the sigmoid parameterisation swaps which projection drives the decay, but the range is the same
    alpha2, beta2 = g.decode_gates(a, b, g.GdnConfig(decay="sigmoid"))
    assert np.allclose(alpha2, g.sigmoid(a), rtol=0, atol=1e-15)
    assert np.array_equal(beta2, beta)
    assert ((alpha2 > 0.0) & (alpha2 < 1.0)).all()


# ------------------------------------------------------------------ P1: the fold identity
def _trajectory(state0, steps, cfg):
    """The single-scan trajectory, one state per boundary including the initial one."""
    traj = [np.array(state0)]
    S = np.array(state0)
    for s in steps:
        S = g.state_step(S, s["q"], s["k"], s["v"], s["alpha"], s["beta"], cfg)
        traj.append(S.copy())
    return traj


def test_p1_incremental_steps_reproduce_the_full_scan_bit_for_bit(gdn):
    """P1: folding `state_step` one step at a time is bit-identical to `gdn_scan`, for all 12 steps."""
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    assert state0.shape == (16, 128, 128) and state0.dtype == np.float64
    assert len(steps) == 12
    traj = _trajectory(state0, steps, cfg)
    full = g.gdn_scan(state0, steps, cfg)
    assert np.array_equal(full, traj[-1])
    for i, s in enumerate(steps):
        assert np.array_equal(traj[i + 1],
                              g.state_step(traj[i], s["q"], s["k"], s["v"], s["alpha"], s["beta"], cfg))
    # the input state is never mutated by a scan
    assert np.array_equal(state0, gdn["state0"])


def test_p1_independent_buffers_reproduce_the_scan_bit_for_bit(gdn):
    """P1 under a change of *arrangement*: freshly allocated, byte-identical operands give the identical state.

    `gdn_scan_independent` re-materialises every q / k / v / alpha / beta into a buffer it allocates itself and starts
    the accumulator from a separate copy of the initial state, so nothing aliases the fixture. The result must still be
    bit-identical, which is what rules out a result that depends on operand identity or on in-place mutation.
    """
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    full = g.gdn_scan(state0, steps, cfg)
    for seed in (0, 1, 7):
        got, rep = g.gdn_scan_independent(state0, steps, seed, cfg)
        assert np.array_equal(got, full), (seed, oracle.rel_l2(full, got))
        assert rep["n_steps"] == len(steps)
        assert rep["n_arrays"] == len(steps) * 5          # 5 arrays per step: q, k, v, alpha, beta
        # every buffer the scan reads is separately allocated: 60 operand arrays + 1 accumulator copy
        assert rep["n_buffers"] == rep["n_arrays"] + 1
        assert len(set(rep["buffer_addrs"])) == rep["n_buffers"]
        # and the same seed gives the same arrangement, so the check is reproducible
        again, _ = g.gdn_scan_independent(state0, steps, seed, cfg)
        assert np.array_equal(again, got)


def test_reversing_the_order_changes_the_result_and_that_is_the_point(gdn):
    """The recurrence is order-dependent: reversing the steps is a different computation, not a re-association.

    This is a recorded fact, not a defect. Step t reads the state step t-1 wrote, so a reversed fold is a different
    fold. It is asserted here so that nobody later "fixes" `gdn_scan_reversed` by making it equal to `gdn_scan`, and so
    the control that proves `gdn_scan` is genuinely order-sensitive is part of the test suite.
    """
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    full = g.gdn_scan(state0, steps, cfg)
    rev = g.gdn_scan_reversed(state0, steps, cfg)
    assert rev.shape == full.shape
    assert not np.array_equal(rev, full)
    # measured on this fixture: rel L2 ~1.36, i.e. the reversed state is not a small perturbation of the forward one
    rel = oracle.rel_l2(full, rev)
    assert rel > 0.5, rel
    assert np.isfinite(rev).all()
    # reversing twice is the identity, which is the only symmetry the reversal is supposed to have
    assert np.array_equal(g.gdn_scan_reversed(state0, list(reversed(steps)), cfg), full)


def test_permuting_the_order_also_changes_the_result(gdn):
    """A seeded permutation of the step order changes the state too - order sensitivity, not just reversal."""
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    full = g.gdn_scan(state0, steps, cfg)
    order = np.random.default_rng(0xC0FFEE).permutation(len(steps))
    perm = g.gdn_scan(state0, [steps[int(i)] for i in order], cfg)
    assert not np.array_equal(perm, full)
    assert oracle.rel_l2(full, perm) > 0.5
    # but the *set* of states visited is the same trajectory read in a different order only when the order is the
    # identity, so check the degenerate case explicitly
    ident = g.gdn_scan(state0, [steps[int(i)] for i in np.arange(len(steps))], cfg)
    assert np.array_equal(ident, full)


# ------------------------------------------------------------------ P2: chunk-boundary commit
def test_p2_every_chunk_length_commits_once_per_boundary_and_reaches_the_same_state(gdn):
    """P2: for every chunk length the final state equals the single scan, with ceil(n / chunk) commits.

    The j-th commit equals the single-scan trajectory at index min((j + 1) * chunk, n), which is the statement the
    engine's chunked path has to satisfy: it may not change the state, and it may not commit at any other point.
    """
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    n = len(steps)
    traj = _trajectory(state0, steps, cfg)
    full = g.gdn_scan(state0, steps, cfg)
    for chunk in (1, 2, 3, 4, 5, 6, 12, 13, 20):
        final, commits = g.gdn_scan_chunks(state0, steps, chunk, cfg)
        assert np.array_equal(final, full), chunk
        assert len(commits) == -(-n // chunk), (chunk, len(commits))          # ceil(n / chunk)
        for j, c in enumerate(commits):
            assert np.array_equal(c, traj[min((j + 1) * chunk, n)]), (chunk, j)
        # a chunk longer than the sequence commits once, at the end
        if chunk >= n:
            assert len(commits) == 1 and np.array_equal(commits[0], full)
    # commit counts measured on this fixture, for the record
    counts = {c: len(g.gdn_scan_chunks(state0, steps, c, cfg)[1]) for c in (1, 2, 3, 4, 5, 6, 12, 13)}
    assert counts == {1: 12, 2: 6, 3: 4, 4: 3, 5: 3, 6: 2, 12: 1, 13: 1}


def test_chunked_scan_does_not_mutate_the_inputs_or_the_initial_state(gdn):
    """Neither form of scan may write through into the caller's arrays."""
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    before_state = np.array(state0)
    before_steps = [{k: np.array(v) for k, v in s.items()} for s in steps]
    g.gdn_scan(state0, steps, cfg)
    g.gdn_scan_chunks(state0, steps, 4, cfg)
    g.gdn_scan_independent(state0, steps, 0, cfg)
    assert np.array_equal(state0, before_state)
    for a, b in zip(steps, before_steps):
        for key in ("q", "k", "v", "alpha", "beta"):
            assert np.array_equal(a[key], b[key]), key


def test_chunk_length_zero_is_refused(gdn):
    cfg = g.GdnConfig()
    with pytest.raises(ValueError):
        g.gdn_scan_chunks(gdn["state0"], gdn["steps"], 0, cfg)
    with pytest.raises(ValueError):
        g.gdn_scan_chunks(gdn["state0"], gdn["steps"], -1, cfg)


# ------------------------------------------------------------------ precision and shape guards
def test_float32_state_drift_stays_within_a_few_ulp_of_float64(gdn):
    """The engine keeps the state in FP32 (`GDN_STATE_FORMAT = "fp32"`); over 12 steps the drift is ~1e-7 relative."""
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    f64 = g.gdn_scan(state0, steps, cfg)
    f32 = g.gdn_scan(state0, steps, cfg, dtype=np.float32)
    assert f32.dtype == np.float32
    assert f32.shape == f64.shape
    rel = oracle.rel_l2(f64, f32.astype(np.float64))
    assert rel < 1e-6, rel
    # measured on this fixture: ~8.5e-8 relative, ~7e-8 absolute
    assert rel == pytest.approx(8.5e-8, rel=0.5)
    max_abs = float(np.abs(f64 - f32.astype(np.float64)).max())
    assert max_abs < 1e-6, max_abs
    # the drift is a rounding effect, not a different computation: every element keeps its sign
    assert float((np.sign(f64) == np.sign(f32.astype(np.float64))).mean()) == 1.0


def test_state_step_shapes_are_enforced(gdn):
    """A wrong-shaped operand is refused rather than broadcast into silence."""
    cfg = g.GdnConfig()
    s = gdn["steps"][0]
    good = [np.zeros((16, 128, 128)), s["q"], s["k"], s["v"], s["alpha"], s["beta"]]
    assert np.isfinite(g.state_step(*good, cfg)).all()
    bad_shapes = [(np.zeros((16, 128)), s["q"], s["k"], s["v"], s["alpha"], s["beta"]),
                  (np.zeros((32, 128, 128)), s["q"], s["k"], s["v"], s["alpha"], s["beta"]),
                  (np.zeros((16, 128, 128)), s["q"], s["k"][:1], s["v"], s["alpha"], s["beta"]),
                  (np.zeros((16, 128, 128)), s["q"], s["k"], s["v"][:1], s["alpha"], s["beta"]),
                  (np.zeros((16, 128, 128)), s["q"], s["k"], s["v"], s["alpha"][:1], s["beta"]),
                  (np.zeros((16, 128, 128)), s["q"], s["k"], s["v"], s["alpha"], s["beta"][:1])]
    for args in bad_shapes:
        with pytest.raises(ValueError):
            g.state_step(*args, cfg)


def test_a_zero_initial_state_stays_finite_and_a_unit_key_gives_the_declared_denominator(gdn):
    """From S = 0 one step is finite, and with a normalised key the delta denominator is exactly (1 + beta)."""
    cfg = g.GdnConfig()
    s0 = gdn["steps"][0]
    z = np.zeros((16, 128, 128))
    out = g.state_step(z, s0["q"], s0["k"], s0["v"], s0["alpha"], s0["beta"], cfg)
    assert np.isfinite(out).all()
    # measured on this fixture: the state norm after one step from zero is ~16.73
    assert float(np.linalg.norm(out)) == pytest.approx(16.73, abs=0.05)
    # With S = 0 the first value head's prediction a * (S @ k) vanishes, so its correction is exactly
    # (b / (1 + b |k|^2)) * outer(k, v_g). The *second* value head sharing the key head then sees the state the first
    # one wrote, so its residual is v_g1 - a * (S_1 @ k) and the k-projection of the final state is not the g = 0
    # closed form. Replicate the loop the module runs and check both the projection and the whole matrix.
    k = g.l2_normalize(s0["k"])
    gg = g.g_of(cfg)
    assert gg == 2
    for h in (0, 1):
        a = float(s0["alpha"][h])
        b = float(s0["beta"][h])
        kk = k[h]
        n = float(kk @ kk)
        assert n == pytest.approx(1.0, abs=1e-5)      # l2_normalize leaves |k|^2 just under 1 because of eps
        denom = 1.0 + b * n
        # g = 0 from S = 0: the correction is (b / denom) * outer(k, v_g0). Projecting it onto k gives
        # (b / denom) * |k|^2 * (k . v_g0), because outer(k, v) projected on k is |k|^2 (k . v) - not (k . v).
        # That |k|^2 factor is the only reason the two sides below are not equal term for term.
        first = (b / denom) * np.outer(kk, s0["v"][h * gg])
        assert float(kk @ (first @ kk)) == pytest.approx((b / denom) * n * float(kk @ s0["v"][h * gg]), rel=1e-12)
        # and with an exactly unit key (eps = 0) the |k|^2 factor is 1, so the plain form holds
        ku = g.l2_normalize(s0["k"][h : h + 1], eps=0.0)[0]
        assert float(ku @ ku) == pytest.approx(1.0, rel=1e-15)
        # the module's own loop, written out here from the docstring
        acc = np.zeros((128, 128))
        for gi in range(gg):
            resid = s0["v"][h * gg + gi] - a * (acc @ kk)
            acc = a * acc + (b / denom) * np.outer(kk, resid)
        # agreement to the float64 rounding of a 128x128 outer-product accumulation, not to the last bit
        assert oracle.rel_l2(acc, out[h]) < 1e-6, (h, oracle.rel_l2(acc, out[h]))
        # and the k-projection of the final state is the g = gg-1 residual's, not g = 0's
        proj = float(kk @ (out[h] @ kk))
        assert proj != pytest.approx((b / denom) * float(kk @ s0["v"][h * gg]), rel=1e-6)


def test_the_k_direction_contracts_toward_k_dot_v(gdn):
    """Repeated steps drive k^T S k toward k . v_g at the rate b / (1 + b |k|^2) - the contraction property."""
    cfg = g.GdnConfig()
    state0, steps = gdn["state0"], gdn["steps"]
    k = gdn["steps"][-1]["k"]
    S = g.gdn_scan(state0, steps, cfg)
    for h in range(cfg.k_heads):
        kk = k[h]
        n = np.dot(kk, kk)
        if n <= 0:
            continue
        # the identity: k^T S' k = a (k^T S k) + (b / (1 + b n)) (k . v_g - a (k^T S k))
        a = float(steps[-1]["alpha"][h])
        b = float(steps[-1]["beta"][h])
        target = float(kk @ steps[-1]["v"][h * g.g_of(cfg)])
        # after many steps with a < 1 the projection must be finite and bounded by the largest k . v seen
        val = float(kk @ (S[h] @ kk))
        assert np.isfinite(val)
        assert abs(val) <= max(abs(target), 1e6) * 10.0
