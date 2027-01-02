# STARFIRE S0.37–S0.38 · December 29, 2026

Keep the installed PHX FP8H binary. In the experimental S0.35 tree, moving selected-page work to the selection stream left no measurable overlap for batched copies. No production change was made.

## S0.37 · Page movement

The corrected diagnostic snapshots cover ten layer maps per active slot before host storage is trimmed. The initial release-only counters omitted the primary slot. Use the t-prefixed runs and counters.txt. The earlier p-prefixed runs only provide a parity reference. Miss percentage is distinct page fetches divided by recorded page lookups, including repeats. Bytes are miss count times 2304 bytes per page. They exclude other host traffic. The GPU global timer samples the first page-copy thread block per nonempty resolve through its block barrier. The mean is a latency sample under load, not a serial cost to sum across concurrent pages. Each row covers one workload with up to 192 generated tokens per stream.

| Prompt × streams | Miss % | Fetched MiB | Mean sampled µs |
|---|---:|---:|---:|
| 1K × 4 | 0.47 | 26.78 | 2.69 |
| 16K × 4 | 1.69 | 352.27 | 8.76 |
| 64K × 4 | 5.73 | 1039.88 | 19.02 |
| 128K × 4 | 8.65 | 1770.28 | 23.96 |
| 256K × 1 | 14.66 | 376.65 | 8.15 |

The solo run emitted 97 tokens and used one stream. Its transfer volume cannot be compared directly with the four-stream runs.

## S0.38 · Stream scheduling

The experimental branch waits for both selection and K/V writes and joins before attention. This allows independent query work to run concurrently. The paired Nsight Systems traces at four streams and 64K showed zero concurrent kernel time in all 670 segmented copy calls per arm. The candidate's 370 solo copy calls overlapped other kernels by only 5.1 microseconds in total. Kernel timestamps measure concurrency under profiling, not production throughput.

The clean comparison used one uninstrumented experimental binary with the scheduling switch off (A) and on (B), in A1 B1 B2 A2 order. RTX 5090 power limit 575 W, NVFP4 KV, 40960 resident cells, all 10240 experts on GPU, 16 slots, 4096 prefill chunk, prompt cache disabled. Profiling and cold starts were separate. Each warm process measured two prompt mixes per cell after two warmups per concurrency. Pooled decode excludes admission tokens. Wall time includes prompt processing and excludes model loading.

| Workload | A tok/s | B tok/s | Decode change | Wall change |
|---|---:|---:|---:|---:|
| Cold 64K × 4 | 642.15 | 631.72 | −1.62% | +0.19% |
| Warm sweep | 750.40 | 746.24 | −0.55% | +0.75% |
| Warm 256K × 1 | 569.25 | 561.53 | −1.36% | +0.68% |

Warm paired decode deltas were −1.51% and +0.40%. The screen does not establish a repeatable speedup. Across 22 runs all 324 sequence instances matched by prompt batch. Inputs are synthetic greedy replays. No broad quality or KLD claim follows.

## Recheck

Run python3 verify.py, python3 counters.py and python3 analyze.py here. The Nsight reports are under traces/. On the original host bash export.sh regenerates SQLite files from them, then python3 trace.py traceA traceB reports interval intersections. CPU refusal tests and streamed GPU parity passed. The systemd guard restored original production, released the lock and removed the temporary override. See restore.txt and smoke.txt.

The record_qsa.cpp patch applies to the S0.35 experiment with its existing S0.33 and S0.34 dependencies. Apply kv_stream.cu.patch and then layer.cpp.patch only for diagnostics. The original host-specific scripts are evidence of the guarded window. The first bench driver was initial-bench.py. The final driver added an untimed supplemental counter pass after matrixA2 exited. No measured timing logic changed.
