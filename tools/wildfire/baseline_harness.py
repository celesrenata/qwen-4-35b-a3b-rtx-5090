#!/usr/bin/env python3
"""WILDFIRE unprofiled baseline harness (wf-03). CPU-side code only: it starts nothing but the command it is given and `nvidia-smi`.

  run        fl_step.py (unchanged, imported) with a richer GPU sampler and a host-memory sampler, plus two optional guards before the engine starts:
               --cold FILE            posix_fadvise(DONTNEED) on that one file (never a host-wide cache drop); warm start is the default
               --guard-context N ...  the allocation-safety precheck below; when it fails the engine is NOT started, a
                                      FOXFIRE_MEASURE {"skipped": reason} line is printed and the step exits 0
  precheck   the same check on its own
  summarize  one step's stdout, stderr and gpu.jsonl into the numbers the baseline reports
  fadvise    the cold-start primitive on its own

Allocation precheck (no GPU, from tools/quantize/kv_alloc.py, the engine-derived allocation model): the predicted peak of a run at
context N with KV format F is a MEASURED peak from an earlier, smaller run plus the model's difference between the two allocations:
    predicted = measured_peak(calibration run at context C0, format F0) + derived(F, N) - derived(F0, C0)
The run is allowed only when predicted + margin <= budget. Without a measured calibration peak the check refuses (an allocation that
has not been demonstrated at a smaller size is never launched blindly).
"""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import types

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
sys.path.insert(0, str(ROOT / "tools" / "quantize"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import fl_step  # noqa: E402
import kv_alloc  # noqa: E402
import spec_counters  # noqa: E402

MIB = 2**20
SMI_FIELDS = "memory.used,memory.total,utilization.gpu,power.draw,clocks.sm,clocks.mem,temperature.gpu"


# ---- sampling -----------------------------------------------------------------------------------------------------------------
def _num(x: str):
    try:
        return float(x)
    except ValueError:
        return None   # nvidia-smi prints "[N/A]" or "[Not Supported]"


def smi_sample_full(binary: str):
    """fl_step.smi_sample plus power (W), SM and memory clocks (MHz) and temperature (C); keeps the three keys fl_step reads."""
    try:
        r = subprocess.run([binary, f"--query-gpu={SMI_FIELDS}", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        v = [_num(x.strip()) for x in r.stdout.strip().splitlines()[0].split(",")]
        return {"used_mib": v[0], "total_mib": v[1], "util_pct": v[2], "power_w": v[3], "sm_clock_mhz": v[4], "mem_clock_mhz": v[5], "temp_c": v[6]}
    except Exception:  # noqa: BLE001 - a failing nvidia-smi must not kill the step
        return None


def proc_status_kib(pid: int, proc_root: str = "/proc") -> dict:
    """VmRSS and VmHWM (KiB) of a process, {} when it is gone or the host has no /proc."""
    out = {}
    try:
        for line in pathlib.Path(proc_root, str(pid), "status").read_text().splitlines():
            m = re.match(r"(VmRSS|VmHWM):\s+(\d+) kB", line)
            if m:
                out[m[1]] = int(m[2])
    except OSError:
        pass
    return out


class HostSampler(threading.Thread):
    """Peak resident set of the engine process (and its own high-water mark) every `interval` seconds."""

    def __init__(self, pid_box: list, interval: float, proc_root: str = "/proc"):
        super().__init__(daemon=True)
        self.pid_box, self.interval, self.proc_root = pid_box, interval, proc_root
        self.stop = threading.Event()
        self.peak_rss_kib = 0
        self.hwm_kib = 0
        self.samples = 0

    def run(self):
        while not self.stop.wait(self.interval):
            if not self.pid_box:
                continue
            s = proc_status_kib(self.pid_box[0], self.proc_root)
            if s:
                self.samples += 1
                self.peak_rss_kib = max(self.peak_rss_kib, s.get("VmRSS", 0))
                self.hwm_kib = max(self.hwm_kib, s.get("VmHWM", 0))


# ---- cold start -----------------------------------------------------------------------------------------------------------------
def fadvise_dontneed(path: str) -> dict:
    """Drop the page-cache pages of ONE regular file (POSIX_FADV_DONTNEED). Refuses anything else; pages in use by others are kept by the kernel."""
    p = pathlib.Path(path)
    if not p.is_file():
        raise SystemExit(f"fadvise: {path} is not a regular file")
    if not hasattr(os, "posix_fadvise"):
        return {"path": str(p), "applied": False, "reason": "os.posix_fadvise unavailable on this platform"}
    fd = os.open(p, os.O_RDONLY)
    try:
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    finally:
        os.close(fd)
    return {"path": str(p), "applied": True, "bytes": p.stat().st_size}


# ---- allocation precheck --------------------------------------------------------------------------------------------------------
def peak_from_gpu_jsonl(text: str) -> float | None:
    vals = [json.loads(line).get("used_mib") for line in text.splitlines() if line.strip()]
    vals = [v for v in vals if v is not None]
    return max(vals) if vals else None


def precheck(context: int, fmt: str, calib_peak_mib: float | None, calib_context: int, calib_fmt: str, budget_mib: float, margin_mib: float,
             slots: int = 1) -> dict:
    d_new = kv_alloc.allocation(fmt, context, slots=slots).derived_total
    d_cal = kv_alloc.allocation(calib_fmt, calib_context, slots=slots).derived_total
    res = {"context": context, "kv": fmt, "calibration_context": calib_context, "calibration_kv": calib_fmt, "budget_mib": budget_mib,
           "margin_mib": margin_mib, "model_delta_mib": (d_new - d_cal) / MIB, "calibration_peak_mib": calib_peak_mib}
    if calib_peak_mib is None:
        res.update(allowed=False, reason="no measured calibration peak: the allocation is not demonstrated at a smaller size")
        return res
    res["predicted_peak_mib"] = calib_peak_mib + (d_new - d_cal) / MIB
    res["allowed"] = res["predicted_peak_mib"] + margin_mib <= budget_mib
    res["reason"] = "within budget" if res["allowed"] else "predicted peak plus margin exceeds the VRAM budget"
    return res


# ---- summary of one step ----------------------------------------------------------------------------------------------------------
def summarize_step(stdout: str, stderr: str, gpu_jsonl: str, measure: dict | None = None) -> dict:
    out: dict = {}
    m = re.search(r"^decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s", stdout, re.M)
    if m:
        out.update(decode_tokens=int(m[1]), decode_ms=float(m[2]), decode_tok_s=float(m[3]))
    m = re.search(r"^prefill\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s\s+\(time to first token ([\d.]+) ms\)", stdout, re.M)
    if m:
        out.update(prefill_tokens=int(m[1]), prefill_ms=float(m[2]), prefill_tok_s=float(m[3]), ttft_ms=float(m[4]))
    m = re.search(r"^pcie experts\s+([\d.]+) distinct experts per layer read over PCIe", stdout, re.M)
    if m:
        out["pcie_distinct_experts_per_layer_per_round"] = float(m[1])
    m = re.search(r"^expert tiers\s+decode: RAM (\d+) blobs, files (\d+) blobs, ([\d.]+) MB read from the files", stdout, re.M)
    if m:
        out.update(decode_ram_blobs=int(m[1]), decode_file_blobs=int(m[2]), decode_file_mb=float(m[3]))
    m = re.search(r"experts live in VRAM ([\d.]+) GiB \((\d+)%\), peer GPU ([\d.]+) GiB \((\d+)%\), RAM ([\d.]+) GiB \((\d+)%\), file \(SSD\) ([\d.]+) GiB \((\d+)%\)", stderr)
    if m:
        out["expert_residency"] = {"vram_gib": float(m[1]), "vram_pct": int(m[2]), "peer_pct": int(m[4]), "ram_pct": int(m[6]), "file_pct": int(m[8])}
    m = re.search(r"prefill (\d+) tokens in (\d+) chunks.*experts streamed (\d+) \((\d+) by DMA", stderr)
    if m:
        out["prefill_h2d"] = {"chunks": int(m[2]), "experts_streamed": int(m[3]), "by_dma": int(m[4])}
    m = re.search(r"PCIe probe: ([\d.]+) GB/s host->device", stderr)
    if m:
        out["pcie_probe_gb_s"] = float(m[1])
    rows = [json.loads(x) for x in gpu_jsonl.splitlines() if x.strip()]
    for key, name in (("power_w", "power_w"), ("sm_clock_mhz", "sm_clock_mhz"), ("temp_c", "temp_c"), ("used_mib", "gpu_mib")):
        v = [r[key] for r in rows if r.get(key) is not None]
        if v:
            out[name] = {"max": max(v), "mean": sum(v) / len(v), "min": min(v), "samples": len(v)}
    spec = spec_counters.derive(spec_counters.parse_report(stdout))
    if spec.get("verification_calls"):
        out["speculation"] = spec
    if measure:
        for k in ("wall_s", "load_marker_s", "first_stdout_line_s", "gpu_peak_used_mib"):
            if measure.get(k) is not None:
                out[k] = measure[k]
        if measure.get("wall_s") is not None:
            out["end_to_end_s"] = measure["wall_s"]
    return out


# ---- run --------------------------------------------------------------------------------------------------------------------------
def run(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="baseline_harness.py run")
    ap.add_argument("--cold", help="posix_fadvise(DONTNEED) this file before the engine starts")
    ap.add_argument("--host-interval", type=float, default=0.5)
    ap.add_argument("--guard-context", type=int)
    ap.add_argument("--guard-kv", default="fp16")
    ap.add_argument("--guard-calib-gpu-jsonl")
    ap.add_argument("--guard-calib-context", type=int)
    ap.add_argument("--guard-calib-kv", default="fp16")
    ap.add_argument("--guard-budget-mib", type=float, default=31 * 1024)
    ap.add_argument("--guard-margin-mib", type=float, default=2048)
    ap.add_argument("--step", required=True)
    cut = argv.index("--") if "--" in argv else len(argv)       # options of this wrapper and fl_step.py come before `--`, the command after
    own, rest = ap.parse_known_args(argv[:cut])
    rest = rest + argv[cut:]
    if own.guard_context:
        calib = None
        if own.guard_calib_gpu_jsonl and pathlib.Path(own.guard_calib_gpu_jsonl).is_file():
            calib = peak_from_gpu_jsonl(pathlib.Path(own.guard_calib_gpu_jsonl).read_text())
        res = precheck(own.guard_context, own.guard_kv, calib, own.guard_calib_context or 0, own.guard_calib_kv, own.guard_budget_mib, own.guard_margin_mib)
        print(fl_step.MEASURE + json.dumps({"step": own.step, "precheck": res}, sort_keys=True), flush=True)
        if not res["allowed"]:
            print(fl_step.MEASURE + json.dumps({"step": own.step, "skipped": res["reason"]}, sort_keys=True), flush=True)
            return 0
    if own.cold:
        print(fl_step.MEASURE + json.dumps({"step": own.step, "cold_start": fadvise_dontneed(own.cold)}, sort_keys=True), flush=True)
    pid_box: list = []
    real_popen = subprocess.Popen

    def popen(*a, **k):
        p = real_popen(*a, **k)
        pid_box.append(p.pid)
        return p

    shim = types.SimpleNamespace(**{k: getattr(subprocess, k) for k in dir(subprocess) if not k.startswith("__")})
    shim.Popen = popen
    saved = fl_step.subprocess, fl_step.smi_sample
    fl_step.subprocess, fl_step.smi_sample = shim, smi_sample_full
    host = HostSampler(pid_box, own.host_interval, os.environ.get("BASELINE_PROC_ROOT", "/proc"))
    host.start()
    t0 = time.time()
    try:
        rc = fl_step.main(["--step", own.step] + rest)
    finally:
        host.stop.set()
        host.join(2)
        fl_step.subprocess, fl_step.smi_sample = saved
    print(fl_step.MEASURE + json.dumps({"step": own.step, "host_rss_peak_mib": host.peak_rss_kib / 1024, "host_rss_hwm_mib": host.hwm_kib / 1024,
                                        "host_samples": host.samples, "harness_wall_s": round(time.time() - t0, 3)}, sort_keys=True), flush=True)
    return rc


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("run", "precheck", "summarize", "fadvise"):
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "run":
        return run(rest)
    ap = argparse.ArgumentParser(prog=f"baseline_harness.py {cmd}")
    if cmd == "fadvise":
        ap.add_argument("path")
        print(json.dumps(fadvise_dontneed(ap.parse_args(rest).path)))
        return 0
    if cmd == "summarize":
        ap.add_argument("--stdout", required=True)
        ap.add_argument("--stderr", required=True)
        ap.add_argument("--gpu-jsonl", required=True)
        a = ap.parse_args(rest)
        rd = lambda p: pathlib.Path(p).read_text(errors="replace")  # noqa: E731
        print(json.dumps(summarize_step(rd(a.stdout), rd(a.stderr), rd(a.gpu_jsonl)), indent=1, sort_keys=True))
        return 0
    ap.add_argument("--context", type=int, required=True)
    ap.add_argument("--kv", default="fp16")
    ap.add_argument("--calib-gpu-jsonl")
    ap.add_argument("--calib-context", type=int, default=8192)
    ap.add_argument("--calib-kv", default="fp16")
    ap.add_argument("--budget-mib", type=float, default=31 * 1024)
    ap.add_argument("--margin-mib", type=float, default=2048)
    a = ap.parse_args(rest)
    calib = peak_from_gpu_jsonl(pathlib.Path(a.calib_gpu_jsonl).read_text()) if a.calib_gpu_jsonl else None
    res = precheck(a.context, a.kv, calib, a.calib_context, a.calib_kv, a.budget_mib, a.margin_mib)
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0 if res["allowed"] else 1


if __name__ == "__main__":
    sys.exit(main())
