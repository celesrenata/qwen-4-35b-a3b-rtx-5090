"""FEAT-007 step 3: golden vectors of the Four Over Six writer rule, their generator, the host-compiled test of kv_f6.hpp, and the mask semantics."""
import json
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import kv_profiles as kv  # noqa: E402
import f6_golden as g  # noqa: E402

DOC = json.loads(g.JSON_PATH.read_text())


def x_of(v):
    return np.array([int(b, 16) for b in v["x_bits"]], np.uint32).view(np.float32)


def test_committed_files_have_no_drift():
    assert g.main(["check"]) == 0


def test_golden_equals_the_python_reference_rule():
    for v in DOC["vectors"]:
        x = x_of(v)[None]
        codes, sc, _ = kv.quantize_nvfp4_blocks(x, "f6")
        lcodes, lsc, _ = kv.quantize_nvfp4_blocks(x, "legacy")
        assert int(sc[0]) == v["f6_scale"] and [int(c) for c in codes[0]] == v["f6_codes"], v["id"]
        assert int(lsc[0]) == v["legacy_scale"] and [int(c) for c in lcodes[0]] == v["legacy_codes"], v["id"]
        assert v["took_c4"] == (v["f6_scale"] != v["legacy_scale"])


def test_device_arithmetic_emulation_agrees_with_the_reference_on_every_kept_vector():
    xs = np.stack([x_of(v) for v in DOC["vectors"]])
    dev, _ = g.device_f6(xs)
    assert np.array_equal(dev, np.array([v["f6_scale"] for v in DOC["vectors"]], np.uint8))
    assert DOC["excluded_near_ties"] == 0 or DOC["excluded_near_ties"] < 0.01 * DOC["candidates"]


def test_the_set_covers_every_branch_of_the_rule():
    pc = DOC["per_class"]
    assert DOC["took_c4"] > 0 and DOC["took_c4"] < DOC["vectors_total"]
    for cls in ("normal", "one_outlier", "tiny", "huge", "zeros", "tie_c0_exact", "c4_exact"):
        assert pc.get(cls, 0) > 0, cls
    ties = [v for v in DOC["vectors"] if v["class"] == "tie_c0_exact"]
    assert ties and all(not v["took_c4"] for v in ties)              # equal (zero) error: c0 stays
    exact = [v for v in DOC["vectors"] if v["class"] == "c4_exact"]
    assert exact and all(v["took_c4"] for v in exact)                # amax 1: amax/4 = 0.25 is exact, amax/6 is not
    assert all(1 <= v["f6_scale"] <= 126 and 1 <= v["legacy_scale"] <= 126 for v in DOC["vectors"])
    assert all(max(v["f6_codes"]) <= 15 for v in DOC["vectors"])


def test_f6_never_has_a_higher_block_error_than_legacy_on_the_golden_set():
    for v in DOC["vectors"]:
        x = x_of(v)
        out = []
        for rule in ("legacy_scale", "f6_scale"):
            s = np.float32(kv.nf.E4M3[v[rule]])
            c = (np.signbit(np.clip(x / s, -6, 6)).astype(np.uint8) << 3) | kv.nf.e2m1_encode_magnitude(np.abs(np.clip(x / s, -6, 6)))
            dq = kv.nf.E2M1[c].astype(np.float32) * s
            out.append(float(((x.astype(np.float64) - dq) ** 2).sum()))
        assert out[1] <= out[0] + 1e-12, v["id"]


def test_blocks32_use_the_engine_slot_layout():
    for b in DOC["blocks32"][:6]:
        assert len(b["bytes"]) == 18 and len(b["x_bits"]) == 32
        # d = scale_a | scale_b << 8 (little endian), then qs[j] = code[j] | code[j + 16] << 4
        a = [v for v in DOC["vectors"] if v["x_bits"] == b["x_bits"][:16]][0]
        c = [v for v in DOC["vectors"] if v["x_bits"] == b["x_bits"][16:]][0]
        rule = b["rule"]
        assert b["bytes"][0] == a[f"{rule}_scale"] and b["bytes"][1] == c[f"{rule}_scale"]
        assert b["bytes"][2] == (a[f"{rule}_codes"][0] | (c[f"{rule}_codes"][0] << 4))


def test_mask_semantics_k_v_kv_and_default_off():
    assert g.MASKS == {"off": 0, "k": 1, "v": 2, "kv": 3}
    assert [(g.rule_for(m, False), g.rule_for(m, True)) for m in (0, 1, 2, 3)] == [("legacy", "legacy"), ("f6", "legacy"), ("legacy", "f6"), ("f6", "f6")]
    # the kernels select with the same expression: kv_q4.cu `(F6 >> (is_v ? 1 : 0)) & 1`, qsa_dec_fused `a.kv_f6 & 1` / `& 2`
    patch = (ROOT / "patches" / "basalt" / "0010-qwen4exp-four-over-six-kv-writer.patch").read_text()
    assert "(F6 >> (is_v ? 1 : 0)) & 1" in patch and "(a.kv_f6 & 1) != 0" in patch and "(a.kv_f6 & 2) != 0" in patch
    assert 'v == "k" ? 1 : v == "v" ? 2 : v == "kv" ? 3 : -1' in patch


def test_patch_leaves_the_default_path_in_place():
    patch = (ROOT / "patches" / "basalt" / "0010-qwen4exp-four-over-six-kv-writer.patch").read_text()
    # unset env: kv4_f6_mask() == 0 selects the original instantiations; the legacy rule is the branch taken when F6 == 0
    assert "if constexpr (F6 == 0)" in patch and "kv_append_q4_kernel<true><<<grid, 32, 0, cs>>>" in patch
    assert 'e == nullptr || *e == 0 || std::string(e) == "off") return 0' in patch
    # the byte layout is not touched: no change to the readers, the layout types or the pool sizes
    assert "kv_gather_q4" not in "".join(l for l in patch.splitlines() if l.startswith(("+", "-")))


def test_host_compiled_header_test():
    cxx = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    if cxx is None:
        pytest.skip("no host C++ compiler")
    hdr = ROOT / ".f6-host-build"
    hdr.mkdir(exist_ok=True)
    # kv_f6.hpp lives in the patch: extract the added file's text to compile the very header the engine builds
    patch = (ROOT / "patches" / "basalt" / "0010-qwen4exp-four-over-six-kv-writer.patch").read_text()
    start = patch.index("+++ b/include/basalt/kernels/kv_f6.hpp")
    body = []
    for line in patch[start:].splitlines()[2:]:
        if line.startswith("diff --git"):
            break
        if line.startswith("@@"):
            continue
        body.append(line[1:])
    (hdr / "basalt" / "kernels").mkdir(parents=True, exist_ok=True)
    (hdr / "basalt" / "kernels" / "kv_f6.hpp").write_text("\n".join(body) + "\n")
    exe = hdr / "f6_golden_test"
    try:
        subprocess.run([cxx, "-std=c++17", "-O1", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", f"-I{hdr}", f"-I{ROOT / 'tests' / 'engine'}",
                        str(ROOT / "tests" / "engine" / "f6_golden_test.cpp"), "-o", str(exe)], check=True, capture_output=True, text=True)
        out = subprocess.run([str(exe)], capture_output=True, text=True)
        assert out.returncode == 0, out.stdout
        assert " 0 failures" in out.stdout
    finally:
        shutil.rmtree(hdr, ignore_errors=True)
