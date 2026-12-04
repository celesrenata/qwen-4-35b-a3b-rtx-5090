"""sass_compare on small synthetic SASS and res-usage text: identity normalisation, regression flags, missing and added functions."""
import gzip
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import sass_compare as sc  # noqa: E402
def fn(name, instrs):
    lines = [f"\t\tFunction : {name}", "\t.headerflags\t@\"EF_CUDA_SM120\""]
    for i, op in enumerate(instrs):
        lines.append(f"        /*{i * 16:04x}*/                   {op} ;   /* 0x0000000000000000 */")
        lines.append("                                                                                       /* 0x000fc00000000000 */")
    return "\n".join(lines) + "\n"
def res(name, reg, stack, shared, local):
    return f"\tFunction {name}:\n\tREG:{reg} STACK:{stack} SHARED:{shared} LOCAL:{local} CONSTANT[0]:1 TEXTURE:0 SURFACE:0 SAMPLER:0\n"
K13 = "_ZN6basalt7kernels43_GLOBAL__N__61f60edd_10_dec_moe_cu_2433bd8f14dm_vram_kernelILi23ELi8EEEvPKi"
K15 = "_ZN6basalt7kernels43_GLOBAL__N__aaaa1111_10_dec_moe_cu_bbbb2222" + "14dm_vram_kernelILi23ELi8EEEvPKi"
def make(tmp, tag, kernels, resu):
    s, r = tmp / f"s{tag}.txt", tmp / f"r{tag}.txt"
    s.write_text("".join(fn(n, i) for n, i in kernels))
    r.write_text("".join(res(n, *v) for n, v in resu))
    return sc.build_audit(str(s), str(r))
def test_strip_mangled_removes_unit_hashes():
    assert sc.strip_mangled(K13).replace("43_GLOBAL", "") == sc.strip_mangled(K15).replace("43_GLOBAL", "")
    assert sc.strip_mangled("_ZN3cub13_V_300304_SM_1200") == sc.strip_mangled("_ZN3cub13_V_300500_SM_1200")
def test_identity_splits_namespace_kernel_and_template_args():
    i = sc.identity("void basalt::kernels::(anonymous namespace)::dm_vram_kernel<23, 8>(int const*)")
    assert (i["namespace"], i["kernel"], i["template_args"]) == ("basalt::kernels::(anonymous namespace)", "dm_vram_kernel", "23, 8")
def test_code_size_and_audit_fields(tmp_path):
    a = make(tmp_path, "a", [("k1", ["LDG.E R0, [R2]", "OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X R4, R8, R12, R4", "EXIT"])], [("k1", (40, 8, 128, 0))])
    f = a["functions"]["k1"]
    assert f["size"] == 48 and f["ninstr"] == 3 and f["reg"] == 40 and f["stack"] == 8 and f["shared"] == 128
    assert f["mma"] == {"OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X": 1}
def test_same_instantiation_matches_across_unit_hashes_and_flags_regressions(tmp_path):
    ctl = make(tmp_path, "c", [(K13, ["LDG.E R0", "EXIT"])], [(K13, (40, 0, 0, 0))])
    cand = make(tmp_path, "d", [(K15, ["LDG.E R0", "LDL R1", "STL [R2], R1", "EXIT"])], [(K15, (64, 16, 0, 0))])
    cmp = sc.compare(ctl["functions"], cand["functions"])
    assert not cmp["missing_in_candidate"] and not cmp["added_in_candidate"] and cmp["common"] == 1
    (row,) = cmp["rows"].values()
    assert {"reg_increase", "new_spill", "local_mem_instr_changed", "ninstr_changed", "size_changed"} <= set(row["flags"])
    assert row["reg"] == [40, 64] and row["stack"] == [0, 16] and row["LDL"] == [0, 1]
def test_missing_added_and_mma_family_change(tmp_path):
    ctl = make(tmp_path, "e", [("gone", ["HMMA.16816.F32 R0, R4, R8, R0", "EXIT"]), ("kept", ["IMMA.16832.S8.S8 R0, R4, R8, R0", "EXIT"])],
               [("gone", (32, 0, 0, 0)), ("kept", (32, 0, 0, 0))])
    cand = make(tmp_path, "f", [("kept", ["QMMA.16832.F32.E4M3.E4M3 R0, R4, R8, R0", "EXIT"]), ("fresh", ["EXIT"])],
                [("kept", (32, 0, 0, 0)), ("fresh", (8, 0, 0, 0))])
    cmp = sc.compare(ctl["functions"], cand["functions"])
    assert cmp["missing_in_candidate"] == ["gone"] and cmp["added_in_candidate"] == ["fresh"]
    assert "mma_family_count_changed" in cmp["rows"]["kept"]["flags"]
    assert sc.family_counts(ctl["functions"]["kept"]) == {"IMMA": 1} and sc.family_counts(cand["functions"]["kept"]) == {"QMMA": 1}
def test_spotlight_reports_absent_kernels_with_a_reason(tmp_path):
    ctl = make(tmp_path, "g", [("dm_peer_kernel", ["EXIT"])], [("dm_peer_kernel", (64, 0, 0, 0))])
    cmp = sc.compare(ctl["functions"], ctl["functions"])
    sp = sc.spotlight(cmp, ("dm_peer_kernel", "prefill::fp4"))
    assert sp["dm_peer_kernel"]["instances_common"] == 1 and sp["dm_peer_kernel"]["max_reg_delta"] == 0
    assert sp["prefill::fp4"]["instances_common"] == 0 and "absent_reason" in sp["prefill::fp4"]
def test_arch_lists(tmp_path):
    (tmp_path / "e.txt").write_text("ELF file    1: b.1.sm_120.cubin\nELF file    2: b.2.sm_120a.cubin\n")
    (tmp_path / "p.txt").write_text("PTX file    1: b.1.sm_120.ptx\n")
    a = sc.parse_arch_lists(str(tmp_path / "e.txt"), str(tmp_path / "p.txt"))
    assert a == {"cubins": 2, "cubin_arch": {"sm_120": 1, "sm_120a": 1}, "ptx_files": 1, "ptx_arch": {"sm_120": 1}}
def test_committed_comparison_covers_all_spotlight_kernels():
    d = json.loads((ROOT / "results/wildfire/cuda135/sass-compare.json").read_text())
    for pat in sc.SPOTLIGHT:
        e = d["spotlight"][pat]
        assert e["instances_common"] > 0 or e["missing_in_candidate"] or e.get("absent_reason"), pat
    assert d["totals"]["control"]["functions_with_native_e2m1_omma"] == d["totals"]["candidate"]["functions_with_native_e2m1_omma"] == 10
    assert d["control"]["sha256"].startswith("2a4a5a79") and d["candidate"]["sha256"].startswith("86a4db34")
