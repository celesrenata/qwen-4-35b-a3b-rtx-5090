"""Engine-derived KV and session allocation model for Basalt qwen4exp at pin 53aa09a6 (IGNITION section 4).

Every constant below is transcribed from the pinned engine source (third_party/basalt) with its file and line of
origin. Nothing here is measured on a GPU. Three kinds of number are kept apart:

  payload   [T]  the idealised bytes of the stored K/V rows (what a format alone would cost)
  derived   [D]  what the engine's allocation code asks for, read from source (rows, indexer keys, rope tables, fixed
                 per-session regions, planner constants), including page and granule rounding bounds
  measured  [M]  residency observed on a GPU. None exists. FIRST LIGHT is the first source of [M].

The payload arithmetic in the directive (144 B per head row, 576 B per layer-position, 5,760 / 6,336 B per position)
is reproduced exactly and is the [T] figure. The [D] figure adds what the engine really allocates beside it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

GIB, MIB = 2**30, 2**20

# ---- geometry: config.json text_config, confirmed in the pack's gguf_kv and tensor shapes (docs/NATIVE_ARTIFACT_INSPECTION.md)
N_LAYERS, N_QSA, N_GDN = 40, 10, 30                    # full_attention_interval 4
N_HEAD, N_HEAD_KV, HEAD_DIM = 16, 2, 256
IDX_HEADS, IDX_DIM, IDX_BLOCK, IDX_TOP_K = 4, 128, 4, 2048
N_ROT = 64                                              # partial_rotary_factor 0.25 x 256
SSM_STATE, SSM_V_HEADS, SSM_CONV_CHANNELS, SSM_D_CONV = 128, 32, 8192, 4
PAGE_CELLS = 4                                          # include/.../kernels/qsa.hpp qsa_real_shapes: page_size = 4
MTP_QSA_LAYERS = 1                                      # one drafter layer, full attention (config mtp.layer_types)
DEVICE_MIB = 32607                                      # docs/VRAM_BUDGET.md [V], RTX 5090

# ---- bytes per stored K+V cell (both KV heads) for one layer, per --kv value (decode/layer.cpp kv_pool_bytes, kernels/kv_*.hpp)
#   fp16   2 arrays x 2 heads x 256 x 2 B
#   int8   kv_q8.hpp: codes + one fp16 scale per 64 values
#   k8v5   kv_k8v5.hpp: Q8_0 K (8 blocks x 34 B) + Q5_1 V (8 x 24 B) per head
#   k8v4   layer.cpp hybrid: INT8 K half (codes + scales) + Q4_0 V (8 x 18 B) per head
#   nvfp4  kv_q4.hpp with the fp4 flag: 8 blocks x 18 B per head and array, i.e. 16 NVFP4 groups of (8 B codes + 1 B E4M3 scale)
_CELL = {
    "fp16": N_HEAD_KV * HEAD_DIM * 2 * 2,
    "int8": N_HEAD_KV * HEAD_DIM * 2 + N_HEAD_KV * (HEAD_DIM // 64) * 2 * 2,
    "k8v5": N_HEAD_KV * (272 + 192),
    "k8v4": N_HEAD_KV * (HEAD_DIM + (HEAD_DIM // 64) * 2 + 144),
    "nvfp4": N_HEAD_KV * 144 * 2,
}
KV_FORMATS = tuple(_CELL)
# Engine-native `--kv` values for qwen4exp. `fp8` (E4M3, no scale) is not among them: the engine's `--kv fp8` is for other
# models' compressed-attention caches, so KV-1 has no native allocation to model.
KV_NOT_NATIVE = ("fp8_e4m3_no_scale",)
# The drafter's own KV state is built with the hybrid and k8v5 flags off and INT8 on (decode/mtp/load.cpp:154-156).
MTP_FALLBACK = {"k8v4": "int8", "k8v5": "int8"}


def cell_payload(fmt: str) -> int:
    """[T] K+V bytes of one layer for one position."""
    return _CELL[fmt]


def payload_bounds() -> dict:
    """The directive's conditional arithmetic bounds for NVFP4 [T]."""
    row = (HEAD_DIM // 16) * 9              # 16 blocks x (8 B codes + 1 B E4M3 scale) = 144
    layer = row * N_HEAD_KV * 2
    return {"bytes_per_head_row": row, "bytes_per_layer_position": layer,
            "backbone_bytes_per_position": layer * N_QSA, "with_mtp_bytes_per_position": layer * (N_QSA + MTP_QSA_LAYERS)}


# Indexer pooled keys: FP32 rows of idx_dim, one per idx_block cells (layer.cpp:495 `pooled_rows * idx_dim * 4`,
# kv_plan pooled_rows = max_cells / idx_block + 2). Not FP8, not compressed.
IDX_BYTES_PER_CELL = IDX_DIM * 4 // IDX_BLOCK
IDX_FIXED_PER_LAYER = (IDX_BLOCK - 1) * IDX_DIM * 4 + IDX_DIM * 4 + 16 + 2 * IDX_DIM * 4   # tail, dead, block_pos, 2 spare rows
# cos+sin tables, FP32, n_rot/2 each, built once per session and shared by its drafter state (layer.cpp:505, mtp/load.cpp:166)
ROPE_BYTES_PER_CELL = (N_ROT // 2) * 4 * 2
# qsa_buffers_bytes: `max_cells * 4` (cell scores), allocated at the session's context, not elastic
SESSION_BUFFER_BYTES_PER_CELL = 4
# decode fixed regions per session (conversation_state_sizes, conversation_state.cpp:113-117)
GDN_RECURRENCE = SSM_STATE * SSM_V_HEADS * SSM_STATE * 4
GDN_CONV = SSM_CONV_CHANNELS * (SSM_D_CONV - 1) * 4
GDN_PER_SESSION = N_GDN * (GDN_RECURRENCE + GDN_CONV)
PLE_HIST_BYTES = 9 * 8192 * 4          # NG_HIST (ngram.hpp:47) x ple_hc_dim x 4. ple_hc_dim = 8192 is read from tensor shapes, not the kernel
IDX_STATE_PER_SESSION = N_QSA * IDX_FIXED_PER_LAYER
# planner constants (load/layer_plan.cpp:41, load/cache_size.cpp): these are the engine's own budgets, not allocations
WINDOW_MIB = 96                         # kWindowMib: the verify windows, with margin
WINDOW_ROW_MIB, VERIFY_MAX_T, VERIFY_SEG_MAX_T = 6, 64, 8
SLOT_WINDOWS_MIB, LAZY_KERNELS_MIB = 24, 96
PREFILL_BASE_MIB, PREFILL_KIB_PER_TOKEN = 160, 680       # cache_size.cpp: used when the prompt path does not borrow expert slots
DEFAULT_RESERVE_MIB, FLOOR_MIB, STALL_MIB = 700, 128, 256   # options.hpp:73, serve/state.hpp:83-84
# VMM: arrays map in steps of 4 allocation granules (elastic_array.hpp `step_granules = 4`); granule is the driver's
# recommended granularity, 2 MiB on current drivers (assumed, not queried)
GRANULE_BYTES = 2 * MIB
STEP_BYTES = 4 * GRANULE_BYTES


@dataclass(frozen=True)
class Allocation:
    fmt: str
    positions: int
    slots: int
    mtp: str                               # "persistent" | "none"
    payload: dict = field(default_factory=dict)
    derived: dict = field(default_factory=dict)
    measured: dict = field(default_factory=dict)       # always empty until a GPU run fills it

    @property
    def payload_total(self) -> int:
        return sum(self.payload.values())

    @property
    def derived_total(self) -> int:
        return sum(self.derived.values())


def per_position_bytes(fmt: str, mtp: str = "persistent") -> dict:
    """[D] bytes that scale with the number of cached positions, by category."""
    mtp_fmt = MTP_FALLBACK.get(fmt, fmt)
    out = {"backbone_kv_payload": N_QSA * _cell(fmt), "backbone_indexer_keys": N_QSA * IDX_BYTES_PER_CELL,
           "rope_tables": ROPE_BYTES_PER_CELL, "session_cell_scores": SESSION_BUFFER_BYTES_PER_CELL}
    if mtp == "persistent":
        out["mtp_kv_payload"] = MTP_QSA_LAYERS * _cell(mtp_fmt)
        out["mtp_indexer_keys_unused"] = MTP_QSA_LAYERS * IDX_BYTES_PER_CELL    # state_bytes allocates pooled rows; the drafter never reads them
    return out


def _cell(fmt: str) -> int:
    return _CELL[fmt]


def fixed_per_session_bytes() -> dict:
    return {"gdn_recurrent_and_conv": GDN_PER_SESSION, "ple_history": PLE_HIST_BYTES, "qsa_indexer_tail_dead": IDX_STATE_PER_SESSION}


def granule_waste_bytes(slots: int, mtp: str = "persistent") -> tuple[int, int]:
    """[D] (min, max) bytes lost to mapping in whole 8 MiB steps. Grouped K/V ranges, one indexer range per layer and the
    rope pair are separate ranges per session; each can leave up to one step unused at its tail."""
    ranges = 1 + N_QSA + (MTP_QSA_LAYERS if mtp == "persistent" else 0) + 2
    return 0, slots * ranges * (STEP_BYTES - GRANULE_BYTES)


def planner_reserve_bytes(slots: int, chunk: int = 256, borrow_prefill: bool = True, batch: bool = True) -> dict:
    """[D] allocations the engine makes after the cache is sized and keeps room for (cache_size.cpp)."""
    out = {"verify_windows": WINDOW_MIB * MIB, "lazy_kernels": LAZY_KERNELS_MIB * MIB}
    if batch and slots >= 2:
        out["batch_window_rows"] = (VERIFY_MAX_T - VERIFY_SEG_MAX_T) * WINDOW_ROW_MIB * MIB
        out["slot_windows"] = SLOT_WINDOWS_MIB * MIB
    if not borrow_prefill:
        out["prefill_workspace"] = (PREFILL_BASE_MIB * MIB) + chunk * PREFILL_KIB_PER_TOKEN * 1024
    out["rollback_gdn_snapshot"] = GDN_PER_SESSION          # late_b += ConversationStateSizes.gdn when prompt_cache > 0
    return out


def allocation(fmt: str, positions: int, slots: int = 6, mtp: str = "persistent") -> Allocation:
    p = {"backbone_kv_payload": N_QSA * _cell(fmt) * positions}
    if mtp == "persistent":
        p["mtp_kv_payload"] = _cell(fmt) * positions
    d = {k: v * positions for k, v in per_position_bytes(fmt, mtp).items()}
    for k, v in fixed_per_session_bytes().items():
        d[k] = v * slots
    d["granule_waste_max"] = granule_waste_bytes(slots, mtp)[1]
    for k, v in planner_reserve_bytes(slots).items():
        d[k] = v
    return Allocation(fmt, positions, slots, mtp, p, d, {})


def positions_that_fit(weights_bytes: float, fmt: str, reserve_bytes: float, slots: int = 6, mtp: str = "persistent",
                       device_mib: int = DEVICE_MIB, basis: str = "derived") -> int:
    """Largest position count whose allocation fits beside the weights. basis: 'payload' (T) or 'derived' (D)."""
    free = device_mib * MIB - weights_bytes - reserve_bytes
    if basis == "payload":
        per = N_QSA * _cell(fmt) + (_cell(MTP_FALLBACK.get(fmt, fmt)) if mtp == "persistent" else 0)
        return max(int(free // per), 0)
    fixed = sum(fixed_per_session_bytes().values()) * slots + granule_waste_bytes(slots, mtp)[1] + sum(planner_reserve_bytes(slots).values())
    per = sum(per_position_bytes(fmt, mtp).values())
    return max(int((free - fixed) // per), 0)


# ---- the recalculated 60-pack matrix: weight budgets x engine-native KV formats x reserves
TARGET_POSITIONS, TARGET_SLOTS = 1_081_296, 6
BUDGETS_GIB, RESERVES_GIB = (24, 22, 21, 20), (1.5, 2.5, 3.5)


def matrix(slots: int = TARGET_SLOTS, mtp: str = "persistent") -> list[dict]:
    rows = []
    for b in BUDGETS_GIB:
        for f in KV_FORMATS:
            for r in RESERVES_GIB:
                d = positions_that_fit(b * GIB, f, r * GIB, slots, mtp)
                t = positions_that_fit(b * GIB, f, r * GIB, slots, mtp, basis="payload")
                rows.append({"budget_gib": b, "kv": f, "reserve_gib": r, "payload_positions": t, "derived_positions": d,
                             "meets_target": d >= TARGET_POSITIONS, "payload_only_meets_target": t >= TARGET_POSITIONS})
    return rows


def render_matrix(rows: list[dict] | None = None) -> str:
    rows = rows or matrix()
    out = ["| weights GiB | KV | reserve GiB | payload-only positions [T] | engine-derived positions [D] | derived meets 1,081,296 | payload-only would have met |",
           "|---:|---|---:|---:|---:|---|---|"]
    for r in rows:
        out.append(f"| {r['budget_gib']} | {r['kv']} | {r['reserve_gib']} | {r['payload_positions']:,} | {r['derived_positions']:,} | "
                   f"{'yes' if r['meets_target'] else 'no'} | {'yes' if r['payload_only_meets_target'] else 'no'} |")
    return "\n".join(out)


def render_categories(fmt: str = "nvfp4", positions: int = TARGET_POSITIONS, slots: int = TARGET_SLOTS) -> str:
    a = allocation(fmt, positions, slots)
    out = ["| category | evidence | bytes | MiB |", "|---|---|---:|---:|"]
    for k, v in a.payload.items():
        out.append(f"| {k} | [T] payload | {v:,} | {v / MIB:,.1f} |")
    for k, v in a.derived.items():
        out.append(f"| {k} | [D] derived | {v:,} | {v / MIB:,.1f} |")
    out.append(f"| **payload total** | [T] | {a.payload_total:,} | {a.payload_total / MIB:,.1f} |")
    out.append(f"| **derived total** | [D] | {a.derived_total:,} | {a.derived_total / MIB:,.1f} |")
    out.append("| measured residency | [M] | none | none |")
    return "\n".join(out)


def write_blocks(doc_path) -> None:
    """Rewrite the generated blocks `kv-alloc-categories` and `kv-alloc-matrix` of the doc; text outside them is kept."""
    import pathlib
    import re
    p = pathlib.Path(doc_path)
    text = p.read_text()
    for name, body in (("kv-alloc-categories", render_categories()), ("kv-alloc-matrix", render_matrix())):
        pat = re.compile(rf"(<!-- BEGIN GENERATED: {name} -->\n).*?(<!-- END GENERATED: {name} -->)", re.S)
        text = pat.sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)
    p.write_text(text)


if __name__ == "__main__":
    print(render_categories())
    print()
    print(render_matrix())
