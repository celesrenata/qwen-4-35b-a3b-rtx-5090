#!/usr/bin/env python3
"""H-03 measured VRAM (CPU only; reads the step's nvidia-smi samples and, when given, the engine log):
  vram_measure.py check --gpu-jsonl STEP.stdout.gpu.jsonl [--home DIR | --engine-log LOG] [--json OUT]
Input: the step wrapper's `<step>.stdout.gpu.jsonl` (one `{t_s, used_mib, total_mib, ...}` sample every 0.5 s while the step runs, from before the server starts to after it stops).
Output: baseline used VRAM before the engine, the allocation changes (every rise or fall of at least STEP_MIB between samples, runs of consecutive rises merged, with the sample time),
peak used and the MINIMUM FREE VRAM of the whole step (total - peak), the steady level while serving, and, with the engine log, the engine's own `serve: N MiB of VRAM free with
everything loaded` beside the free VRAM nvidia-smi shows at the same plateau. nvidia-smi also counts the CUDA context and driver reservations that the engine's figure leaves out, so the
two differ by an amount neither names: that difference is reported, not attributed (docs/FOXFIRE_G02_VRAM_BUDGET.md keeps its 411.2 MiB row `difference`).
`derived_free_after_load_mib` is the budget's margin plus the safety reserve (8,632.5 + 1,024): the free VRAM the derivation predicts if what loads after the cache stays inside the
158 MiB it holds back. Verdict `pass`: at least MIN_SAMPLES samples, a baseline, and the minimum free VRAM at or above the engine's 1,024 MiB safety reserve. Exit 0 pass, 1 fail."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys

STEP_MIB = 128
MIN_SAMPLES = 20
RESERVE_MIB = 1024.0
DERIVED_MARGIN_MIB = 8632.5               # docs/FOXFIRE_G02_VRAM_BUDGET.md: margin after the cache and the reserve
SHUTDOWN_DROP_MIB = 1024.0
FREE_RE = re.compile(r"serve: (\d+) MiB of VRAM free with everything loaded")


def load_samples(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("used_mib") is not None and r.get("total_mib") is not None:
                rows.append(r)
    return rows


def allocation_events(rows: list[dict], step_mib: float = STEP_MIB) -> list[dict]:
    """Runs of consecutive same-direction changes of at least step_mib per sample, merged: {t_start_s, t_end_s, from_mib, to_mib, delta_mib}."""
    ev: list[dict] = []
    cur = None
    for a, b in zip(rows, rows[1:]):
        d = b["used_mib"] - a["used_mib"]
        sign = 1 if d >= step_mib else -1 if d <= -step_mib else 0
        if cur and sign == cur["sign"]:
            cur.update(t_end_s=b["t_s"], to_mib=b["used_mib"])
            continue
        if cur:
            ev.append(cur)
            cur = None
        if sign:
            cur = {"sign": sign, "t_start_s": a["t_s"], "t_end_s": b["t_s"], "from_mib": a["used_mib"], "to_mib": b["used_mib"]}
    if cur:
        ev.append(cur)
    return [{"t_start_s": e["t_start_s"], "t_end_s": e["t_end_s"], "from_mib": e["from_mib"], "to_mib": e["to_mib"], "delta_mib": e["to_mib"] - e["from_mib"]} for e in ev]


def engine_free_mib(text: str | None) -> int | None:
    if not text:
        return None
    m = FREE_RE.search(text)
    return int(m.group(1)) if m else None


def find_engine_log(home: str | None) -> pathlib.Path | None:
    if not home:
        return None
    found = sorted(pathlib.Path(home).glob("**/engine.log"))
    return found[0] if found else None


def measure(rows: list[dict], engine_log_text: str | None = None) -> dict:
    res: dict = {"samples": len(rows), "step_mib": STEP_MIB, "reserve_mib": RESERVE_MIB}
    why: list[str] = []
    if len(rows) < MIN_SAMPLES:
        why.append(f"{len(rows)} samples < {MIN_SAMPLES}: the step was not sampled")
        res.update(pass_=False)
    if rows:
        total = rows[0]["total_mib"]
        used = [r["used_mib"] for r in rows]
        base = statistics.median(used[:3])
        peak = max(used)
        ev = allocation_events(rows)
        grow = [e for e in ev if e["delta_mib"] > 0]
        last_grow_end = grow[-1]["t_end_s"] if grow else rows[0]["t_s"]
        drops = [e for e in ev if e["delta_mib"] <= -SHUTDOWN_DROP_MIB and e["t_start_s"] >= last_grow_end]
        t_stop = drops[0]["t_start_s"] if drops else rows[-1]["t_s"]
        plateau = [r["used_mib"] for r in rows if last_grow_end <= r["t_s"] <= t_stop]
        steady = statistics.median(plateau) if plateau else None
        res.update(total_mib=total, baseline_used_mib=base, peak_used_mib=peak, min_free_mib=total - peak, allocation_events=ev,
                   engine_allocated_peak_mib=peak - base, steady_used_mib=steady, steady_free_mib=(total - steady) if steady is not None else None,
                   duration_s=rows[-1]["t_s"], derived_free_after_load_mib=DERIVED_MARGIN_MIB + RESERVE_MIB, derived_margin_mib=DERIVED_MARGIN_MIB)
        if total - peak < RESERVE_MIB:
            why.append(f"minimum free VRAM {total - peak:.0f} MiB is below the {RESERVE_MIB:.0f} MiB safety reserve")
        if not grow:
            why.append("no allocation event of at least 128 MiB: the engine's load was not sampled")
    ef = engine_free_mib(engine_log_text)
    res["engine_reported_free_mib"] = ef
    if ef is not None and res.get("steady_free_mib") is not None:
        res["smi_free_minus_engine_free_mib"] = res["steady_free_mib"] - ef
        res["engine_free_minus_derived_mib"] = ef - res["derived_free_after_load_mib"]
        res["difference_note"] = ("nvidia-smi free VRAM minus the engine's figure: the CUDA context and driver reservations plus whatever the engine's accounting leaves out. "
                                  "A measured number, not an attribution of the budget's 411.2 MiB row.")
    elif engine_log_text is not None:
        res["engine_note"] = "the engine log has no `serve: N MiB of VRAM free with everything loaded` line"
    res["pass"] = not why
    res.pop("pass_", None)
    res["reasons"] = why
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--gpu-jsonl", required=True)
    c.add_argument("--home")
    c.add_argument("--engine-log")
    c.add_argument("--json")
    a = ap.parse_args(argv)
    p = pathlib.Path(a.gpu_jsonl)
    if not p.is_file():
        res = {"pass": False, "reasons": [f"{a.gpu_jsonl} does not exist: the step was not sampled"]}
    else:
        log = pathlib.Path(a.engine_log) if a.engine_log else find_engine_log(a.home)
        res = measure(load_samples(p.read_text()), log.read_text(errors="replace") if log and log.is_file() else None)
        res["engine_log"] = str(log) if log else None
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        out = pathlib.Path(a.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n")
    print(text)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
