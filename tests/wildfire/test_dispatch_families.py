"""dispatch_families.py: the kernel-name mapping (names from the engine source named in docs/FOXFIRE_DISPATCH_PATH_AUDIT.md) and the enumeration of an nsys-schema sqlite."""
import pathlib
import sqlite3
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dispatch_families as df  # noqa: E402
CASES = {
    "void basalt::kernels::native_gu_multi_kernel<40, false, 128>(int*)": ("expert", "integer_dot"),
    "void basalt::kernels::native_down_sub8_kernel<40, false, 32>(int*)": ("expert", "integer_dot"),
    "void basalt::kernels::native_gu_mma_kernel<1>(int*)": ("expert", "tensor_core"),
    "void basalt::kernels::mmvq_iq3s_mma_kernel(int*)": ("expert", "tensor_core"),
    "void qwen4exp::native::route_plan(const float*, int*)": ("expert", "support"),
    "void basalt::kernels::dm_combine_kernel<1>(int*)": ("moe_tail", "device_planned"),
    "void qwen4exp::mid_chain_a3b<4>(int*)": ("gdn_mid_layer", "mid_chain"),
    "void qwen4exp::dec_gdn_rec_seg_split_kernel(int*)": ("gdn_mid_layer", "seg_split_recurrence"),
    "void qwen4exp::dec_gdn_rec_kernel(int*)": ("gdn_mid_layer", "fused_recurrence"),
    "void qwen4exp::gdn_conv_kernel(int*)": ("gdn_mid_layer", "multi_launch_path"),
    "void qwen4exp::dense_tc_pair_kernel<2>(int*)": ("dense", "tensor_core_projection"),
    "void qwen4exp::qsa_dec_kv_post_seg(int*)": ("attention_prelude", "segment_prelude"),
    "void qwen4exp::qsa_dec_kv_post(int*)": ("attention_prelude", "per_token_prelude"),
    "void qwen4exp::qsa_dec_fused_body(int*)": ("attention_prelude", "fused_prelude"),
    "void qwen4exp::q80p_vhead_post(int*)": ("output_head", "screened"),
    "void qwen4exp::q80p_mmvq_kernel(int*)": ("output_head", "exact_mmvq"),
}
@pytest.mark.parametrize("name,want", CASES.items())
def test_names_map_to_their_families(name, want):
    assert df.classify(name) == want
def test_an_unknown_name_is_unmapped():
    assert df.classify("void cub::DeviceScanKernel<int>(int*)") is None
def sqlite_with(tmp, names):
    p = tmp / "t.sqlite"
    con = sqlite3.connect(p)
    con.executescript("create table StringIds(id integer primary key, value text); create table CUPTI_ACTIVITY_KIND_KERNEL(start int, end int, deviceId int, streamId int, demangledName int, shortName int, correlationId int, graphId int);")
    for i, (n, g) in enumerate(names):
        con.execute("insert into StringIds values (?,?)", (i, n))
        con.execute("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,?,?,?,?,?,?)", (i * 10, i * 10 + 5, 0, 7, i, i, i, g))
    con.commit()
    con.close()
    return p
def test_enumerate_and_compare_the_one_to_two_session_change(tmp_path):
    solo = df.enumerate_trace(df.pn.load(str(sqlite_with(tmp_path / "a" if (tmp_path / "a").mkdir() is None else tmp_path, [("void qwen4exp::mid_chain_a3b<4>(int*)", 5), ("void qwen4exp::q80p_vhead_post(int*)", 5), ("void native_gu_multi_kernel<1>(int*)", 5), ("void foo(int*)", 0)]))))
    (tmp_path / "b").mkdir()
    duo = df.enumerate_trace(df.pn.load(str(sqlite_with(tmp_path / "b", [("void qwen4exp::dec_gdn_rec_seg_split_kernel(int*)", 6), ("void qwen4exp::q80p_mmvq_kernel(int*)", 6), ("void native_gu_multi_kernel<1>(int*)", 6)]))))
    assert solo["node_level"] is True and solo["kernels_total"] == 4 and solo["kernels_mapped"] == 3 and solo["unmapped"] == {"foo": 1}
    c = df.compare(solo, duo)
    assert c["only_in_a"] == ["gdn_mid_layer/mid_chain", "output_head/screened"] and c["only_in_b"] == ["gdn_mid_layer/seg_split_recurrence", "output_head/exact_mmvq"]
    assert c["in_both"] == ["expert/integer_dot"]
