"""CPU tests for foxfire_quantize.recipe_runner on a synthetic Qwen4-shaped model (task 9.1)."""
import numpy as np
import pytest
from foxfire_quantize import ledger
from foxfire_quantize import recipe_runner as rr


@pytest.fixture
def model(tmp_path):
    t = rr.make_synthetic_qwen4(num_layers=4)
    return t, rr.write_source(tmp_path / "src", t)


def cfg(tmp_path, source, **kw):
    kw.setdefault("recipe", "rtn_control")
    return rr.RunConfig(source=source, work_dir=tmp_path / "work", ledger_path=tmp_path / "ledger.md", **kw)


def test_rtn_quantizes_experts_and_keeps_router_dense(tmp_path, model):
    t, src = model
    res = rr.run(cfg(tmp_path, src, staging="cpu"))
    layer0 = res.layers[0]
    name = "model.language_model.layers.0.mlp.experts.gate_up_proj"
    assert layer0[name].dtype == np.uint8
    deq = rr.nvfp4_dequantize(layer0[name], layer0[name + "_scale"], layer0[name + "_scale_2"])
    assert np.abs(deq - t[name]).max() < 0.5 * np.abs(t[name]).max()
    router = "model.language_model.layers.0.mlp.gate.weight"
    assert np.array_equal(layer0[router], t[router])


def test_resume_skips_completed_layers_and_detects_corruption(tmp_path, model):
    _, src = model

    def interrupt(layer):
        if layer == 1:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        rr.run(cfg(tmp_path, src), on_layer_done=interrupt)
    res = rr.run(cfg(tmp_path, src))
    assert res.skipped_layers == [0, 1]
    assert res.completed_layers == [2, 3]

    (tmp_path / "work" / "layers" / "layer_0000.npz").write_bytes(b"garbage")
    with pytest.raises(rr.LayerCheckpointCorruptError):
        rr.run(cfg(tmp_path, src))


def test_gguf_refused_when_bf16_exists(tmp_path, model):
    _, src = model
    with pytest.raises(rr.SourceSelectionError, match="BF16 source exists"):
        rr.run(cfg(tmp_path, src, source_kind="gguf"))


def test_radix_expert_copy_is_byte_identical(tmp_path, model):
    t, src = model
    radix_t = rr.make_synthetic_radix_experts(t)
    radix = rr.write_source(tmp_path / "radix", radix_t)
    res = rr.run(cfg(tmp_path, src, radix_experts=radix, staging="cpu"))
    for layer, tensors in res.layers.items():
        for name, ref in radix.load_layer(layer).items():
            assert tensors[name].tobytes() == ref.tobytes() and tensors[name].dtype == ref.dtype
    # non-expert tensors were still quantized
    assert res.layers[0]["model.language_model.layers.0.linear_attn.in_proj_qkv.weight"].dtype == np.uint8


def test_real_path_needs_authorization_then_library(tmp_path, model):
    _, src = model
    c = cfg(tmp_path, src, recipe="modelopt_local_hessian", mode="real")
    with pytest.raises(ledger.AuthorizationRequiredError):
        rr.run(c)
    ledger.record_authorization("gpu:modelopt_local_hessian", "tester", ledger_path=c.ledger_path)
    with pytest.raises(rr.MissingDependencyError):
        rr.run(c)


def test_schur_replay_refuses_routed_experts(tmp_path, model):
    _, src = model
    with pytest.raises(rr.RecipeIncompatibleError):
        rr.run(cfg(tmp_path, src, recipe="gptqmodel_schur_replay"))
