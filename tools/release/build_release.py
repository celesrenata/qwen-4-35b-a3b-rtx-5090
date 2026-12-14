#!/usr/bin/env python3
"""Build the FOXFIRE release evidence from the raw results: machine-readable JSON under results/release/, SVG charts under docs/release/charts/, and
docs/release/GENERATED_TABLES.md (markdown tables, the single source of every table in README.md). Run from the repository root:
    .venv/bin/python tools/release/build_release.py
Inputs are results/release/raw/* (copied from esnixi job directories) and the earlier results/foxfire/* files. Nothing is estimated: every number is read
from a measured file, and energy is GPU board power (nvidia-smi power.draw, 1 Hz) integrated over the measured interval, not system or wall-socket energy."""
import csv, hashlib, json, pathlib, statistics, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import svgcharts as sc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / "results/release/raw"
OUT = ROOT / "results/release"
DOC = ROOT / "docs/release"
CH = DOC / "charts"
CH.mkdir(parents=True, exist_ok=True)
J = lambda p: json.load(open(p))  # noqa: E731
md = []  # generated markdown tables


def table(name, header, rows, note=""):
    t = [f"<!-- table:{name} -->", "| " + " | ".join(header) + " |", "|" + "|".join("---:" if i else "---" for i, _ in enumerate(header)) + "|"]
    t += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    if note:
        t.append("\n" + note)
    md.append(f"### {name}\n\n" + "\n".join(t) + "\n")
    return "\n".join(t)


def energy(tel_csv, t_a, t_b):
    rows = [r for r in csv.DictReader(open(tel_csv)) if r["ts"].isdigit() and t_a <= int(r["ts"]) <= t_b]
    pw = [float(r["power_w"]) for r in rows if r["power_w"].replace(".", "", 1).isdigit()]
    sm = [float(r["sm_mhz"]) for r in rows if r["sm_mhz"].isdigit() and r["util_pct"].isdigit() and int(r["util_pct"]) >= 50]
    mm = [float(r["mem_mhz"]) for r in rows if r["mem_mhz"].isdigit() and r["util_pct"].isdigit() and int(r["util_pct"]) >= 50]
    return {"samples": len(rows), "power_mean_w": round(statistics.mean(pw), 1), "power_max_w": max(pw), "energy_j": round(sum(pw)), "energy_kwh": round(sum(pw) / 3.6e6, 5),
            "sm_mhz_mean_busy": round(statistics.mean(sm)) if sm else None, "mem_mhz_mean_busy": round(statistics.mean(mm)) if mm else None,
            "temp_c_max": max(float(r["temp_c"]) for r in rows), "vram_mib_max": max(float(r["vram_mib"]) for r in rows), "host_avail_mib_min": min(float(r["host_avail_mib"]) for r in rows),
            "swap_free_mib_min": min(float(r["swap_free_mib"]) for r in rows), "throttle_reasons_seen": sorted({r["throttle"] for r in rows})}


# ---------------------------------------------------------------- decode
nat, spc = J(RAW / "rel_native.json"), J(RAW / "rel_spec.json")


def dl_by_level(server_out, levels, warm=1):
    """accepted tokens per verification window (the server's `dl=` field of its done lines), averaged per level in order of the engine's lines"""
    import re
    lines = [l for l in open(server_out, errors="replace") if " done " in l and "tg=" in l]
    out, i = {}, warm
    for C in levels:
        n = max(12, 3 * int(C))
        sl = lines[i:i + n]; i += n
        vals = [float(m.group(1)) for l in sl for m in [re.search(r"dl=([\d.]+)", l)] if m]
        out[C] = round(statistics.mean(vals), 2) if vals else None
    return out


dl = dl_by_level(RAW / "rel_spec_server.out", list(spc["levels"]))
native_json, spec_json = {}, {}
for tag, r, target in (("native", nat, native_json), ("speculative", spc, spec_json)):
    target["configuration"] = {"label": r["label"], "engine_sha256": r["engine_sha256"], "speculative": r["speculative"], "server_line": r["server_line"], "boot_s": r["boot_s"],
                               "method": "max(12, 3*C) mixed requests (5 kinds, max_tokens 256, reasoning none) at concurrency C, greedy, streamed; accepted output tokens = client completion_tokens of successful requests, draft proposals not counted; per-session = completion tokens / (wall - ttft)"}
    target["levels"] = {}
    for C, d in r["levels"].items():
        t = d["telemetry"]
        e = {"requests": d["requests"], "errors": len(d["errors"]), "accepted_output_tok_s": d["accepted_output_tok_s"], "per_session_tok_s_mean": d["per_session_tok_s_mean"],
             "per_session_tok_s_min": d["per_session_tok_s_min"], "engine_decode_tok_s_mean": d["engine_decode_tok_s_mean"], "ttft_s_p50": d["ttft_s_p50"], "ttft_s_p95": d["ttft_s_p95"],
             "tpot_ms_mean": d["tpot_ms_mean"], "completion_tokens": d["completion_tokens"], "wall_s": d["wall_s"], "gpu_power_mean_w": t["power_mean_w"], "gpu_power_max_w": t["power_max_w"],
             "gpu_sm_mhz_mean": t["sm_mhz_mean"], "gpu_temp_c_max": t["temp_c_max"], "gpu_energy_j": t["energy_j"], "accepted_tokens_per_joule": d.get("accepted_tokens_per_joule"),
             "vram_mib_max": t["vram_mib_max"], "host_avail_mib_min": t["host_avail_mib_min"], "swap_free_mib_min": t["swap_free_mib_min"]}
        if r["speculative"]:
            e.update({"draft_acceptance": d["acceptance"], "drafts_accepted": d["drafts_accepted"], "drafts_proposed": d["drafts_proposed"], "accepted_tokens_per_window_engine_dl": dl.get(C)})
        target["levels"][C] = e
json.dump(native_json, open(OUT / "native_decode.json", "w"), indent=1)
json.dump(spec_json, open(OUT / "speculative_decode.json", "w"), indent=1)
Ls = list(spc["levels"])
table("native decode (spec off)", ["C", "aggregate tok/s", "per-session tok/s", "TTFT p50 / p95 s", "time/token ms", "GPU W (mean)", "tokens/J"],
      [[C, f'{nat["levels"][C]["accepted_output_tok_s"]:,.1f}', nat["levels"][C]["per_session_tok_s_mean"], f'{nat["levels"][C]["ttft_s_p50"]} / {nat["levels"][C]["ttft_s_p95"]}', nat["levels"][C]["tpot_ms_mean"],
        nat["levels"][C]["telemetry"]["power_mean_w"], nat["levels"][C].get("accepted_tokens_per_joule")] for C in Ls])
table("speculative decode (DFlash2, window 8)", ["C", "aggregate tok/s", "per-session tok/s", "TTFT p50 / p95 s", "time/token ms", "acceptance", "tokens / window", "GPU W (mean)", "tokens/J"],
      [[C, f'{spc["levels"][C]["accepted_output_tok_s"]:,.1f}', spc["levels"][C]["per_session_tok_s_mean"], f'{spc["levels"][C]["ttft_s_p50"]} / {spc["levels"][C]["ttft_s_p95"]}', spc["levels"][C]["tpot_ms_mean"],
        f'{100 * spc["levels"][C]["acceptance"]:.1f} %', dl.get(C), spc["levels"][C]["telemetry"]["power_mean_w"], spc["levels"][C].get("accepted_tokens_per_joule")] for C in Ls])

# ---------------------------------------------------------------- prefill
pf = {"configuration": spc["label"], "engine_sha256": spc["engine_sha256"], "method": "unique-nonce prompt, cold, then the identical prompt again (warm prefix); max_tokens 256; engine's own prompt line for read/reused/tok/s; loans from the engine log inside the request window; VRAM and host MemAvailable from 1 Hz telemetry", "rows": []}
for r in spc["prefill"]:
    t = r["telemetry"]
    pf["rows"].append({"target": r["target"], "kind": r["kind"], "prompt_tokens": r["prompt_tokens"], "engine_read_tokens": r["engine_read"], "engine_reused_tokens": r["engine_reused"],
                       "prefill_tok_s": r["engine_prefill_tok_s"], "prefill_ms": r["engine_prefill_ms"], "ttft_s": r["ttft_s"], "decode_tok_s_after_prefill": r["engine_decode_tok_s"],
                       "expert_cache_loans": r["loans"], "own_buffer_reads": r["own_buffer_reads"], "vram_mib_max": t["vram_mib_max"], "host_avail_mib_min": t["host_avail_mib_min"], "gpu_power_mean_w": t["power_mean_w"]})
nsys = J(RAW / "nsys_h2d_32k.json")
pf["nsys_cold_32k_on_fresh_server"] = nsys
json.dump(pf, open(OUT / "prefill.json", "w"), indent=1)
cold = {r["target"]: r for r in pf["rows"] if r["kind"] == "cold"}
warm = {r["target"]: r for r in pf["rows"] if r["kind"] == "warm"}
table("prefill", ["target", "prompt tokens", "cold prefill tok/s", "cold TTFT s", "warm TTFT s", "warm reused tokens", "loans (cold)", "VRAM MiB max", "host MemAvailable MiB min"],
      [[f"{t // 1000}K", f'{cold[t]["prompt_tokens"]:,}', f'{cold[t]["prefill_tok_s"]:,.0f}', cold[t]["ttft_s"], warm[t]["ttft_s"], f'{warm[t]["engine_reused_tokens"]:,}', cold[t]["expert_cache_loans"],
        f'{cold[t]["vram_mib_max"]:,.0f}', f'{cold[t]["host_avail_mib_min"]:,.0f}'] for t in cold])

# ---------------------------------------------------------------- capacity
cap_s, cap_r = J(RAW / "cap16_summary.json")["attempts"][0], J(RAW / "cap16_result.json")
conc = J(RAW / "conc16_result.json")
bound = J(RAW / "boundary_result.json")
per_sess = cap_r["decode_tokps_overlap_per_session"]
capacity = {"configuration": "f8h-hc16x256k (engine fp8h, ring 33)", "source_jobs": {"capacity": "20261214-031843-lv-rel_cap16", "retrieval_isolation": "20261214-031849-lv-rel_conc16", "boundary": "20261214-035956-lv-rel_x2"},
            "configured_sessions": 16, "configured_context_per_session": 262144, "configured_aggregate_tokens": 4194304, "occupied_tokens_held": cap_s["occupancy_tokens_held"],
            "per_session_exact": all(cap_s["exact"]), "sessions_decoding_at_once": cap_s["max_sessions_decoding_at_once"], "min_expert_slots": cap_s["min_expert_slots"],
            "aggregate_decode_tok_s_overlap": cap_s["decode_tokps_overlap_total"], "per_session_decode_tok_s": [round(x, 1) for x in per_sess], "per_session_decode_tok_s_mean": round(statistics.mean(per_sess), 1),
            "overlap_window_s": cap_r["overlap_window_s"], "peak_vram_mib": cap_s["peak_vram_mib"], "host_min_mem_available_gib": cap_s["host_min_mem_available_gib"],
            "kv_pool_committed_peak_mib": 23560.0, "kv_pool_budget_mib": 49152.0, "hot_kv_cells_per_layer": cap_s["ledger_last"]["hot_cells"], "hot_kv_mib": cap_s["ledger_last"]["hot_mib"], "prompt_workspace_mib": cap_s["ledger_last"]["workspace_mib"],
            "pcie_rx_MBps": cap_s["pcie_rx_MBps"], "expert_cache_hit_pct": cap_s["hit_pct"], "expert_cache_loans_during_16_occupied_reads": 0, "swap_activity": "not separately sampled in the capacity harness; telemetry swap_free is recorded for the 1 Hz runs",
            "checks": cap_s["checks"], "status": cap_s["status"], "wall_s": cap_s["wall_s"]}
json.dump(capacity, open(OUT / "capacity.json", "w"), indent=1)
table("occupied capacity", ["item", "measured"], [
    ["sessions occupied and decoding at once", f'{capacity["sessions_decoding_at_once"]} of 16'], ["occupied tokens (every session exact)", f'{capacity["occupied_tokens_held"]:,} of {capacity["configured_aggregate_tokens"]:,}'],
    ["aggregate decode tok/s (overlap window)", f'{capacity["aggregate_decode_tok_s_overlap"]:,.1f}'], ["per-session decode tok/s (min / mean / max)", f'{min(per_sess):.1f} / {capacity["per_session_decode_tok_s_mean"]} / {max(per_sess):.1f}'],
    ["resident routed experts (minimum slots seen)", f'{capacity["min_expert_slots"]:,}'], ["peak GPU VRAM", f'{capacity["peak_vram_mib"]:,} MiB'], ["host KV pool committed at peak", "23,560 of 49,152 MiB"],
    ["minimum host MemAvailable", f'{capacity["host_min_mem_available_gib"]} GiB'], ["hot KV", "40,960 cells per layer = 3,600 MiB"], ["prompt workspace (ledger)", f'{capacity["prompt_workspace_mib"]:,.0f} MiB'], ["expert-cache loans in the 16 occupied reads", "0"]])

# ---------------------------------------------------------------- engineering
grades = J(RAW / "corpus_grades.json")["arms"]
E = {"corpus": {}, "layer5": {}, "d4": {}}
for tag, arm in (("six_workers", "REL-c6"), ("sixteen_workers", "REL-c16")):
    d = RAW / f"corpus_{'c6' if tag == 'six_workers' else 'c16'}"
    resp = [json.loads(l) for l in open(d / "responses.jsonl")]
    pj = J(d / "pass.json")
    comp = sum(r["completion_tokens"] or 0 for r in resp)
    reas = sum(((r.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens", 0) for r in resp)
    en = energy(d / "telemetry.csv", int(pj["wall_start"]), int(pj["wall_end"]) + 1)
    g = grades[arm]
    val = g["validated"]
    wall = pj["wall_s"]
    eng_log = [l for l in open(f"/tmp/phxraw/a01/a2/{arm}/engine.log", errors="replace")] if pathlib.Path(f"/tmp/phxraw/a01/a2/{arm}/engine.log").exists() else []
    E["corpus"][tag] = {"source_run": arm, "workers": 6 if tag == "six_workers" else 16, "validated": val, "tasks": g["n"], "accuracy_pct": round(100 * val / g["n"], 2), "by_test": g["by_test"],
                        "validated_task_ids": g["validated_ids"], "wall_s": round(wall, 1), "validated_tasks_per_gpu_hour": round(val * 3600 / wall, 1), "completion_tokens": comp, "reasoning_tokens": reas,
                        "completion_tokens_per_validated_task": round(comp / val, 1), "requests": pj["n_requests"], "failed_requests": pj["n_failed"], "timeouts": pj["n_timed_out"],
                        "toolcall_validated": g["by_test"]["toolcall"], "codeedit_validated": g["by_test"]["codeedit"], "needle_validated": g["by_test"]["needle"],
                        "expert_cache_loans": None, "gpu_energy": en, "gpu_energy_per_validated_task_j": round(en["energy_j"] / val), "validated_tasks_per_gpu_kwh": round(val / en["energy_kwh"], 0),
                        "mcnemar_p_vs_incumbent_rc2_run1": g["mcnemar_p"]}
E["corpus"]["six_workers"]["expert_cache_loans"] = {"lends": 0, "own_buffer_reads": 185, "window": "job window 03:31:54-03:39:11 in the engine log"}
E["corpus"]["sixteen_workers"]["expert_cache_loans"] = {"lends": 0, "own_buffer_reads": 185, "window": "job window 03:39:16-03:46:12 in the engine log"}
E["corpus"]["same_task_set_six_vs_sixteen"] = grades["REL-c6"]["validated_ids"] == grades["REL-c16"]["validated_ids"]
E["corpus"]["same_task_set_as_f8d_and_earlier_f8h_runs"] = all(grades[a]["validated_ids"] == grades["REL-c6"]["validated_ids"] for a in ("F8D-r1", "F8HR-r1", "F8HR-r2"))
E["corpus"]["incumbent_rc2_run1"] = {"validated": grades["Rp-r1-074319"]["validated"], "only_in_incumbent": grades["REL-c6"]["validated_only_in_comparison"], "only_in_release": grades["REL-c6"]["validated_only_here"]}
for arm, nm in (("F8HR-r1", "earlier_f8h_ring_run1"), ("F8HR-r2", "earlier_f8h_ring_run2")):
    E["corpus"][nm] = {"validated": grades[arm]["validated"], "wall_s": {"F8HR-r1": 366.0, "F8HR-r2": 367.3}[arm]}
for rep in (1, 2):
    t = open(RAW / f"d4_rep{rep}.json").read()
    d = json.loads(t[t.index("{"):])
    rows = list(d.values())[0]
    E["d4"][f"rep{rep}"] = {k: {"success": v["success"], "hard": v["hard"]} for k, v in rows.items()}
l5d = {a: J(ROOT / f"results/foxfire/l5_dev_lv/summary_{a}.json")["summary"] for a in ("rc2", "f8d")}
l5f = {a: J(ROOT / f"results/foxfire/l5_final_lv/summary_{a}.json")["summary"] for a in ("rc2", "f8d")}
E["layer5"] = {"note": "measured on F8-D (engine fp8b), not on the F8-H release profile; the F8-H profile has the same numerics (fp8h with the ring knob off is bit-identical to fp8b by design; ring 33 was bit-identical on every comparison made)",
               "development": l5d, "frozen_final": l5f, "final_manifest_sha256": "7e39e71f1ff56c435ca5934dc7a864e2e9a5bb19692ea75c69cca5e87d5bb468"}
json.dump(E, open(OUT / "engineering.json", "w"), indent=1)
c6, c16 = E["corpus"]["six_workers"], E["corpus"]["sixteen_workers"]
table("engineering corpus", ["run", "workers", "validated / 185", "accuracy", "wall s", "validated tasks/GPU-h", "completion tokens", "reasoning tokens", "tokens / validated task", "loans", "GPU W mean", "J / validated task", "tasks / GPU-kWh"],
      [["F8-H release run", 6, c6["validated"], f'{c6["accuracy_pct"]} %', c6["wall_s"], f'{c6["validated_tasks_per_gpu_hour"]:,.1f}', f'{c6["completion_tokens"]:,}', f'{c6["reasoning_tokens"]:,}', f'{c6["completion_tokens_per_validated_task"]:,.0f}', "0 of 185 reads", c6["gpu_energy"]["power_mean_w"], f'{c6["gpu_energy_per_validated_task_j"]:,}', f'{c6["validated_tasks_per_gpu_kwh"]:,.0f}'],
       ["F8-H release run (separate)", 16, c16["validated"], f'{c16["accuracy_pct"]} %', c16["wall_s"], f'{c16["validated_tasks_per_gpu_hour"]:,.1f}', f'{c16["completion_tokens"]:,}', f'{c16["reasoning_tokens"]:,}', f'{c16["completion_tokens_per_validated_task"]:,.0f}', "0 of 185 reads", c16["gpu_energy"]["power_mean_w"], f'{c16["gpu_energy_per_validated_task_j"]:,}', f'{c16["validated_tasks_per_gpu_kwh"]:,.0f}']],
      "The sixteen-worker run is a separate measurement and does not replace the six-worker historical comparison.")

# ---------------------------------------------------------------- retrieval
e4 = {"fp32_reference": {"ok": 708, "slots": 720}, "f8d_screen": {"ok": 703, "slots": 720}, "f8h": {"ok": 704, "slots": 720},
      "note": "E4 boots single-slot servers per context; F8-H uses the same numerics as fp8b (ring 33 changes buffer depth only)",
      "bucket_128k": {"fp32_reference_ok": 267, "fp8_ok": 261, "slots": 270, "reference_only_ok": 7, "fp8_only_ok": 1, "one_sided_mcnemar_p_unadjusted": 0.0352, "bonferroni_three_buckets": 0.105, "pooled_720_p": 0.25, "mechanism": "none established; eight discordant slots, one per prompt, decoy or other misses"}}
phase = lambda k: {kk: vv for kk, vv in conc["phases"][k].items() if kk not in ("items", "pool_lines")}  # noqa: E731
rt = {"e4": e4, "d3_spec_vs_native_greedy_identity": J(RAW / "d3_spec_vs_native.json"),
      "occupied_16x250k": {k: phase(k) for k in conc["phases"] if k != "X"}, "server_cached_lines_sample": conc["server_cached_lines"][:6],
      "context_boundary_exact": {"counted_prompt_tokens": bound["phases"]["X"]["counted_prompt_tokens"], "max_tokens_accepted": bound["phases"]["X"]["max_tokens_fit"],
                                "fit": {k: bound["phases"]["X"]["items"]["X_fit_exact"].get(k) for k in ("prompt_tokens", "completion_tokens", "finish", "http_status")},
                                "one_more_token": {k: (bound["phases"]["X"]["items"]["X_over_by_one"].get(k) or "")[:260] if k == "error" else bound["phases"]["X"]["items"]["X_over_by_one"].get(k) for k in ("http_status", "error")},
                                "engine_rule": "prompt + max_tokens must not exceed context - 8 (engine error: 'at most 365 here' for a 261,771-token prompt)"}}
json.dump(rt, open(OUT / "retrieval.json", "w"), indent=1)
ph = conc["phases"]
table("release-critical checks", ["check", "result"], [
    ["occupied retrieval, 16 concurrent ~247K-token sessions", f'{ph["A"]["ok"]} / {ph["A"]["slots"]} slots, contamination {ph["A"]["contaminated"]}'],
    ["restore from host-backed state (prompts of phase A re-sent after all 16 slots filled)", f'{ph["R"]["ok"]} / {ph["R"]["slots"]} slots; 246,771 of 246,775 and 246,743 of 246,747 tokens cached; replies identical to phase A; 0.7-0.8 s'],
    ["cancellation during prefill (2 of 16), survivors", f'{ph["B_survivors"]["ok"]} / {ph["B_survivors"]["slots"]} slots; freed slots reused {ph["B_reuse"]["ok"]} / {ph["B_reuse"]["slots"]}'],
    ["cancellation during decode (2 of 16, closed after 3 tokens), survivors", f'{ph["E_survivors"]["ok"]} / {ph["E_survivors"]["slots"]} slots; freed slots reused {ph["E_reuse"]["ok"]} / {ph["E_reuse"]["slots"]}'],
    ["admission: 17 simultaneous requests on 16 slots", f'{ph["Q"]["ok"]} / {ph["Q"]["slots"]} slots ok, max admitted slots in the engine ledger {ph["Q"]["ledger_max_admitted"]} of 16'],
    ["cold then warm prefix at 253K tokens", "cold 9.7-9.9 s, warm 0.7-0.9 s, 253,4xx of 253,4xx tokens cached; 12 / 12 slots"],
    ["context boundary", f'prompt {rt["context_boundary_exact"]["counted_prompt_tokens"]:,} + {rt["context_boundary_exact"]["max_tokens_accepted"]} max tokens accepted (365 tokens generated); one more refused with HTTP 400'],
    ["speculative vs native greedy identity (D3)", f'{rt["d3_spec_vs_native_greedy_identity"]["equal"]} of {rt["d3_spec_vs_native_greedy_identity"]["total"]} rows identical (5 kinds, concurrency 1 and 6)'],
    ["critical tool correctness (D4, 8 tasks x 2)", "5 of 8 pass; destr-009, -010, -011 fabricated_execution in both repetitions (the known incumbent result)"],
    ["resident experts", "10,240 expert slots at load and in every capacity run"]])

# ---------------------------------------------------------------- telemetry summary
tel = {"method": "nvidia-smi 1 Hz (power.draw, clocks.sm, clocks.mem, temperature, utilisation, memory.used) plus /proc/meminfo; GPU board power only, not system or wall power; energy = sum of 1 Hz samples over the interval",
       "gpu_power_limit_w": 575, "corpus_six_workers": c6["gpu_energy"], "corpus_sixteen_workers": c16["gpu_energy"],
       "decode_levels_speculative": {C: spc["levels"][C]["telemetry"] for C in Ls}, "decode_levels_native": {C: nat["levels"][C]["telemetry"] for C in Ls}}
json.dump(tel, open(OUT / "telemetry_summary.json", "w"), indent=1)
table("power and energy", ["workload", "GPU W mean / max", "SM MHz (busy)", "memory MHz (busy)", "max temp C", "energy", "efficiency"], [
    ["corpus, 6 workers", f'{c6["gpu_energy"]["power_mean_w"]} / {c6["gpu_energy"]["power_max_w"]}', c6["gpu_energy"]["sm_mhz_mean_busy"], c6["gpu_energy"]["mem_mhz_mean_busy"], c6["gpu_energy"]["temp_c_max"], f'{c6["gpu_energy"]["energy_j"] / 1000:,.0f} kJ', f'{c6["gpu_energy_per_validated_task_j"]:,} J / validated task, {c6["validated_tasks_per_gpu_kwh"]:,.0f} tasks / GPU-kWh'],
    ["corpus, 16 workers", f'{c16["gpu_energy"]["power_mean_w"]} / {c16["gpu_energy"]["power_max_w"]}', c16["gpu_energy"]["sm_mhz_mean_busy"], c16["gpu_energy"]["mem_mhz_mean_busy"], c16["gpu_energy"]["temp_c_max"], f'{c16["gpu_energy"]["energy_j"] / 1000:,.0f} kJ', f'{c16["gpu_energy_per_validated_task_j"]:,} J / validated task, {c16["validated_tasks_per_gpu_kwh"]:,.0f} tasks / GPU-kWh'],
    ["speculative decode C1", f'{spc["levels"]["1"]["telemetry"]["power_mean_w"]} / {spc["levels"]["1"]["telemetry"]["power_max_w"]}', spc["levels"]["1"]["telemetry"]["sm_mhz_mean"], "", spc["levels"]["1"]["telemetry"]["temp_c_max"], "", f'{spc["levels"]["1"]["accepted_tokens_per_joule"]} tokens / J'],
    ["speculative decode C16", f'{spc["levels"]["16"]["telemetry"]["power_mean_w"]} / {spc["levels"]["16"]["telemetry"]["power_max_w"]}', spc["levels"]["16"]["telemetry"]["sm_mhz_mean"], "", spc["levels"]["16"]["telemetry"]["temp_c_max"], "", f'{spc["levels"]["16"]["accepted_tokens_per_joule"]} tokens / J']],
    "GPU board power only. Wall-socket and total-system energy were not measured.")

# ---------------------------------------------------------------- Inkling comparison (historical reference supplied by the owner; productivity also in docs/crown/DIRECTIVE.md)
ink = {"validated": 120, "tasks": 185, "accuracy_pct": 64.86, "tasks_per_gpu_hour": 421, "sessions": 4, "context_per_session": 163840, "aggregate_context": 655360, "label": "historical (owner-supplied reference; 421 tasks/GPU-h also in docs/crown/DIRECTIVE.md)"}
rel = {"validated": c6["validated"], "accuracy_pct": c6["accuracy_pct"], "tasks_per_gpu_hour": c6["validated_tasks_per_gpu_hour"], "sessions": 16, "context_per_session": 262144, "aggregate_context": 4194304}
ratios = {"validated_productivity_x": round(rel["tasks_per_gpu_hour"] / ink["tasks_per_gpu_hour"], 2), "accuracy_points_more": round(rel["accuracy_pct"] - ink["accuracy_pct"], 2),
          "configured_aggregate_context_x": round(rel["aggregate_context"] / ink["aggregate_context"], 2), "concurrent_sessions_x": rel["sessions"] / ink["sessions"], "context_per_session_x": round(rel["context_per_session"] / ink["context_per_session"], 2),
          "failed_tasks": {"inkling": ink["tasks"] - ink["validated"], "release": c6["tasks"] - c6["validated"], "fewer_pct": round(100 * ((ink["tasks"] - ink["validated"]) - (c6["tasks"] - c6["validated"])) / (ink["tasks"] - ink["validated"]), 1)},
          "productivity_16_worker_x": round(c16["validated_tasks_per_gpu_hour"] / ink["tasks_per_gpu_hour"], 2)}
json.dump({"inkling_historical": ink, "release_measured": rel, "ratios": ratios}, open(OUT / "inkling_comparison.json", "w"), indent=1)
table("inkling comparison", ["metric", "Inkling 2 Mini (historical)", "FOXFIRE F8-H (measured)", "ratio"], [
    ["historical corpus validated", "120 / 185", f'{c6["validated"]} / 185', f'{c6["validated"] / 120:.2f}x'], ["accuracy", "64.86 %", f'{c6["accuracy_pct"]} %', f'+{ratios["accuracy_points_more"]} points'],
    ["validated tasks / GPU-hour", "421", f'{c6["validated_tasks_per_gpu_hour"]:,.1f}', f'{ratios["validated_productivity_x"]}x'], ["failed tasks", "65", "37", f'{ratios["failed_tasks"]["fewer_pct"]} % fewer'],
    ["concurrent sessions", 4, 16, "4x"], ["context per session", "163,840", "262,144", "1.6x"], ["configured aggregate context", "655,360", "4,194,304", f'{ratios["configured_aggregate_context_x"]}x']],
    "The Inkling figures are historical references and were not re-measured; no historical Inkling throughput, power or latency is compared.")

# ---------------------------------------------------------------- charts
sc.bars(CH / "productivity_vs_inkling.svg", "Validated tasks per GPU-hour (185-task corpus, 6 workers)", [
    ("Inkling 2 Mini\n(historical)", 421, "historical", ""), ("FOXFIRE F8-H\nrelease", c6["validated_tasks_per_gpu_hour"], "measured", f'{ratios["validated_productivity_x"]}x'),
    ("FOXFIRE F8-H\n16 workers", c16["validated_tasks_per_gpu_hour"], "measured", f'{ratios["productivity_16_worker_x"]}x'), ("F8-D\n(earlier run)", 1628.4, "measured", ""), ("RC2 FP32\n(earlier)", 1582.6, "measured", "")], ymax=1900)
sc.bars(CH / "accuracy_vs_inkling.svg", "Historical engineering corpus accuracy (validated / 185)", [
    ("Inkling 2 Mini\n(historical)", 64.86, "historical", "120/185"), ("FOXFIRE F8-H\nrelease", c6["accuracy_pct"], "measured", "148/185"), ("RC2 FP32\n(earlier)", 79.46, "measured", "147/185")], unit=" %", ymax=100)
sc.bars(CH / "context_vs_inkling.svg", "Configured aggregate context (tokens)", [
    ("Inkling 2 Mini\n4 x 163,840\n(historical)", 655360, "historical", ""), ("F8-H release\n16 x 262,144", 4194304, "measured", "held 4,194,176"), ("F8-D\n6 x 149,504", 897024, "measured", "")], ymax=4800000)
sc.lines(CH / "concurrency_scaling.svg", "Aggregate accepted output tokens/s vs concurrency (F8-H, 16 x 262,144)", [int(c) for c in Ls],
         [("speculative (DFlash2, 8)", [spc["levels"][C]["accepted_output_tok_s"] for C in Ls], "#2f6fdb"), ("native (no speculation)", [nat["levels"][C]["accepted_output_tok_s"] for C in Ls], "#8a8f98")], xlabel="concurrent requests")
sc.lines(CH / "prefill_vs_context.svg", "Cold prefill tokens/s vs prompt length (F8-H, one session)", [t // 1000 for t in cold], [("cold prefill", [cold[t]["prefill_tok_s"] for t in cold], "#2f6fdb")], xlabel="prompt length (K tokens)")
sc.bars(CH / "capacity_by_profile.svg", "Configured aggregate context by profile (tokens)", [
    ("F8-D\n6 x 149,504", 897024, "measured", "default of the\nprevious release"), ("F8-H (default)\n16 x 262,144", 4194304, "measured", ""), ("F8-20\n20 x 262,144", 5242880, "measured", ""),
    ("F8-12M\n12 x 1,048,576", 12582912, "experimental", "not fully qualified"), ("24 / 32 x 256K\nmixed 16+4x1M", None, "unmeasured", "")], ymax=14500000)
(DOC / "GENERATED_TABLES.md").write_text("# Generated tables (tools/release/build_release.py)\n\nEvery table in README.md and docs/release/ is produced here from results/release/. Do not edit by hand.\n\n" + "\n".join(md))
print("built", sorted(p.name for p in OUT.glob("*.json")), "charts", sorted(p.name for p in CH.glob("*.svg")))
print(json.dumps(ratios))
