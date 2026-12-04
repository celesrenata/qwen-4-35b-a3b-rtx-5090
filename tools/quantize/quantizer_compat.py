"""CPU-only quantizer compatibility analysis for Qwen4-35B-A3B (task 8.1, requirements 7.1-7.6).

Nothing here imports torch, ModelOpt, GPTQModel or llm-compressor. The upstream files that decide
module selection are vendored verbatim under ``recon/raw/quantizer_src/`` (provenance in each file
header or in ``SOURCES``). Each analysis runs that real upstream rule data or function source against
the real Qwen4 BF16 module names from ``recon/raw/Qwen_Qwen4-35B-A3B/model.safetensors.index.json``.

Evidence labels used in the generated document:
  tested      a CPU test in tests/quantize/test_quantizer_compat.py executes or parses vendored upstream
              source against the real Qwen4 names or config and passes.
  source-read upstream file or changelog was read at a pinned ref but nothing was executed against Qwen4.
  unverified  no test and no source evidence; treated as unknown.

Regenerate the document with: python tools/quantize/quantizer_compat.py
"""
from __future__ import annotations

import ast
import fnmatch
import json
import pathlib
import re
import textwrap
from dataclasses import dataclass

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "recon" / "raw" / "quantizer_src"
CKPT = ROOT / "recon" / "raw" / "Qwen_Qwen4-35B-A3B"
DOC = ROOT / "docs" / "QUANTIZER_COMPATIBILITY.md"

MODELOPT_VERSIONS = ("0.48.0", "0.49.0rc1")
SOURCES = {
    "ModelOpt 0.48.0": "NVIDIA/Model-Optimizer tag 0.48.0 = e2f328a19de789e73b91aca2908042388cf6d496",
    "ModelOpt 0.49.0rc1": "NVIDIA/Model-Optimizer tag 0.49.0rc1 = 4d6566483885fe75781adc3a2026a6d4d5136c2a",
    "GPTQModel": "ModelCloud/GPTQModel 1c34e2fbbf75739a19fb7921544370897431c0ff (pinned in pins/PINS.md; release v7.14.0 is 3c0a9236)",
    "llm-compressor": "vllm-project/llm-compressor 258560ba1a598d9e2bb6f6dcaedd46adea8b6d4c (pinned in pins/PINS.md; release 0.15.0)",
}

# ---------------------------------------------------------------- Qwen4 names

CATEGORIES = (
    "routed_experts_fused", "shared_expert", "router", "shared_expert_gate",
    "gdn_projections", "gdn_conv", "gdn_in_proj_ab", "qsa_projections", "qsa_indexer",
    "hyper_connection", "ple", "embedding_head", "vision", "mtp",
)


def load_weight_names() -> list[str]:
    index = json.loads((CKPT / "model.safetensors.index.json").read_text())
    return sorted(index["weight_map"])


def load_text_config() -> dict:
    return json.loads((CKPT / "config.json").read_text())["text_config"]


def categorize(name: str) -> str | None:
    """Category for a checkpoint tensor name, or None for norms, scalars and tables."""
    n = name
    if n.startswith("mtp."):
        return "mtp" if n.endswith(".weight") and "norm" not in n else None
    if n.startswith("model.visual."):
        return "vision" if re.search(r"(attn\.(proj|qkv)|linear_fc[12])\.weight$", n) else None
    if n == "lm_head.weight":
        return "embedding_head"
    if "hyper_connection" in n:
        return "hyper_connection" if n.endswith(".weight") and "hc_norm" not in n else None
    if ".ple." in n:
        return "ple" if n.endswith(".weight") and "norm" not in n and "ngram_embedding" not in n else None
    if re.search(r"\.mlp\.experts\.(gate_up_proj|down_proj)$", n):
        return "routed_experts_fused"
    if ".mlp.shared_expert_gate." in n:
        return "shared_expert_gate"
    if re.search(r"\.mlp\.gate\.weight$", n):
        return "router"
    if ".mlp.shared_expert." in n:
        return "shared_expert"
    if ".self_attn.indexer." in n:
        return "qsa_indexer" if "index_qk_proj" in n else None
    if ".self_attn." in n:
        return "qsa_projections" if re.search(r"\.(q|k|v|o)_proj\.weight$", n) else None
    if ".linear_attn." in n:
        if ".conv1d." in n:
            return "gdn_conv"
        if re.search(r"\.in_proj_[ab]\.weight$", n):
            return "gdn_in_proj_ab"
        if re.search(r"\.(in_proj_qkv|in_proj_z|out_proj)\.weight$", n):
            return "gdn_projections"
    return None


def module_of(name: str) -> str:
    """Module path of a parameter name (strip the trailing parameter name)."""
    return name.rsplit(".", 1)[0]


def modules_by_category() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {c: [] for c in CATEGORIES}
    for n in load_weight_names():
        c = categorize(n)
        if c:
            out[c].append(module_of(n))
    return {c: sorted(set(v)) for c, v in out.items()}


# --------------------------------------------------------------------- ModelOpt

def _load_quant_entries(path: pathlib.Path) -> list[dict]:
    """Quantizer entries from a ModelOpt units YAML (comment-only header, then a list)."""
    return yaml.safe_load(path.read_text())


def modelopt_default_disabled(version: str) -> list[dict]:
    return _load_quant_entries(SRC / f"modelopt_{version}_default_disabled_quantizers.yaml")


def modelopt_weight_quantizer_enabled(module: str, version: str) -> bool:
    """Replay the ``nvfp4_w4a4_weight_local_hessian`` preset order for one module's weight quantizer.

    Order (preset file): disable all, enable ``*weight_quantizer``, then the default disabled list.
    Later entries win. Entries with ``parent_class`` depend on module type and are skipped, which is
    correct for nn.Linear modules.
    """
    qname = f"{module}.weight_quantizer"
    enabled = False
    entries = [{"quantizer_name": "*weight_quantizer", "enable": True}] + modelopt_default_disabled(version)
    for e in entries:
        if "parent_class" in e:
            continue
        if fnmatch.fnmatchcase(qname, e["quantizer_name"]):
            enabled = e.get("enable", True)
    return enabled


def modelopt_module_discovery(version: str) -> dict[str, dict[str, int]]:
    """Per category: count of Linear-like modules whose weight quantizer stays enabled vs disabled."""
    result: dict[str, dict[str, int]] = {}
    for cat, mods in modules_by_category().items():
        if cat == "routed_experts_fused":
            continue
        on = sum(modelopt_weight_quantizer_enabled(m, version) for m in mods)
        result[cat] = {"enabled": on, "disabled": len(mods) - on}
    return result


class _Param:
    def __init__(self, ndim: int):
        self._ndim = ndim

    def dim(self) -> int:
        return self._ndim


class _NN:
    Parameter = _Param


class _Marker:
    pass


class _FusedExpertsStub:
    def __init__(self, **attrs):
        self.__dict__.update(attrs)


def modelopt_fused_experts_detects(version: str, module) -> object:
    """Execute the vendored upstream detection function on a stand-in module object."""
    path = SRC / f"modelopt_{version}_fused_experts_wrapper_class.py"
    tree = ast.parse(path.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef))
    ns = {"nn": _NN, "Tensor": _Param, "_QuantFusedExperts": "_QuantFusedExperts",
          "_QuantNonGatedFusedExperts": "_QuantNonGatedFusedExperts"}
    exec(compile(ast.Module([fn], []), str(path), "exec"), ns)  # noqa: S102 - vendored, verified source
    return ns[fn.name](module)


def qwen4_experts_stub() -> _FusedExpertsStub:
    """Stand-in shaped from the checkpoint: 3-D fused ``gate_up_proj`` and ``down_proj`` plus ``num_experts``.

    The three-dimensional layout is the checkpoint fact (names ``mlp.experts.gate_up_proj`` and
    ``mlp.experts.down_proj`` have no per-expert index). That the transformers ``qwen4_moe`` modeling
    class exposes ``num_experts`` and keeps the tensors as 3-D parameters is NOT tested.
    """
    cfg = load_text_config()
    return _FusedExpertsStub(num_experts=cfg["num_experts"], gate_up_proj=_Param(3), down_proj=_Param(3))


# --------------------------------------------------------------------- GPTQModel

@dataclass
class GptqLeaf:
    block: str
    leaf: str
    quantized: bool


def gptqmodel_module_tree() -> list[GptqLeaf]:
    """Parse ``Qwen4ExpQModel.module_tree`` with ast and flatten it to leaves (``:!`` means kept dense)."""
    tree = ast.parse((SRC / "gptqmodel_qwen4_exp.py").read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Qwen4ExpQModel")
    assign = next(n for n in cls.body if isinstance(n, ast.Assign) and n.targets[0].id == "module_tree")
    mt = ast.literal_eval(assign.value)
    layer_spec = mt[-1]
    leaves: list[GptqLeaf] = []

    def flags(spec: str) -> tuple[str, bool]:
        name, *rest = spec.split(":")
        return name, "!" not in rest

    def walk(prefix: str, node):
        if isinstance(node, dict):
            for key, val in node.items():
                kname, kq = flags(key)
                if key.endswith(":!") or not isinstance(val, (dict, tuple)):
                    leaves.append(GptqLeaf(prefix, kname, kq))
                    continue
                walk(f"{prefix}.{kname}" if prefix else kname, val)
        else:  # tuple of leaf specs
            for spec in node:
                n, q = flags(spec)
                leaves.append(GptqLeaf(prefix, n, q))

    walk("", layer_spec)
    return leaves


def gptqmodel_decision(name: str) -> str:
    """'quantized', 'dense' or 'uncovered' for one per-layer checkpoint tensor name under GPTQModel."""
    m = re.match(r"model\.language_model\.layers\.\d+\.(.*)\.weight$", name)
    if not m:
        return "uncovered"
    rel = m.group(1)
    rel_generic = re.sub(r"\.experts\.\d+\.", ".experts.#.", rel)
    for leaf in gptqmodel_module_tree():
        # ``"gate": ("gate:!",)`` names the module ``mlp.gate`` itself, so a leaf equal to the last
        # path component of its block refers to the block (interpretation, noted in the document).
        if leaf.block.rsplit(".", 1)[-1] == leaf.leaf:
            full = leaf.block
        else:
            full = f"{leaf.block}.{leaf.leaf}" if leaf.block else leaf.leaf
        if rel_generic == full or rel_generic.startswith(full + "."):
            return "quantized" if leaf.quantized else "dense"
    return "uncovered"


def gptqmodel_discovery() -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for n in load_weight_names():
        if not n.startswith("model.language_model.layers.") or not n.endswith(".weight"):
            continue
        c = categorize(n)
        if c is None:
            continue
        d = out.setdefault(c, {"quantized": 0, "dense": 0, "uncovered": 0})
        d[gptqmodel_decision(n)] += 1
    return out


def nvfp4_group_divisibility(group: int = 16) -> dict[str, tuple[int, bool]]:
    """in_features of each quantized Linear family from config.json and whether it divides by ``group``."""
    t = load_text_config()
    h = t["hidden_size"]
    fams = {
        "q_proj/k_proj/v_proj (in)": h,
        "o_proj (in)": t["num_attention_heads"] * t["head_dim"],
        "gdn in_proj_qkv/in_proj_z (in)": h,
        "gdn out_proj (in)": t["linear_num_value_heads"] * t["linear_value_head_dim"],
        "expert/shared gate_proj+up_proj (in)": h,
        "expert/shared down_proj (in)": t["moe_intermediate_size"],
        "shared down_proj (in)": t["shared_expert_intermediate_size"],
    }
    return {k: (v, v % group == 0) for k, v in fams.items()}


# ---------------------------------------------------------------- llm-compressor

def llmcompressor_recipe() -> dict:
    """Targets, scheme and ignore patterns parsed from the vendored Qwen3.8-Flash-Next example."""
    text = (SRC / "llmcompressor_qwen38_flash_next_nvfp4.md").read_text()
    block = re.search(r"QuantizationModifier\((.*?)\n\)", text, re.S).group(1)
    return {
        "targets": re.search(r'targets="([^"]+)"', block).group(1),
        "scheme": re.search(r'scheme="([^"]+)"', block).group(1),
        "ignore": re.findall(r'"(re:[^"]+)"', block),
        "pipeline": re.search(r'pipeline="([^"]+)"', text).group(1),
    }


def llmcompressor_discovery() -> dict[str, dict[str, int]]:
    """nn.Linear-like modules (every ``.weight`` module except conv, norm, embedding) targeted by the recipe.

    ``targets="Linear"`` plus the ``ignore`` regexes (matched with ``re.match`` on the module path, as
    compressed-tensors does) decide the set. Fused 3-D experts are not nn.Linear and are reported
    separately by the document.
    """
    recipe = llmcompressor_recipe()
    patterns = [re.compile(p[3:]) for p in recipe["ignore"]]
    out: dict[str, dict[str, int]] = {}
    for cat, mods in modules_by_category().items():
        if cat in ("routed_experts_fused", "gdn_conv"):
            continue
        quant = sum(not any(p.match(m) for p in patterns) for m in mods)
        out[cat] = {"quantized": quant, "ignored": len(mods) - quant}
    return out


# ------------------------------------------------------------------- the document

@dataclass
class Claim:
    text: str
    label: str  # tested | source-read | unverified
    evidence: str = ""


def _c(label, text, evidence=""):
    return Claim(text, label, evidence)


def build_matrix() -> list[tuple[str, dict[str, Claim]]]:
    T = "tested"
    S = "source-read"
    U = "unverified"
    cols = ("ModelOpt 0.48.0 (pinned)", "ModelOpt 0.49.0rc1 (latest)", "GPTQModel", "llm-compressor")
    rows = [
        ("Qwen4 model type recognized", [
            _c(U, "No `qwen4_moe` spec in tag. A `qwen3_5_moe` spec exists, nothing for `qwen4_moe`", "test_modelopt_has_no_qwen4_spec_in_0_48_0"),
            _c(S, "`models/qwen4_exp` spec and QSA indexer plugin exist (needs transformers >= 5.16). The checkpoint model_type is `qwen4_moe`, so applicability is unknown", "modelopt_tree_facts.json"),
            _c(S, "`Qwen4TextQModel` aliases `qwen4_moe` and `qwen4_moe_text`; reads `qwen4_exp` ports", "gptqmodel_qwen4_exp.py"),
            _c(U, "Only a Qwen3.8-Flash-Next (`qwen4_exp`) example. No `qwen4_moe` statement", ""),
        ]),
        ("Per-expert modules (routed experts)", [
            _c(T, "Fused 3-D `gate_up_proj` + `down_proj` with `num_experts` is detected (stand-in module shaped from the checkpoint). The real `qwen4_moe` modeling class is unverified", "test_modelopt_fused_experts_detected"),
            _c(T, "Same detection; the 0.49.0rc1 function is gated-only (non-gated variant dropped), which does not affect Qwen4", "test_modelopt_fused_experts_detected"),
            _c(S, "Module tree lists `experts.#.{gate_proj,up_proj,down_proj}` per expert. The checkpoint stores fused tensors, so the unpack path is unverified", "gptqmodel_qwen4_exp.py"),
            _c(U, "Linearize helper (`FusedExpertsProtocol`) exists generically. Not shown to cover `qwen4_moe` experts", ""),
        ]),
        ("GDN (`linear_attn`)", [
            _c(T, "`in_proj_qkv`/`in_proj_z`/`out_proj` get a weight quantizer. `conv1d`, `in_proj_a`, `in_proj_b` are disabled by default", "test_modelopt_module_discovery_gdn"),
            _c(T, "Same default list as 0.48.0", "test_modelopt_module_discovery_gdn"),
            _c(T, "`in_proj_qkv`/`in_proj_z`/`out_proj` quantized; `conv1d`, `in_proj_a`/`in_proj_b`, `norm` dense", "test_gptqmodel_module_tree_covers_checkpoint"),
            _c(T, "`targets=Linear` catches `in_proj_qkv`, `in_proj_z`, `out_proj` AND `in_proj_a`/`in_proj_b`. Only the router and shared-expert gate are in the example's ignore list", "test_llmcompressor_discovery_hazards"),
        ]),
        ("QSA (`self_attn`) and indexer", [
            _c(T, "`q/k/v/o_proj` get a weight quantizer. `indexer.index_qk_proj` is NOT disabled by default (hazard, needs an explicit disable)", "test_modelopt_module_discovery_qsa"),
            _c(T, "Same default list. Dedicated `indexer_q_nvfp4` / `indexer_k_nvfp4` units exist; QSA indexer fast path added for `qwen4_exp`", "test_modelopt_module_discovery_qsa"),
            _c(T, "`q/k/v/o_proj` quantized; `indexer.index_qk_proj`, indexer norms, `q_norm`, `k_norm` dense", "test_gptqmodel_module_tree_covers_checkpoint"),
            _c(T, "`q/k/v/o_proj` AND `indexer.index_qk_proj` targeted (indexer not in the ignore list)", "test_llmcompressor_discovery_hazards"),
        ]),
        ("Hyper-connections", [
            _c(T, "`attn_/mlp_hyper_connection.{block_inject_weight,input_mix_weight_up,input_mix_weight_down}` and the final mixer match `*weight_quantizer` and are NOT disabled (hazard). Needs an explicit recipe exclusion", "test_modelopt_module_discovery_hyper_connection"),
            _c(T, "Same: not disabled by default", "test_modelopt_module_discovery_hyper_connection"),
            _c(T, "Declared `:!` (dense) for `attn_hyper_connection` and `mlp_hyper_connection`", "test_gptqmodel_module_tree_covers_checkpoint"),
            _c(T, "Targeted by `Linear` (not ignored). Needs an explicit ignore pattern", "test_llmcompressor_discovery_hazards"),
        ]),
        ("Router, shared-expert gate, `lm_head`, vision, MTP", [
            _c(T, "`mlp.gate`, `shared_expert_gate`, `lm_head`, `visual`, `mtp` disabled by default", "test_modelopt_module_discovery_router_and_heads"),
            _c(T, "Same", "test_modelopt_module_discovery_router_and_heads"),
            _c(T, "Router and shared-expert gate dense. MTP is declared out of model via `out_of_model_tensors` (source-read, not tested)", "test_gptqmodel_module_tree_covers_checkpoint"),
            _c(T, "Router, shared-expert gate and `lm_head` ignored. Vision (110) and MTP (18) Linear modules are targeted (hazard, the example does not address them)", "test_llmcompressor_discovery_hazards"),
        ]),
        ("NVFP4 W4A4", [
            _c(S, "Preset `nvfp4_w4a4_weight_local_hessian` and `nvfp4`. RadixArk was produced with 0.48.0 per its metadata (checkpoint self-declaration)", "modelopt_tree_facts.json"),
            _c(S, "Same presets present", "modelopt_tree_facts.json"),
            _c(S, "Weight-only NVFP4 (W4A16). Activations keep the model dtype, so W4A4 is not offered", "gptqmodel_nvfp4.md"),
            _c(S, "`scheme=NVFP4` in the example (weights and activations per the scheme; not tested here)", "llmcompressor example"),
        ]),
        ("FP8", [
            _c(S, "Preset `fp8` present", "modelopt_tree_facts.json"),
            _c(S, "Preset `fp8` present", "modelopt_tree_facts.json"),
            _c(U, "FP8 weight-only docs exist (`docs/fp8-*.md`). Qwen4 not addressed", ""),
            _c(U, "FP8 schemes exist upstream. Qwen4 not addressed", ""),
        ]),
        ("MXFP8", [
            _c(S, "Preset `mxfp8` present", "modelopt_tree_facts.json"),
            _c(S, "Preset `mxfp8` present", "modelopt_tree_facts.json"),
            _c(U, "No MXFP8 weight format found in `docs/nvfp4.md`; unverified", ""),
            _c(U, "Not examined for this task", ""),
        ]),
        ("Local-Hessian or equivalent calibration", [
            _c(S, "`algorithm.method: local_hessian` (preset `nvfp4_w4a4_weight_local_hessian`)", "preset in 0.48.0 tree"),
            _c(S, "`local_hessian` plus `hessian_input_dtype`; GPTQ now covers fused MoE experts with per-expert Hessians (changelog)", "modelopt_changelog extract"),
            _c(S, "GPTQ Hessian (X^T X) with Schur Replay block-scale selector", "gptqmodel_nvfp4.md"),
            _c(U, "GPTQ modifier exists; NVFP4 calibration here is activation-statistics only (example). Hessian path for Qwen4 not examined", ""),
        ]),
        ("Layerwise calibration", [
            _c(S, "`layerwise.*` config, `layerwise.export_dir`, `calib_mutates_weights`, `get_qdq_activations_from_prev_layer` (changelog and `layerwise_calib.py`)", "modelopt_changelog extract"),
            _c(S, "Same, plus layerwise GPTQ batch auto-sizing", "modelopt_changelog extract"),
            _c(S, "Layer-by-layer processing documented in the base class; Qwen4 not run", "gptqmodel_qwen4.md"),
            _c(S, "`pipeline=\"sequential\"` in the example (sequential onloading, CPU/disk offload). fx tracing of Qwen4 GDN/QSA/HC is unverified", "llmcompressor example"),
        ]),
        ("Memory management", [
            _c(S, "Layerwise checkpoint dir with resume, CPU/offloaded placement for FP8/NVFP4 export", "modelopt_changelog extract"),
            _c(S, "Adds expert-parallel PTQ, FSDP2 paths, no-gather export", "modelopt_changelog extract"),
            _c(U, "Hessian per layer held on device; no Qwen4 figure", ""),
            _c(S, "Sequential onloading keeps one layer on GPU; GPTQ Hessians add auxiliary memory (`docs/guides/memory.md`)", "llmcompressor docs"),
        ]),
    ]
    return [(name, dict(zip(cols, claims))) for name, claims in rows]


def _cell(c: Claim) -> str:
    return f"**{c.label}**: {c.text}"


def render_document() -> str:
    cols = ("ModelOpt 0.48.0 (pinned)", "ModelOpt 0.49.0rc1 (latest)", "GPTQModel", "llm-compressor")
    matrix = build_matrix()
    mo48 = modelopt_module_discovery("0.48.0")
    mo49 = modelopt_module_discovery("0.49.0rc1")
    gptq = gptqmodel_discovery()
    llmc = llmcompressor_discovery()
    llmc_recipe = llmcompressor_recipe()
    div = nvfp4_group_divisibility()
    cats = modules_by_category()

    L: list[str] = []
    a = L.append
    a("# Quantizer compatibility for Qwen4-35B-A3B")
    a("")
    a("Generated by `python tools/quantize/quantizer_compat.py` from the tests in `tests/quantize/test_quantizer_compat.py`. CPU only: no torch, no ModelOpt, no GPTQModel, no llm-compressor were installed or run.")
    a("")
    a("## How to read this document")
    a("")
    a("- **tested**: a CPU test executes or parses vendored upstream source (`recon/raw/quantizer_src/`) against the real Qwen4 BF16 tensor names in `recon/raw/Qwen_Qwen4-35B-A3B/model.safetensors.index.json` or its `config.json`. The test name is in the Evidence column of the section tables.")
    a("- **source-read**: the upstream file or changelog was read at the pinned ref. Nothing was run against Qwen4. For Qwen4 this counts as unverified.")
    a("- **unverified**: no evidence collected. Do not rely on it.")
    a("")
    a("Nothing here was run on a GPU or on the real 105 GB checkpoint. No quantization quality or memory number is claimed.")
    a("")
    a("## Refs examined")
    a("")
    for k, v in SOURCES.items():
        a(f"- {k}: {v}")
    a("- PyPI `nvidia-modelopt`: latest stable is 0.48.0; latest prerelease is 0.49.0rc0 on PyPI, 0.49.0rc1 as a GitHub release (2026-12-01). Captured 2026-12-04.")
    a("")
    a("## Qwen4 module naming used by the tests")
    a("")
    a("Names come from the BF16 index (1466 tensors, 40 layers: 30 GDN `linear_attn`, 10 QSA `self_attn`). The routed experts are **fused 3-D tensors** (`mlp.experts.gate_up_proj`, `mlp.experts.down_proj`), not per-expert modules. Module counts per category:")
    a("")
    a("| Category | Modules |")
    a("|---|---|")
    for c in CATEGORIES:
        a(f"| {c} | {len(cats[c])} |")
    a("")
    a("## Capability matrix (requirements 7.1, 7.2, 7.3)")
    a("")
    a("| Capability | " + " | ".join(cols) + " |")
    a("|---|" + "---|" * len(cols))
    for name, row in matrix:
        a(f"| {name} | " + " | ".join(_cell(row[c]) for c in cols).replace("\n", " ") + " |")
    a("")
    a("Evidence names (test function or vendored file) per cell:")
    a("")
    for name, row in matrix:
        ev = "; ".join(f"{c.split(' (')[0]}: `{row[c].evidence}`" for c in cols if row[c].evidence)
        a(f"- {name}: {ev or 'none'}")
    a("")
    a("## Module-discovery results")
    a("")
    a("### ModelOpt weight-quantizer state under `nvfp4_w4a4_weight_local_hessian`")
    a("")
    a("Replays the preset order (disable all, enable `*weight_quantizer`, import `default_disabled_quantizers`) with `fnmatch` on `<module>.weight_quantizer`. Routed experts are excluded here because they are fused parameters, handled by the fused-experts detector below.")
    a("")
    a("| Category | 0.48.0 enabled / disabled | 0.49.0rc1 enabled / disabled |")
    a("|---|---|---|")
    for c in mo48:
        a(f"| {c} | {mo48[c]['enabled']} / {mo48[c]['disabled']} | {mo49[c]['enabled']} / {mo49[c]['disabled']} |")
    a("")
    a("Hazards found by the test: `hyper_connection`, `qsa_indexer` and `ple` weights are enabled by the default recipe in both versions. A Qwen4 recipe must add explicit disables for them.")
    a("")
    exp = qwen4_experts_stub()
    a("### ModelOpt fused-experts detection")
    a("")
    for v in MODELOPT_VERSIONS:
        a(f"- {v}: vendored `{('_fused_experts_wrapper_class' if v == '0.48.0' else '_fused_experts_wrapper')}` returns `{modelopt_fused_experts_detects(v, exp)}` for a stand-in with `num_experts={exp.num_experts}`, 3-D `gate_up_proj`, 3-D `down_proj`.")
    a("- Not tested: that transformers' `qwen4_moe` experts class has `num_experts` and keeps these as 3-D `nn.Parameter` objects. **unverified**.")
    a("")
    a("### GPTQModel `module_tree` (Qwen4Exp definition) against the checkpoint")
    a("")
    a("| Category | Quantized | Dense | Uncovered |")
    a("|---|---|---|---|")
    for c, d in sorted(gptq.items()):
        a(f"| {c} | {d['quantized']} | {d['dense']} | {d['uncovered']} |")
    a("")
    a("The tree names per-expert leaves (`experts.#.gate_proj` and so on). The checkpoint has no per-expert names, so the fused experts do not appear above. How GPTQModel's native port unpacks the fused tensors is **unverified**. Its own `tests/test_qwen4_support.py` runs on a synthetic checkpoint it built itself, not on this one.")
    a("")
    a("### llm-compressor recipe from the Qwen3.8-Flash-Next example")
    a("")
    a(f"`targets=\"{llmc_recipe['targets']}\"`, `scheme=\"{llmc_recipe['scheme']}\"`, `pipeline=\"{llmc_recipe['pipeline']}\"`, ignore: " + ", ".join(f"`{p}`" for p in llmc_recipe["ignore"]) + ".")
    a("")
    a("| Category | Quantized | Ignored |")
    a("|---|---|---|")
    for c, d in llmc.items():
        a(f"| {c} | {d['quantized']} | {d['ignored']} |")
    a("")
    a("The example recipe would quantize hyper-connection, GDN `in_proj_a`/`in_proj_b`, indexer and PLE Linear modules. Those need extra ignore patterns. Fused 3-D experts are not `nn.Linear`; whether they are linearized for `qwen4_moe` is **unverified**.")
    a("")
    a("## ModelOpt: newer versions against v0.48.0 (requirement 7.4)")
    a("")
    a("| Aspect | 0.48.0 (pinned) | 0.49.0rc1 | Label |")
    a("|---|---|---|---|")
    a("| Release status | stable, on PyPI | release candidate; stable 0.49.0 not published | source-read |")
    a("| Algorithms | `local_hessian`, GPTQ, AutoQuantize, `nvfp4_act_headroom` | adds GPTQ over fused MoE experts with per-expert Hessians, `hessian_input_dtype`, `local_hessian` for GGML IQ formats, imatrix, sharded AutoQuantize | source-read |")
    a("| Qwen4 compatibility | no `qwen4_exp` spec; `qwen3_5_moe` spec only | adds `models/qwen4_exp` with a QSA indexer fast path (transformers >= 5.16). Our checkpoint is `qwen4_moe`, not `qwen4_exp` | source-read; applicability unverified |")
    a("| Fused experts detection | gated and non-gated | gated only (shape-based) | tested (detects Qwen4-shaped experts in both) |")
    a("| Memory management | layerwise checkpoint/resume, `calib_mutates_weights`, layerwise export | layerwise batch auto-sizing (up to 32,768 tokens), expert-parallel PTQ, FSDP2 and no-gather export | source-read |")
    a("| Default disabled quantizers | no hyper-connection, indexer or PLE exclusion | same, plus `SyncBatchNorm`/`LayerNorm` parent-class rules | tested |")
    a("| Reproduction of existing checkpoint | RadixArk metadata declares 0.48.0 | not applicable | checkpoint self-declaration (see `docs/CHECKPOINT_COMPARISON.md`) |")
    a("")
    a("### Recommendation (requirement 7.5): keep ModelOpt pinned at v0.48.0")
    a("")
    a("- 0.49.0 is not a stable release. Only rc builds exist.")
    a("- The 0.49.0rc1 features that would help Qwen4 (per-expert GPTQ Hessians on fused experts, larger layerwise batches, QSA indexer speed-up) are source-read only. No test shows they work on `qwen4_moe` rather than `qwen4_exp`.")
    a("- Both versions leave hyper-connection, indexer and PLE weights enabled by default, so the recipe needs explicit exclusions either way (tested).")
    a("- RadixArk's NVFP4 experts claim 0.48.0, so staying on it keeps reproduction comparable.")
    a("- Upgrade trigger: a stable 0.49.x release, plus a small-layer run of that version on a `qwen4_moe` layer (one GDN, one QSA, one MoE layer, CPU) that matches or beats 0.48.0 on module discovery and on fused-expert calibration. Until this document records that evidence, `tools/quantize` keeps 0.48.0 (requirement 7.5).")
    a("")
    a("## GPTQModel NVFP4 Schur-Replay (requirement 7.6)")
    a("")
    a("Schur Replay is available in the pinned GPTQModel (`QuantizeConfig(method=\"nvfp4\")`, solver in `gptqmodel/quantization/nvfp4.py`). Status for Qwen4 MoE:")
    a("")
    a("| Question | Answer | Label |")
    a("|---|---|---|")
    a("| Weight format matches ModelOpt NVFP4 | E2M1 codes, E4M3 block scale per 16 columns, FP32 per-tensor multiplier. Same as the RadixArk pack layout | source-read |")
    a("| Quantizes activations (W4A4) | No. Activations keep the model dtype (W4A16) | source-read |")
    a("| Group size constraint (16, no `desc_act`) satisfied by the quantized Linear in_features | " + ", ".join(f"{k}={v[0]}" for k, v in div.items()) + (": all divisible by 16" if all(ok for _, ok in div.values()) else ": NOT all divisible by 16") + " | tested (`test_nvfp4_group_size_divisibility`) |")
    a("| Dense modules in the module tree (QSA, GDN, shared expert) fit the solver | Module tree marks them quantizable; no run on Qwen4 weights | tested for discovery, unverified for numerics |")
    a("| Routed experts (fused 3-D in the BF16 checkpoint) | Solver needs a Hessian per Linear; the definition uses per-expert leaves (`dynamic_expert_index = \"num_experts\"`). Unpack of fused tensors untested | unverified |")
    a("| Hyper-connections, router, indexer, PLE | Kept dense by the definition | tested (`test_gptqmodel_module_tree_covers_checkpoint`) |")
    a("")
    a("**Verdict: compatible at the module-discovery and shape level for QSA, GDN, shared experts. Compatibility for the routed experts, the 76% of resident bytes, is unverified.** Because it is weight-only, it does not produce the calibrated `input_scale` tensors; the Basalt engine currently discards `input_scale` anyway (`docs/TENSOR_INVENTORY.md`), so this is a documentation point rather than a known blocker, but numerics are unmeasured. Treat Schur Replay as a candidate recipe for task 9.1 and as a Gate Q3/Q4 ablation, not as a default.")
    a("")
    a("## Open items (all unverified)")
    a("")
    a("1. Whether transformers' `qwen4_moe` model classes load with each toolkit (none of them was installed).")
    a("2. Fused-expert handling for GPTQModel and llm-compressor on this checkpoint.")
    a("3. Real memory behavior of any quantizer on the 105 GB checkpoint.")
    a("4. Whether the 0.49.0rc1 Qwen3.8 (`qwen4_exp`) support transfers to `qwen4_moe`.")
    a("5. MXFP8 support in GPTQModel and llm-compressor for this architecture.")
    a("")
    return "\n".join(L)


def main() -> None:
    DOC.write_text(render_document())
    print(f"wrote {DOC}")


if __name__ == "__main__":
    main()
