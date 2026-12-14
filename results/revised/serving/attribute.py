#!/usr/bin/env python3
"""Attribution for the serving-path matched cells (docs/phoenix/SERVING_PATH.md). Pure stdlib.

Parsers (one per arm, all take log text and return a dict of numbers):
  parse_engine_done(text)   engine stdout `DONE n_generated n_prompt prompt_ms decode_ms finish ...`   (request_finish.cpp:114)
  parse_prompt_log(text)    `prompt N tokens = R reused + X read in MS ms (T tok/s)` engine log line     (request_finish.cpp:131)
  parse_generate_log(text)  `batched prefill K tokens in MS ms` lines of `basalt` generate               (adapter.cpp:158)
  parse_bench_line(text)    `run R ppD N tokens, E t/s engine, W t/s wall`                                (bench_main.cpp:1204)
  parse_pp_lines(text)      engine `PP at total ms tps` progress lines (cumulative ms per position)       (session_engine.cpp:1217)
  nsys_kernel_summary(csv)  `nsys stats --report cuda_gpu_kern_sum --format csv` -> total ms by category

Attribution (attribute_cell): per arm, engine prompt ms, client-visible ms, and the named gaps
  gap_client_engine_ms = client_ttft_ms - engine_prompt_ms     (HTTP, template, tokenization, queueing, first-token decode)
  gap_engine_chunks_ms = engine_prompt_ms - sum(chunk ms)       (restore/prefix match, checkpoints, drafter priming, loan/refill, end_prompt)
Rates: engine_tok_s = (prompt - reused) / engine_prompt_ms; client_tok_s = prompt / client_ttft.
CLI: attribute.py cells.json [--nsys-a A.csv --nsys-b B.csv] -> JSON on stdout.   attribute.py --selftest
"""
import argparse, csv, io, json, re, sys

DONE_RE = re.compile(r"^DONE (\d+) (\d+) ([\d.]+) ([\d.]+) (\S+)(?: (\d+) (\d+) (\d+))?", re.M)
PROMPT_RE = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+(?: of \d+)?) read in (\d+) ms \(([\d.]+) tok/s\)")
GEN_RE = re.compile(r"batched prefill (\d+) tokens in (\d+) ms")
BENCH_RE = re.compile(r"run (\d+) pp(\d+) (\d+) tokens, (\d+) t/s engine, (\d+) t/s wall")
PP_RE = re.compile(r"^PP (\d+) (\d+) (\d+) ([\d.]+)$", re.M)

# kernel-name categories for the Nsight pair (the engine has no NVTX ranges; same approach as AFTERBURNER_RESULTS section on nsys)
CATEGORIES = [
    ("attention", r"prompt_attn|split_d_kernel|union_attn|qsa_|gate_attn|fwht"),
    ("expert_gemm", r"moe|expert|mmq|grouped|fp4_gemm|nvfp4"),
    ("dense_gemm", r"gemm|cutlass|cublas|i8_gemm|q8_gemm"),
    ("ple", r"ple"),
    ("drafter_mtp", r"mtp|draft|dflash"),
    ("gdn_ssm", r"gdn|ssm|conv1d|delta"),
    ("copy_memset", r"memcpy|memset|copy|refill"),
]


def parse_engine_done(text):
    m = None
    for m in DONE_RE.finditer(text):
        pass
    if not m:
        return {}
    return {"generated": int(m[1]), "prompt": int(m[2]), "prompt_ms": float(m[3]), "decode_ms": float(m[4]), "finish": m[5],
            "reused": int(m[8]) if m[8] is not None else 0}


def parse_prompt_log(text):
    m = None
    for m in PROMPT_RE.finditer(text):
        pass
    if not m:
        return {}
    return {"prompt": int(m[1]), "reused": int(m[2]), "read": m[3], "prompt_ms": float(m[4]), "tok_s": float(m[5])}


def parse_generate_log(text):
    chunks = [(int(a), int(b)) for a, b in GEN_RE.findall(text)]
    return {"chunks": [{"tokens": a, "ms": b} for a, b in chunks], "chunk_ms": float(sum(b for _, b in chunks)),
            "tokens": sum(a for a, _ in chunks)}


def parse_bench_line(text):
    m = None
    for m in BENCH_RE.finditer(text):
        pass
    if not m:
        return {}
    return {"run": int(m[1]), "depth": int(m[2]), "prompt": int(m[3]), "engine_tok_s": float(m[4]), "wall_tok_s": float(m[5])}


def parse_pp_lines(text):
    """-> [{at, total, ms, tok_s}] cumulative; chunk ms = difference of consecutive `ms`."""
    out = [{"at": int(a), "total": int(t), "ms": float(ms), "tok_s": float(r)} for a, t, ms, r in PP_RE.findall(text)]
    return out


def chunk_ms_from_pp(pp):
    prev, res = 0.0, []
    for p in pp:
        res.append(round(p["ms"] - prev, 3))
        prev = p["ms"]
    return res


def rate(tokens, ms):
    return round(tokens / (ms / 1000.0), 1) if ms and ms > 0 and tokens > 0 else 0.0


def attribute_cell(cell):
    """cell: {arm, prompt, reused, engine_prompt_ms, client_ttft_ms?, client_total_ms?, chunk_ms?: [..]} -> cell + derived."""
    out = dict(cell)
    n, reused = cell.get("prompt", 0), cell.get("reused", 0)
    ep = cell.get("engine_prompt_ms")
    out["engine_tok_s"] = rate(n - reused, ep)
    ttft = cell.get("client_ttft_ms")
    if ttft is not None:
        out["client_tok_s"] = rate(n, ttft)
        if ep is not None:
            out["gap_client_engine_ms"] = round(ttft - ep, 3)
    chunks = cell.get("chunk_ms")
    if chunks and ep is not None:
        out["chunk_sum_ms"] = round(sum(chunks), 3)
        out["gap_engine_chunks_ms"] = round(ep - sum(chunks), 3)
    return out


def compare_arms(cells, base="bench"):
    """Ratios of each arm's engine prompt ms and client TTFT to the base arm, same cell id only."""
    by = {c["arm"]: c for c in cells}
    if base not in by:
        return {}
    b = by[base]
    res = {}
    for arm, c in by.items():
        r = {}
        if b.get("engine_prompt_ms") and c.get("engine_prompt_ms"):
            r["engine_ms_ratio"] = round(c["engine_prompt_ms"] / b["engine_prompt_ms"], 3)
        if b.get("client_ttft_ms") and c.get("client_ttft_ms"):
            r["client_ttft_ratio"] = round(c["client_ttft_ms"] / b["client_ttft_ms"], 3)
        res[arm] = r
    return res


def categorize(name):
    low = name.lower()
    for cat, pat in CATEGORIES:
        if re.search(pat, low):
            return cat
    return "other"


def nsys_kernel_summary(csv_text):
    """`nsys stats --report cuda_gpu_kern_sum --format csv` (Total Time (ns), Instances, Name) -> {total_ms, by_category_ms, top}."""
    lines = [l for l in csv_text.splitlines() if l and not l.startswith(("Generating", "Processing", "["))]
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    tcol = next((k for k in (rows[0] if rows else {}) if k.lower().startswith("total time")), None)
    ncol = next((k for k in (rows[0] if rows else {}) if k.lower() == "name"), None)
    icol = next((k for k in (rows[0] if rows else {}) if k.lower() == "instances"), None)
    cats, total, items = {}, 0.0, []
    for r in rows:
        if not tcol or not ncol:
            break
        ms = float(r[tcol]) / 1e6
        total += ms
        c = categorize(r[ncol])
        cats[c] = round(cats.get(c, 0.0) + ms, 3)
        items.append({"name": r[ncol][:120], "ms": round(ms, 3), "instances": int(r[icol]) if icol else None})
    items.sort(key=lambda x: -x["ms"])
    return {"total_ms": round(total, 3), "by_category_ms": cats, "top": items[:15]}


def nsys_pair_diff(a, b):
    """Per-category ms of arm b minus arm a (positive: b spends more)."""
    keys = set(a["by_category_ms"]) | set(b["by_category_ms"])
    return {"total_delta_ms": round(b["total_ms"] - a["total_ms"], 3),
            "category_delta_ms": {k: round(b["by_category_ms"].get(k, 0.0) - a["by_category_ms"].get(k, 0.0), 3) for k in sorted(keys)}}


def _selftest():
    assert parse_engine_done("x\nDONE 1 32768 1000.5 12.0 length 0 0 0 0 0\n")["prompt_ms"] == 1000.5
    p = parse_prompt_log("prompt 33323 tokens = 0 reused + 33322 read in 922 ms (36142.1 tok/s)")
    assert p["prompt_ms"] == 922 and p["reused"] == 0
    g = parse_generate_log("batched prefill 33322 tokens in 1800 ms\n")
    assert g["chunk_ms"] == 1800
    assert parse_bench_line("  run 1 pp32768 33323 tokens, 36142 t/s engine, 35000 t/s wall")["engine_tok_s"] == 36142
    pp = parse_pp_lines("PP 11264 33323 300 37546.7\nPP 22528 33323 610 36934.4\n")
    assert chunk_ms_from_pp(pp) == [300.0, 310.0]
    c = attribute_cell({"arm": "serve", "prompt": 33323, "reused": 0, "engine_prompt_ms": 1000.0, "client_ttft_ms": 1300.0,
                        "chunk_ms": [300.0, 310.0, 290.0]})
    assert c["gap_client_engine_ms"] == 300.0 and c["gap_engine_chunks_ms"] == 100.0 and c["engine_tok_s"] == 33323.0
    s = nsys_kernel_summary("Total Time (ns),Instances,Name\n654200000,30,prompt_attn_kernel<5>\n1000000,2,memcpy\n")
    assert s["by_category_ms"]["attention"] == 654.2
    d = nsys_pair_diff(s, nsys_kernel_summary("Total Time (ns),Instances,Name\n162800000,30,prompt_attn_warp_kernel<2,true>\n"))
    assert d["category_delta_ms"]["attention"] == -491.4
    print("selftest ok")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="?")
    ap.add_argument("--nsys-a")
    ap.add_argument("--nsys-b")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not a.cells:
        ap.error("cells.json required")
    cells = json.load(open(a.cells))
    cells = cells["cells"] if isinstance(cells, dict) else cells
    out = {"cells": [attribute_cell(c) for c in cells]}
    out["ratios_to_bench"] = compare_arms(out["cells"], "bench")
    if a.nsys_a and a.nsys_b:
        sa, sb = (nsys_kernel_summary(open(p).read()) for p in (a.nsys_a, a.nsys_b))
        out["nsys"] = {"a": sa, "b": sb, "diff_b_minus_a": nsys_pair_diff(sa, sb)}
    json.dump(out, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
