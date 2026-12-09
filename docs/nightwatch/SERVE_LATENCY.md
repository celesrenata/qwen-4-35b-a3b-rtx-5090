# Serving-layer latency: the 5 to 6 second "client overhead" is the engine's start, not a per-request cost
Measured on esnixi, INTEGRATED engine, R0M-KV pack, `--spec 4 --drafter mtp`, `--kv nvfp4`, GPU queue job `20261209-034211-serve-latency`, raw `results/nightwatch/serve-latency/`. Unprofiled client wall times.

## Finding
`/health` returns HTTP 200 about 1.25 s after the process starts, long before the engine has loaded. The engine reports `loaded` about 7.8 s after the start (weights placed, drafter loaded, prompt path warmed). A client that treats HTTP 200 as ready and sends its first request at once waits for the rest of the load:
| first request issued | wall time |
|---|---|
| immediately after `/health` is 200 (cell A; `/v1/models` says `status.value = "loading"`) | **7.105 s** (an 8-token chat, 26 prompt tokens) |
| after `/v1/models` reports `loaded` (cell B, loaded at 7.79 s) | 0.797 s |
| the next request, either cell | 0.044 to 0.055 s |
The difference between the two first requests is 6.3 s, which is the load that was still running (7.79 s loaded against 1.25 s health, 6.5 s). That is the 5.3 to 6.0 s that `docs/phoenix/SERVING_PATH.md` section 5.1 found "in every cell, including 16K, independent of prompt length": each of its arms started a fresh server and sent one request, so each paid the remaining engine start. The constant is the start-up, not the Python, HTTP or SSE layer.

## Steady state, same server, same session
| request | wall |
|---|---|
| 8 tokens, back to back (R2) | 0.055 s (A), 0.052 s (B) |
| after 5 s idle (R3) | 0.044 s |
| after 45 s idle (R4) | 0.049 / 0.050 s (no idle or wake penalty, `--idle-sleep` is off by default) |
| streaming 24 tokens | first byte 1 ms, first content 31 to 33 ms |
| 9,497-token prompt, cold (R6) | 1.85 s (prefill chunk 256 in this probe, so about 5.1K tok/s; not the production chunk) |
| the same prompt again, prompt cache (R7) | 0.057 s |
The engine's own lines for the 26-token request: 29 ms prompt, 19 ms for 8 tokens; the client sees 55 ms. So the HTTP and Python layer adds about 5 to 10 ms of a 50 ms request.

## What is left
- **One-time first-request cost after load: about 0.75 s** (0.797 s against 0.05 s), present in both cells. Not explained here; it is paid once per server process, so it matters for per-arm cold benchmarks and not for a running service. Candidates are first-use work in the engine or in the Python layer (first tokenizer use, first graph launch, grammar machinery); a per-stage timer would settle it, and it is not worth building for a one-time cost.
- **Readiness semantics:** `/health` (`serve/handler.py:558`) answers 200 with `"loaded": false, "loading": true` while loading; only the `starting` state before any service registers returns 503. Any client keyed on the status code, including every harness of this project, starts early. Suggested change: answer 503 with the same JSON while `shown.loading`, or add `/ready`. This is a behavioural change to the server and is not made here (no default changes authorized); the harnesses were fixed instead: the NW-01 driver, the capacity, adaptive-speculation and drafter probes now wait for `status.value == "loaded"`.

## Consequences
1. The "largest practical item" of `SERVING_PATH.md` section 5.4 (client-visible latency through `serve`: 7.4 s against 1.5 s of engine time at 32K) is an artifact of the measurement. In steady state the serving layer costs milliseconds. No serving-layer optimization is warranted.
2. Any prior client-visible TTFT figure taken with a fresh server and a first request right after `/health` carries about 6.3 s of start-up and about 0.75 s of first-request cost; that includes the serve cells of the matched comparison (`results/revised/serving`) and anything derived from them.
3. Agents that talk to a long-lived server see none of it. A restart of the service costs about 7.8 s until loaded.
