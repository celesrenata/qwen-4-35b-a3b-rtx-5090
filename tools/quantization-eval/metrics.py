"""Eval_Harness metrics (Task 12.1; Req 12.1, 12.2, 12.7, 12.8).

Pure numpy functions over arrays; no live model, CPU only. Sampling-dependent metrics take an explicit
`SamplingProfile` so deterministic and recommended sampling are always reported separately.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np

DETERMINISTIC = "deterministic"
RECOMMENDED = "recommended"


@dataclass(frozen=True)
class SamplingProfile:
    """name: 'deterministic' (greedy; raw distribution) or 'recommended' (temperature-scaled sampling).

    The recommended temperature is supplied by the caller (from the model card); it is not assumed here.
    """
    name: str
    temperature: float = 1.0

    def __post_init__(self):
        if self.name not in (DETERMINISTIC, RECOMMENDED):
            raise ValueError(f"unknown sampling profile {self.name!r}")
        if not self.temperature > 0:
            raise ValueError("temperature must be > 0")

    @property
    def greedy(self) -> bool:
        return self.name == DETERMINISTIC


def deterministic_profile() -> SamplingProfile:
    return SamplingProfile(DETERMINISTIC, 1.0)


def recommended_profile(temperature: float) -> SamplingProfile:
    return SamplingProfile(RECOMMENDED, float(temperature))


def _log_softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    x = np.asarray(logits, dtype=np.float64) / temperature
    x = x - x.max(axis=-1, keepdims=True)
    return x - np.log(np.exp(x).sum(axis=-1, keepdims=True))


def _check_same_shape(a: np.ndarray, b: np.ndarray) -> None:
    if a.shape != b.shape:
        raise ValueError(f"shape mismatch: {a.shape} vs {b.shape}")


def layer_output_error(reference: np.ndarray, candidate: np.ndarray) -> dict[str, float]:
    """Layer output error vs reference: relative L2, max abs error, and MSE."""
    ref = np.asarray(reference, dtype=np.float64)
    cand = np.asarray(candidate, dtype=np.float64)
    _check_same_shape(ref, cand)
    diff = cand - ref
    ref_norm = float(np.linalg.norm(ref))
    diff_norm = float(np.linalg.norm(diff))
    if ref_norm == 0.0:
        rel = 0.0 if diff_norm == 0.0 else float("inf")
    else:
        rel = diff_norm / ref_norm
    return {
        "rel_l2": rel,
        "max_abs": float(np.abs(diff).max()) if diff.size else 0.0,
        "mse": float(np.mean(diff ** 2)) if diff.size else 0.0,
    }


def logit_kld(reference_logits: np.ndarray, candidate_logits: np.ndarray, profile: SamplingProfile) -> float:
    """Mean teacher-forced KL(reference || candidate) in nats over positions (last axis = vocab).

    Logits are temperature-scaled by the profile's temperature (1.0 for deterministic).
    """
    ref = np.asarray(reference_logits)
    cand = np.asarray(candidate_logits)
    _check_same_shape(ref, cand)
    lp = _log_softmax(ref, profile.temperature)
    lq = _log_softmax(cand, profile.temperature)
    kl = (np.exp(lp) * (lp - lq)).sum(axis=-1)
    kl = np.maximum(kl, 0.0)  # clamp tiny negative float noise
    return float(kl.mean())


def topk_agreement(reference_logits: np.ndarray, candidate_logits: np.ndarray, k: int = 1) -> float:
    """Mean per-position overlap fraction |topk(ref) ∩ topk(cand)| / k. k=1 is argmax agreement."""
    ref = np.asarray(reference_logits)
    cand = np.asarray(candidate_logits)
    _check_same_shape(ref, cand)
    vocab = ref.shape[-1]
    if not 1 <= k <= vocab:
        raise ValueError("k must be in [1, vocab]")
    r = ref.reshape(-1, vocab)
    c = cand.reshape(-1, vocab)
    rt = np.argpartition(-r, k - 1, axis=-1)[:, :k]
    ct = np.argpartition(-c, k - 1, axis=-1)[:, :k]
    overlaps = [len(set(a.tolist()) & set(b.tolist())) / k for a, b in zip(rt, ct)]
    return float(np.mean(overlaps)) if overlaps else 1.0


def selection_change_rate(reference_selected: np.ndarray, candidate_selected: np.ndarray) -> float:
    """Fraction of selected slots (expert ids / indexer-chosen token ids) that changed.

    Inputs are integer arrays [tokens, k] of selected ids; order within a row is ignored. Returns
    1 - mean(|ref ∩ cand| / k).
    """
    ref = np.asarray(reference_selected)
    cand = np.asarray(candidate_selected)
    _check_same_shape(ref, cand)
    if ref.ndim != 2:
        raise ValueError("expected [tokens, k] arrays")
    if ref.shape[0] == 0 or ref.shape[1] == 0:
        return 0.0
    k = ref.shape[1]
    kept = [len(set(a.tolist()) & set(b.tolist())) / k for a, b in zip(ref, cand)]
    return float(1.0 - np.mean(kept))


def routing_change_rate(reference_experts: np.ndarray, candidate_experts: np.ndarray) -> float:
    """MoE routing change: fraction of top-k expert selections that differ per token."""
    return selection_change_rate(reference_experts, candidate_experts)


def indexer_selection_change_rate(reference_indices: np.ndarray, candidate_indices: np.ndarray) -> float:
    """Sparse-attention indexer change: fraction of selected positions that differ per token."""
    return selection_change_rate(reference_indices, candidate_indices)


def mtp_acceptance(
    target_logits: np.ndarray,
    draft_logits: np.ndarray,
    profile: SamplingProfile,
) -> float:
    """MTP draft acceptance rate per position, averaged.

    deterministic: fraction of positions where draft argmax == target argmax.
    recommended: expected speculative-sampling acceptance sum_v min(p_target, p_draft) at the profile
    temperature.
    """
    t = np.asarray(target_logits)
    d = np.asarray(draft_logits)
    _check_same_shape(t, d)
    if t.size == 0:
        return 1.0
    if profile.greedy:
        return float(np.mean(t.argmax(axis=-1) == d.argmax(axis=-1)))
    p = np.exp(_log_softmax(t, profile.temperature))
    q = np.exp(_log_softmax(d, profile.temperature))
    return float(np.minimum(p, q).sum(axis=-1).mean())


def evaluate_profile(
    profile: SamplingProfile,
    reference_logits: np.ndarray,
    candidate_logits: np.ndarray,
    *,
    ks: tuple[int, ...] = (1, 5),
    reference_experts: np.ndarray | None = None,
    candidate_experts: np.ndarray | None = None,
    reference_indexer: np.ndarray | None = None,
    candidate_indexer: np.ndarray | None = None,
    mtp_draft_logits: np.ndarray | None = None,
) -> dict[str, float]:
    """Compute all logit-level metrics for one profile (results are reported per profile, Req 12.2).

    `mtp_draft_logits` are the MTP head's logits aligned to `reference_logits` positions.
    """
    out: dict[str, float] = {"logit_kld": logit_kld(reference_logits, candidate_logits, profile)}
    for k in ks:
        out[f"top{k}_agreement"] = topk_agreement(reference_logits, candidate_logits, k)
    if reference_experts is not None and candidate_experts is not None:
        out["routing_change"] = routing_change_rate(reference_experts, candidate_experts)
    if reference_indexer is not None and candidate_indexer is not None:
        out["indexer_change"] = indexer_selection_change_rate(reference_indexer, candidate_indexer)
    if mtp_draft_logits is not None:
        out["mtp_acceptance"] = mtp_acceptance(candidate_logits, mtp_draft_logits, profile)
    return out


def evaluate_all_profiles(
    profiles: Mapping[str, SamplingProfile], reference_logits: np.ndarray, candidate_logits: np.ndarray, **kw
) -> dict[str, dict[str, float]]:
    """Run evaluate_profile for each named profile and return {profile_name: metrics}."""
    return {n: evaluate_profile(p, reference_logits, candidate_logits, **kw) for n, p in profiles.items()}
