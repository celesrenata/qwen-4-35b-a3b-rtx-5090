#!/usr/bin/env python3
"""Markdown table over any number of result.json files (a label is taken from `LABEL=path`, else the file's parent directory name)."""
import json
import sys
from pathlib import Path
COLS = ["run", "engine", "verdict", "validated", "tasks/GPU-h", "prompt tok", "reused tok", "read tok", "avoided %", "TTFT p50 s", "TTFT p95 s",
        "wall s", "VRAM peak MiB", "host RSS peak MiB", "host locked MiB", "energy Wh"]
def f(x, nd=None):
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}" if nd is not None and isinstance(x, float) else str(x)
def row(label, r):
    m = r["metrics"]
    h = m["host"]
    e = r.get("engine", {})
    eng = (e.get("sha256") or e.get("sha256_expected") or "?")[:8]
    return [label, eng, r["verdict"], f"{m['validated_tasks']}/{m['tasks']}", f(m["validated_tasks_per_gpu_hour"]), f(m["prompt_tokens"]), f(m["reused_tokens"]),
            f(m["read_tokens"]), f(m["avoided_prefill_pct"]), f(m["ttft_s"]["p50"], 3), f(m["ttft_s"]["p95"], 3), f(m["run_wall_s"]), f(m["vram_peak_mib"]),
            f(h.get("rss_mib_peak")), f(h.get("locked_mib_peak")), f(m["energy_wh"])]
def table(items):
    rows = [COLS] + [row(label, r) for label, r in items]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "|".join("---" for _ in COLS) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)
def load(arg):
    label, sep, path = arg.partition("=")
    if not sep:
        label, path = Path(arg).resolve().parent.name, arg
    return label, json.load(open(path))
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        print("usage: report.py [LABEL=]RESULT.json ...")
        return 0 if argv else 2
    print(table([load(a) for a in argv]))
    return 0
if __name__ == "__main__":
    sys.exit(main())
