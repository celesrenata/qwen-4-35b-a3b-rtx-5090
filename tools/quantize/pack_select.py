"""Sensitivity_Optimizer Pack generation (Requirements 10.1-10.5). CPU-only; every number is calculated, not GPU-measured.

Budget arithmetic is taken from tools/recon/vram_budget.py (KV byte table, pooled-index table, GDN state, device size)
so this tool and docs/VRAM_BUDGET.md cannot drift apart.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import vram_budget as vb  # tools/recon (path registered by foxfire_env)

GIB = vb.GIB
DEVICE_BYTES = vb.TOTAL_MIB * 2**20
TARGET_POSITIONS = vb.POOL            # 1,081,296
SLOTS = vb.SLOTS                      # 6
QSA_LAYERS = vb.QSA_LAYERS
BUDGETS_GIB = (24, 22, 21, 20)
RESERVES_GIB = (1.5, 2.5, 3.5)
STRICT_NVFP4_BUDGETS = (20, 21, 22)   # Finding 1: only NVFP4-class KV may be paired with the target at these budgets

_KV_ALIASES = {
    "bf16": "bf16 (2 B/elem)",
    "fp8": "fp8 e4m3, no scales",
    "int8": "basalt int8 (+1 fp16 scale/64)",
    "nvfp4_rotated": "basalt nvfp4 rotated (144 B/head, kv_q4.hpp comment)",
    "nvfp4_vllm": "vllm native nvfp4 (3.6x smaller than bf16, vendor claim)",
}
_IDX_KEY = "fp8 pooled /4 (vllm indexer_kv_dtype fp8, scales ignored)"
KV_BYTES_PER_CELL = {a: vb.KV[k] for a, k in _KV_ALIASES.items()}   # KeyError here means vram_budget.py changed
INDEX_BYTES_PER_CELL = vb.IDX[_IDX_KEY]
KV_FORMATS = tuple(KV_BYTES_PER_CELL)
GDN_BYTES_PER_SLOT = (vb.GDN_STATE_MIB + vb.GDN_CONV_MIB) * 2**20


def is_nvfp4_class(kv_format: str) -> bool:
    return "nvfp4" in kv_format

# Requirement 10.1 objective terms -> evidence label (10.2). Nothing here has a GPU measurement yet.
OBJECTIVE_TERMS: dict[str, str] = {
    "device_bytes": "measured",              # nvidia-smi, VRAM_BUDGET.md [V]
    "gpu_resident_bytes": "estimated",       # budget target; converted RadixArk text pack is 20.060 GiB [M] but not a candidate Pack
    "kv_bytes_per_cell": "estimated",        # formula/vendor claim, VRAM_BUDGET.md [C]
    "gdn_state_bytes": "estimated",          # formula, VRAM_BUDGET.md [C]
    "measured_kernel_time": "estimated",
    "sm120_tensor_core_compat": "estimated",
    "memory_bandwidth_per_committed_token": "estimated",
    "speculative_drafting_cost_and_acceptance": "estimated",
    "long_context_recall": "estimated",
    "tool_call_accuracy": "estimated",
    "code_editing_accuracy": "estimated",
    "validated_tasks_per_gpu_hour": "estimated",
}


@dataclass(frozen=True)
class Pack:
    budget_gib: int                     # 24, 22, 21, 20
    policy: str
    kv_format: str
    reserve_gib: float
    gpu_resident_bytes: int
    disk_bytes: int
    kv_positions: int
    status: Literal["achievable", "unachievable"]
    blocking_constraint: str | None


@dataclass(frozen=True)
class PackReport:
    """A Pack plus the 10.4/10.5 flags and 10.2 evidence labels."""
    pack: Pack
    below_target_positions: bool
    supports_six_slots: bool
    terms: dict[str, str]
    measured_terms: tuple[str, ...]
    estimated_terms: tuple[str, ...]


def kv_bytes(kv_format: str, positions: int, index_bytes_per_cell: float = INDEX_BYTES_PER_CELL) -> float:
    """Main KV + pooled index bytes for `positions` cells across the QSA layers."""
    return (KV_BYTES_PER_CELL[kv_format] + index_bytes_per_cell) * QSA_LAYERS * positions


def gdn_bytes(slots: int = SLOTS) -> float:
    return GDN_BYTES_PER_SLOT * slots


def budget_check(weights_bytes: float, kv_format: str, reserve_gib: float, slots: int = SLOTS,
                 positions: int = TARGET_POSITIONS, device_bytes: float = DEVICE_BYTES,
                 index_bytes_per_cell: float = INDEX_BYTES_PER_CELL) -> tuple[bool, str | None]:
    """Property 11: fits iff weights + KV(main+index) + GDN_state <= device - reserve.

    The blocking constraint is the first term (weights, KV, GDN_state) that, zeroed out, makes the budget fit;
    if no single term does, the largest term is named.
    """
    terms = {"weights": float(weights_bytes), "KV": kv_bytes(kv_format, positions, index_bytes_per_cell),
             "GDN_state": gdn_bytes(slots)}
    avail = device_bytes - reserve_gib * GIB
    if sum(terms.values()) <= avail:
        return True, None
    total = sum(terms.values())
    name = next((n for n, v in terms.items() if total - v <= avail), None)
    if name is None:
        name = max(terms, key=terms.get)
        how = "largest term; no single term fixes the overshoot"
    else:
        how = "removing it would fit"
    others = {n: v for n, v in terms.items() if n != name}
    free_for_it = avail - sum(others.values())
    return False, (f"{name}: needs {terms[name]/GIB:.2f} GiB, only {max(free_for_it, 0)/GIB:.2f} GiB free "
                   f"after {', '.join(others)} and {reserve_gib} GiB reserve ({how})")


def positions_that_fit(weights_bytes: float, kv_format: str, reserve_gib: float, slots: int = SLOTS,
                       device_bytes: float = DEVICE_BYTES, index_bytes_per_cell: float = INDEX_BYTES_PER_CELL) -> int:
    free = device_bytes - reserve_gib * GIB - weights_bytes - gdn_bytes(slots)
    per_position = (KV_BYTES_PER_CELL[kv_format] + index_bytes_per_cell) * QSA_LAYERS
    return max(int(free // per_position), 0)


def make_pack(budget_gib: int, kv_format: str, reserve_gib: float, policy: str = "unassigned",
              disk_extra_bytes: int = 0, slots: int = SLOTS) -> PackReport:
    weights_bytes = budget_gib * GIB
    fits, blocking = budget_check(weights_bytes, kv_format, reserve_gib, slots)
    if budget_gib in STRICT_NVFP4_BUDGETS and not is_nvfp4_class(kv_format):
        # Finding 1: rejected for the 1,081,296-position target regardless of the arithmetic outcome.
        fits = False
        blocking = (f"kv_format: {kv_format} is not NVFP4-class; {budget_gib} GiB Packs are only valid with NVFP4-class KV "
                    f"at {TARGET_POSITIONS:,} positions / {slots} slots" + (f" ({blocking})" if blocking else ""))
    positions = positions_that_fit(weights_bytes, kv_format, reserve_gib, slots)
    pack = Pack(budget_gib, policy, kv_format, reserve_gib, weights_bytes, weights_bytes + disk_extra_bytes, positions,
                "achievable" if fits else "unachievable", blocking)
    measured = tuple(t for t, v in OBJECTIVE_TERMS.items() if v == "measured")
    estimated = tuple(t for t, v in OBJECTIVE_TERMS.items() if v == "estimated")
    return PackReport(pack, positions < TARGET_POSITIONS,
                      budget_check(weights_bytes, kv_format, reserve_gib, slots)[0] and positions >= TARGET_POSITIONS,
                      dict(OBJECTIVE_TERMS), measured, estimated)


def generate_packs(policy: str = "unassigned", disk_extra_bytes: int | None = None) -> list[PackReport]:
    """Every budget x KV format x reserve combination (24/22/21/20 x 5 x 3)."""
    if disk_extra_bytes is None:   # host-resident n-gram table lives on disk too (estimate)
        try:
            disk_extra_bytes = int(vb.weights("radix")[2] * GIB)
        except OSError:
            disk_extra_bytes = 0
    return [make_pack(b, kv, r, policy, disk_extra_bytes)
            for b in BUDGETS_GIB for kv in KV_FORMATS for r in RESERVES_GIB]


def render(reports: list[PackReport]) -> str:
    lines = ["| budget GiB | KV | reserve | positions | status | flags | blocking constraint |", "|---|---|---:|---:|---|---|---|"]
    for r in reports:
        p = r.pack
        flags = ", ".join(f for f, on in (("below-1,081,296", r.below_target_positions), ("no-six-slots", not r.supports_six_slots)) if on)
        lines.append(f"| {p.budget_gib} | {p.kv_format} | {p.reserve_gib} | {p.kv_positions:,} | {p.status} | {flags or '-'} | {p.blocking_constraint or '-'} |")
    lines.append("\nMeasured terms: " + ", ".join(reports[0].measured_terms) + ". Estimated terms: " + ", ".join(reports[0].estimated_terms) + ".")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render(generate_packs()))
