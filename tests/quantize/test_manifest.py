"""Sanity tests for foxfire_quantize.manifest (Task 6.1)."""
import pytest
from foxfire_quantize import manifest as m

TENSORS = [
    "model.language_model.layers.0.mlp.gate.weight",
    "model.language_model.layers.0.mlp.experts.0.w",
    "model.language_model.layers.0.ple.ple_embedding.ngram_embedding.w",
    "lm_head.weight",
]
S = m.TensorGroupSpec


def good(**kw):
    groups = [
        S("router", "bf16"), S("routed_experts", "nvfp4", 16, "e4m3"),
        S("ple.ngram_table", "fp8_e4m3", residency="host"), S("output_head", "bf16", kv_format="nvfp4"),
    ]
    return m.PrecisionManifest("R1", "R0", tuple(groups), **kw)


def test_valid_and_roundtrip():
    x = good()
    x.validate(TENSORS)
    j = x.to_json()
    y = m.PrecisionManifest.from_json(j)
    assert y == x and y.to_json() == j


def test_yaml_load():
    y = m.PrecisionManifest.from_yaml(
        "policy: R0\nparent: null\ngroups:\n  router: {format: bf16}\n  gdn: {format: passthrough}\n"
    )
    assert [g.group for g in y.groups] == ["gdn", "router"]


def test_yaml_duplicate_key_rejected():
    with pytest.raises(m.ManifestValidationError):
        m.PrecisionManifest.from_yaml("policy: R0\ngroups:\n  router: {format: bf16}\n  router: {format: bf16}\n")


def test_lists_all_defects():
    bad = m.PrecisionManifest("R9", None, (
        S("router", "nvfp4"), S("router", "bf16"), S("bogus", "bf16"), S("gdn", "zz"),
        S("ple.ngram_table", "bf16", residency="gpu"),
    ), gdn_state_format="bf16")
    d = "\n".join(bad.defects(TENSORS))
    for s in ("R0..R7", "overlapping", "unknown tensor group 'bogus'", "unknown format 'zz'",
              "9.7", "9.6", "not assigned"):
        assert s in d
    with pytest.raises(m.ManifestValidationError) as e:
        bad.validate(TENSORS)
    assert len(e.value.defects) >= 7


def test_bf16_invariant_and_gdn_override():
    x = m.PrecisionManifest("R2", None, (S("router", "nvfp4"),))
    assert any("9.5" in d for d in x.defects())
    ok = m.PrecisionManifest("R2", None, (), gdn_state_format="bf16", gdn_state_qualification_run="run-1")
    assert ok.defects() == []
