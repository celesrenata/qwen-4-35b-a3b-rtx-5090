"""Quantization recipe runner (task 9.1, requirements 8.1, 8.3-8.7, 14.5).

Recipes are adapters. Each adapter has two paths:

* ``real``: calls the real quantizer library (ModelOpt, GPTQModel). This is a GPU step. It calls
  ``require_authorization`` first (14.5), then checks that the library imports and CUDA is present, and
  fails with ``MissingDependencyError`` / ``GpuRequiredError`` otherwise. None of those libraries are
  installed in this repo's CPU environment, so the real path is a clearly failing stub here.
* ``synthetic``: a CPU round-to-nearest stand-in in the recipe's output format (NVFP4, FP8, MXFP8).
  It does no calibration. Outputs carry ``calibration = "none"`` in the run state so they can never be
  mistaken for a calibrated checkpoint. It exists to test layerwise execution, staging, resume and copy
  behaviour on a synthetic Qwen4-shaped model.

Layerwise execution: tensors are grouped by ``model.language_model.layers.<N>.``; layer results are
written to ``work_dir/layers/layer_NNNN.npz`` (atomic rename) with a sha256 recorded in ``state.json``.
A re-run verifies every completed layer's hash (``LayerCheckpointCorruptError`` on mismatch) and skips
them. ``staging="nvme"`` keeps only the files; ``staging="cpu"`` also returns results in memory.

GPTQModel Schur-Replay is compatible at module level for non-expert tensors only; routed experts are
unverified in docs/QUANTIZER_COMPATIBILITY.md, so that adapter refuses them unless the non-expert
ablation (RadixArk expert copy) is used.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping

import numpy as np

from foxfire_quantize import quantizer_compat
from foxfire_quantize.ledger import DEFAULT_LEDGER_PATH, require_authorization

LAYER_RE = re.compile(r"^model\.language_model\.layers\.(\d+)\.")
EXPERT_RE = re.compile(r"\.mlp\.experts\.")
QUANTIZED_CATEGORIES = ("routed_experts_fused", "shared_expert", "gdn_projections", "qsa_projections")
EXTRA_KEY = "extra"
E2M1_GRID = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 6], dtype=np.float32)


class RecipeError(RuntimeError):
    """Base class for recipe runner failures."""


class SourceSelectionError(RecipeError):
    """GGUF requantization requested while the BF16 source exists, or no usable source (8.6)."""


class LayerCheckpointCorruptError(RecipeError):
    """A completed layer checkpoint is missing or its hash differs from state.json (8.4)."""


class MissingDependencyError(RecipeError):
    """A real-path recipe needs a library that is not installed."""


class GpuRequiredError(RecipeError):
    """A real-path recipe needs a CUDA device and none is available."""


class RecipeIncompatibleError(RecipeError):
    """The recipe is not known to be compatible with the requested tensors."""


class StateMismatchError(RecipeError):
    """work_dir holds state from a different recipe, source revision, seed or expert mode."""


class ExpertCopyError(RecipeError):
    """RadixArk expert tensors are missing or were not copied byte-identically (8.7)."""


# ----------------------------------------------------------------------------- numeric formats

def _round_e4m3(x: np.ndarray) -> np.ndarray:
    """Round to a 3-bit-mantissa grid, clamped to 448. Subnormals are not modelled."""
    m, e = np.frexp(x.astype(np.float32))
    return np.clip(np.ldexp(np.round(m * 16) / 16, e), -448, 448).astype(np.float32)


def nvfp4_quantize(w: np.ndarray) -> dict[str, np.ndarray]:
    """RTN NVFP4: E2M1 codes (two per byte), E4M3 block scale per 16 along the last axis, FP32 scale_2."""
    w = np.asarray(w, dtype=np.float32)
    if w.shape[-1] % 16:
        raise RecipeError(f"NVFP4 needs last dim divisible by 16, got shape {w.shape}")
    blocks = w.reshape(*w.shape[:-1], -1, 16)
    amax = np.abs(w).max()
    scale_2 = np.float32(amax / (6.0 * 448.0)) if amax > 0 else np.float32(1.0)
    block_amax = np.abs(blocks).max(axis=-1, keepdims=True)
    scale = _round_e4m3(block_amax / 6.0 / scale_2)
    scale = np.where(scale == 0, np.float32(1.0), scale)
    normed = blocks / (scale * scale_2)
    idx = np.abs(np.abs(normed)[..., None] - E2M1_GRID).argmin(axis=-1).astype(np.uint8)
    nib = idx | ((normed < 0).astype(np.uint8) << 3)
    nib = nib.reshape(*w.shape[:-1], -1)
    codes = (nib[..., 0::2] | (nib[..., 1::2] << 4)).astype(np.uint8)
    return {"": codes, "_scale": scale[..., 0].astype(np.float32), "_scale_2": np.array(scale_2, np.float32)}


def nvfp4_dequantize(codes: np.ndarray, scale: np.ndarray, scale_2: np.ndarray) -> np.ndarray:
    nib = np.stack([codes & 0xF, codes >> 4], axis=-1).reshape(*codes.shape[:-1], -1)
    vals = E2M1_GRID[nib & 7] * np.where(nib & 8, -1.0, 1.0)
    vals = vals.reshape(*vals.shape[:-1], -1, 16) * (scale[..., None] * scale_2)
    return vals.reshape(*codes.shape[:-1], -1).astype(np.float32)


def fp8_quantize(w: np.ndarray) -> dict[str, np.ndarray]:
    """Per-tensor FP8 E4M3 (values stored on the E4M3 grid as float32)."""
    w = np.asarray(w, dtype=np.float32)
    amax = np.abs(w).max()
    scale = np.float32(amax / 448.0) if amax > 0 else np.float32(1.0)
    return {"": _round_e4m3(w / scale), "_scale": np.array(scale, np.float32)}


def mxfp8_quantize(w: np.ndarray) -> dict[str, np.ndarray]:
    """MXFP8: E4M3 values with a power-of-two scale per 32 along the last axis."""
    w = np.asarray(w, dtype=np.float32)
    if w.shape[-1] % 32:
        raise RecipeError(f"MXFP8 needs last dim divisible by 32, got shape {w.shape}")
    blocks = w.reshape(*w.shape[:-1], -1, 32)
    amax = np.abs(blocks).max(axis=-1, keepdims=True)
    scale = np.exp2(np.ceil(np.log2(np.maximum(amax, 1e-30) / 448.0))).astype(np.float32)
    q = _round_e4m3(blocks / scale).reshape(w.shape)
    return {"": q, "_scale": scale[..., 0]}


FORMATS: dict[str, Callable[[np.ndarray], dict[str, np.ndarray]]] = {
    "nvfp4": nvfp4_quantize, "fp8": fp8_quantize, "mxfp8": mxfp8_quantize,
}

# ----------------------------------------------------------------------------- recipe adapters

TensorMap = dict[str, np.ndarray]


def _is_quantizable(name: str, arr: np.ndarray) -> str | None:
    """Tensor group name if this tensor is quantized by the pipeline, else None (kept as-is)."""
    if arr.dtype.kind != "f" or arr.ndim < 2:
        return None
    cat = quantizer_compat.categorize(name)
    return cat if cat in QUANTIZED_CATEGORIES else None


@dataclass(frozen=True)
class RecipeAdapter:
    """One recipe. ``format_for`` maps a tensor group to an output format for the synthetic path."""
    name: str
    required_libs: tuple[str, ...] = ()
    needs_gpu: bool = True
    default_format: str = "nvfp4"
    format_overrides: Mapping[str, str] = field(default_factory=dict)
    calibration: str = "none (synthetic RTN stand-in)"
    refuses_routed_experts: bool = False

    @property
    def auth_step(self) -> str:
        return f"gpu:{self.name}"

    def format_for(self, group: str) -> str:
        return self.format_overrides.get(group, self.default_format)

    def check_real_prerequisites(self, ledger_path: str | Path) -> None:
        """Authorization first (14.5), then libraries, then CUDA. Raises a clear error on failure."""
        require_authorization(self.auth_step, ledger_path)
        missing = [lib for lib in self.required_libs if importlib.util.find_spec(lib) is None]
        if missing:
            raise MissingDependencyError(
                f"recipe {self.name!r} real path needs {missing}, which are not installed in this environment")
        if self.needs_gpu:
            torch_spec = importlib.util.find_spec("torch")
            if torch_spec is None:
                raise GpuRequiredError(f"recipe {self.name!r} needs a CUDA GPU and torch is not installed")
            import torch  # noqa: PLC0415
            if not torch.cuda.is_available():
                raise GpuRequiredError(f"recipe {self.name!r} needs a CUDA GPU; none is available")

    def quantize_layer_real(self, tensors: TensorMap, layer: int) -> TensorMap:
        raise MissingDependencyError(
            f"real {self.name!r} quantization is not implemented in this CPU-only toolkit build; "
            f"it must be wired to {list(self.required_libs)} on a GPU host")

    def quantize_layer_synthetic(self, tensors: TensorMap) -> TensorMap:
        out: TensorMap = {}
        for name, arr in tensors.items():
            group = _is_quantizable(name, arr)
            if group is None:
                out[name] = arr
                continue
            if group == "routed_experts_fused" and self.refuses_routed_experts:
                raise RecipeIncompatibleError(
                    f"recipe {self.name!r}: routed (fused 3-D) experts are unverified for this method "
                    "(docs/QUANTIZER_COMPATIBILITY.md); use the non-expert ablation to copy experts")
            for suffix, piece in FORMATS[self.format_for(group)](arr).items():
                out[name + suffix] = piece
        return out


RECIPES: dict[str, RecipeAdapter] = {r.name: r for r in (
    RecipeAdapter("modelopt_local_hessian", ("modelopt",), calibration="none (synthetic RTN stand-in)"),
    RecipeAdapter("modelopt_autoquantize", ("modelopt",),
                  format_overrides={"gdn_projections": "fp8", "qsa_projections": "fp8"}),
    RecipeAdapter("nvfp4_w4a4", ("modelopt",)),
    RecipeAdapter("fp8_mxfp8_mixed", ("modelopt",), default_format="fp8",
                  format_overrides={"routed_experts_fused": "nvfp4", "shared_expert": "mxfp8"}),
    RecipeAdapter("gptqmodel_schur_replay", ("gptqmodel",), refuses_routed_experts=True),
    RecipeAdapter("rtn_control", (), needs_gpu=False, calibration="none (RTN control)"),
)}

# ----------------------------------------------------------------------------- sources

class NpzSource:
    """Directory of ``layer_NNNN.npz`` plus optional ``extra.npz`` (non-layer tensors)."""

    def __init__(self, path: str | Path, revision: str = "unpinned"):
        self.path = Path(path)
        self.revision = revision

    def layer_ids(self) -> list[int]:
        return sorted(int(p.stem.split("_")[1]) for p in self.path.glob("layer_*.npz"))

    def load_layer(self, layer: int) -> TensorMap:
        return self._load(self.path / f"layer_{layer:04d}.npz")

    def load_extra(self) -> TensorMap:
        p = self.path / "extra.npz"
        return self._load(p) if p.exists() else {}

    @staticmethod
    def _load(p: Path) -> TensorMap:
        with np.load(p) as z:
            return {k: z[k] for k in z.files}


def write_source(path: str | Path, tensors: TensorMap) -> NpzSource:
    """Split a flat tensor map into layer files and write it as an NpzSource (test and tooling helper)."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    by_layer: dict[int | None, TensorMap] = {}
    for name, arr in tensors.items():
        m = LAYER_RE.match(name)
        by_layer.setdefault(int(m.group(1)) if m else None, {})[name] = arr
    for key, group in by_layer.items():
        np.savez(path / ("extra.npz" if key is None else f"layer_{key:04d}.npz"), **group)
    return NpzSource(path)


def make_synthetic_qwen4(num_layers: int = 4, hidden: int = 32, num_experts: int = 4, moe_inter: int = 16,
                         seed: int = 0, full_attention_every: int = 4) -> TensorMap:
    """Small BF16-like (float32) model with Qwen4 tensor naming: GDN and QSA layers, fused 3-D experts."""
    rng = np.random.default_rng(seed)
    t: TensorMap = {}

    def w(*shape):
        return rng.standard_normal(shape).astype(np.float32)

    pre = "model.language_model.layers"
    for i in range(num_layers):
        p = f"{pre}.{i}"
        if (i + 1) % full_attention_every == 0:
            for q in ("q_proj", "k_proj", "v_proj", "o_proj"):
                t[f"{p}.self_attn.{q}.weight"] = w(hidden, hidden)
            t[f"{p}.self_attn.indexer.index_qk_proj.weight"] = w(8, hidden)
        else:
            for q in ("in_proj_qkv", "in_proj_z", "out_proj"):
                t[f"{p}.linear_attn.{q}.weight"] = w(hidden, hidden)
            t[f"{p}.linear_attn.in_proj_a.weight"] = w(4, hidden)
        t[f"{p}.mlp.gate.weight"] = w(num_experts, hidden)
        t[f"{p}.mlp.experts.gate_up_proj"] = w(num_experts, 2 * moe_inter, hidden)
        t[f"{p}.mlp.experts.down_proj"] = w(num_experts, hidden, moe_inter)
        for q in ("gate_proj", "up_proj", "down_proj"):
            t[f"{p}.mlp.shared_expert.{q}.weight"] = w(moe_inter, hidden) if q != "down_proj" else w(hidden, moe_inter)
        t[f"{p}.input_layernorm.weight"] = w(hidden)
    t["model.language_model.embed_tokens.weight"] = w(64, hidden)
    t["lm_head.weight"] = w(64, hidden)
    return t


def make_synthetic_radix_experts(source: TensorMap, seed: int = 1) -> TensorMap:
    """Stand-in RadixArk expert tensors: random uint8 codes and E4M3-like scales, same names as the source."""
    rng = np.random.default_rng(seed)
    out: TensorMap = {}
    for name, arr in source.items():
        if EXPERT_RE.search(name):
            out[name] = rng.integers(0, 256, size=(*arr.shape[:-1], arr.shape[-1] // 2), dtype=np.uint8)
            out[name + "_scale"] = rng.random((*arr.shape[:-1], arr.shape[-1] // 16)).astype(np.float32)
            out[name + "_scale_2"] = np.array(rng.random(), np.float32)
    return out


# ----------------------------------------------------------------------------- runner

@dataclass(frozen=True)
class RunConfig:
    recipe: str
    source: NpzSource
    work_dir: Path
    seed: int = 0
    mode: str = "synthetic"                  # "synthetic" (CPU RTN stand-in) or "real" (GPU, authorized)
    staging: str = "nvme"                    # "nvme" (files only) or "cpu" (also kept in memory)
    source_kind: str = "bf16"                # "bf16" or "gguf"
    bf16_source_exists: bool | None = None   # default: source path exists
    radix_experts: NpzSource | None = None   # non-expert ablation: copy these expert tensors byte-identically
    ledger_path: Path = DEFAULT_LEDGER_PATH


@dataclass
class RunResult:
    completed_layers: list[int]
    skipped_layers: list[int]
    layer_files: dict[int, Path]
    layers: dict[int, TensorMap]             # populated only for staging="cpu"
    extra: TensorMap


def tensor_map_digest(tensors: Mapping[str, np.ndarray]) -> str:
    h = hashlib.sha256()
    for k in sorted(tensors):
        a = np.ascontiguousarray(tensors[k])
        h.update(k.encode() + str(a.dtype).encode() + str(a.shape).encode() + a.tobytes())
    return h.hexdigest()


def _file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _atomic_savez(p: Path, tensors: TensorMap) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp.npz")
    np.savez(tmp, **tensors)
    os.replace(tmp, p)


def _check_source_selection(cfg: RunConfig) -> None:
    exists = cfg.source.path.exists() if cfg.bf16_source_exists is None else cfg.bf16_source_exists
    if cfg.source_kind == "gguf":
        if exists:
            raise SourceSelectionError(
                "recipe requests requantization from GGUF but the BF16 source exists; "
                "quantization must read the original BF16 checkpoint (requirement 8.6)")
        raise SourceSelectionError("GGUF requantization is not supported; provide the BF16 source")
    if cfg.source_kind != "bf16":
        raise SourceSelectionError(f"unknown source kind {cfg.source_kind!r}")
    if not exists:
        raise SourceSelectionError(f"BF16 source not found at {cfg.source.path}")


def _copy_experts(layer_src: TensorMap, radix: TensorMap, layer: int) -> tuple[TensorMap, TensorMap]:
    """Split a BF16 layer into (non-expert tensors, RadixArk expert tensors copied unchanged)."""
    non_expert = {k: v for k, v in layer_src.items() if not EXPERT_RE.search(k)}
    expected = {k for k in layer_src if EXPERT_RE.search(k)}
    copied = {k: v for k, v in radix.items() if EXPERT_RE.search(k)}
    missing = [k for k in expected if k not in copied]
    if missing:
        raise ExpertCopyError(f"layer {layer}: RadixArk source lacks expert tensors {sorted(missing)}")
    return non_expert, copied


def run(cfg: RunConfig, on_layer_done: Callable[[int], None] | None = None) -> RunResult:
    """Run a recipe layerwise with resume. ``on_layer_done`` fires after each layer is checkpointed."""
    if cfg.recipe not in RECIPES:
        raise RecipeError(f"unknown recipe {cfg.recipe!r}; known: {sorted(RECIPES)}")
    adapter = RECIPES[cfg.recipe]
    if cfg.staging not in ("cpu", "nvme"):
        raise RecipeError(f"staging must be 'cpu' or 'nvme', got {cfg.staging!r}")
    _check_source_selection(cfg)
    if cfg.mode == "real":
        adapter.check_real_prerequisites(cfg.ledger_path)  # authorization before any resource use
    elif cfg.mode != "synthetic":
        raise RecipeError(f"unknown mode {cfg.mode!r}")

    work = Path(cfg.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    run_id = hashlib.sha256(json.dumps({
        "recipe": cfg.recipe, "revision": cfg.source.revision, "seed": cfg.seed, "mode": cfg.mode,
        "expert_copy": cfg.radix_experts is not None, "calibration": adapter.calibration,
    }, sort_keys=True).encode()).hexdigest()
    state_path = work / "state.json"
    state = {"run_id": run_id, "completed": {}}
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state["run_id"] != run_id:
            raise StateMismatchError(f"{work} holds a run with a different recipe, revision, seed or mode")
    for layer, sha in state["completed"].items():  # verify before trusting any prior work
        p = work / "layers" / f"layer_{int(layer):04d}.npz"
        if not p.exists() or _file_sha(p) != sha:
            raise LayerCheckpointCorruptError(f"layer {layer} checkpoint {p} is missing or its hash differs from state.json")

    result = RunResult([], [], {}, {}, {})
    for layer in cfg.source.layer_ids():
        p = work / "layers" / f"layer_{layer:04d}.npz"
        if str(layer) in state["completed"]:
            result.skipped_layers.append(layer)
        else:
            src = cfg.source.load_layer(layer)
            copied: TensorMap = {}
            if cfg.radix_experts is not None:
                src, copied = _copy_experts(src, cfg.radix_experts.load_layer(layer), layer)
            out = (adapter.quantize_layer_synthetic(src) if cfg.mode == "synthetic"
                   else adapter.quantize_layer_real(src, layer))
            out.update(copied)
            _atomic_savez(p, out)
            if copied and tensor_map_digest({k: v for k, v in _load_npz(p).items() if k in copied}) != tensor_map_digest(copied):
                raise ExpertCopyError(f"layer {layer}: expert tensors differ from RadixArk source after write")
            state["completed"][str(layer)] = _file_sha(p)
            _atomic_json(state_path, state)
            result.completed_layers.append(layer)
            if on_layer_done:
                on_layer_done(layer)
        result.layer_files[layer] = p
        if cfg.staging == "cpu":
            result.layers[layer] = _load_npz(p)
    extra_src = cfg.source.load_extra()
    result.extra = extra_src  # non-layer tensors (embeddings, head) pass through unquantized
    return result


def _load_npz(p: Path) -> TensorMap:
    return NpzSource._load(p)


def _atomic_json(p: Path, obj: object) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True))
    os.replace(tmp, p)
