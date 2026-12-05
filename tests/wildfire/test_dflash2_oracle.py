"""dflash2_oracle on tiny random drafters (hand-computed primitives, a brute-force loop for attention and the convolutions, determinism,
stage schema, earliest-divergence reporting, shift scan) and, when the checkpoint is present, on the real weights."""
import json
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_audit as da  # noqa: E402
import dflash2_oracle as do  # noqa: E402

CFG = {"hidden_size": 32, "vocab_size": 20, "num_hidden_layers": 2, "intermediate_size": 16, "num_attention_heads": 4,
       "num_key_value_heads": 2, "head_dim": 8, "sliding_window": 64, "is_causal": True, "rope_theta": 10000.0, "rms_norm_eps": 1e-06,
       "dflash_config": {"block_size": 4, "target_layer_ids": [1, 2], "mask_token_id": 19, "conv_kernel_size": 2, "conv_group_size": 16,
                         "selector_rank": 4, "selector_top_k": 4}}


def tiny(seed=0, cfg=CFG, dtype=np.float32):
    rng = np.random.default_rng(seed)
    t = {}
    for n, s in da.expected_shapes(cfg).items():
        a = rng.standard_normal(s) * (0.3 if "norm" not in n else 0.0)
        if "norm" in n:
            a = 1.0 + 0.1 * rng.standard_normal(s)
        t[n] = a.astype(np.float32)
    embed = rng.standard_normal((cfg["vocab_size"], cfg["hidden_size"])).astype(dtype)
    head = rng.standard_normal((cfg["vocab_size"], cfg["hidden_size"])).astype(dtype)
    return do.Drafter(cfg, t, dtype), embed, head


def run(dr, embed, head, seed=0, rows=6, **kw):
    fx = do.make_fixture(dr.cfg, rows=rows, seed=seed, p0=20)
    S, p = dr.draft(fx["taps"].astype(dr.dt), fx["ctx_pos"], int(fx["anchor"]), embed, head, **kw)
    return fx, S, p


# ---- primitives, by hand ----------------------------------------------------------------------------------------------------
def test_rms_norm_by_hand():
    x = np.array([[3.0, 4.0]], dtype=np.float32)
    out = do.rms_norm(x, np.array([1.0, 2.0], dtype=np.float32), 0.0)
    r = np.sqrt((9 + 16) / 2)
    assert np.allclose(out, [[3 / r, 8 / r]], atol=1e-6)


def test_rope_rotation_by_hand():
    cos, sin = do.rope_tables([1], 4, 10000.0, np.float64)
    out = do.apply_rope(np.array([[[1.0, 0.0, 0.0, 0.0]]]), cos, sin)       # x1 = [1, 0], x2 = [0, 0] (neox halves)
    assert np.allclose(out[0, 0], [np.cos(1.0), 0.0, np.sin(1.0), 0.0])
    out = do.apply_rope(np.array([[[0.0, 1.0, 0.0, 0.0]]]), cos, sin)       # second frequency 10000^(-2/4) = 0.01
    assert np.allclose(out[0, 0], [0.0, np.cos(0.01), 0.0, np.sin(0.01)])
    cos0, sin0 = do.rope_tables([0], 4, 10000.0, np.float64)
    x = np.arange(4.0).reshape(1, 1, 4)
    assert np.array_equal(do.apply_rope(x, cos0, sin0), x)


def test_two_tap_conv_by_hand():
    H, groups = 4, 2
    base = np.zeros((2, 2, H), dtype=np.float64)
    base[:, 0], base[:, 1] = 1.0, 1.0                                        # both taps 1: y_t = x_t + x_{t-1}
    coef = do.conv_coeffs(base, np.zeros((3, 2 * 2 * groups)), 0, 2, groups)
    x = np.arange(12.0).reshape(3, 4)
    y = do.grouped_conv(x, coef, 2, groups)
    assert np.array_equal(y[0], x[0]) and np.array_equal(y[1], x[1] + x[0]) and np.array_equal(y[2], x[2] + x[1])
    # a dynamic coefficient adds to one group's taps only: group 1 tap 1 of side 0 gets +1 (projection layout [side][tap][group])
    proj = np.zeros((3, 8))
    proj[:, 0 * 4 + 1 * 2 + 1] = 1.0                                         # side 0, tap 1, group 1
    y = do.grouped_conv(x, do.conv_coeffs(base, proj, 0, 2, groups), 2, groups)
    assert np.array_equal(y[1, :2], x[1, :2] + x[0, :2]) and np.array_equal(y[1, 2:], x[1, 2:] + 2 * x[0, 2:])
    # side 1 reads its own base and its own slice of the projection
    base[1, 1] = 0.0
    y = do.grouped_conv(x, do.conv_coeffs(base, proj, 1, 2, groups), 2, groups)
    assert np.array_equal(y[1], x[1])


def test_visibility_causal_and_window():
    v = do.visibility([10, 11, 12], [5, 6, 7, 8, 9], window=3)       # keys: context 5..9, then the block's own rows 10..12
    assert v.shape == (3, 8)
    assert v[0].tolist() == [False, False, False, True, True, True, False, False]   # q = 10 sees 8, 9 and itself
    assert v[2].tolist() == [False, False, False, False, False, True, True, True]   # q = 12 sees 10, 11, 12 (9 is 3 away)
    assert do.visibility([10, 11], [5], window=100, causal=True)[0].tolist() == [True, True, False]
    assert do.visibility([10, 11], [5], window=100, causal=False)[0].tolist() == [True, True, True]


# ---- the whole forward ------------------------------------------------------------------------------------------------------
def test_stage_schema_order_and_shapes():
    dr, e, h = tiny()
    _, S, p = run(dr, e, h)
    assert list(S) == do.stage_names(CFG["num_hidden_layers"])
    assert S["fc_out"].shape == (6, 32) and S["l0.q"].shape == (4, 4, 8) and S["final_norm"].shape == (3, 32)
    assert S["topk_ids"].shape == (3, 4) and S["selector_scores"].shape == (3, 4) and len(p) == 3
    assert int(S["first_token"]) == p[0]


def test_deterministic():
    dr, e, h = tiny()
    _, a, pa = run(dr, e, h)
    _, b, pb = run(dr, e, h)
    assert pa == pb and all(np.array_equal(a[k], b[k]) for k in a)


def test_float64_agrees_with_float32():
    dr32, e32, h32 = tiny()
    dr64, e64, h64 = tiny(dtype=np.float64)
    _, a, _ = run(dr32, e32, h32)
    _, b, _ = run(dr64, e64.astype(np.float64), h64.astype(np.float64))
    for k in a:
        if k not in do.ID_STAGES:
            assert do.rel_err(a[k], b[k]) < 1e-4, k


def test_selector_path_by_hand():
    dr, e, h = tiny()
    fx, S, p = run(dr, e, h)
    pred, succ = dr.t["candidate_selector.predecessor_codebook"], dr.t["candidate_selector.successor_codebook"]
    ids, vals = S["topk_ids"], S["topk_vals"]
    prev = int(fx["anchor"])
    for i in range(3):
        sc = [vals[i, j] + float((pred[prev] * S["selector_h"][i]) @ succ[ids[i, j]]) for j in range(4)]
        assert np.allclose(sc, S["selector_scores"][i], atol=1e-5)
        prev = int(ids[i, int(np.argmax(sc))])
        assert p[i] == prev
    logits = S["final_norm"] @ h.T
    assert (np.argsort(-logits, axis=1, kind="stable")[:, :4] == ids).all()


def naive_layer0(dr, embed, S, taps, ctx_pos, kv_prefix=None):
    """Layer 0's attention sublayer by explicit loops over heads, queries and keys, from the stage `l0.attn_conv_in` inputs."""
    H, nh, nkv, hd, B = dr.H, dr.nh, dr.nkv, dr.hd, dr.B
    w = dr.w
    ctx = S["hidden_norm_out"]
    cin = S["l0.attn_conv_in"]
    A = int(ctx_pos[-1]) + 1

    def rn(v, wt):
        return v / np.sqrt((v * v).mean() + dr.eps) * wt

    def rope(vec, pos):
        half = hd // 2
        out = np.empty_like(vec)
        for i in range(half):
            ang = pos / dr.theta ** (2 * i / hd)
            c, s = np.cos(ang), np.sin(ang)
            out[i] = vec[i] * c - vec[i + half] * s
            out[i + half] = vec[i + half] * c + vec[i] * s
        return out

    keys, vals, kpos = [], [], []
    for r in range(len(ctx)):
        kk = (ctx[r] @ w("layers.0.self_attn.k_proj.weight").T).reshape(nkv, hd)
        vv = (ctx[r] @ w("layers.0.self_attn.v_proj.weight").T).reshape(nkv, hd)
        keys.append(np.stack([rope(rn(kk[g], w("layers.0.self_attn.k_norm.weight")), int(ctx_pos[r])) for g in range(nkv)]))
        vals.append(vv)
        kpos.append(int(ctx_pos[r]))
    for r in range(B):
        kk = (cin[r] @ w("layers.0.self_attn.k_proj.weight").T).reshape(nkv, hd)
        vv = (cin[r] @ w("layers.0.self_attn.v_proj.weight").T).reshape(nkv, hd)
        keys.append(np.stack([rope(rn(kk[g], w("layers.0.self_attn.k_norm.weight")), A + r) for g in range(nkv)]))
        vals.append(vv)
        kpos.append(A + r)
    att = np.zeros((B, nh * hd))
    for qi in range(B):
        qq = (cin[qi] @ w("layers.0.self_attn.q_proj.weight").T).reshape(nh, hd)
        for hh in range(nh):
            qv = rope(rn(qq[hh], w("layers.0.self_attn.q_norm.weight")), A + qi)
            g = hh // (nh // nkv)
            idx = [k for k in range(len(kpos)) if kpos[k] <= A + qi and (A + qi) - kpos[k] < dr.window]
            sc = np.array([qv @ keys[k][g] * hd ** -0.5 for k in idx])
            pr = np.exp(sc - sc.max())
            pr /= pr.sum()
            att[qi, hh * hd:(hh + 1) * hd] = sum(pr[j] * vals[k][g] for j, k in enumerate(idx))
    raw = att @ w("layers.0.self_attn.o_proj.weight").T
    proj = S["l0.attn_norm"] @ w("layers.0.attention_conv.kernel_projection.weight").T
    base = w("layers.0.attention_conv.base_kernel")
    out = np.zeros_like(raw)
    gs = dr.group
    for t in range(B):
        for tap in range(dr.k_conv):
            if t - tap < 0:
                continue
            for c in range(H):
                g = c // gs
                coef = base[1, tap, c] + proj[t, 1 * dr.k_conv * dr.groups + tap * dr.groups + g]
                out[t, c] += coef * raw[t - tap, c]
    return out


def test_attention_and_output_conv_match_a_brute_force_loop():
    dr, e, h = tiny(seed=4)
    fx, S, _ = run(dr, e, h, seed=4)
    ref = naive_layer0(dr, e, S, fx["taps"], fx["ctx_pos"])
    assert do.rel_err(S["l0.attn_out"], ref) < 1e-4


def test_window_excludes_far_context_and_includes_near_context():
    cfg = dict(CFG, sliding_window=4)
    dr, e, h = tiny(cfg=cfg)
    fx = do.make_fixture(cfg, rows=8, seed=1, p0=20)

    def go(taps):
        return dr.draft(taps, fx["ctx_pos"], int(fx["anchor"]), e, h)[0]

    base = go(fx["taps"])
    far = fx["taps"].copy()
    far[0] += 10.0                                       # position 20; the block starts at 28: distance >= 8 > window
    near = fx["taps"].copy()
    near[-1] += 10.0                                     # position 27, distance 1 to the anchor
    assert all(np.array_equal(base[k], go(far)[k]) for k in ("l0.attn_out", "l1.attn_out", "final_norm"))
    assert not np.array_equal(base["l0.attn_out"], go(near)["l0.attn_out"])
    # the tap of a context row reaches the drafts only through the stage after `hidden_norm_out`
    assert not np.array_equal(base["fc_out"], go(far)["fc_out"])


def test_draft_kv_prefix_state_is_used_when_inside_the_window():
    dr, e, h = tiny()
    fx = do.make_fixture(CFG, rows=6, seed=2, p0=20)
    a = dr.draft(fx["taps"], fx["ctx_pos"], int(fx["anchor"]), e, h)[0]
    b = dr.draft(fx["taps"], fx["ctx_pos"], int(fx["anchor"]), e, h, kv_prefix=do.kv_prefix_of(fx, CFG["num_hidden_layers"]))[0]
    assert not np.array_equal(a["l0.attn_out"], b["l0.attn_out"])
    assert np.array_equal(a["fc_out"], b["fc_out"]), "the prefix changes attention, not the context projection"


def test_fixture_is_deterministic_and_complete():
    a, b = do.make_fixture(CFG, rows=6, seed=5), do.make_fixture(CFG, rows=6, seed=5)
    assert all(np.array_equal(a[k], b[k]) for k in a)
    assert {"taps", "ctx_pos", "anchor", "history", "block_pos", "mask", "kv_prefix_pos"} <= set(a)
    assert a["mask"].shape == (4, 6 + 4) and a["history"][-1] == a["anchor"]
    assert int(a["block_pos"][0]) == int(a["ctx_pos"][-1]) + 1
    assert not np.array_equal(a["taps"], do.make_fixture(CFG, rows=6, seed=6)["taps"])


def test_fixture_roundtrip(tmp_path):
    fx = do.make_fixture(CFG, rows=6, seed=5)
    do.save_fixture(fx, tmp_path)
    back = do.load_fixture(tmp_path)
    assert all(np.array_equal(fx[k], back[k]) for k in fx)


# ---- earliest divergence ----------------------------------------------------------------------------------------------------
def perturb_from(S, stage, frac=0.05):
    names = list(S)
    out = {}
    hit = False
    for n in names:
        hit = hit or n == stage
        v = np.array(S[n])
        out[n] = (v + frac * np.abs(v).mean() * np.sign(np.sin(np.arange(v.size).reshape(v.shape) + 1.0))) if hit and n not in do.ID_STAGES else v
    return out


@pytest.mark.parametrize("stage", ["fc_out", "l0.attn_conv_in", "l1.ffn_out", "final_norm", "selector_h"])
def test_injected_divergence_is_reported_as_the_earliest_stage(stage):
    dr, e, h = tiny()
    _, S, _ = run(dr, e, h)
    rep = do.compare_stages(S, perturb_from(S, stage), layers=2)
    assert rep["earliest_divergence"] == stage


def test_no_injection_reports_none_and_small_noise_stays_inside_the_tolerance():
    dr, e, h = tiny()
    _, S, _ = run(dr, e, h)
    rep = do.compare_stages(S, dict(S), layers=2)
    assert rep["earliest_divergence"] is None and rep["topk_overlap"] == 1.0
    assert all(r["verdict"] == "ok" for r in rep["stages"])
    tiny_noise = perturb_from(S, "fc_out", frac=1e-4)
    assert do.compare_stages(S, tiny_noise, layers=2)["earliest_divergence"] is None


def test_id_stage_disagreement_and_absent_stage():
    dr, e, h = tiny()
    _, S, _ = run(dr, e, h)
    got = dict(S)
    got["topk_ids"] = S["topk_ids"][:, ::-1].copy()
    assert do.compare_stages(S, got, layers=2)["earliest_divergence"] == "topk_ids"
    del got["l1.q"]
    rep = do.compare_stages(S, got, layers=2)
    assert {r["stage"]: r["verdict"] for r in rep["stages"]}["l1.q"] == "absent"


def test_shift_scan_flags_a_proposal_list_shifted_by_one():
    target = [11, 12, 13, 14, 15, 16, 17, 18]
    proposals = target[1:7]                       # proposal i is the target's row i + 1: the draft is one position ahead
    r = do.shift_scan(proposals, target)
    best = max(r, key=lambda k: r[k]["rate"])
    assert best == 1 and r[1]["rate"] == 1.0 and r[0]["agree"] == 0
    r0 = do.shift_scan(target[:6], target)
    assert max(r0, key=lambda k: r0[k]["rate"]) == 0 and r0[0]["rate"] == 1.0


def test_bf16_round_helper():
    x = np.array([1.0, 1.00390625, 3.14159265], dtype=np.float32)
    r = do.bf16_round(x)
    assert r[0] == 1.0 and r[1] == 1.0 and abs(r[2] - 3.140625) < 1e-6


# ---- the 0014 dump round trip ------------------------------------------------------------------------------------------------
class FakeTables:
    def __init__(self, embed, head):
        self.e, self.h = embed, head

    def embed_rows(self, ids, dtype=np.float32):
        return self.e

    def head(self):
        return self.h


def write_dump(d, dr, tt, fx, defs=None, mutate_stage=None, target_rows=None):
    S, p = dr.draft(fx["taps"], fx["ctx_pos"], int(fx["anchor"]), tt.e, tt.h)
    (d / "stages_engine").mkdir(parents=True)
    for n, v in S.items():
        if mutate_stage and n == mutate_stage[0]:
            v = mutate_stage[1](v)
        np.save(d / "stages_engine" / f"{n}.npy", v)
    np.save(d / "taps_engine.npy", fx["taps"])
    for name, t in (defs or {}).items():
        np.save(d / f"taps_{name}.npy", t)
    (d / "meta.json").write_text(json.dumps({"anchor": int(fx["anchor"]), "anchor_pos": int(fx["block_pos"][0]),
                                             "ctx_positions": fx["ctx_pos"].tolist(), "target_rows": target_rows or [0] * 8}))
    return p


def test_dump_compare_reports_none_for_an_identical_engine_and_the_stage_for_a_perturbed_one(tmp_path):
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    write_dump(tmp_path / "ok", dr, tt, fx)
    assert do.compare_dump(dr, tt, tmp_path / "ok")["earliest_divergence"] is None
    write_dump(tmp_path / "bad", dr, tt, fx, mutate_stage=("l1.attn_out", lambda v: v * 1.2))
    rep = do.compare_dump(dr, tt, tmp_path / "bad")
    assert rep["earliest_divergence"] == "l1.attn_out" and "l1.attn_out" in rep["stages_in_dump"]


def test_dump_with_missing_stages_reports_them_absent_not_passing(tmp_path):
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    write_dump(tmp_path, dr, tt, fx)
    (tmp_path / "stages_engine" / "l0.q.npy").unlink()
    rep = do.compare_dump(dr, tt, tmp_path)
    assert {r["stage"]: r["verdict"] for r in rep["stages"]}["l0.q"] == "absent"
    assert rep["earliest_divergence"] is None


def test_replay_defs_scores_each_candidate_definition_against_the_target_rows(tmp_path):
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    _, p = dr.draft(fx["taps"], fx["ctx_pos"], int(fx["anchor"]), e, h)
    other = (fx["taps"] * 3.0 + 1.0).astype(np.float32)
    write_dump(tmp_path, dr, tt, fx, defs={"stream_mean": other}, target_rows=p + [0])
    res = do.replay_defs(dr, tt, tmp_path)
    assert set(res) == {"engine", "stream_mean", "mixed_rmsnorm"}
    assert res["engine"]["agree"] == 3 and res["engine"]["first_matches"]       # the target rows were set to the engine definition's drafts
    assert res["stream_mean"]["agree"] < 3
    assert res["engine"]["shift_scan"][0]["agree"] == 3


def test_replay_derives_the_rmsnorm_definition_and_attach_target_matches_by_position_and_anchor(tmp_path):
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    p = write_dump(tmp_path, dr, tt, fx)
    meta = json.loads((tmp_path / "meta.json").read_text())
    meta.update(anchor_pos=int(fx["block_pos"][0]), proposals=p)
    del meta["target_rows"]
    (tmp_path / "meta.json").write_text(json.dumps(meta))
    log = tmp_path / "p.jsonl"
    other = {"window": 1, "pos": 999, "anchor": meta["anchor"], "proposals": p, "target_rows": [0] * 4, "sampled": [0] * 4}
    mine = {"window": 2, "pos": meta["anchor_pos"], "anchor": meta["anchor"], "proposals": p + [1], "target_rows": p + [7, 8], "sampled": p + [7, 8]}
    log.write_text(json.dumps(other) + "\n" + json.dumps(mine) + "\n")
    assert do.attach_target(tmp_path, log)
    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["target_rows"] == p + [7, 8] and meta["verified_by_window"] == 2
    res = do.replay_defs(dr, tt, tmp_path)
    assert set(res) == {"engine", "mixed_rmsnorm"} and res["engine"]["agree"] == 3
    log.write_text(json.dumps(other) + "\n")
    assert not do.attach_target(tmp_path, log)


def test_derived_rmsnorm_rows_have_unit_rms():
    t = np.random.default_rng(0).standard_normal((4, 2, 32)).astype(np.float32) * 50
    d = do.derive_defs(t)["mixed_rmsnorm"]
    assert np.allclose(np.sqrt((d.astype(np.float64) ** 2).mean(-1)), 1.0, atol=1e-4)


def test_npy_header_literal_of_patch_0014_is_readable_by_numpy(tmp_path):
    # the bytes dflash2_report_test.cpp asserts npy_header_f32({2, 3}) produces, followed by six floats
    def pad(d):   # to the next multiple of 64 bytes counting the 10-byte prefix and the newline, as NumPy and the engine do
        total = -(-(10 + len(d) + 1) // 64) * 64
        return d + " " * (total - 10 - len(d) - 1) + "\n"
    d = pad("{'descr': '<f4', 'fortran_order': False, 'shape': (2, 3), }")
    blob = b"\x93NUMPY\x01\x00" + len(d).to_bytes(2, "little") + d.encode() + np.arange(1, 7, dtype="<f4").tobytes()
    assert (len(blob) - 24) % 64 == 0
    f = tmp_path / "a.npy"
    f.write_bytes(blob)
    assert np.load(f).tolist() == [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
    d1 = pad("{'descr': '<f4', 'fortran_order': False, 'shape': (5,), }")
    f.write_bytes(b"\x93NUMPY\x01\x00" + len(d1).to_bytes(2, "little") + d1.encode() + np.zeros(5, dtype="<f4").tobytes())
    assert np.load(f).shape == (5,)


# ---- the real weights -------------------------------------------------------------------------------------------------------
REAL = ROOT / "work" / "dflash2" / "model.safetensors"
TARGET = ROOT / "work" / "models" / "radixark-nvfp4" / "model.safetensors.index.json"


@pytest.mark.realweights
@pytest.mark.skipif(not (REAL.is_file() and TARGET.is_file()), reason="work/dflash2 or the target checkpoint absent")
def test_real_checkpoint_forward_is_finite_and_deterministic():
    dr = do.Drafter.from_checkpoint(ROOT / "work" / "dflash2")
    tt = do.TargetTables(TARGET.parent)
    fx = do.make_fixture(dr.cfg, rows=16, seed=0)
    S1, p1 = do.run_forward(dr, tt, fx)
    S2, p2 = do.run_forward(dr, tt, fx)
    assert p1 == p2 and len(p1) == 7 and all(0 <= t < 248320 for t in p1)
    for n, v in S1.items():
        assert np.isfinite(np.asarray(v, dtype=np.float64)).all(), n
        assert np.array_equal(v, S2[n]), n
    assert list(S1) == do.stage_names(5)
# ---- the independent NumPy replay (FOXFIRE G-02) and the verdict that refuses without it -----------------------------------------------------
import f_gates  # noqa: E402
def test_replay_of_a_cell_dump_root_is_complete_and_reports_the_divergence(tmp_path):
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    p = write_dump(tmp_path / "ok" / "call-0", dr, tt, fx, target_rows=None)
    write_dump(tmp_path / "ok" / "call-1", dr, tt, fx, target_rows=p + [0])
    rep = do.replay(dr, tt, [tmp_path / "ok"])
    assert rep["schema"] == do.REPLAY_SCHEMA and rep["status"] == "complete" and rep["earliest_divergence"] is None
    assert [pathlib.Path(c["call"]).name for c in rep["calls"]] == ["call-0", "call-1"] and rep["calls"][1]["defs"]["engine"]["first_matches"]
    write_dump(tmp_path / "bad" / "call-0", dr, tt, fx, mutate_stage=("l0.attn_out", lambda v: v * 1.3))
    assert do.replay(dr, tt, [tmp_path / "bad"])["earliest_divergence"] == "l0.attn_out"
def test_replay_without_a_dump_is_no_evidence_and_an_unreadable_call_is_partial(tmp_path):
    (tmp_path / "empty").mkdir()
    assert do.replay(None, None, [tmp_path / "empty"])["status"] == "no_evidence"
    assert do.main(["replay", "--dump", str(tmp_path / "empty"), "--out", str(tmp_path / "r.json")]) == 1
    assert json.loads((tmp_path / "r.json").read_text())["status"] == "no_evidence"
    dr, e, h = tiny()
    tt = FakeTables(e, h)
    fx = do.make_fixture(CFG, rows=6, seed=3, p0=20)
    write_dump(tmp_path / "d" / "call-0", dr, tt, fx)
    (tmp_path / "d" / "call-1").mkdir()
    (tmp_path / "d" / "call-1" / "meta.json").write_text("{}")
    rep = do.replay(dr, tt, [tmp_path / "d"])
    assert rep["status"] == "partial" and rep["calls"][1]["status"] == "unreadable"
def test_g02_verdict_refuses_before_the_replay_exists(tmp_path):
    pa = {"classification": "sound", "evidence": {"windows": 9}, "counters": {"violations": []}}
    ok = {"want": "bf16", "verdict": "pass"}
    done = {"schema": do.REPLAY_SCHEMA, "status": "complete", "calls": [{}], "earliest_divergence": None}
    for bad in (None, dict(done, status="no_evidence"), dict(done, status="partial"), dict(done, schema="x")):
        with pytest.raises(f_gates.ReplayMissing):
            f_gates.decide_g02(pa, [ok], bad)
    assert f_gates.decide_g02(pa, [ok], done) == ("proceed", [])
    v, why = f_gates.decide_g02(pa, [ok], dict(done, earliest_divergence="l2.q"))
    assert v == "stop" and "l2.q" in why[0]
    (tmp_path / "pa.json").write_text(json.dumps(pa))
    (tmp_path / "r.json").write_text(json.dumps(ok))
    args = ["write-verdict-g02", "--analysis", str(tmp_path / "pa.json"), "--repr", str(tmp_path / "r.json"), "--out", str(tmp_path / "v.json")]
    assert f_gates.main(args) == 5 and not (tmp_path / "v.json").exists()
    assert f_gates.main(args + ["--replay", str(tmp_path / "missing.json")]) == 5
    (tmp_path / "rp.json").write_text(json.dumps(done))
    assert f_gates.main(args + ["--replay", str(tmp_path / "rp.json")]) == 0
    d = json.loads((tmp_path / "v.json").read_text())
    assert d["schema"] == "foxfire-g02-verdict-v1" and d["verdict"] == "proceed" and len(d["evidence_sha256"]) == 3
