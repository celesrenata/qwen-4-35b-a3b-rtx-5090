#!/usr/bin/env python3
"""Matched-cell driver for the serving-path investigation (docs/phoenix/SERVING_PATH.md section 4).

One cell = one prompt (a fixed token-id list), one cold engine process per arm, and the same chunk, drafter, KV and
residency flags in every arm. Arms:
  engine    `basalt --serve ARGS`, a GEN request with the ids on stdin (what basalt-bench sends; no HTTP, no tokenizer)
  bench     `basalt-bench -p DEPTH -r 1 --seed S` with fixtures built from the same ids (it adds 4 random nonce ids)
  generate  `basalt ARGS --tokens-file IDS --max-new 1` (no --serve)
  serve     `basalt serve MODEL ARGS` + POST /v1/completions with the text whose /tokenize equals the ids
Each arm reports engine prompt ms (engine DONE / log) and client-visible ms (client TTFT, wall).
GPU use is gated: real runs refuse to start unless --gate-markers pass tools/infra/gpu_gate.py.

  run_cells.py --dry-run                      stub server + canned engine logs, prints the plan and a result JSON (no GPU, no engine)
  run_cells.py --run --gate-markers M1 M2 ... real run (esnixi session only; see nsys_pair.sh for the session wrapper)
"""
import argparse, http.client, http.server, json, os, pathlib, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import attribute  # noqa: E402

# controlled variables: identical in every arm of a cell (SERVING_PATH.md section 4.1)
CONTROLLED = {
    "tokens": 32768,                 # prompt length target (ids come from one file, same for every arm)
    "ids_source": "one ids file; text for serve is the detokenization, checked with /tokenize == ids",
    "cache_state": "cold: fresh engine process per arm and repetition; prompt starts with the 4 nonce ids, reused == 0",
    "prompt_cache": 6,               # basalt default (options.hpp:155); explicit in every arm
    "prefill_chunk": 16384,          # --prefill 16384 (AFTERBURNER/PHOTON setup); effective chunk read back from the engine log
    "drafter": "mtp",                # --drafter mtp in every arm; variant cell: off
    "kv": "nvfp4",                   # R0M-KV pack, PHOTON-0/INTEGRATED engine
    "ple_io": "ram",                 # --ple-io ram
    "max_context": 262144,
    "max_running": 1,                # --max-running 1 (no batch windows)
    "residency": "all experts resident (10,240 slots, profile qwen4exp-40x256); free VRAM recorded after load",
    "decode_tokens": 1,              # max_new 1: the prompt path is measured, decode excluded
    "seed": 1,
    "gpu_state": "575 W cap, same session, power and clocks sampled before/after",
}
ARMS = ("engine", "bench", "generate", "serve")


def engine_args(c):
    return ["--model", c["model"], "--kv", c["kv"], "--prefill", str(c["prefill_chunk"]), "--drafter", c["drafter"],
            "--ple-io", c["ple_io"], "--max-context", str(c["max_context"]), "--max-running", str(c["max_running"]),
            "--prompt-cache", str(c["prompt_cache"]), "--seed", str(c["seed"])]


def commands(c, bin_dir="$BASALT_BIN", ids_file="$IDS_FILE", port=18082):
    a = engine_args(c)
    return {
        "engine": [f"{bin_dir}/basalt", "--serve", *a],
        "bench": [f"{bin_dir}/basalt-bench", "-p", str(c["tokens"]), "-r", "1", "--seed", str(c["seed"]), "--fixtures", "$FIXTURES",
                  "--engine", f"{bin_dir}/basalt", *a],
        "generate": [f"{bin_dir}/basalt", *a, "--tokens-file", ids_file, "--max-new", "1", "--greedy"],
        "serve": [f"{bin_dir}/basalt", "serve", c["model"], "--port", str(port), *a[2:]],
    }


def cell_spec(model="$MODEL", **over):
    c = dict(CONTROLLED)
    c.update({"model": model})
    c.update(over)
    return c


def matrix():
    """The cells to run, in order. Base cell first; variants change exactly one variable."""
    base = cell_spec()
    cells = [dict(base, id="C0-base")]
    cells.append(dict(base, id="C1-drafter-off", drafter="off"))
    cells.append(dict(base, id="C2-prompt-cache-0", prompt_cache=0))
    cells.append(dict(base, id="C3-chunk-11264", prefill_chunk=11264))
    cells.append(dict(base, id="C4-16k", tokens=16384))
    return cells


# ---------------------------------------------------------------- clients
def serve_request(host, port, text, max_tokens=1, timeout=900):
    """POST /v1/completions with stream=true. -> {client_ttft_ms, client_total_ms, chunks}"""
    body = json.dumps({"model": "x", "prompt": text, "max_tokens": max_tokens, "temperature": 0, "stream": True})
    t0 = time.perf_counter()
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    conn.request("POST", "/v1/completions", body, {"Content-Type": "application/json"})
    resp = conn.getresponse()
    ttft, n = None, 0
    while True:
        line = resp.readline()
        if not line:
            break
        if line.startswith(b"data: ") and b"[DONE]" not in line:
            n += 1
            if ttft is None:
                ttft = (time.perf_counter() - t0) * 1000.0
    total = (time.perf_counter() - t0) * 1000.0
    conn.close()
    return {"status": resp.status, "client_ttft_ms": round(ttft if ttft is not None else total, 3), "client_total_ms": round(total, 3),
            "chunks": n}


def engine_request(proc, ids, max_new=1):
    """GEN protocol on the engine's stdin/stdout (serve/engine/process.py header). -> parsed DONE + client-visible ms"""
    t0 = time.perf_counter()
    proc.stdin.write(f"GEN {max_new} temperature=0 {','.join(map(str, ids))}\n".encode())
    proc.stdin.flush()
    first, lines = None, []
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace")
        lines.append(line)
        if line.startswith("T ") and first is None:
            first = (time.perf_counter() - t0) * 1000.0
        if line.startswith("DONE ") or line.startswith("ERR "):
            break
    total = (time.perf_counter() - t0) * 1000.0
    text = "".join(lines)
    d = attribute.parse_engine_done(text)
    d.update({"client_ttft_ms": round(first if first is not None else total, 3), "client_total_ms": round(total, 3),
              "chunk_ms": attribute.chunk_ms_from_pp(attribute.parse_pp_lines(text))})
    return d


# ---------------------------------------------------------------- stub server (dry run)
class _Stub(http.server.BaseHTTPRequestHandler):
    delay = 0.05

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        self.rfile.read(n)
        time.sleep(self.delay)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"text":"x"}]}\n\n')
        self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")


def stub_server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


CANNED = {   # shaped like the real engine outputs (formats at the parsers' file:line); numbers are placeholders, flagged synthetic
    "engine_done": "PP 11264 32771 300 37546.7\nPP 22528 32771 610 36934.4\nPP 32770 32771 905 36210.5\nDONE 1 32771 910.0 4.0 length 0 0 0 0 0\n",
    "bench": "  run 1 pp32768 32771 tokens, 36142 t/s engine, 35100 t/s wall\n",
    "generate": "batched prefill 32770 tokens in 1780 ms\n",
}


def dry_run():
    plan = {"controlled": CONTROLLED, "cells": []}
    for c in matrix():
        plan["cells"].append({"id": c["id"], "differs_from_base": {k: c[k] for k in c if k != "id" and c[k] != CONTROLLED.get(k, c[k])},
                              "commands": commands(c)})
    srv = stub_server()
    try:
        s = serve_request("127.0.0.1", srv.server_address[1], "stub prompt")
    finally:
        srv.shutdown()
    done = attribute.parse_engine_done(CANNED["engine_done"])
    results = [
        {"arm": "engine", "synthetic": True, **{k: done[k] for k in ("prompt", "reused")}, "engine_prompt_ms": done["prompt_ms"],
         "client_ttft_ms": 915.0, "chunk_ms": attribute.chunk_ms_from_pp(attribute.parse_pp_lines(CANNED["engine_done"]))},
        {"arm": "bench", "synthetic": True, "prompt": attribute.parse_bench_line(CANNED["bench"])["prompt"], "reused": 0,
         "engine_prompt_ms": 906.0, "client_ttft_ms": 930.0},
        {"arm": "generate", "synthetic": True, "prompt": 32771, "reused": 0, "engine_prompt_ms": 1800.0,
         "chunk_ms": [attribute.parse_generate_log(CANNED["generate"])["chunk_ms"]]},
        {"arm": "serve", "synthetic": True, "stub_client": s, "prompt": 32771, "reused": 0, "engine_prompt_ms": 920.0,
         "client_ttft_ms": s["client_ttft_ms"]},
    ]
    out = {"mode": "dry-run", "note": "engine numbers are canned placeholders to exercise the parsers; only stub_client.* was measured (against a local stub HTTP server)",
           "plan": plan, "attributed": [attribute.attribute_cell(r) for r in results]}
    out["ratios_to_bench"] = attribute.compare_arms(out["attributed"], "bench")
    return out


def run_real(a):
    gate = HERE.parents[2] / "tools" / "infra" / "gpu_gate.py"
    if not a.gate_markers or subprocess.call([sys.executable, str(gate), *a.gate_markers]) != 0:
        print("refusing to run: GPU gate markers not complete (tools/infra/gpu_gate.py)", file=sys.stderr)
        return 3
    print("PENDING-GPU: real runs are executed from the esnixi session (nsys_pair.sh); the arm drivers are serve_request/engine_request above",
          file=sys.stderr)
    return 4


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--gate-markers", nargs="*")
    a = ap.parse_args(argv)
    if a.dry_run:
        json.dump(dry_run(), sys.stdout, indent=1)
        print()
        return 0
    if a.run:
        return run_real(a)
    ap.error("one of --dry-run / --run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
