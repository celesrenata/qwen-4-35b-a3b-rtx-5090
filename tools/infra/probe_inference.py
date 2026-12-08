#!/usr/bin/env python3
"""Latency probe for the local ds4-server: one 8-token greedy completion every INTERVAL s until killed or DURATION s elapse.
usage: probe_inference.py OUT.jsonl [DURATION_S] [INTERVAL_S]   (127.0.0.1:8085; stdlib only; ~8 tokens per probe)"""
import json, sys, time, urllib.request
out, dur, itv = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1e9, float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
body = json.dumps({"model": "x", "messages": [{"role": "user", "content": "Reply with the single word: ok"}], "max_tokens": 8, "temperature": 0}).encode()
t_end = time.time() + dur
with open(out, "a") as f:
    while time.time() < t_end:
        t = time.time()
        try:
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8085/v1/chat/completions", body, {"content-type": "application/json"}), timeout=120).read()
            ok = True
        except Exception as e:
            ok = False
        f.write(json.dumps({"t": round(t, 2), "s": round(time.time() - t, 3), "ok": ok}) + "\n"); f.flush()
        time.sleep(itv)
