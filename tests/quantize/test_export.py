"""CPU tests for foxfire_quantize.export (task 9.4)."""
import json

import numpy as np
import pytest
from foxfire_quantize import export as ex
from foxfire_quantize import recipe_runner as rr
from foxfire_quantize.manifest import PrecisionManifest, TensorGroupSpec, group_of


@pytest.fixture
def tensors():
    src = rr.make_synthetic_qwen4(num_layers=2)
    out = {}
    for layer in range(2):
        out.update(rr.RECIPES["rtn_control"].quantize_layer_synthetic(
            {k: v for k, v in src.items() if f"layers.{layer}." in k}))
    out.update({k: v for k, v in src.items() if ".layers." not in k})
    return out


@pytest.fixture
def manifest(tensors):
    groups = sorted({group_of(re.sub(r"_scale(_2)?$", "", n)) for n in tensors})
    def spec(g):
        if g in ("router", "hyper_connections", "qsa_indexer"):
            return TensorGroupSpec(g, "bf16")
        if g == "ple.ngram_table":
            return TensorGroupSpec(g, "fp8_e4m3", residency="host")
        return TensorGroupSpec(g, "passthrough")
    return PrecisionManifest(policy="R0", parent=None, groups=tuple(spec(g) for g in groups))


import re  # noqa: E402


def do_export(tmp_path, tensors, manifest):
    return ex.export_bundle(tensors, manifest, tmp_path / "bundle", revisions={"source": "abc123"},
                            calibration_identity={"content_hash": "h", "sample_count": 1, "token_count": 2, "seed": 0})


def test_round_trip_reload_and_pending_reports(tmp_path, tensors, manifest):
    b = do_export(tmp_path, tensors, manifest)
    assert b["status"] == "valid", b["reports"]["integrity"]
    assert set(b["pending_reports"]) == set(ex.GPU_DEPENDENT_REPORTS)
    assert b["promotable"] is False  # pending GPU reports
    back = ex.read_safetensors(tmp_path / "bundle" / ex.SAFETENSORS_NAME)
    assert set(back) == set(tensors)
    for n, a in tensors.items():
        assert back[n].dtype == a.dtype and np.array_equal(back[n], a)
    assert (tmp_path / "bundle" / ex.BASALT_PENDING_NAME).exists()


def test_checksums_match_files_on_disk(tmp_path, tensors, manifest):
    do_export(tmp_path, tensors, manifest)
    d = tmp_path / "bundle"
    sums = json.loads((d / ex.CHECKSUMS_NAME).read_text())
    assert ex.SAFETENSORS_NAME in sums
    assert all(ex.sha256_file(d / rel) == h for rel, h in sums.items())


def test_injected_checksum_mismatch_marks_invalid(tmp_path, tensors, manifest):
    do_export(tmp_path, tensors, manifest)
    d = tmp_path / "bundle"
    sums = json.loads((d / ex.CHECKSUMS_NAME).read_text())
    sums[ex.MANIFEST_NAME] = "0" * 64
    (d / ex.CHECKSUMS_NAME).write_text(json.dumps(sums))
    b = ex.verify_bundle(d)
    assert b["status"] == "invalid" and b["promotable"] is False
    assert "checksum" in b["promotion_withheld_reason"]
    assert json.loads((d / ex.BUNDLE_NAME).read_text())["status"] == "invalid"


def test_dtype_mismatch_against_inventory_is_invalid(tmp_path, tensors, manifest):
    do_export(tmp_path, tensors, manifest)
    d = tmp_path / "bundle"
    inv = json.loads((d / ex.INVENTORY_NAME).read_text())
    name = next(iter(inv))
    inv[name]["dtype"] = "F16" if inv[name]["dtype"] != "F16" else "F32"
    (d / ex.INVENTORY_NAME).write_text(json.dumps(inv))
    sums = json.loads((d / ex.CHECKSUMS_NAME).read_text())
    sums[ex.INVENTORY_NAME] = ex.sha256_file(d / ex.INVENTORY_NAME)
    (d / ex.CHECKSUMS_NAME).write_text(json.dumps(sums))
    assert ex.verify_bundle(d)["status"] == "invalid"
