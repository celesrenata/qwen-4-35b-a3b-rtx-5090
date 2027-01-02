# STARFIRE S0.35 repeat and S0.36 KV residency screen

29 December 2026, esnixi. Keep installed PHX FP8H. Both comparisons used the same S0.35 experimental binary verified against ../S0.35/binaries.txt. See run.py for flags and schedule, bench.py for wave timing, results.txt for per-process and pooled results, and each .info for actual allocations. Run python3 summarize.py from this directory to recheck completed outputs. The launcher depends on the original host and guarded maintenance window.

## Draft cost at 1K

Three fresh starts per policy in rotated order. Each process ran two warmup mixes then three measured mixes across 1, 4, 8 and 16 streams. All 435 sequences per policy including warmups matched the first baseline run exactly. The comparison isolates scheduler settings within one binary. The baseline uses the adaptive scheduler with the experimental cost switches off.

| Policy | Decode tok/s | Measured wall s | Accepted / offered | Slot windows |
|---|---:|---:|---:|---:|
| Adaptive | 1699.02 | 54.534 | 34578 / 43980 | 16107 |
| Original cost | 1695.34 | 54.632 | 34505 / 43575 | 16186 |
| Feasibility guard | 1703.61 | 54.517 | 33938 / 42856 | 16220 |

The guard reduced proposals but also reduced acceptances. Its +0.27% decode advantage translated to 0.03% less wall time. At 16 streams it trailed adaptive by 0.57%. Leave cost disabled.

## KV capacity with S0.33 direct and slim enabled

Four streams, all 10240 experts, 4096 prefill chunk. ABBA process order with three 1K warmups and two repeats each at 16K and 64K per process. Each run matched all 28 sequences against the first run. The engine rounded 35260 requested cells to 40960. Increasing to 49152 consumed 720 MiB more hot storage.

| Cells | 16K tok/s | 64K tok/s | Pooled tok/s | Wall s |
|---|---:|---:|---:|---:|
| 40960 | 982.41 | 739.20 | 851.39 | 48.322 |
| 49152 | 981.90 | 743.55 | 853.88 | 54.516 |

The larger cache took 12.82% longer overall. Both sizes had identical draft counts. This measures capacity sensitivity. It does not isolate transfer costs or predict performance beyond 64K. Wall time includes prompt processing and decode, excluding startup and warmup. These synthetic greedy tests only establish parity on the inputs used.

The original binary was restored with 16 slots, 262144 context, 40960 resident cells and 10240 experts. The front and model units were active, temporary override removed, restart policy restored and GPU lock released. The chat smoke returned OK.
