"""Metrics and resource samplers. Token, reuse and prefill numbers come from the engine's own `prompt N tokens = R reused + X read` lines;
the client's `usage.prompt_tokens` is kept beside them as a cross-check only. Standard library only (the esnixi serve python is enough).
"""
import math
import os
import shutil
import subprocess
import threading
import time
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import enginelog as E  # noqa: E402
def wilson(k, n, z=1.96):
    """Wilson score interval for k of n, as (low, high); (0, 0) for n == 0"""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))
def percentiles(xs, ps=(50, 95)):
    """nearest-rank percentiles over xs; None for an empty list"""
    xs = sorted(x for x in xs if x is not None)
    out = {}
    for p in ps:
        out[f"p{p}"] = xs[min(len(xs) - 1, max(0, math.ceil(p / 100 * len(xs)) - 1))] if xs else None
    out["max"] = xs[-1] if xs else None
    out["sum"] = sum(xs) if xs else 0.0
    out["n"] = len(xs)
    return out
def totals_from_log(log):
    """sums over every request-end line in the window (independent of any pairing)"""
    ls = E.done_lines(log)
    prompt = sum(l["prompt"] for l in ls)
    reused = sum(l["reused"] for l in ls)
    read = sum(l["read"] for l in ls)
    return {"lines": len(ls), "prompt_tokens": prompt, "reused_tokens": reused, "read_tokens": read,
            "avoided_prefill_pct": round(100.0 * reused / prompt, 2) if prompt else 0.0,
            "prefill_s": round(sum(l["prefill_ms"] for l in ls) / 1000, 3), "decode_s": round(sum(l["decode_ms"] for l in ls) / 1000, 3),
            "generated_tokens": sum(l["generated"] for l in ls),
            "decode_tok_s": round(sum(l["generated"] for l in ls) / (sum(l["decode_ms"] for l in ls) / 1000), 2) if any(l["decode_ms"] for l in ls) else None}
def pair_requests(reqs, lines):
    """attach each request's engine line. A request pairs with the first unused line whose full prompt length equals the client's
    usage.prompt_tokens; what is left pairs in order. Returns the number paired by order (0 means every pairing was by length)."""
    used = [False] * len(lines)
    left = []
    for r in reqs:
        r["engine"] = None
        r["paired_by_order"] = False
        for i, l in enumerate(lines):
            if not used[i] and r.get("prompt_tokens") is not None and l["prompt"] == r["prompt_tokens"]:
                used[i] = True
                r["engine"] = l
                break
        else:
            left.append(r)
    rest = [l for i, l in enumerate(lines) if not used[i]]
    by_order = 0
    for r, l in zip(left, rest):
        r["engine"] = l
        r["paired_by_order"] = True
        by_order += 1
    return by_order
class GpuSampler:
    """nvidia-smi at 1 Hz: peak and mean memory.used, min free, power, energy by trapezoid integration, utilization.
    Without nvidia-smi (the Mac tests) result() is {} and `note` says why."""
    def __init__(self, interval=1.0, gpu=0):
        self.interval, self.gpu = interval, gpu
        self.samples = []
        self.note = None
        self._stop = threading.Event()
        self._t = None
    def _one(self):
        out = subprocess.run(["nvidia-smi", "-i", str(self.gpu), "--query-gpu=memory.used,memory.total,power.draw,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout.strip().split("\n")[0]
        u, t, p, g = [float(x) for x in out.split(",")]
        self.samples.append((time.time(), u, t, p, g))
    def _loop(self):
        while not self._stop.is_set():
            try:
                self._one()
            except Exception as e:  # a failed sample is skipped, never fatal
                self.note = f"sample failed: {e!r}"[:120]
            self._stop.wait(self.interval)
    def start(self):
        if shutil.which("nvidia-smi") is None:
            self.note = "nvidia-smi not found"
            return self
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()
        return self
    def stop(self):
        self._stop.set()
        if self._t:
            self._t.join(timeout=15)
        return self.result()
    def result(self):
        s = self.samples
        if not s:
            return {"note": self.note or "no samples"}
        wh = sum((b[0] - a[0]) * (a[3] + b[3]) / 2 for a, b in zip(s, s[1:])) / 3600
        return {"samples": len(s), "mem_used_mib_peak": max(x[1] for x in s), "mem_used_mib_mean": round(sum(x[1] for x in s) / len(s), 1),
                "mem_free_mib_min": min(x[2] - x[1] for x in s), "mem_total_mib": s[0][2], "power_w_mean": round(sum(x[3] for x in s) / len(s), 1),
                "power_w_max": max(x[3] for x in s), "energy_wh": round(wh, 3), "util_pct_mean": round(sum(x[4] for x in s) / len(s), 1)}
def _status_kb(pid):
    out = {}
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            k, _, v = line.partition(":")
            if k in ("VmRSS", "VmHWM", "VmLck"):
                out[k] = int(v.split()[0])
    except OSError:
        pass
    return out
def _children(pid):
    try:
        return [int(x) for x in Path(f"/proc/{pid}/task/{pid}/children").read_text().split()]
    except OSError:
        return []
def tree_pids(pid):
    seen, todo = [], [pid]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.append(p)
        todo.extend(_children(p))
    return seen
class HostSampler:
    """VmRSS, VmHWM and VmLck summed over the server's process tree at 1 Hz (peak of the sum). Linux only; {} with a note elsewhere."""
    def __init__(self, pid, interval=1.0):
        self.pid, self.interval = pid, interval
        self.peak = {"VmRSS": 0, "VmHWM": 0, "VmLck": 0}
        self.n = 0
        self._stop = threading.Event()
        self._t = None
        self.note = None
    def _loop(self):
        while not self._stop.is_set():
            tot = {"VmRSS": 0, "VmHWM": 0, "VmLck": 0}
            for p in tree_pids(self.pid):
                for k, v in _status_kb(p).items():
                    tot[k] += v
            if any(tot.values()):
                self.n += 1
                for k in tot:
                    self.peak[k] = max(self.peak[k], tot[k])
            self._stop.wait(self.interval)
    def start(self):
        if not os.path.isdir("/proc") or self.pid is None:
            self.note = "no /proc or no pid"
            return self
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()
        return self
    def stop(self):
        self._stop.set()
        if self._t:
            self._t.join(timeout=15)
        return self.result()
    def result(self):
        if not self.n:
            return {"note": self.note or "no samples"}
        return {"samples": self.n, "rss_mib_peak": round(self.peak["VmRSS"] / 1024, 1), "hwm_mib_peak": round(self.peak["VmHWM"] / 1024, 1),
                "locked_mib_peak": round(self.peak["VmLck"] / 1024, 1)}
def summarize(rec):
    """the metrics dict for one run. rec: requests (paired), log, run_wall_s, boot_s, tasks [{name, scenario, validated}], gpu, host"""
    reqs = rec["requests"]
    ok_reqs = [r for r in reqs if not r.get("error")]
    tasks = rec["tasks"]
    n, k = len(tasks), sum(1 for t in tasks if t["validated"])
    lo, hi = wilson(k, n)
    wall = rec["run_wall_s"]
    per_sc = {}
    for t in tasks:
        d = per_sc.setdefault(t["scenario"], {"tasks": 0, "validated": 0})
        d["tasks"] += 1
        d["validated"] += 1 if t["validated"] else 0
    tot = totals_from_log(rec["log"])
    by_cls = {}
    for r in ok_reqs:
        by_cls.setdefault(r.get("cls", "other"), []).append(r["ttft_s"])
    reuse_cls = {}
    for r in ok_reqs:
        e = r.get("engine")
        if e:
            d = reuse_cls.setdefault(r.get("cls", "other"), {"prompt": 0, "reused": 0})
            d["prompt"] += e["prompt"]
            d["reused"] += e["reused"]
    host = dict(rec.get("host") or {})
    lm = E.ledger_host_mib(rec["log"])
    pl = E.pool_last_mib(rec["log"])
    host["ledger_host_mib_last"] = lm
    host["pool_mib_last"] = {"committed": pl[0], "of": pl[1]} if pl else None
    host["share_lines"] = len(E.share_lines(rec["log"]))
    host["respell_lines"] = len(E.respell_lines(rec["log"]))
    gpu = rec.get("gpu") or {}
    cross = [(r["prompt_tokens"], r["engine"]["prompt"]) for r in ok_reqs if r.get("engine") and r.get("prompt_tokens") is not None]
    return {
        "tasks": n, "validated_tasks": k, "pass_rate": round(k / n, 4) if n else 0.0, "pass_rate_wilson95": [round(lo, 4), round(hi, 4)],
        "per_scenario": per_sc,
        "run_wall_s": round(wall, 2), "boot_s": round(rec.get("boot_s") or 0.0, 2),
        "validated_tasks_per_gpu_hour": round(k / (wall / 3600), 2) if wall > 0 else None,
        "validated_tasks_per_gpu_hour_incl_boot": round(k / ((wall + (rec.get("boot_s") or 0.0)) / 3600), 2) if wall > 0 else None,
        "requests": len(reqs), "request_errors": len(reqs) - len(ok_reqs),
        "engine_totals": tot,
        "prompt_tokens": tot["prompt_tokens"], "reused_tokens": tot["reused_tokens"], "read_tokens": tot["read_tokens"],
        "avoided_prefill_pct": tot["avoided_prefill_pct"], "prefill_s": tot["prefill_s"], "decode_s": tot["decode_s"], "decode_tok_s": tot["decode_tok_s"],
        "client_prompt_tokens": sum(r["prompt_tokens"] or 0 for r in ok_reqs),
        "client_vs_engine_prompt_mismatches": sum(1 for a, b in cross if a != b),
        "paired_by_order": sum(1 for r in ok_reqs if r.get("paired_by_order")),
        "reuse_by_class": {c: dict(d, avoided_pct=round(100.0 * d["reused"] / d["prompt"], 2) if d["prompt"] else 0.0) for c, d in sorted(reuse_cls.items())},
        "ttft_s": dict(percentiles([r["ttft_s"] for r in ok_reqs]), by_class={c: percentiles(v) for c, v in sorted(by_cls.items())}),
        "gpu": gpu, "vram_peak_mib": gpu.get("mem_used_mib_peak"), "energy_wh": gpu.get("energy_wh"),
        "host": host,
    }
