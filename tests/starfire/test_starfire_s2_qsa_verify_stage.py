"""STARFIRE S2 (#55371): the QSA verify staging-depth model and the FP4-KV applicability finding.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This computes struct sizes and launch shapes out of the engine's own
constants; it is arithmetic on source, not a compiled `sizeof` and not a run. Whether the 83.0 KiB dynamic
shared-memory request is granted on the target device, and what a deeper pipeline costs, are GPU questions and are
BLOCKED pending authorization (results/starfire/manifests/starfire-patches.sha256.json, id S2).

Provenance the tests below pin: upstream sgl-project/sglang PR #55371, merged 87c7111d60cd96885c2df5a4f0b6f7ceefd45c95;
the local candidate is patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch against engine base
a8c99e072946458da9744423202cb2d3795cefa9. #55371 teaches an SM120 backend to read the selected KV straight from the
pool instead of gathering a copy; Basalt already does that, so the upstream change is recorded as NOT APPLICABLE and
the local candidate is a different change to the same kernel.

Run:  pytest tests/starfire/test_starfire_s2_qsa_verify_stage.py -q     (no GPU, no numpy)
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "starfire"))
import foxfire_env  # noqa: E402,F401
import qsa_verify_stage as qs  # noqa: E402

PATCH = ROOT / "patches" / "starfire" / "basalt-sglang" / "0003-qsa-verify-deep-stage.patch"

ARMS = ((1, qs.VNW_ONE, qs.VSTG_ONE), (qs.VRP_WIDE, qs.VNW_WIDE, qs.VSTG_WIDE), (qs.VRP_WIDE, qs.VNW_WIDE, qs.VSTG_ONE))


def test_the_struct_arithmetic_matches_the_source_constants():
    # kc/vc int8 [STG][VT][HD], ks/vs uint16 [STG][VT][NSC], tile __half [VT][VROW], row int [VSPAN]
    assert qs.HD == 256 and qs.VT == 32 and qs.VSPAN == 128 and qs.NSC == 4 and qs.VROW == 264
    assert qs.vsmem_bytes(1) == 34304
    assert qs.vsmem_bytes(4) == 84992
    # the per-stage part scales linearly, the tile and the row index do not: they are shared across stages
    # the struct splits into a part that grows with STG and a shared tail (lines 752-757)
    assert qs.per_stage_bytes() == 2 * 32 * 256 + 2 * 32 * 4 * 2 == 16896
    assert qs.shared_tail_bytes() == 32 * 264 * 2 + 128 * 4 == 17408
    assert qs.per_stage_bytes() + qs.shared_tail_bytes() == qs.vsmem_bytes(1)
    for stg in range(0, 5):
        assert qs.vsmem_bytes(stg) == stg * qs.per_stage_bytes() + qs.shared_tail_bytes()
    # so the shared tail is ONE fp16 tile (K then V, both __half [VT][VROW]) plus the span's int row index
    assert qs.shared_tail_bytes() == qs.VT * qs.VROW * 2 + qs.VSPAN * 4
    assert qs.vsmem_bytes(0) == qs.VT * qs.VROW * 2 + qs.VSPAN * 4
    # 33.5 KiB and 83.0 KiB are the numbers the patch comment and the blocked-GPU record quote
    assert round(qs.vsmem_bytes(1) / 1024, 1) == 33.5
    assert round(qs.vsmem_bytes(4) / 1024, 1) == 83.0


def test_the_opt_in_floor_says_which_arm_asks_for_more_than_48_kib():
    # opt_in_merge returns early at `bytes <= 48 * 1024`, so only the deeper request is an opt-in at all
    assert qs.OPT_IN_FLOOR == 49152
    assert qs.opt_in_requested(34304) is False
    assert qs.opt_in_requested(84992) is True
    assert qs.opt_in_requested(49152) is False          # exactly at the floor is NOT requested
    assert qs.opt_in_requested(49153) is True
    # so the candidate's arm is the only wide arm that changes what the kernel asks the device for
    assert qs.launch_shape(2, False)["opt_in_requested"] is False
    assert qs.launch_shape(2, True)["opt_in_requested"] is True


def test_the_static_assert_holds_for_every_shipped_shape_and_every_arm():
    # line 814: NW >= 2*RP && sizeof(VCombine<RP>) <= sizeof(VSmem<STG>) && STG <= 4
    for name, heads in qs.SHAPES.items():
        g = heads // 2                                  # G = Q4_SHAPE.heads / 2
        for rp, nw, stg in ARMS:
            r = qs.shape_ok(rp, nw, stg, g)
            assert r["ok"], (name, rp, nw, stg, r)
            assert set(r["clauses"]) == {"nw_ge_2rp", "vcombine_fits_vsmem", "stg_le_4"}
    assert qs.report()["static_assert_holds_for_every_shape"] is True
    # and the binding clause is VCombine-fits-VSmem, not the warp count: check it is not vacuous
    assert qs.vcombine_bytes(qs.VRP_WIDE, qs.SHAPES["kFlash"] // 2) <= qs.vsmem_bytes(qs.VSTG_ONE)
    assert qs.vcombine_bytes(qs.VRP_WIDE, qs.SHAPES["kFlash"] // 2) > qs.vsmem_bytes(0)
    # the three shapes differ only in G, so the widest one is kFlash's 12
    assert qs.SHAPES["kFlash"] // 2 == 12 and qs.SHAPES["kMoe"] // 2 == 8 and qs.SHAPES["kA3b"] // 2 == 8


def test_the_launch_arms_and_the_candidate_moves_only_the_wide_one():
    one = qs.launch_shape(1, False)
    wide = qs.launch_shape(2, False)
    deep = qs.launch_shape(2, True)
    assert one["arm"] == "one-row" and one["rp"] == 1 and one["nw"] == 8 and one["stg"] == 4
    assert one["threads"] == 256 and one["opt_in_kind_base"] == 4
    assert wide["arm"] == "wide" and wide["rp"] == 2 and wide["nw"] == 4 and wide["stg"] == 1
    assert wide["threads"] == 128 and wide["opt_in_kind_base"] == 6
    assert deep["arm"] == "wide-deep" and deep["rp"] == 2 and deep["nw"] == 4 and deep["stg"] == 4
    assert deep["opt_in_kind_base"] == 6                # the wide arm keeps KIND 6 + SEG under the flag
    # the flag changes ONLY the wide arm's staging depth
    assert one == qs.launch_shape(1, True)
    assert deep["vsmem_bytes"] == qs.vsmem_bytes(qs.VSTG_ONE)
    assert wide["vsmem_bytes"] == qs.vsmem_bytes(qs.VSTG_WIDE)
    # and the row count is what selects the arm, so the flag cannot reach a one-row call
    for n in (3, 4, 8, 17):
        assert qs.launch_shape(n, False)["arm"] == "wide"
        assert qs.launch_shape(n, True)["arm"] == "wide-deep"


def test_the_upstream_change_is_recorded_as_already_present_in_basalt():
    # #55371 removes a BF16 gather copy. Basalt has none: it stages the pool rows straight in via cp_async.
    assert qs.kv_mode_of(True, True) == 6               # NVFP4 pool
    assert qs.kv_mode_of(False, True) == 5              # Q4_0 pool
    assert qs.kv_mode_of(False, False) == 0             # BF16: no pool set, kv_fp4 is irrelevant
    assert qs.kv_mode_of(True, False) == 0              # kv_fp4 only selects BETWEEN the two quantized pools
    assert qs.kv_mode_of(False, True) == 5 and qs.kv_mode_of(True, True) == 6
    r = qs.report()
    assert "NOT APPLICABLE" in r["upstream_applicability"]
    assert "page_table != nullptr" in r["upstream_applicability"]
    assert "no BF16 gather copy to remove" in r["upstream_applicability"]
    doc = qs.__doc__
    assert "#55371" in doc and "87c7111d60cd96885c2df5a4f0b6f7ceefd45c95" in doc
    assert "qsa_fp4_sparse_decode.py" in doc            # the 270-line file #55371 adds
    assert "_sm120_fp4_sparse_decode" in doc            # its Python gate
    assert "FINDING, recorded rather than patched" in doc


def test_the_report_is_a_model_and_says_what_it_cannot_show():
    r = qs.report()
    assert r["class"] == "model-not-measurement"
    assert r["timing"] is None
    assert "BLOCKED pending GPU authorization" in r["measured_scope"]
    for word in ("cudaFuncSetAttribute", "device property", "RadixArk checkpoint"):
        assert word in r["unverified"] or word in r["measured_scope"], word
    assert "not from a compiled sizeof" in r["unverified"]
    assert r["toggle"].startswith("--exp qsa_verify_deep_stage")
    assert "default 0, off" in r["toggle"]
    assert r["engine_base"] == "a8c99e072946458da9744423202cb2d3795cefa9"
    assert r["vsmsp"] == {"VSmem<1>": 34304, "VSmem<4>": 84992}
    assert r["opt_in_requested"] == {1: False, 4: True}


def test_the_local_patch_exists_and_records_the_namespace_root_cause():
    assert PATCH.is_file(), PATCH
    text = PATCH.read_text()
    # the gate reads the same convention as the rest of the engine
    assert 'basalt::core::exp_flag("qsa_verify_deep_stage", 0)' in text
    assert "default 0, off" in text
    # the include lives in the .cu harness, and the patch says why
    assert '#include "basalt/core/diag.hpp"' in text
    assert "src/models/qwen4exp/kernels/qsa_dec_attn.cu" in text
    assert "src/models/qwen4exp/kernels/qsa_dec_attn_body.inc" in text
    assert "included twice" in text
    assert "namespace basalt::kernels" in text
    assert 'must be a' in text and 'class or namespace name' in text
    # the flag-off path is the pristine arm, verbatim: the new branch is an `else if` ahead of it
    assert "+    } else if (qsa_verify_deep_stage()) {" in text
    assert " verify_attn<VRP_WIDE, VNW_WIDE, VSTG_WIDE, SEG>" in text
    # the deep arm is the one-row depth applied to the wide shape, same KIND
    assert "+        constexpr auto k = verify_attn<VRP_WIDE, VNW_WIDE, VSTG_ONE, SEG>;" in text
    assert "+        opt_in_merge<6 + SEG>(k, bytes);" in text
    assert "+        launch_pdl(k, grid, dim3(32 * VNW_WIDE), bytes, st, a);" in text
    # only additions: no pristine line is deleted anywhere in the patch
    for line in text.splitlines():
        assert not line.startswith("-") or line.startswith("--- "), line
