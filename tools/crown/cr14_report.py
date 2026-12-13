#!/usr/bin/env python3
"""CROWN CR-14: metrics of 185-task corpus passes, from the engine's own lines.
  cr14_report.py RAW LABEL=DIR [LABEL=DIR ...] [--json OUT]
RAW holds work/cases-qwen4.pkl. DIR holds L6-full/{responses.jsonl,pass.json,server-lines.txt}.
Per run: validated tasks (analyze.grade_one, a task validates only when every item scores 1.0; completed requests are not validated tasks), wall, tasks/GPU-h
(validated / (wall_s / 3600)), generated tokens per validated task (sum of the engine's `tg=` over all request lines / validated), accepted output tok/s
(generated tokens / wall), per-request draft acceptance and tokens per window (`acc=`, `dl=`), TTFT p50 / p95 (`ttft=`), prefill tok/s (prompt tokens / `pp` seconds
of requests with at least 1k tokens read), prefix reuse (`pp=N/Cc`), GPU peak memory, power, and the expert-cache `hit=` / `pcie=` fields when the engine prints them.
Request lines are the server's `sN done  pp=P/Cc T s ...` lines; a run whose done-line count differs from 185 + warmups is flagged."""
import json
import multiprocessing
import pathlib
import re
import statistics
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import t2_taskdiff as T

DONE = re.compile(r"\] s\d+ done\s+pp=(\d+)/(\d+)c\s+([\d.]+)s\s+(\d+)t/s\s+tg=(\d+)\s+([\d.]+)t/s(?:\s+acc=(\d+)%)?(?:\s+dl=([\d.]+))?(?:\s+hit=(\d+)%)?(?:\s+pcie=([\d.]+)\w*)?\s+ttft=([\d.]+)s")
HITPCIE = re.compile(r"(hit=\S+|pcie=\S+)")

def pct(v, q):
    v = sorted(v)
    return round(v[min(len(v) - 1, int(q * (len(v) - 1) + 0.5))], 3) if v else None

def lines_of(d):
    rows = []
    for l in (d / "L6-full/server-lines.txt").read_text(errors="replace").splitlines():
        m = DONE.search(l)
        if m: rows.append(m.groups())
    return rows

def metrics(an, pkl, d, pool):
    recs = [json.loads(l) for l in (d / "L6-full/responses.jsonl").read_text().splitlines() if l.strip()]
    g = pool.map(an.grade_one, [(pkl, r["id"], r) for r in recs])
    ok = {r["id"]: (1 if x and x["score"] == 1.0 else 0) for r, x in zip(recs, g)}
    p = json.loads((d / "L6-full/pass.json").read_text())
    wall = p["wall_s"]; n = sum(ok.values())
    rows = lines_of(d)
    # the first rows are warm-ups when there are more than 185
    req = rows[-185:] if len(rows) >= 185 else rows
    gen = sum(int(r[4]) for r in req)
    prompt = sum(int(r[0]) for r in req); cached = sum(int(r[1]) for r in req)
    acc = [int(r[6]) for r in req if r[6] is not None]; dl = [float(r[7]) for r in req if r[7] is not None]
    ttft = [float(r[10]) for r in req]
    big = [(int(r[0]) - int(r[1]), float(r[2])) for r in req if int(r[0]) - int(r[1]) >= 1000 and float(r[2]) > 0]
    text = (d / "L6-full/server-lines.txt").read_text(errors="replace")
    return {"validated": n, "responses": len(recs), "wall_s": round(wall, 1), "tasks_per_gpu_h": round(n / (wall / 3600), 1),
            "done_lines": len(rows), "done_lines_ok": len(rows) >= 185,
            "generated_tokens": gen, "generated_per_validated_task": round(gen / n, 1) if n else None, "accepted_output_tok_s": round(gen / wall, 1),
            "acceptance_pct_mean": round(statistics.mean(acc), 1) if acc else None, "tokens_per_window_mean": round(statistics.mean(dl), 2) if dl else None,
            "ttft_s_p50": pct(ttft, .5), "ttft_s_p95": pct(ttft, .95), "ttft_s_max": max(ttft or [0]),
            "prefill_tok_s_mean": round(statistics.mean([t / s for t, s in big]), 0) if big else None, "prompt_tokens": prompt, "reused_tokens": cached,
            "reuse_pct": round(100.0 * cached / prompt, 2) if prompt else None,
            "gpu_peak_mib": p["gpu"]["peak_used_mib"], "gpu_min_free_mib": p["gpu"]["min_free_mib"], "gpu_power_mean_w": round(p["gpu"]["mean_power_w"], 1), "gpu_util_mean_pct": round(p["gpu"]["mean_util_pct"], 1),
            "hit_pcie_fields_printed": sorted(set(HITPCIE.findall(text)))[:5], "ids": sorted(i for i, x in ok.items() if x)}

def main():
    raw = pathlib.Path(sys.argv[1]); an = T.load_analyze(); pkl = str(raw / "work/cases-qwen4.pkl")
    out = {}
    with multiprocessing.Pool(8) as pool:
        for a in sys.argv[2:]:
            if "=" not in a or a.startswith("--"): continue
            k, v = a.split("=", 1)
            out[k] = metrics(an, pkl, pathlib.Path(v), pool)
            print(k, {x: y for x, y in out[k].items() if x != "ids"})
    if "--json" in sys.argv:
        pathlib.Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1) + "\n")

if __name__ == "__main__":
    main()
