# STARFIRE S0.44 · December 29, 2026

CLOCK profiling only. No promotion. The isolated S0.43 test geometry uses 12 slots, 40960 resident positions, all 10240 experts resident, 4096 prefill and no prompt caching. The previous Xid workload at 128K x4 remains excluded. Each of the eleven launches ran one warmup and four measured waves alternating two prompt mixes. All 130 sequences including 26 warmups matched the m4clock reference and passed token accounting.

## Where time went

Solo shared verification accounted for 88.6–90.8% of reported window time. At 256K it averaged 7.327 of 8.065 ms per window. The number of tokens kept varied from 2.62 at 16K to 4.27 at 1K. These differences depend on the prompts. Solo logs expose verification totals only.

At four active slots, gate_up averaged 2.567, 2.146 and 1.993 ms per window at 1K, 16K and 64K respectively. This represents 26.4%, 22.7% and 20.0% of summed GPU stages. The adjacent VRAM hits stage includes the resident expert down projection on the tiled path. Taken together these stages consumed 39.6%, 34.6% and 31.1%. At 64K KV resolution averaged 0.675 ms. The next test should isolate gate_up_tile for the observed row counts and compare resulting expert values, token parity and uninstrumented throughput.

## Interpretation

Run python3 analysis.py to regenerate CSVs. Suffix p enables profile and decode timing. Suffix t measures throughput without either flag. At 1K and 64K instrumented throughput was 11–18% lower, so the stage fractions are diagnostic. The 16K and 256K cells have no uninstrumented measurement. Exclude warmups, admission timings and the first batch interval per wave because counters span waves. Require matching GPU and batch window counts. Weight intervals by windows. batch.csv further restricts to four active slots throughout (96, 176 and 64 windows). At 64K that retains only waves 1 and 3, the same prompt mix. Including partial tails from both mixes in tails.csv gives 224 windows, 20.1% gate_up and 6.3% KV resolution. No per-kernel speedup is established.

## Recovery

Queue completed on attempt one. In 279 samples, minimum free memory was 2285 MiB and peak temperature was 81 C. No Xids this boot. Original production wrapper and engine command hashes verified, 16 x 262144, 35260 resident, NVFP4, 8192 prefill, DFlash2. Readiness and streaming HTTP 200 with normal stop and DONE passed after load.
