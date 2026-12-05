#!/usr/bin/env python3
"""HAWKEYE: the engine's KV/session allocation by component, recomputed from the source formulas of UPSTREAM bd262913 (CPU only).
Evidence classes are kept apart: every formula below is `source-derived` (transcribed from work/upstream/basalt with file:line); the
only `measured` values are the Campaign O o-05 `kv cuda0` / `kv draft cuda0` byte counts (results/overdrive/raw/co-w1-r1/o-05-kv-alloc-and-dispatch,
docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 6). `check()` recomputes those measured points to the byte from the formulas.
  alloc_breakdown.py table [--tokens N ...]   component table (markdown) of the main session and the MTP draft state
  alloc_breakdown.py check                    recompute every measured point, print the max difference (exit 1 when any is not 0)
  alloc_breakdown.py stretch                  the 1,572,864-position arithmetic (FP8 indexer, DFlash2 in place of the MTP)
Geometry: Qwen4-35B-A3B = shape kA3b (shape.hpp:28) + ModelGeometry defaults (layout.hpp:27-60): 40 layers, every 4th full attention (10),
30 GDN layers; K = n_expert_used = 8 is taken from the model (load/model.cpp:36); the byte counts do not discriminate K = 8 from 10 (see
`k_sensitivity`), the doc says so."""
import argparse
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dflash2_capacity as dc  # noqa: E402

MIB = 1 << 20

# ---- geometry (all from UPSTREAM bd262913 include/basalt/models/qwen4exp)
G = dict(n_embd=2048, n_layers=40, qsa_interval=4, ssm_state_size=128, ssm_v_heads=32, ssm_d_conv=4, ssm_conv_channels=8192,
         ssm_value_dim=4096, n_head=16, n_head_kv=2, head_dim=256, idx_q_heads=4, idx_key_dim=128, idx_top_k=2048, idx_block=4,
         n_rot=64, hc=4, hc_lr=256, n_expert=256, n_ff=512, page_size=4, ple_hc_dim=8192, ng_hist=9)
G["n_qsa"] = G["n_layers"] // G["qsa_interval"]
G["n_gdn"] = G["n_layers"] - G["n_qsa"]
K_USED = 8
Q8K_BLOCK, Q8K_BYTES = 256, 292           # layer.cpp:44-45
TOPK_MAX_CELLS = 32768                     # qsa.hpp:278 kTopkMaxCells
CHUNK = 64                                 # qsa_decode_attn_body.inc:8
SESSION_ALIGN, SESSION_TRAILER = 256, 4096  # session.cpp:23, :68
FORMATS = ("nvfp4", "fp16")

# file:line of each term (bd262913)
REF = {
    "kv_pool": "decode/layer.cpp:478-491 kv_pool_bytes (+ 4 * 16 at :505); nvfp4: kv_q4_bytes_per_cell = 2 x 144 x 2 = 576 B (kernels/kv_q4.hpp:35), + 64 at :488",
    "page_table": "decode/layer.cpp:506 pages * 4; kv_plan :459 pages = ceil(max_cells / page_size), page_size = 4 (kernels/qsa.hpp:112)",
    "idx_tail": "decode/layer.cpp:508 (idx_block - 1) * idx_dim * 4",
    "idx_dead": "decode/layer.cpp:509 idx_dim * 4",
    "idx_pooled": "decode/layer.cpp:510 pooled_rows * idx_dim * 4; kv_plan :461 pooled_rows = max_cells / idx_block + 2",
    "rope": "decode/layer.cpp:512 max_cells * (n_rot / 2) * 4 * 2, first QSA state only (session.cpp:63)",
    "step_pos": "decode/layer.cpp:511 block_pos 16, :513 qsa_step_bytes = 4 x int32 (kernels/qsa.hpp:165), :514 pos_dev n_head * 4",
    "qsa_state_align": "decode/layer.cpp:515 align_up16 + 256",
    "qsa_buffers": "decode/layer.cpp:1040-1052 qsa_buffers_bytes (cell_scores max_cells * 4 at :1050)",
    "gdn_scratch": "decode/layer.cpp:143 gdn_buffers_bytes (includes one layer's state and conv state)",
    "gdn_state": "decode/session.cpp:60 gdn_n * gdn_state_floats * 4 (30 layers; gdn_state_floats session.cpp:36)",
    "moe_buffers": "decode/layer.cpp:267 moe_buffers_bytes(g, K)",
    "block_buffers": "decode/layer.cpp:1382 block_buffers_bytes",
    "ple_hist": "decode/session.cpp:46 NG_HIST (9) x ple_hc_dim (8192) x 4 (kernels/ngram.hpp:47)",
    "session_pad": "decode/session.cpp:68 align_up(n, 256) + 4096",
    "printed_by": "load/sessions.cpp:389 LoadProgress::kv(cuda0, solo_kv_bytes + mapped) with solo_kv_bytes = session_bytes (sessions.cpp:~212); core/load_progress.hpp:150",
    "draft_printed_by": "decode/mtp/load.cpp:231 LoadProgress::kv(cuda, draft_kv_bytes, max_cells, \"draft\", ...) with sb = qsa_state_bytes(g, max_cells, false, ring) (:160, ring -1 = fully resident)",
}


def a16(n):
    return (n + 15) & ~15


def q8k(n):
    return (n // Q8K_BLOCK) * Q8K_BYTES


def cell_bytes(fmt):
    """Bytes of one K+V cell of one layer."""
    if fmt == "nvfp4":
        return G["n_head_kv"] * (G["head_dim"] // 32 * 18) * 2          # 8 blocks x 18 B per head and array: 144 x 2 heads x 2 = 576
    if fmt == "fp16":
        return G["n_head_kv"] * G["head_dim"] * 2 * 2                   # 2,048
    raise ValueError(fmt)


def qsa_state(mc, fmt, rope, k_used=K_USED):
    """qsa_state_bytes components of ONE QSA layer's state (decode/layer.cpp:498). Not elastic (generate mode)."""
    pages = (mc + G["page_size"] - 1) // G["page_size"]
    pooled_rows = mc // G["idx_block"] + 2
    pool = pages * G["page_size"] * cell_bytes(fmt) + (64 if fmt == "nvfp4" else 0) + 4 * 16
    parts = {"kv_pool": pool, "page_table": pages * 4, "idx_tail": (G["idx_block"] - 1) * G["idx_key_dim"] * 4,
             "idx_dead": G["idx_key_dim"] * 4, "idx_pooled": pooled_rows * G["idx_key_dim"] * 4,
             "rope": mc * (G["n_rot"] // 2) * 4 * 2 if rope else 0, "step_pos": 16 + 16 + G["n_head"] * 4}
    listed = sum(parts.values())
    total = a16(listed) + 256
    parts["qsa_state_align"] = total - listed
    return parts, total


def gdn_buffers():
    C, V, S, H = G["ssm_conv_channels"], G["ssm_value_dim"], G["ssm_state_size"], G["ssm_v_heads"]
    parts = [q8k(G["n_embd"]), (G["n_embd"] // 32) * 34, G["n_embd"] * 2, C * 4, C * 4, C * 4, H * 4, H * 4, H * 4, H * S * 4, V * 4, V * 4,
             q8k(V), (V // 32) * 34, S * H * S * 4, C * (G["ssm_d_conv"] - 1) * 4]
    return sum(a16(p) for p in parts)


def gdn_state_floats():
    return G["ssm_state_size"] * G["ssm_v_heads"] * G["ssm_state_size"] + G["ssm_conv_channels"] * (G["ssm_d_conv"] - 1)


def shared_expert_scratch(ff):
    return a16(ff * 4) * 2 + a16((ff // 32) * 34) + a16((ff // 256) * 292) + 32      # shared_expert.cu:148


def moe_buffers(k_used=K_USED):
    n = G["n_embd"]
    parts = [n * 2, n * 2, G["n_expert"] * 4, k_used * 4, k_used * 4, n * 4, shared_expert_scratch(G["n_ff"]), (n // 32) * 34, q8k(n),
             G["n_ff"] * 4, G["n_ff"] * 4, (n // 32) * 36]       # native_q8_1_bytes(n, 1): n/32 Q81Block of 36 B (native_mmvq.cu:1996, :62)
    return sum(a16(p) for p in parts)


def block_buffers():
    hc_dim = G["hc"] * G["n_embd"]
    gr = a16(hc_dim * 4) + a16(hc_dim * 4) + a16(G["hc_lr"] * 4)                 # gr_workspace_init: xn, gated, lo (gr.cu:30)
    n = hc_dim * 4 + G["n_embd"] * 4 * 2 + G["hc"] * 4 + G["hc"] * 4 * 2 + 32 + q8k(G["n_embd"]) + gr
    return a16(n) + 256


def qsa_buffers(mc):
    cap = min(TOPK_MAX_CELLS, G["idx_top_k"] + G["idx_block"] - 1)              # qsa_selection_width (qsa.hpp:130)
    chunks = (cap + CHUNK - 1) // CHUNK
    hd, nh, nkv = G["head_dim"], G["n_head"], G["n_head_kv"]
    cell_scores = mc * 4
    rest = (q8k(G["n_embd"]) + (G["n_embd"] // 32) * 34 + G["n_embd"] * 2 + nh * 2 * hd * 4 + nh * hd * 4 + nkv * hd * 4 * 2 + G["idx_key_dim"] * 4
            + G["idx_q_heads"] * G["idx_key_dim"] * 4 + cap * 4 + cap * nkv * hd * 2 * 2 + nh * hd * 4 + nh * hd * 2 + nh * hd * 4
            + q8k(nh * hd) + (chunks * nh * (hd + 2) + 64) * 4 + 16)            # qsa_decode_attn_scratch_floats (qsa_decode_attn_body.inc:344)
    total = a16(rest + cell_scores) + 256
    return {"cell_scores": cell_scores, "other_scratch_and_align": total - cell_scores}, total


def session(mc, fmt="nvfp4", k_used=K_USED):
    """Components of session_bytes (decode/session.cpp:50) = the `kv cuda0` value of a solo generate-mode session."""
    first_parts, first = qsa_state(mc, fmt, True)
    rest_parts, rest = qsa_state(mc, fmt, False)
    qb_parts, qb = qsa_buffers(mc)
    comp = {"gdn_scratch": gdn_buffers(), "gdn_state": G["n_gdn"] * gdn_state_floats() * 4, "qsa_first_state": first,
            "qsa_other_states": (G["n_qsa"] - 1) * rest, "qsa_buffers": qb, "moe_buffers": moe_buffers(k_used), "block_buffers": block_buffers(),
            "ple_hist": G["ng_hist"] * G["ple_hc_dim"] * 4}
    n = sum(comp.values())
    total = (n + SESSION_ALIGN - 1) // SESSION_ALIGN * SESSION_ALIGN + SESSION_TRAILER
    comp["session_pad"] = total - n
    detail = {"qsa_first_state": first_parts, "qsa_other_state_each": rest_parts, "qsa_buffers": qb_parts}
    return comp, total, detail


def draft(mc, fmt="nvfp4"):
    """The MTP draft state: qsa_state_bytes(g, max_cells, with_rope=false, ring=-1) (decode/mtp/load.cpp:160). Fully resident, indexer rows allocated."""
    parts, total = qsa_state(mc, fmt, False)
    return parts, total


def slot_state(mc, fmt="nvfp4"):
    """slot_state_bytes (decode/session.cpp:138): what a batch slot past the first holds, SOURCE-DERIVED, never measured in this repo's evidence.
    GDN state of 30 layers, 10 QSA states without the rope tables (borrowed), the PLE history; the scratch a window runs on is the verifier's, not the slot's."""
    _, rest = qsa_state(mc, fmt, False)
    n = ((G["n_gdn"] * gdn_state_floats() * 4 + SESSION_ALIGN - 1) // SESSION_ALIGN * SESSION_ALIGN
         + (G["n_qsa"] * rest + SESSION_ALIGN - 1) // SESSION_ALIGN * SESSION_ALIGN
         + (G["ng_hist"] * G["ple_hc_dim"] * 4 + SESSION_ALIGN - 1) // SESSION_ALIGN * SESSION_ALIGN)
    return n + SESSION_TRAILER


def per_position_slope(fmt="nvfp4"):
    """Bytes per cached position of the main session, by component (differenced between two context sizes; linearity is checked by `check`)."""
    a, b = 8192, 16384
    ca, ta, da = session(a, fmt)
    cb, tb, db = session(b, fmt)
    out = {}
    for k in ("qsa_first_state", "qsa_other_states", "qsa_buffers"):
        out[k] = (cb[k] - ca[k]) / (b - a)
    for kk in ("kv_pool", "page_table", "idx_pooled", "rope"):
        out[kk] = (db["qsa_first_state"][kk] - da["qsa_first_state"][kk] + (G["n_qsa"] - 1) * (db["qsa_other_state_each"][kk] - da["qsa_other_state_each"][kk])) / (b - a)
    out["cell_scores"] = (db["qsa_buffers"]["cell_scores"] - da["qsa_buffers"]["cell_scores"]) / (b - a)
    out["total"] = (tb - ta) / (b - a)
    return out


def fixed_and_slope(points):
    """Least-squares-free exact line through (n, bytes) points; raises when the points are not one straight line."""
    (n0, y0), (n1, y1) = points[0], points[-1]
    slope = (y1 - y0) // (n1 - n0)
    fixed = y0 - slope * n0
    for n, y in points:
        if fixed + slope * n != y:
            raise ValueError(f"not a line at {n}: {y} vs {fixed + slope * n}")
    return fixed, slope


# ---- measured points (Campaign O o-05 and Campaign R; docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 6)
MEASURED = {
    ("nvfp4", "main"): {8192: 133_458_944, 16384: 193_342_464, 32768: 313_109_504, 65536: 552_643_584},
    ("nvfp4", "draft"): {8192: 5_778_912, 16384: 11_554_272, 32768: 23_104_992, 65536: 46_206_432},
    ("fp16", "main"): {8192: 254_044_416, 16384: 434_514_176, 32768: 795_453_696},
    ("fp16", "draft"): {8192: 17_837_472, 16384: 35_671_456, 32768: 71_339_424},
}
EQUATIONS = {("nvfp4", "main"): (73_575_424, 7_310), ("nvfp4", "draft"): (3_552, 705), ("fp16", "main"): (73_574_656, 22_030),
             ("fp16", "draft"): (3_488, 2_177)}


def check():
    """Rows (fmt, part, tokens, measured, computed, difference)."""
    rows = []
    for (fmt, part), pts in MEASURED.items():
        for n, m in pts.items():
            c = session(n, fmt)[1] if part == "main" else draft(n, fmt)[1]
            rows.append((fmt, part, n, m, c, c - m))
    return rows


def k_sensitivity():
    """Whether the measured `kv cuda0` bytes tell K = 8 from K = 10: totals at 8,192 tokens for each K."""
    return {k: session(8192, "nvfp4", k)[1] for k in (8, 10)}


def hypothesis():
    """The owner's decomposition of the 7,310 B/position main slope: 5,760 + 1,280 + 270."""
    s = per_position_slope("nvfp4")
    kv = s["kv_pool"]
    idx = s["idx_pooled"]
    other = s["total"] - kv - idx
    return {"slope": s["total"], "attention_kv_codes_and_scales": kv, "fp32_indexer_pooled_keys": idx, "other": other,
            "other_terms": {"rope_tables": s["rope"], "cell_scores_buffer": s["cell_scores"], "page_table": s["page_table"]}}


def decomposition(fmt="nvfp4"):
    """The two exact equations as component sums: for each leaf term its fixed part (bytes at zero positions) and its bytes per position.
    Leaves are computed at 8,192 and 16,384 tokens and differenced; `check_decomposition` asserts that they add up to the measured equation."""
    a, b = 8192, 16384
    ca, ta, da = session(a, fmt)
    cb, tb, db = session(b, fmt)

    def leaf(name, va, vb):
        slope = (vb - va) / (b - a)
        return name, va - slope * a, slope

    leaves = [leaf("gdn_scratch (one layer's scratch, state and conv state included)", ca["gdn_scratch"], cb["gdn_scratch"]),
              leaf("gdn_state (30 layers x recurrent + conv)", ca["gdn_state"], cb["gdn_state"])]
    for key, label in (("kv_pool", "attention K/V codes + scales (10 layers)"), ("page_table", "page tables (10 layers)"),
                       ("idx_pooled", "FP32 pooled indexer keys (10 layers)"), ("rope", "RoPE cos+sin tables (first state only)"),
                       ("idx_tail", "indexer tail (10 layers)"), ("idx_dead", "indexer dead row (10 layers)"),
                       ("step_pos", "block_pos + step counts + pos_dev (10 layers)"), ("qsa_state_align", "QSA state 16-byte align + 256 trailer (10 layers)")):
        va = da["qsa_first_state"][key] + (G["n_qsa"] - 1) * da["qsa_other_state_each"][key]
        vb = db["qsa_first_state"][key] + (G["n_qsa"] - 1) * db["qsa_other_state_each"][key]
        leaves.append(leaf(label, va, vb))
    leaves.append(leaf("cell_scores buffer (max_cells x 4)", da["qsa_buffers"]["cell_scores"], db["qsa_buffers"]["cell_scores"]))
    leaves.append(leaf("other QSA scratch + align", da["qsa_buffers"]["other_scratch_and_align"], db["qsa_buffers"]["other_scratch_and_align"]))
    for k, label in (("moe_buffers", "MoE buffers"), ("block_buffers", "block buffers"), ("ple_hist", "PLE history"), ("session_pad", "session align 256 + 4,096")):
        leaves.append(leaf(label, ca[k], cb[k]))
    return leaves


def check_decomposition(fmt="nvfp4"):
    leaves = decomposition(fmt)
    fixed, slope = EQUATIONS[(fmt, "main")]
    return sum(f for _, f, _ in leaves) == fixed and sum(s for _, _, s in leaves) == slope


def draft_decomposition(fmt="nvfp4"):
    a, b = 8192, 16384
    pa, _ = draft(a, fmt)
    pb, _ = draft(b, fmt)
    return [(k, pa[k] - (pb[k] - pa[k]) / (b - a) * a, (pb[k] - pa[k]) / (b - a)) for k in pa]


def render_equations():
    out = []
    for fmt in FORMATS:
        for part, leaves in (("main (`kv cuda0`)", decomposition(fmt)), ("MTP draft (`kv draft cuda0`)", draft_decomposition(fmt))):
            f, s = EQUATIONS[(fmt, "main" if part.startswith("main") else "draft")]
            out.append(f"**{fmt.upper()} {part}** = {f:,} B + {s:,} B per position\n")
            out.append("| term | fixed B | B per position |\n|---|---:|---:|\n")
            for name, fx, sl in leaves:
                if fx == 0 and sl == 0:
                    continue
                out.append(f"| {name} | {fx:,.0f} | {sl:,.0f} |\n")
            out.append(f"| **sum** | **{sum(x for _, x, _ in leaves):,.0f}** | **{sum(y for _, _, y in leaves):,.0f}** |\n\n")
    return "".join(out)


def render_checks():
    out = ["| format | state | tokens | measured B | recomputed B | difference |\n|---|---|---:|---:|---:|---:|\n"]
    for fmt, part, n, m, c, d in check():
        out.append(f"| {fmt} | {part} | {n:,} | {m:,} | {c:,} | {d} |\n")
    return "".join(out)


def render_stretch():
    r = stretch()
    out = [f"Free VRAM at zero context {r['free_zero_context_MiB']:,} MiB (Campaign R); requirement at {r['positions']:,} positions.\n\n",
           "| configuration | main B/position | main KV MiB | drafter MiB | needs MiB | free left MiB | positions that fit | reaches 1,572,864 |\n|---|---:|---:|---:|---:|---:|---:|---|\n"]
    for name, c in r["configs"].items():
        out.append(f"| {name} | {c['main_slope_B_per_pos']:,.0f} | {c['main_B'] / MIB:,.1f} | {c['drafter_B'] / MIB:,.1f} | {c['need_MiB']:,.1f} | {c['free_left_MiB']:,.1f} | "
                   f"{c['positions_fitting']:,} | {'yes' if c['reaches_stretch'] else 'no'} |\n")
    return "".join(out)


def write_blocks(doc_path):
    """Rewrite the generated blocks of docs/HAWKEYE_ALLOCATION.md; text outside them is kept."""
    import re
    p = pathlib.Path(doc_path)
    text = p.read_text()
    blocks = {"hawkeye-components": markdown_table(), "hawkeye-equations": render_equations(), "hawkeye-checks": render_checks(),
              "hawkeye-stretch": render_stretch()}
    for name, body in blocks.items():
        pat = re.compile(rf"(<!-- BEGIN GENERATED: {name} -->\n).*?(<!-- END GENERATED: {name} -->)", re.S)
        text = pat.sub(lambda m: m.group(1) + body + m.group(2), text)
    p.write_text(text)


# ---- stretch arithmetic ---------------------------------------------------------------------------------------
STRETCH = 1_572_864
FREE_ZERO_CTX_MIB = 10_046       # Campaign R: free VRAM at zero context, fp16 whole-card fit, 1,024 MiB reserve kept (docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 6)
IDX_FP32_PER_POS = G["n_qsa"] * G["idx_key_dim"] * 4 // G["idx_block"]                   # 1,280
IDX_CODES_PER_POS = G["n_qsa"] * G["idx_key_dim"] // G["idx_block"]                       # 320: E4M3 codes only
IDX_ROW_SCALE_PER_POS = G["n_qsa"] * 4 / G["idx_block"]                                   # 10: one FP32 scale per 128-value row
IDX_G32_SCALE_PER_POS = G["n_qsa"] * (G["idx_key_dim"] // 32) * 4 / G["idx_block"]        # 40: four FP32 scales per row


def indexer_saving(mode):
    """Bytes per position saved on the 10 main indexer layers. codes: the 1,280 -> 320 of the owner's figure (no scale stored);
    row: codes + one FP32 scale per row (330, the spec); g32: codes + four scales per row (360)."""
    stored = {"codes_only": IDX_CODES_PER_POS, "row": IDX_CODES_PER_POS + IDX_ROW_SCALE_PER_POS, "g32": IDX_CODES_PER_POS + IDX_G32_SCALE_PER_POS}[mode]
    return IDX_FP32_PER_POS - stored, stored


def stretch(free_mib=FREE_ZERO_CTX_MIB, n=STRETCH):
    """Source-derived arithmetic: VRAM the KV-related allocations need at `n` positions in each configuration and what is left of `free_mib`.
    Counting rule (no double count): the FP8 indexer saving is taken on the MAIN session's 10 layers only; the MTP draft state's own indexer
    rows (128 B/position, allocated and never read) are inside `mtp_draft`, and disappear WITH the MTP when DFlash2 replaces it, so the
    drafter-side FP8 saving is counted in no row. `free_mib` is assumed to be measured with the MTP head and its draft state loaded (the
    MTP head 279 MiB is the engine-log claim of Campaign O); if it was not, every DFlash2 row moves by +279 MiB (see `free_without_mtp_head_note`)."""
    main_fixed, main_slope = EQUATIONS[("nvfp4", "main")]
    mtp_fixed, mtp_slope = EQUATIONS[("nvfp4", "draft")]
    free = free_mib * MIB
    save_row, _ = indexer_saving("row")
    save_codes, _ = indexer_saving("codes_only")
    save_g32, _ = indexer_saving("g32")
    cfgs = {}
    cfgs_kind = {}
    mtp_total = mtp_fixed + mtp_slope * n
    head = dc.MTP_HEAD_MIB_LOG * MIB
    _, lane = dc.lane_bytes()
    df2_fixed_bf16 = dc.SECTION_BYTES + dc.ring_bytes(1) + dc.LANES * lane
    df2_fixed_nvfp4 = dc.rounded_section_bytes()[0] + dc.ring_bytes(1) + dc.LANES * lane
    # the MTP head and draft state are in the baseline; DFlash2 replaces both
    def row(name, kind, slope_b, extra_fixed, note):
        cfgs_kind[name] = kind
        fixed_drafter = {"mtp": head + mtp_total, "df2_bf16": df2_fixed_bf16, "df2_nvfp4": df2_fixed_nvfp4}[kind]
        main_B = main_fixed + slope_b * n
        need = main_B + fixed_drafter
        # positions that fit: free = main_fixed + slope*N + drafter_fixed (+ mtp slope*N for the MTP) -> N
        dslope = mtp_slope if kind == "mtp" else 0
        dfix = (head + mtp_fixed) if kind == "mtp" else fixed_drafter
        fit = int((free - main_fixed - dfix) // (slope_b + dslope))
        cfgs[name] = {"main_slope_B_per_pos": slope_b, "main_B": main_B, "drafter_B": fixed_drafter, "need_MiB": need / MIB,
                      "free_left_MiB": (free - need) / MIB, "positions_fitting": fit, "reaches_stretch": fit >= n, "note": note}
    row("baseline_mtp", "mtp", main_slope, 0, "NVFP4 KV, MTP head + persistent MTP draft KV (705 N + 3,552)")
    row("fp8_idx_row_mtp", "mtp", main_slope - save_row, 0, f"main indexer FP8 + one FP32 scale per row: saves {save_row:g} B/position")
    row("fp8_idx_codes_only_mtp", "mtp", main_slope - save_codes, 0, f"the owner's 1,280 -> 320 (no scale stored): saves {save_codes:g} B/position")
    row("dflash2_bf16", "df2_bf16", main_slope, 0, "DFlash2 BF16 weights + 1 ring set + 2 lanes in place of the MTP head and draft KV")
    row("dflash2_nvfp4", "df2_nvfp4", main_slope, 0, "DFlash2 with --dflash2-weights nvfp4 (PR 1341)")
    row("fp8_idx_row_dflash2_bf16", "df2_bf16", main_slope - save_row, 0, "FP8 indexer (row scale) and DFlash2 BF16: savings are on disjoint terms")
    row("fp8_idx_row_dflash2_nvfp4", "df2_nvfp4", main_slope - save_row, 0, "FP8 indexer (row scale) and DFlash2 NVFP4 projections")
    row("fp8_idx_g32_dflash2_nvfp4", "df2_nvfp4", main_slope - save_g32, 0, "FP8 indexer (per-32 scale) and DFlash2 NVFP4 projections")
    return {"positions": n, "free_zero_context_MiB": free_mib, "configs": cfgs,
            "free_without_mtp_head_note": "if the 10,046 MiB was measured without the 279 MiB MTP head, add 279 MiB of requirement to every dflash2_* row and none to the MTP rows"}


def markdown_table(mc_list=(8192, 16384, 32768, 65536), fmt="nvfp4"):
    names = ["gdn_scratch", "gdn_state", "qsa_first_state", "qsa_other_states", "qsa_buffers", "moe_buffers", "block_buffers", "ple_hist", "session_pad"]
    head = "| component | " + " | ".join(f"{n:,}" for n in mc_list) + " |\n|---|" + "---:|" * len(mc_list) + "\n"
    rows = {n: [] for n in names}
    totals = []
    for mc in mc_list:
        comp, total, _ = session(mc, fmt)
        for n in names:
            rows[n].append(comp[n])
        totals.append(total)
    body = "".join(f"| {n} | " + " | ".join(f"{v:,}" for v in rows[n]) + " |\n" for n in names)
    return head + body + "| **session_bytes (`kv cuda0`)** | " + " | ".join(f"**{t:,}**" for t in totals) + " |\n"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("table", "check", "stretch", "hypothesis", "write-doc"))
    ap.add_argument("--doc", default=str(pathlib.Path(__file__).resolve().parents[2] / "docs" / "HAWKEYE_ALLOCATION.md"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "table":
        print(markdown_table())
        return 0
    if a.cmd == "check":
        rows = check()
        bad = [r for r in rows if r[5] != 0]
        for r in rows:
            print(*r)
        print("max |difference| =", max(abs(r[5]) for r in rows))
        return 1 if bad else 0
    if a.cmd == "write-doc":
        write_blocks(a.doc)
        return 0
    if a.cmd == "hypothesis":
        print(json.dumps(hypothesis(), indent=1))
        return 0
    print(json.dumps(stretch(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
