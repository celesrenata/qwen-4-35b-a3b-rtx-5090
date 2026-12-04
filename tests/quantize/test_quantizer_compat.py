"""CPU-only module-discovery tests for ModelOpt, GPTQModel and llm-compressor against Qwen4 names.

Run vendored upstream source/rule data against the real Qwen4 BF16 tensor names. Requirements 7.1-7.6.
"""
import json
import pathlib

import pytest

import importlib.util
import sys

_spec = importlib.util.spec_from_file_location(
    "quantizer_compat", pathlib.Path(__file__).resolve().parents[2] / "tools" / "quantize" / "quantizer_compat.py")
qc = importlib.util.module_from_spec(_spec)
sys.modules["quantizer_compat"] = qc
_spec.loader.exec_module(qc)

VERSIONS = qc.MODELOPT_VERSIONS


def test_checkpoint_has_expected_layout():
    cats = qc.modules_by_category()
    assert len(cats["gdn_projections"]) == 30 * 3
    assert len(cats["qsa_projections"]) == 10 * 4
    assert len(cats["hyper_connection"]) == 40 * 2 * 3 + 2
    assert len(cats["routed_experts_fused"]) == 40  # one fused experts module per layer holds both tensors; fused: no per-expert module names
    assert not any(".experts." in n and n.split(".experts.")[1][0].isdigit() for n in qc.load_weight_names())


@pytest.mark.parametrize("version", VERSIONS)
def test_modelopt_module_discovery_gdn(version):
    r = qc.modelopt_module_discovery(version)
    assert r["gdn_projections"] == {"enabled": 90, "disabled": 0}
    assert r["gdn_conv"] == {"enabled": 0, "disabled": 30}
    assert r["gdn_in_proj_ab"] == {"enabled": 0, "disabled": 60}


@pytest.mark.parametrize("version", VERSIONS)
def test_modelopt_module_discovery_qsa(version):
    r = qc.modelopt_module_discovery(version)
    assert r["qsa_projections"] == {"enabled": 40, "disabled": 0}
    # Hazard: the indexer projection is quantized by default and needs an explicit recipe disable.
    assert r["qsa_indexer"] == {"enabled": 10, "disabled": 0}


@pytest.mark.parametrize("version", VERSIONS)
def test_modelopt_module_discovery_hyper_connection(version):
    r = qc.modelopt_module_discovery(version)
    # Hazard: no default exclusion for hyper-connection Linear modules.
    assert r["hyper_connection"]["disabled"] == 0
    assert r["hyper_connection"]["enabled"] == 40 * 2 * 3 + 2


@pytest.mark.parametrize("version", VERSIONS)
def test_modelopt_module_discovery_router_and_heads(version):
    r = qc.modelopt_module_discovery(version)
    assert r["router"] == {"enabled": 0, "disabled": 40}
    assert r["shared_expert_gate"] == {"enabled": 0, "disabled": 40}
    assert r["vision"]["enabled"] == 0 and r["mtp"]["enabled"] == 0
    assert r["ple"]["enabled"] == 3  # hazard: PLE projections are not excluded by default
    assert r["shared_expert"] == {"enabled": 120, "disabled": 0}
    assert not qc.modelopt_weight_quantizer_enabled("lm_head", version)


@pytest.mark.parametrize("version", VERSIONS)
def test_modelopt_fused_experts_detected(version):
    assert qc.modelopt_fused_experts_detects(version, qc.qwen4_experts_stub()) == "_QuantFusedExperts"
    two_d = qc._FusedExpertsStub(num_experts=256, gate_up_proj=qc._Param(2), down_proj=qc._Param(3))
    assert qc.modelopt_fused_experts_detects(version, two_d) is None
    no_count = qc._FusedExpertsStub(gate_up_proj=qc._Param(3), down_proj=qc._Param(3))
    assert qc.modelopt_fused_experts_detects(version, no_count) is None


def test_modelopt_has_no_qwen4_spec_in_0_48_0():
    facts = json.loads((qc.SRC / "modelopt_tree_facts.json").read_text())["paths"]
    assert facts["modelopt/torch/models/qwen4_exp/specs.py"] == {"0.48.0": False, "0.49.0rc1": True}
    assert facts["modelopt/torch/models/qwen3_5_moe/specs.py"]["0.48.0"] is True


def test_gptqmodel_module_tree_covers_checkpoint():
    d = qc.gptqmodel_discovery()
    assert d["gdn_projections"] == {"quantized": 90, "dense": 0, "uncovered": 0}
    assert d["qsa_projections"] == {"quantized": 40, "dense": 0, "uncovered": 0}
    assert d["shared_expert"] == {"quantized": 120, "dense": 0, "uncovered": 0}
    assert d["gdn_conv"]["dense"] == 30 and d["gdn_in_proj_ab"]["dense"] == 60
    assert d["qsa_indexer"]["dense"] == 10
    assert d["router"]["dense"] == 40 and d["shared_expert_gate"]["dense"] == 40
    assert d["hyper_connection"]["dense"] == 40 * 2 * 3
    assert all(v["uncovered"] == 0 for k, v in d.items() if k != "ple"), d


def test_gptqmodel_tree_declares_per_expert_leaves():
    leaves = {(x.block, x.leaf): x.quantized for x in qc.gptqmodel_module_tree()}
    assert leaves[("mlp.experts.#", "gate_proj")] is True
    names = set(leaves)
    assert ("self_attn", "q_proj") in names and ("linear_attn", "in_proj_qkv") in names


def test_llmcompressor_recipe_parsed():
    r = qc.llmcompressor_recipe()
    assert r["targets"] == "Linear" and r["scheme"] == "NVFP4" and r["pipeline"] == "sequential"
    assert len(r["ignore"]) == 3


def test_llmcompressor_discovery_hazards():
    d = qc.llmcompressor_discovery()
    assert d["router"] == {"quantized": 0, "ignored": 40}
    assert d["shared_expert_gate"] == {"quantized": 0, "ignored": 40}
    assert d["gdn_projections"]["quantized"] == 90
    assert d["gdn_in_proj_ab"]["quantized"] == 60  # hazard
    assert d["qsa_indexer"]["quantized"] == 10  # hazard
    assert d["hyper_connection"]["quantized"] == 40 * 2 * 3 + 2  # hazard
    assert d["vision"]["quantized"] == 110 and d["mtp"]["quantized"] == 18  # hazard
    assert d["embedding_head"] == {"quantized": 0, "ignored": 1}  # lm_head


def test_nvfp4_group_size_divisibility():
    div = qc.nvfp4_group_divisibility(16)
    assert all(ok for _, ok in div.values()), div


def test_document_labels_and_pin_recommendation():
    text = qc.render_document()
    for needle in ("unverified", "source-read", "tested", "keep ModelOpt pinned at v0.48.0",
                   "Schur Replay", "0.49.0rc1", "Verdict"):
        assert needle in text
    # Every tested claim in the matrix must name an existing test function.
    src = pathlib.Path(__file__).read_text()
    for _, row in qc.build_matrix():
        for c in row.values():
            if c.label == "tested":
                assert c.evidence in src, c


def test_committed_document_is_current():
    assert qc.DOC.read_text() == qc.render_document()
