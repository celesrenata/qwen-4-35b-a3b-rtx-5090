#!/usr/bin/env python3
"""FL-04 v2 allocation measurement (wf-01-fl04-v2): parse the engine's allocation log lines of one run, and fit
bytes = fixed + marginal * tokens by least squares per component and per KV format over runs at several capacities.
Log lines read (basalt qwen4exp, pinned 53aa09a6; formats checked against FL-01's real stderr):
  basalt load: kv cuda0 <bytes> <cells> <bytes>            the session's main state: KV payload, indexer keys, rope, GDN/PLE fixed regions
  basalt load: kv draft cuda0 <bytes> <cells> <bytes>      the MTP drafter state (persistent K/V + unused indexer rows)
  basalt generate: expert cache N slots, X GiB of VRAM     auto-sized AFTER the KV: free VRAM minus reserve, so KV bytes displace expert slots
  basalt verify: window up to T tokens, X MiB of device buffers
  basalt mtp: draft layer loaded, N MiB of VRAM            weights, constant
The device sample file (fl_step.py `<step>.stdout.gpu.jsonl`, nvidia-smi whole-device `used_mib`) gives the process's footprint as peak minus the
first sample, valid because the maintenance window leaves the engine the only GPU process. Everything not in a log line (CUDA context, graph
memory, weights, hc8 copies, scratch) is `other_unaccounted` = footprint - (main + draft + verify + expert cache).
Nothing here runs a GPU; it reads files."""
from __future__ import annotations
import json
import pathlib
import re
import sys
MIB, GIB = 2**20, 2**30
_KV = re.compile(r"basalt load: kv (?:(draft) )?(\S+) (\d+) (\d+) (\d+)")
_CACHE = re.compile(r"expert cache (\d+) slots, ([\d.]+) GiB of VRAM")
_VERIFY = re.compile(r"basalt verify: window up to (\d+) tokens, ([\d.]+) MiB of device buffers")
_MTP = re.compile(r"basalt mtp: draft layer loaded, (\d+) MiB of VRAM")
COMPONENTS = ("main_bytes", "draft_bytes", "verify_bytes", "expert_cache_bytes", "other_unaccounted_bytes", "footprint_bytes")
def parse_alloc_log(text: str) -> dict:
    """Allocation facts of one engine stderr. Missing lines stay absent (None) so a partial log cannot pass as complete."""
    out = {"main_bytes": None, "main_cells": None, "draft_bytes": None, "draft_cells": None, "verify_window_tokens": None,
           "verify_bytes": None, "expert_cache_slots": None, "expert_cache_bytes": None, "mtp_weights_mib": None}
    for line in text.splitlines():
        m = _KV.search(line)
        if m:
            key = "draft" if m.group(1) else "main"
            out[f"{key}_bytes"], out[f"{key}_cells"] = int(m.group(3)), int(m.group(4))
            continue
        m = _CACHE.search(line)
        if m:
            out["expert_cache_slots"], out["expert_cache_bytes"] = int(m.group(1)), round(float(m.group(2)) * GIB)
            continue
        m = _VERIFY.search(line)
        if m:
            out["verify_window_tokens"], out["verify_bytes"] = int(m.group(1)), round(float(m.group(2)) * MIB)
            continue
        m = _MTP.search(line)
        if m:
            out["mtp_weights_mib"] = int(m.group(1))
    return out
def parse_gpu_samples(text: str) -> dict:
    """Peak and first `used_mib` of an fl_step gpu.jsonl (whole device)."""
    used = [json.loads(l)["used_mib"] for l in text.splitlines() if l.strip().startswith("{")]
    if not used:
        return {"base_mib": None, "peak_mib": None, "footprint_mib": None, "samples": 0}
    return {"base_mib": used[0], "peak_mib": max(used), "footprint_mib": max(used) - used[0], "samples": len(used)}
def make_run(fmt: str, capacity: int, stderr_text: str, gpu_text: str | None = None) -> dict:
    a = parse_alloc_log(stderr_text)
    run = {"fmt": fmt, "capacity": capacity, **a}
    if a["main_cells"] is not None and a["main_cells"] != capacity:
        run["warning"] = f"engine reports {a['main_cells']} cells for a requested capacity of {capacity}"
    g = parse_gpu_samples(gpu_text) if gpu_text else None
    if g and g["footprint_mib"] is not None:
        run["footprint_bytes"] = int(g["footprint_mib"] * MIB)
        acc = [a[k] for k in ("main_bytes", "draft_bytes", "verify_bytes", "expert_cache_bytes")]
        run["other_unaccounted_bytes"] = run["footprint_bytes"] - sum(acc) if None not in acc else None
    return run
def fit_linear(xs: list[float], ys: list[float]) -> dict:
    """Ordinary least squares y = fixed + marginal * x. status: 'fit' (>=3 distinct x), 'two_point' (exact line, no residual check),
    'underdetermined' (one x: the fixed/marginal split is not identifiable, only the point is known)."""
    pts = [(x, y) for x, y in zip(xs, ys) if y is not None]
    n, distinct = len(pts), len({x for x, _ in pts})
    if n == 0:
        return {"status": "no_data", "n": 0, "fixed": None, "marginal": None, "max_abs_residual": None, "r2": None}
    if distinct < 2:
        return {"status": "underdetermined", "n": n, "fixed": None, "marginal": None, "max_abs_residual": None, "r2": None, "point": pts[0]}
    mx, my = sum(x for x, _ in pts) / n, sum(y for _, y in pts) / n
    sxx = sum((x - mx) ** 2 for x, _ in pts)
    marginal = sum((x - mx) * (y - my) for x, y in pts) / sxx
    fixed = my - marginal * mx
    res = [y - (fixed + marginal * x) for x, y in pts]
    sst = sum((y - my) ** 2 for _, y in pts)
    return {"status": "fit" if distinct >= 3 else "two_point", "n": n, "fixed": fixed, "marginal": marginal,
            "max_abs_residual": max(abs(r) for r in res), "r2": (1 - sum(r * r for r in res) / sst) if sst else 1.0}
def fit_runs(runs: list[dict]) -> dict:
    """{fmt: {component: fit}} over runs, plus the expert-slot count (the displacement of experts by KV)."""
    out = {}
    for fmt in sorted({r["fmt"] for r in runs}):
        rs = sorted((r for r in runs if r["fmt"] == fmt), key=lambda r: r["capacity"])
        xs = [r["capacity"] for r in rs]
        out[fmt] = {c: fit_linear(xs, [r.get(c) for r in rs]) for c in COMPONENTS}
        out[fmt]["expert_cache_slots"] = fit_linear(xs, [r.get("expert_cache_slots") for r in rs])
    return out
def model_expectation(fmt: str, slots: int = 1) -> dict:
    """[D] what docs/KV_ALLOCATION_MODEL.md (tools/quantize/kv_alloc.py) predicts for the two logged states, per position and fixed."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from quantize import kv_alloc as ka
    per = ka.per_position_bytes(fmt)
    main_pp = sum(v for k, v in per.items() if not k.startswith("mtp_"))
    draft_pp = sum(v for k, v in per.items() if k.startswith("mtp_"))
    fx = ka.fixed_per_session_bytes()
    return {"main_marginal": main_pp, "draft_marginal": draft_pp, "main_fixed_modelled": sum(fx.values()) * slots,
            "main_fixed_granule_max": ka.granule_waste_bytes(slots)[1], "draft_fixed_modelled": ka.IDX_FIXED_PER_LAYER}
def compare_to_model(fits: dict) -> list[dict]:
    """Rows: measured marginal and fixed against the model, label 'measured' only where the fit has >= 2 distinct capacities."""
    rows = []
    for fmt, comp in fits.items():
        e = model_expectation(fmt)
        for name, key, fixed_key in (("main", "main_bytes", "main_fixed_modelled"), ("draft", "draft_bytes", "draft_fixed_modelled")):
            f = comp[key]
            ok = f["status"] in ("fit", "two_point")
            exp = e[f"{name}_marginal"]
            rows.append({"fmt": fmt, "component": name, "status": f["status"], "label": "measured" if ok else "derived",
                         "marginal_measured": f["marginal"], "marginal_model": exp,
                         "marginal_delta_pct": (100 * (f["marginal"] - exp) / exp) if ok else None,
                         "fixed_measured": f["fixed"], "fixed_model": e[fixed_key]})
    return rows
def load_run_dir(root: pathlib.Path, steps: list[tuple[str, str, int]]) -> list[dict]:
    """steps: (step id, fmt, capacity); reads <root>/<step>.stderr and <root>/<step>.stdout.gpu.jsonl (fl_step layout)."""
    runs = []
    for step, fmt, cap in steps:
        err, gpu = root / f"{step}.stderr", root / f"{step}.stdout.gpu.jsonl"
        runs.append(make_run(fmt, cap, err.read_text(), gpu.read_text() if gpu.exists() else None))
    return runs
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir", type=pathlib.Path, help="directory with kv_<fmt>_<capacity>.stderr files (fl_step layout)")
    ap.add_argument("--json", type=pathlib.Path)
    a = ap.parse_args(argv)
    steps = []
    for p in sorted(a.run_dir.glob("kv_*_*.stderr")):
        m = re.fullmatch(r"kv_(\w+?)_(\d+)\.stderr", p.name)
        if m:
            steps.append((p.stem, m.group(1), int(m.group(2))))
    runs = load_run_dir(a.run_dir, steps)
    fits = fit_runs(runs)
    rep = {"runs": runs, "fits": fits, "model_comparison": compare_to_model(fits)}
    (a.json.write_text if a.json else print)(json.dumps(rep, indent=1))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
