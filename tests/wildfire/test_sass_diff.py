"""sass_diff: normalised function identity, host-only-change check, native E2M1 OMMA requirement."""
import copy
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import sass_diff as sd  # noqa: E402

CONTROL = ROOT / "results" / "firstlight" / "sm120" / "sass-audit.json.gz"
CANDIDATE = ROOT / "results" / "wildfire" / "sass-audit-fp4-candidate.json.gz"
OM = "OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X"


def test_normalise_drops_translation_unit_hash():
    a = "_ZN6basalt7prefill3fp443_GLOBAL__N__9e10ffaa_10_moe_fp4_cu_808129d817batch_gemm_kernel"
    b = "_ZN6basalt7prefill3fp443_GLOBAL__N__11223344_10_moe_fp4_cu_9988776617batch_gemm_kernel"
    assert sd.normalise(a) == sd.normalise(b) != a


def _fn(mma=None, reg=100):
    return {"counts": {}, "mma": mma or {}, "ninstr": 5, "reg": reg, "stack": 0, "local": 0, "shared": 0}


def test_diff_reports_changes_missing_and_added():
    c = {"fp4_k": _fn({OM: 32}), "other": _fn()}
    k = copy.deepcopy(c)
    assert sd.check(c, k, min_omma=1)[1] == []
    k["other"]["reg"] = 101
    k["new"] = _fn()
    del k["fp4_k"]
    errs = sd.check(c, k, min_omma=1)[1]
    assert len(errs) == 4 and any("missing" in e for e in errs) and any("added" in e for e in errs) and any("changed" in e for e in errs)


def test_omma_requires_the_e2m1_block_scaled_form():
    assert sd.fp4_omma_functions({"fp4_a": _fn({"HMMA.16816.F32.BF16": 4}), "fp4_b": _fn({OM: 2})}) == {"fp4_b": 2}


def test_control_audit_has_ten_native_fp4_functions():
    assert len(sd.fp4_omma_functions(sd.load(str(CONTROL)))) == 10


@pytest.mark.skipif(not CANDIDATE.exists(), reason="candidate audit not produced")
def test_candidate_device_code_equals_control_and_keeps_native_fp4():
    d, errs = sd.check(sd.load(str(CONTROL)), sd.load(str(CANDIDATE)))
    assert errs == [], d
