#!/usr/bin/env python3
"""COMBUSTION Campaign R: parse the raw run directory (engine stdout/stderr, nvidia-smi samples, executor results) into one JSON table per step.
Read-only over the evidence. Usage: combustion_r_parse.py RUN_DIR OUT_JSON [PLAN_DIR_PREFIX, default cr-]"""
from __future__ import annotations
import glob
import json
import os
import re
import sys

RX = {
    "kv_main": re.compile(r"^basalt load: kv cuda0 (\d+) (\d+) (\d+)", re.M),
    "kv_draft": re.compile(r"^basalt load: kv draft cuda0 (\d+) (\d+) (\d+)", re.M),
    "mtp_vram": re.compile(r"basalt mtp: draft layer loaded, (\d+) MiB of VRAM \(experts (\d+), dense (\d+)\)"),
    "cache": re.compile(r"expert cache (\d+) slots, ([\d.]+) GiB of VRAM"),
    "cache_free": re.compile(r"expert cache auto: ([\d.]+) GiB free"),
    "lent": re.compile(r"prompt path borrows (\d+) cache slots \(([\d.]+) GiB\)"),
    "lent_refill": re.compile(r"(\d+) lent slots refilled in ([\d.]+) ms"),
    "engine_prefill": re.compile(r"basalt generate: prefill (\d+) tokens in (\d+) chunks, ([\d.]+) ms \(([\d.]+) tok/s\); experts streamed (\d+) .*?resident (\d+)"),
    "verify_buf": re.compile(r"window up to (\d+) tokens, ([\d.]+) MiB of device buffers"),
    "hc8": re.compile(r"8-bit hyper-connection copies, (\d+) MiB of VRAM"),
    "fused_flat": re.compile(r"prompt experts on the fused flat NVFP4 kernels"),
    "load_total": re.compile(r"^basalt load: total (\d+)", re.M),
    "expert_vram": re.compile(r"experts live in VRAM ([\d.]+) GiB"),
}
RO = {
    "prefill": re.compile(r"^prefill\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s\s+\(time to first token ([\d.]+) ms\)", re.M),
    "decode": re.compile(r"^decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s", re.M),
    "spec": re.compile(r"^speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+) \(([\d.]+)\), ([\d.]+) tokens per round", re.M),
    "accepted_per_round": re.compile(r"^accepted per round\s+(.*)$", re.M),
    "mtp": re.compile(r"^mtp\s+([\d.]+) ms/round drafting \((\d+) rounds\), MTP prompt ([\d.]+) ms", re.M),
    "verify_window": re.compile(r"^verify window\s+(.*)$", re.M),
    "output": re.compile(r"^output\s+:\s+(.*)$", re.M),
    "corrupt": re.compile(r"^.*(corrupt|forced|reject).*$", re.M | re.I),
}


def g(rx, text, conv=float):
    m = rx.search(text)
    return None if m is None else [conv(x) if re.fullmatch(r"[\d.]+", x) else x for x in m.groups()]


def gpu_samples(path):
    out = []
    if os.path.exists(path):
        for line in open(path):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def parse_step(stdout_path):
    base = stdout_path[: -len(".stdout")]
    so = open(stdout_path, errors="replace").read()
    se = open(base + ".stderr", errors="replace").read() if os.path.exists(base + ".stderr") else ""
    smi = gpu_samples(stdout_path + ".gpu.jsonl")
    r = {"step": os.path.basename(base), "plan": os.path.basename(os.path.dirname(base))}
    for k, rx in RX.items():
        if k == "fused_flat":
            r[k] = bool(rx.search(se))
        else:
            r[k] = g(rx, se)
    for k, rx in RO.items():
        if k == "output":
            m = rx.search(so)
            r["output_ids"] = [int(x) for x in m.group(1).split()] if m else None
        elif k == "corrupt":
            r["corrupt_lines"] = [x.strip()[:300] for x in rx.findall(so)][:0] or [l.strip()[:300] for l in so.splitlines() if re.search(r"corrupt|forced|reject", l, re.I)][:20]
        elif k in ("accepted_per_round", "verify_window"):
            m = rx.search(so)
            r[k] = m.group(1).strip() if m else None
        else:
            r[k] = g(rx, so)
    r["stderr_corrupt_lines"] = [l.strip()[:300] for l in se.splitlines() if re.search(r"corrupt|forced|reject|rollback|mismatch|eos", l, re.I)][:30]
    r["stdout_tail"] = [l[:300] for l in so.splitlines() if not l.startswith(("prompt  :", "output  :"))][-40:]
    if smi:
        r["smi_peak_used_mib"] = max(s["used_mib"] for s in smi)
        r["smi_first_used_mib"] = smi[0]["used_mib"]
        r["smi_samples"] = len(smi)
        r["smi_peak_power_w"] = max(s.get("power_w", 0) for s in smi)
        r["smi_peak_temp_c"] = max(s.get("temp_c", 0) for s in smi)
        r["smi_span_s"] = smi[-1]["t_s"] - smi[0]["t_s"]
    return r


def main(run_dir, out, prefix="cr-"):
    steps = [parse_step(p) for p in sorted(glob.glob(os.path.join(run_dir, prefix + "*", "*.stdout")))]
    res = json.load(open(os.path.join(run_dir, "campaign-result.json")))
    durations = {}
    for d in glob.glob(os.path.join(run_dir, "executor-*")):
        rj = json.load(open(os.path.join(d, "result.json")))
        for c in rj["commands"]:
            durations[c["id"]] = c.get("duration_s")
    for s in steps:
        s["step_wall_s"] = durations.get(s["step"])
    json.dump({"campaign": res, "steps": steps}, open(out, "w"), indent=1, sort_keys=True)
    print(f"{len(steps)} steps -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *sys.argv[3:4])
