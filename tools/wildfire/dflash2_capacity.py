#!/usr/bin/env python3
"""DFlash 2 capacity model for the upstream engine (bd262913), CPU only. Every constant is read from source or from the pinned checkpoint;
nothing here is measured on a GPU. Evidence classes are kept apart in the output: `source-derived` (arithmetic over the upstream code and the
checkpoint's config), `measured` (Campaign O fits of the NVFP4 KV allocation, results in docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md) and
`engine-log claim` (a line the engine prints, Campaign O o-02).
  dflash2_capacity.py [--sessions N ...] [--positions N ...] [--json OUT] [--markdown]
Sources (work/upstream/basalt, include/ and src/ of models/qwen4exp):
  Dflash2Drafter::plan_bytes   decode/dflash2.cpp:166   section + rings + taps + screen + rounded + 64 MiB
  Dflash2Drafter::load         decode/dflash2.cpp:208   the allocations that really happen (two lanes, ring cap = window + 64)
  --drafter selection          load/qfn_run.cpp:67      block drafter when the pack has dflash2 and --drafter is dflash2 or (empty on one card);
                               `if (block) o.dflash2 = model; else if (has_mtp) o.mtp = model;` so only one drafter is ever loaded
  MTP is skipped               load/sessions.cpp:394    `if (!o.mtp.empty())` guards MtpDrafter::load and its draft K/V; weights.cpp:45 plan likewise
  --spec 0|1 on --serve        cli/options.cpp:153      clears o.mtp and o.dflash2 (no drafter loaded)
  ring element type            Ring { uint16_t *k, *v } (dflash2.hpp): a fixed 16-bit cache, no --kv argument reaches Dflash2Drafter"""
import argparse
import json
import pathlib
import sys

MIB = 1 << 20
ROOT = pathlib.Path(__file__).resolve().parents[2]

# ---- the pinned checkpoint (pins/dflash2.lock, config.json)
SECTION_BYTES = 790_326_352            # model.safetensors, stored whole as the `dflash2` section
LAYERS, N_HEAD, N_KV, HEAD_DIM = 5, 16, 2, 128
N_EMBD, FF, CONV_GROUP = 2048, 6144, 16
TARGETS = 5                            # target_layer_ids 19,23,27,31,35
BLOCK, WINDOW = 8, 2048
VOCAB = 248_320
# ---- engine constants (dflash2.hpp / dflash2.cpp)
TAP_ROWS = 2048                        # Dflash2Drafter::kTapRows
RING_SLACK = 64                        # cap_ = window + 64
PLAN_SLACK = 64 * MIB                  # plan_bytes: `+ (64ull << 20)`
LANES = 2                              # lane_[2]
# ---- measured NVFP4 KV allocation (Campaign O o-05: exact over 8K-64K), bytes
MAIN_FIXED, MAIN_PER_POS = 73_575_424, 7_310
MTP_KV_FIXED, MTP_KV_PER_POS = 3_552, 705
MTP_HEAD_MIB_LOG = 279                 # engine log claim: 'basalt mtp: draft layer loaded, 279 MiB of VRAM (experts 216, dense 42)'

def ring_cap():
    return WINDOW + RING_SLACK

def kv_bytes_per_token():
    return LAYERS * 2 * N_KV * HEAD_DIM * 2           # K and V, 16-bit: 5,120

def ring_bytes(sessions):
    """Dflash2Drafter::load: per session, per layer, K and V of ring_cap positions x KV width x 2 B."""
    return sessions * LAYERS * 2 * ring_cap() * N_KV * HEAD_DIM * 2

def lane_bytes():
    """The device buffers one lane holds (load(): taps, act, ctx, kb, vb, pos3); kb and vb are R x KV fp32."""
    R, NT, N, KV = TAP_ROWS, TARGETS, N_EMBD, N_KV * HEAD_DIM
    parts = {"taps_f32": R * NT * N * 4, "act_bf16": R * NT * N * 2, "ctx_f32": R * N * 4, "kb_f32": R * KV * 4, "vb_f32": R * KV * 4,
             "pos3_i32": R * 3 * 4}
    return parts, sum(parts.values())

def plan_taps_bytes():
    """plan_bytes counts `kTapRows * targets * n_embd * (4 + 2)` once: one lane's taps and act, not two lanes and not ctx/kb/vb."""
    return TAP_ROWS * TARGETS * N_EMBD * 6

def layer_shapes():
    AQ, KV, conv = N_HEAD * HEAD_DIM, N_KV * HEAD_DIM, 4 * (N_EMBD // CONV_GROUP)
    return [(AQ, N_EMBD), (KV, N_EMBD), (KV, N_EMBD), (N_EMBD, AQ), (FF, N_EMBD), (FF, N_EMBD), (N_EMBD, FF), (conv, N_EMBD), (conv, N_EMBD)]

K_BIG = 7                              # q, k, v, o, gate, up, down

def nvfp4_bytes(rows, k):
    return rows * k // 64 * 36         # nvfp4p::bytes

def q8_bytes(rows, k):
    return rows * (k // 32) * 34

def rounded_section_bytes():
    """plan_bytes with --dflash2-weights nvfp4 (PR 1341): BF16 projections replaced by NVFP4 (q,k,v,o,gate,up,down) and Q8 (fc, convolutions);
    the selector, norms and base kernels stay as they are."""
    bf = N_EMBD * N_EMBD * TARGETS * 2
    rounded = q8_bytes(N_EMBD, N_EMBD * TARGETS)
    for i, (r, k) in enumerate(layer_shapes()):
        bf += LAYERS * r * k * 2
        rounded += LAYERS * (nvfp4_bytes(r, k) if i < K_BIG else q8_bytes(r, k))
    return SECTION_BYTES - bf + rounded, bf, rounded

def nvfp4_main_kv(positions):
    return MAIN_FIXED + MAIN_PER_POS * positions

def mtp_draft_kv(positions):
    return MTP_KV_FIXED + MTP_KV_PER_POS * positions

def model(sessions, positions, weights="bf16"):
    """Drafter allocations (bytes) for `sessions` ring sets at `positions` context positions."""
    sec = SECTION_BYTES if weights == "bf16" else rounded_section_bytes()[0]
    _, lane = lane_bytes()
    dfl = {"weights": sec, "rings": ring_bytes(sessions), "lanes_two": LANES * lane,
           "plan_taps_counted": plan_taps_bytes(), "plan_slack": PLAN_SLACK,
           "draft_kv_vs_positions": 0}                          # bounded ring: independent of positions
    dfl_total = dfl["weights"] + dfl["rings"] + dfl["lanes_two"]
    mtp_total = MTP_HEAD_MIB_LOG * MIB + mtp_draft_kv(positions)
    return {"sessions": sessions, "positions": positions, "weights": weights, "dflash2": dfl, "dflash2_total_known": dfl_total,
            "mtp_head_and_kv": mtp_total, "main_nvfp4_kv": nvfp4_main_kv(positions),
            "dflash2_minus_mtp": dfl_total - mtp_total,
            "plan_bytes_known_terms": dfl["weights"] + dfl["rings"] + dfl["plan_taps_counted"] + dfl["plan_slack"]}

def break_even_positions():
    """Positions N where the MTP's 279 MiB + 3,552 + 705 N equals the DFlash2 BF16 weights + 1 ring set + two lanes (bytes)."""
    _, lane = lane_bytes()
    dfl = SECTION_BYTES + ring_bytes(1) + LANES * lane
    return (dfl - MTP_HEAD_MIB_LOG * MIB - MTP_KV_FIXED) / MTP_KV_PER_POS

def requirement(tok_s, round_ms):
    """Committed tokens per round needed for `tok_s` at a round of `round_ms` milliseconds."""
    return tok_s * round_ms / 1000.0

def tables(sessions=(1, 6), positions=(8192, 32768, 131072, 1_572_864)):
    return [model(s, n, w) for w in ("bf16", "nvfp4") for s in sessions for n in positions]

def markdown(rows):
    h = "| weights | sessions | positions | DFlash2 weights | rings | 2 lanes | DFlash2 known total | MTP head + draft KV | DFlash2 - MTP | main NVFP4 KV |\n|---|---|---|---|---|---|---|---|---|---|\n"
    f = lambda b: f"{b / MIB:,.1f} MiB"
    return h + "".join(f"| {r['weights']} | {r['sessions']} | {r['positions']:,} | {f(r['dflash2']['weights'])} | {f(r['dflash2']['rings'])} | "
                       f"{f(r['dflash2']['lanes_two'])} | {f(r['dflash2_total_known'])} | {f(r['mtp_head_and_kv'])} | {f(r['dflash2_minus_mtp'])} | {f(r['main_nvfp4_kv'])} |\n"
                       for r in rows)

def document():
    parts, lane = lane_bytes()
    sec, bf, rnd = rounded_section_bytes()
    return {"evidence_class": "source-derived (arithmetic over upstream bd262913 and the pinned checkpoint) except main/draft KV equations (measured, Campaign O) and the MTP head (engine-log claim)",
            "draft_kv_bytes_per_token": kv_bytes_per_token(), "ring_cap_positions": ring_cap(), "ring_bytes_per_session": ring_bytes(1),
            "lane_parts": parts, "lane_bytes": lane, "lanes_bytes": LANES * lane, "plan_taps_counted": plan_taps_bytes(),
            "plan_understates_lanes_by": LANES * lane - plan_taps_bytes() - PLAN_SLACK,
            "nvfp4_projection_rounding": {"section_bytes": sec, "bf16_projection_bytes": bf, "rounded_projection_bytes": rnd, "saved_bytes": SECTION_BYTES - sec,
                                         "saved_mib": (SECTION_BYTES - sec) / MIB,
                                         "claim_pr1341_net_mib": 306, "note": "PR 1341's 306 MiB is an external claim, net of the rounded formats' own workspace; this is the weights-only difference"},
            "break_even_positions_bf16_one_session": break_even_positions(),
            "throughput_requirement": {"round_ms": 5.02, "tok_s_412": requirement(412, 5.02), "tok_s_600": requirement(600, 5.02)},
            "rows": tables()}

def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", metavar="OUT")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args(argv)
    d = document()
    if a.markdown:
        print(markdown(d["rows"]))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    if not (a.markdown or a.json):
        print(json.dumps({k: v for k, v in d.items() if k != "rows"}, indent=1, sort_keys=True))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
