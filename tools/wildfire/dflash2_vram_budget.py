#!/usr/bin/env python3
"""G-02 explicit VRAM budget and the cause of `verify: needs the profile-filled VRAM expert tier ... with --expert-cache auto, no VRAM was left for it` (CPU only).
  dflash2_vram_budget.py budget --engine-log LOG [--reference-log LOG] [--context N | --prompt-tokens P --max-new M] [--source work/upstream/basalt] [--json OUT]
  dflash2_vram_budget.py residency --engine-log LOG                 the three engine lines that prove the expert tier is resident
Every constant is read from the engine log it is given (G-02's own, or G-01's for the working configuration) or from the sources named below; the arithmetic
of the engine's `--expert-cache auto` (load/cache_size.cpp) is replayed and must return the slot count the log shows. Evidence classes: `log` (an engine line),
`source` (read in work/upstream/basalt bd262913), `derived` (arithmetic over those), `difference` (the gap between two log lines, not attributed).
Sources: load/cache_size.cpp (auto sizing: slots = (free - reserve) / slot bytes, capped at the profile; reserve = --reserve + prefill + draft head + what loads after),
load/token_path.cpp (`graph_hits = hit_fn != nullptr && !profile.empty() && !o.no_pool`; the device residency table `thits.d_res` is filled only when
`graph_hits && !o.no_capture`), decode/verify/lifecycle.cpp (`!g.dense() && (hits.d_res == nullptr || hits.cache_base == nullptr || hits.blob <= 0)` is the failing test:
a null table, not a byte count), decode/dflash2.cpp (plan_bytes, load), decode/dflash2_dump.hpp patch 0014/0018 (host copies only)."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dflash2_capacity as cap  # noqa: E402

MIB, GIB = 1 << 20, 1 << 30
SAFETY_RESERVE_MIB = 1024          # --vram-reserve default; never lowered by this budget
MIN_DIAG_CONTEXT = 4096            # the engine backs 4096 KV cells per session ("elastic KV: 4096 cells backed"); below it nothing is saved
CONTEXT_STEP = 2048                # the drafter's sliding window: contexts are rounded to it
DRAFT_BLOCK = 8
CONTEXT_MARGIN = 64
RESIDENCY_LINES = {
    "expert_cache_slots": re.compile(r"expert cache (\d+) slots, ([\d.]+) GiB of VRAM"),
    "prefilled_from_profile": re.compile(r"pre-filled (\d+) of (\d+) slots from the profile"),
    "vram_resident": re.compile(r"(100% VRAM resident|experts live in VRAM [\d.]+ GiB \(100%\))"),
}
ERR_RE = re.compile(r"verify: needs the profile-filled VRAM expert tier")


def parse_log(text: str) -> dict:
    """Facts of one engine log (the first start in the file: the engine retries, every try prints the same lines)."""
    def first(rx):
        m = re.search(rx, text)
        return m.groups() if m else None
    f: dict = {}
    if (m := first(r"1 slot sessions on CUDA0 \([\d.]+ GiB in all\); ([\d.]+) GiB free")):
        f["free_after_sessions_gib"] = float(m[0])
    if (m := first(r"expert cache auto: ([\d.]+) GiB free, (\d+) MiB reserved(?: \([^)]*\))? \(\+(\d+) MiB for the draft head, \+(\d+) MiB for what loads after\) -> (\d+) slots")):
        f.update(free_at_sizing_gib=float(m[0]), reserve_mib=int(m[1]), draft_head_mib=int(m[2]), late_mib=int(m[3]), auto_slots=int(m[4]))
    if (m := first(r"profile \S+: (\d+) ranked pairs, built for (\d+) slots")):
        f["profile_slots"] = int(m[1])
    if (m := first(r"pre-filled (\d+) of (\d+) slots from the profile \((\d+) MB")):
        f.update(prefilled=int(m[0]), prefilled_of=int(m[1]), prefilled_mb=int(m[2]))
    if (m := first(r"expert cache (\d+) slots, ([\d.]+) GiB of VRAM")):
        f.update(cache_slots=int(m[0]), cache_gib=float(m[1]))
    if (m := first(r"hc8: 8-bit hyper-connection copies, (\d+) MiB of VRAM")):
        f["hc8_mib"] = int(m[0])
    if (m := first(r"dflash2: weights requested=(\w+) loaded=(\w+) .*device_weight_bytes=(\d+)")):
        f.update(dflash2_requested=m[0], dflash2_loaded=m[1], dflash2_device_weight_bytes=int(m[2]))
    if (m := first(r"verify: window up to (\d+) tokens, ([\d.]+) MiB of device buffers")):
        f.update(verify_window_tokens=int(m[0]), verify_buffers_mib=float(m[1]))
    if (m := first(r"serve: (\d+) MiB of VRAM free with everything loaded")):
        f["free_everything_loaded_mib"] = int(m[0])
    if (m := first(r"the prompt path borrows (\d+) CUDA0 cache slots \(([\d.]+) GiB\)")):
        f.update(prompt_path="borrows", prompt_borrow_slots=int(m[0]))
    elif "the prompt path allocates its own buffers" in text:
        f["prompt_path"] = "own_buffers"
    if (m := first(r"elastic KV: (\d+) cells backed per session")):
        f["elastic_kv_cells"] = int(m[0])
    if (m := first(r"(\d+) slots: ([\d.]+) GiB of KV cache and state per slot \((\d+) tokens\)")):
        f.update(kv_gib_per_slot=float(m[1]), kv_tokens=int(m[2]))
    f["verify_error"] = bool(ERR_RE.search(text))
    f["no_pool"] = "(UNUSED: --no-pool)" in text
    f["residency_lines"] = {k: bool(rx.search(text)) for k, rx in RESIDENCY_LINES.items()}
    return f


def residency_check(text: str) -> dict:
    """The corrected cell's residency gate: the cache holds the whole profile and says so (all three lines, equal counts)."""
    f = parse_log(text)
    why = [k for k, v in f["residency_lines"].items() if not v]
    ok = not why
    if ok and f.get("prefilled") != f.get("prefilled_of"):
        ok, why = False, [f"pre-filled {f.get('prefilled')} of {f.get('prefilled_of')} slots"]
    if ok and f.get("cache_slots") != f.get("prefilled_of"):
        ok, why = False, [f"cache {f.get('cache_slots')} slots but the profile fill is {f.get('prefilled_of')}"]
    return {"pass": ok, "missing_or_unequal": why, "facts": {k: f.get(k) for k in ("cache_slots", "prefilled", "prefilled_of", "cache_gib")}}


def auto_slots(free_gib: float, reserve_mib: int, late_mib: int, draft_head_mib: int, slot_bytes: int, profile_slots: int, prefill_mib: int = 0) -> int:
    """load/cache_size.cpp: slots = (free - reserve) / slot bytes, reserve = reserve + prefill + draft head + what loads after, capped at the profile."""
    reserve = (reserve_mib + prefill_mib + draft_head_mib + late_mib) * MIB
    return max(0, min(profile_slots, int((free_gib * GIB - reserve) // slot_bytes)))


def smallest_context(prompt_tokens: int, max_new: int) -> dict:
    """The smallest context that holds the first-draft workload: prompt + max_new + the draft block + a margin, rounded up to the drafter's window (2048), never
    below 4096 (the engine backs 4096 KV cells per session whatever the context, so a smaller context saves nothing). The tap rows the drafter needs are
    the prompt's and the committed rows (kTapRows 2048 per commit, window 2048): they are positions of the same sequence, so they fit whenever the sequence does."""
    need = prompt_tokens + max_new + DRAFT_BLOCK + CONTEXT_MARGIN
    ctx = max(MIN_DIAG_CONTEXT, math.ceil(need / CONTEXT_STEP) * CONTEXT_STEP)
    return {"prompt_tokens": prompt_tokens, "max_new": max_new, "needed": need, "context": ctx,
            "rule": "max(4096, ceil((prompt + max_new + block 8 + margin 64) / 2048) * 2048)"}


def h2_from_source(src: pathlib.Path | None) -> dict:
    """H2 read from the engine sources: the failing test is a null table, and the flags that make it null."""
    if src is None or not (src / "src/models/qwen4exp/load/token_path.cpp").exists():
        return {"checked": False}
    tp = (src / "src/models/qwen4exp/load/token_path.cpp").read_text()
    lc = (src / "src/models/qwen4exp/decode/verify/lifecycle.cpp").read_text()
    out = {"checked": True,
           "graph_hits_needs_pool": "graph_hits = hit_fn != nullptr && !profile.empty() && !o.no_pool" in re.sub(r"\s+", " ", tp),
           "table_filled_only_with_capture": "if (graph_hits && !o.no_capture)" in tp,
           "no_capture_requires_no_pool": "o.no_capture && !o.no_pool" in tp,
           "verify_fails_on_null_table": "hits.d_res == nullptr || hits.cache_base == nullptr || hits.blob <= 0" in lc,
           "verify_error_names_vram": "no VRAM was left for it" in lc}
    out["confirmed"] = all(out[k] for k in ("graph_hits_needs_pool", "table_filled_only_with_capture", "verify_fails_on_null_table"))
    return out


def budget(g02: dict, ref: dict | None, context: dict | None, h2: dict) -> dict:
    """The explicit budget of the corrected first-draft cell. `g02` = parse_log of the failed G-02 log, `ref` = parse_log of the working same-sizing run (G-01)."""
    slot_bytes = round(g02["prefilled_mb"] * 1_000_000 / g02["prefilled"])   # the log's `18120 MB` over 10240 slots; the engine prints it rounded to 1 MB
    replay = auto_slots(g02["free_at_sizing_gib"], g02["reserve_mib"], g02["late_mib"], g02["draft_head_mib"], slot_bytes, g02["profile_slots"])
    free_sessions_mib = g02["free_after_sessions_gib"] * 1024
    free_sizing_mib = g02["free_at_sizing_gib"] * 1024
    dfl = cap.model(1, (context or {}).get("context", 8192))["dflash2"]
    dfl_mib = (dfl["weights"] + dfl["rings"] + dfl["lanes_two"]) / MIB
    hc8 = g02.get("hc8_mib", 347)
    between = free_sessions_mib - free_sizing_mib
    cache_mib = g02["profile_slots"] * slot_bytes / MIB
    reserve_mib = g02["reserve_mib"] + g02["late_mib"] + g02["draft_head_mib"]
    rows = [
        {"item": "free VRAM after weights and the slot sessions", "mib": round(free_sessions_mib, 1), "class": "log", "note": "28.22 GiB, `slots: ... GiB free`"},
        {"item": "hyper-connection 8-bit copies", "mib": -hc8, "class": "log", "note": "`hc8: ... 347 MiB of VRAM`"},
        {"item": "BF16 drafter: weights", "mib": -round(dfl["weights"] / MIB, 1), "class": "log+derived", "note": "device_weight_bytes 790,757,456 in the log; 790,326,352 section bytes in plan_bytes"},
        {"item": "BF16 drafter: ring set (1 session)", "mib": -round(dfl["rings"] / MIB, 1), "class": "derived", "note": "dflash2_capacity.ring_bytes: 5 layers x K,V x 2112 positions x 256 x 2 B"},
        {"item": "BF16 drafter: two tap/commit lanes", "mib": -round(dfl["lanes_two"] / MIB, 1), "class": "derived", "note": "plan_bytes counts one lane's taps only; load() allocates two full lanes"},
        {"item": "not attributed (the draft head's 2-bit screen copy, logits, workspace, context growth)", "mib": -round(between - hc8 - dfl_mib, 1), "class": "difference",
         "note": "28.22 - 26.46 GiB less the three lines above; no log line names these bytes"},
        {"item": "free VRAM when the expert cache is sized", "mib": round(free_sizing_mib, 1), "class": "log", "note": "26.46 GiB, `expert cache auto: ... free`"},
        {"item": f"required verification expert tier ({g02['profile_slots']} profile slots)", "mib": -round(cache_mib, 1), "class": "log", "note": f"{g02['cache_gib']} GiB; the verifier's `profile-filled` tier"},
        {"item": "safety reserve (--vram-reserve, never lowered)", "mib": -g02["reserve_mib"], "class": "log", "note": "1024 MiB"},
        {"item": "what loads after the cache (verify windows, graphs, lazy kernels)", "mib": -(g02["late_mib"] + g02["draft_head_mib"]), "class": "log", "note": "+158 MiB held back by the sizing; the draft head term is +0 for DFlash 2"},
    ]
    margin = free_sizing_mib - cache_mib - reserve_mib
    out = {"rows": rows, "slot_bytes": slot_bytes, "auto_replay_slots": replay, "auto_logged_slots": g02["auto_slots"], "auto_replay_matches_log": replay == g02["auto_slots"],
           "cache_mib": round(cache_mib, 1), "reserve_total_mib": reserve_mib, "margin_after_cache_and_reserve_mib": round(margin, 1), "margin_positive": margin > 0,
           "uncapped_auto_slots": int((g02["free_at_sizing_gib"] * GIB - reserve_mib * MIB) // slot_bytes),
           "diagnostic_mode_allocations": {"device_bytes": 0, "host_bytes_max": (cap.TAP_ROWS + 64) * 5 * cap.N_EMBD * 4,
                                            "note": "the dump (patches 0014/0018) copies tap rows and stages to host vectors and .npy files; it allocates no device memory"},
           "no_pool_effect": {"prompt_path": g02.get("prompt_path"), "note": "G-02 (--no-pool) logged a 0.71 GiB RAM complement and the prompt path allocating its own buffers; the working same-sizing run logged 1.02 GiB and 188 borrowed slots. The cause of that difference is not read from the sources here"}}
    out["why_auto_fails"] = (
        "It does not fail on VRAM. `--expert-cache auto` resolved to the whole profile (%d slots, %.2f GiB, uncapped it would allow %d) and left %.0f MiB after the cache and the reserve. "
        "The error text is wrong about the cause: lifecycle.cpp tests `hits.d_res == nullptr`, and token_path.cpp leaves that table null whenever `--no-capture` or `--no-pool` is on "
        "(graph_hits needs the pool; the table is filled only when graphs are captured)." % (g02["cache_slots"], g02["cache_gib"], out["uncapped_auto_slots"], margin))
    out["h2"] = h2
    if ref:
        out["reference_same_sizing_run"] = {"cache_slots": ref.get("cache_slots"), "free_everything_loaded_mib": ref.get("free_everything_loaded_mib"),
                                            "verify_buffers_mib": ref.get("verify_buffers_mib"), "prompt_path": ref.get("prompt_path"), "verify_error": ref.get("verify_error"),
                                            "auto_slots": ref.get("auto_slots"), "free_at_sizing_gib": ref.get("free_at_sizing_gib")}
        if ref.get("free_everything_loaded_mib") is not None:
            out["after_everything_loaded_mib_minus_reserve"] = ref["free_everything_loaded_mib"] - g02["reserve_mib"]
            out["loaded_after_cache_mib"] = round(free_sizing_mib - cache_mib - ref["free_everything_loaded_mib"], 1)
    out["decision"] = {
        "expert_cache": g02["profile_slots"] if out["margin_positive"] and out["auto_replay_matches_log"] else None,
        "rule": "pass the explicit slot count the profile holds when the margin after cache and reserve is positive; otherwise the largest profile prefix that leaves the reserve; never lower --vram-reserve",
        "vram_reserve_mib": SAFETY_RESERVE_MIB, "flags_removed": ["--no-capture", "--no-pool"],
        "flags_kept": ["--drafter dflash2", "--dflash2-weights bf16", "--expert-profile <the profile>", "BASALT_QWEN4_DFLASH2_DUMP=<dir>", "BASALT_QWEN4_PROPOSAL_LOG=<file>"],
        "context": context,
        "context_effect": "KV per slot at 8192 tokens is %.2f GiB in the log; the context choice moves the budget by at most that, against a margin of %.1f GiB" % (g02.get("kv_gib_per_slot", 0.06), margin / 1024)}
    return out


def markdown(b: dict) -> str:
    t = "| item | MiB | evidence | note |\n|---|---:|---|---|\n"
    t += "".join(f"| {r['item']} | {r['mib']:,.1f} | {r['class']} | {r['note']} |\n" for r in b["rows"])
    t += f"| **margin after the cache and the reserve** | **{b['margin_after_cache_and_reserve_mib']:,.1f}** | derived | positive = the cache fits with the reserve intact |\n"
    return t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("budget")
    b.add_argument("--engine-log", required=True)
    b.add_argument("--reference-log")
    b.add_argument("--context", type=int)
    b.add_argument("--prompt-tokens", type=int, default=600)
    b.add_argument("--max-new", type=int, default=512)
    b.add_argument("--source")
    b.add_argument("--json")
    b.add_argument("--markdown", action="store_true")
    r = sub.add_parser("residency")
    r.add_argument("--engine-log", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "residency":
        res = residency_check(pathlib.Path(a.engine_log).read_text(errors="replace"))
        print(json.dumps(res, indent=1))
        return 0 if res["pass"] else 1
    g02 = parse_log(pathlib.Path(a.engine_log).read_text(errors="replace"))
    ref = parse_log(pathlib.Path(a.reference_log).read_text(errors="replace")) if a.reference_log else None
    ctx = {"context": a.context, "rule": "given"} if a.context else smallest_context(a.prompt_tokens, a.max_new)
    res = budget(g02, ref, ctx, h2_from_source(pathlib.Path(a.source) if a.source else None))
    if a.markdown:
        print(markdown(res))
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
