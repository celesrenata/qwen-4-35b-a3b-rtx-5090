#!/usr/bin/env python3
"""ASCEND-01 report builder (Mac, CPU). Reads .agents/tasks/ascend/raw/a01/<run>/analysis-<ARM>.json (analyze.py output) and each pass's server-lines.txt;
writes results/ascend/a01_summary.json and prints a markdown table. Acceptance and tokens per verification window are the engine's own `acc=` and `dl=`
fields of its `done` lines, token-weighted by `tg=`; they exist only for speculative arms."""
import json, pathlib, re, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / ".agents/tasks/ascend/raw/a01"
LABEL = {"A-kv0": "A R0M-KV native", "B-kvmtp4": "B R0M-KV old MTP d4", "C4-mtp1207": "C R0M-KV-MTP1207 d4", "C8-mtp1207": "C R0M-KV-MTP1207 d8",
         "D4-kvdf2": "D R0M-KV DFlash2 d4", "D8-kvdf2": "D R0M-KV DFlash2 d8", "E-r00": "E R0 native", "F4-r0mtp1207": "F R0 MTP1207 d4", "F8-r0df2": "F R0 DFlash2 d8"}
DONE = re.compile(r"done\s+pp=(\d+)/(\d+)c?.*?tg=(\d+)\s+([\d.]+)t/s(?:\s+acc=(\d+)%\s+dl=([\d.]+))?")
def spec_stats(path):
    tg = acc = dl = n = 0.0
    for m in DONE.finditer(path.read_text(errors="replace")):
        if m.group(5) is None: continue
        t = int(m.group(3)); tg += t; acc += t * int(m.group(5)); dl += t * float(m.group(6)); n += 1
    return {"acc_pct": round(acc / tg, 1), "tokens_per_window": round(dl / tg, 2), "n_requests": int(n)} if tg else None
def load(run, arm):
    p = RAW / run / f"analysis-{arm}.json"
    if not p.exists(): return None
    d = json.loads(p.read_text())[arm]; o = d["passes"]["L6-full"]
    return {"validated": o["validated"], "n": o["n_requests"], "wall_s": round(o["wall_s"], 1), "t_per_gpu_h": round(o["validated_tasks_per_gpu_hour"], 1),
            "tok_s": round(o["tok_s_per_decode_active_s"], 1), "generated_tokens": o["generated_tokens_total_server"], "uncached_prompt_tokens": o["prompt_tokens_total"] - o["prompt_tokens_cached_server"],
            "cached_prompt_tokens": o["prompt_tokens_cached_server"], "ttft_p50": o["server_ttft_s"]["p50"], "ttft_p95": o["server_ttft_s"]["p95"],
            "lat_p50": round(o["client_latency_all_s"]["p50"], 2), "lat_p95": round(o["client_latency_all_s"]["p95"], 1), "lat_p99": round(o["client_latency_all_s"]["p99"], 1),
            "by_test": {t: f"{o['validated_by_test'].get(t, 0)}/{n}" for t, n in o["tasks_by_test"].items()},
            "finish": o["finish_reasons"], "failed": o["n_failed"], "peak_used_mib": o["gpu"]["peak_used_mib"], "min_free_mib": o["gpu"]["min_free_mib"],
            "jain_slowdown": round(o["fairness"]["jain_slowdown"], 3), "spec": spec_stats(RAW / run / arm / "L6-full" / "server-lines.txt"),
            "validated_ids": sorted(r["id"] for r in d["rows"]["L6-full"] if r["score"] == 1.0)}
def main():
    runs = sorted(p.name for p in RAW.iterdir() if p.is_dir())
    out = {}
    for run in runs:
        for arm in LABEL:
            r = load(run, arm)
            if r: out.setdefault(arm, {})[run] = r
    summ = {}
    for arm, byrun in out.items():
        v = [x["t_per_gpu_h"] for x in byrun.values()]
        summ[arm] = {"runs": byrun, "t_per_gpu_h_mean": round(statistics.mean(v), 1), "t_per_gpu_h_runs": v,
                     "t_per_gpu_h_range": [min(v), max(v)], "validated_runs": [x["validated"] for x in byrun.values()]}
    ref = summ.get("A-kv0", {}).get("runs", {}).get("r1", {}).get("validated_ids")
    for arm, s in summ.items():
        s["same_validated_ids_as_A_r1"] = [x["validated_ids"] == ref for x in s["runs"].values()] if ref else None
        for x in s["runs"].values(): x.pop("validated_ids")
    (ROOT / "results/ascend").mkdir(parents=True, exist_ok=True)
    (ROOT / "results/ascend/a01_summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    print("| arm | runs | valid | t/GPU-h (runs) | wall s | tok/s | TTFT p50/p95 | lat p50/p95/p99 | acc% | tok/window | peak MiB / min free |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm, s in summ.items():
        r1 = next(iter(s["runs"].values()))
        sp = r1["spec"]
        print(f"| {LABEL[arm]} | {len(s['runs'])} | {'/'.join(map(str, s['validated_runs']))} | {' / '.join(map(str, s['t_per_gpu_h_runs']))} | {r1['wall_s']} | {r1['tok_s']} | {r1['ttft_p50']}/{r1['ttft_p95']} | "
              f"{r1['lat_p50']}/{r1['lat_p95']}/{r1['lat_p99']} | {sp['acc_pct'] if sp else '-'} | {sp['tokens_per_window'] if sp else '-'} | {r1['peak_used_mib']:.0f} / {r1['min_free_mib']:.0f} |")
if __name__ == "__main__":
    main()
