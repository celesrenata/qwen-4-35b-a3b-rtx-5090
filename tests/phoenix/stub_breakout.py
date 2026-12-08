#!/usr/bin/env python3
"""CPU stand-in additions for the BREAKOUT certification (never used on the host, never evidence). The FLIGHTCHECK stub engine (tests/wildfire/flightcheck/stub_engine.py, unchanged) does not know the flags
BREAKOUT adds. This wrapper strips them, simulates their documented effect on files and log lines, and hands the rest to the stub:
  --dump-routing / --dump-residual / --dump-mixed FILE   one deterministic file per run: routing depends on nothing but the prompt, the residual and the head input on the prefill chunk (config
                                                         `breakout_diverge_stage`, default `dump-residual`: the first stage that depends on the chunk), none on repeats; --diag-fixed-experts makes
                                                         them chunk-independent when `breakout_fixed_experts_removes` is true
  --diag-fixed-experts, --indexer-fp8, --diag-batch-check   switches (the batch check prints the engine's check lines and exits 0 without a prompt)
  --mtp-window N, --prompt-cache N, --prompt-cache-root N   accepted
The allocation line `basalt load: kv cuda0` is the stub's own (linear in --max-context); `--indexer-fp8` scales it to a quarter of the indexer share only in this stand-in."""
import hashlib
import json
import os
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests" / "wildfire" / "flightcheck"))
import stub_engine  # noqa: E402
VALUE = {"--dump-routing", "--dump-residual", "--dump-mixed", "--dump-final-r", "--mtp-window", "--prompt-cache", "--prompt-cache-root", "--conversation-cache-mib"}
SWITCH = {"--diag-fixed-experts", "--indexer-fp8", "--diag-batch-check"}
def strip(argv):
    out, found, i = [], {"switch": set(), "value": {}}, 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE and i + 1 < len(argv):
            found["value"][a] = argv[i + 1]
            i += 2
        elif a in SWITCH:
            found["switch"].add(a)
            i += 1
        else:
            out.append(a)
            i += 1
    return out, found
def dump_bytes(stage, ids_text, chunk, fixed, cfg):
    diverge = cfg.get("breakout_diverge_stage", "dump-residual")
    order = ["dump-routing", "dump-residual", "dump-mixed"]
    chunk_dep = stage in order and order.index(stage) >= order.index(diverge) and not (fixed and cfg.get("breakout_fixed_experts_removes", True))
    key = f"{stage}|{hashlib.sha256(ids_text.encode()).hexdigest()}|{chunk if chunk_dep else 'x'}"
    return hashlib.sha256(key.encode()).digest() * 64
def main(argv):
    engine = argv[0]
    rest, found = strip(argv[1:])
    cfg = json.loads((pathlib.Path(engine).parent.parent / "stub-config.json").read_text())
    if "--diag-batch-check" in found["switch"]:
        n = rest[rest.index("--max-running") + 1] if "--max-running" in rest else "2"
        print(f"basalt batch-check: {n} sessions, every session's windows alone against the same windows in company, bitwise: identical (STUB)")
        sys.stdout.flush()
        return int(cfg.get("breakout_batch_check_rc", 0))
    if rest[:1] and rest[0].startswith("--") and rest[0] != "--version" and "--tokens-file" in rest:
        ids_text = pathlib.Path(rest[rest.index("--tokens-file") + 1]).read_text()
        chunk = rest[rest.index("--prefill") + 1] if "--prefill" in rest else "auto"
        for flag, path in found["value"].items():
            if flag.startswith("--dump-"):
                pathlib.Path(path).write_bytes(dump_bytes(flag[2:], ids_text, chunk, "--diag-fixed-experts" in found["switch"], cfg))
    rc = stub_engine.main([engine] + rest)
    return rc
if __name__ == "__main__":
    sys.exit(main(sys.argv))
