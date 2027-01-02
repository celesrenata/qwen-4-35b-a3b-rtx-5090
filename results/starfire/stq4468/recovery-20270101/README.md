# STARFIRE recovery · 2027-01-01 PST

Shared N64 remains the experimental C16 baseline. Keep FOXFIRE unchanged. This recovery used CPU tests, offline compilation and existing GPU receipts. No GPU workload was run. The CUDA-hidden snapshot executable returned skip 77 at device discovery. The host snapshot harness ran independently. No service, queue, clock, model or branch was changed.

## Handoff and provenance

The main checkout was dirty at 32e806a, two commits behind its local origin/main. The separate clever-meadow starfire worktree at 38c31b00e57361479af8e45b659a3ab9b845b9ae ends at 0007. Replaying those patches on pinned Basalt v0.12.0 (09a63c28966a905ba28752d74fd99a7ce970c961) gave tree 326afaf28ebc95b754c1fc63e90ff159f7d8770c. Scratch root is /tmp/opencode/starfire. Both worktrees and previous experiments remain intact.

The [linked clock study](../clock120/README.md) passed its offline verifier again, including 2,048 timed completions against frozen IDs. Both engine hashes matched. Shared N64 at 45% cumulative confidence gained 0.1875% over the same policy at reduced clocks. The two [normal boost blocks](../shared120/README.md) disagreed. The restored engine recorded in clock120/after.json is basalt-foxfire63-0.7.2 under the FOXFIRE 64 service, context 262144. The recorded post-job smoke passed. The front, queue and inference service were active and a fresh GET /ready returned loaded. No new generation request was made.

## FP8 indexer

The [isolated 0008](fp8/0008-qwen4exp-indexer-fp8.patch) is overnight31 candidate 0535, SHA-256 7bcd2c091c83ef826b0bf187f7542238a589b0bb0031bb3604af7bbbfcf4fdc2. Apply after 0007 only. The reconstructed tree 61ccce50b9c9a0b1478de06f064be9d0e71488d8 matched the working source except for bin. The archived [Nix log](fp8/nix0535.log) has 221 passes and two skips (iq_single_token_gu_test and native_down_single_token_test), zero failures. This was a log review and installed binary hash check. No new full Nix build.

* 0040–41 cover unscaled pooled E4M3, FP32 tail and spare, selectors, segmented and fused paths, slots, flags and snapshots. Generated flags checked cleanly. The host CUDA conversion oracle passed all 254 finite codes, signed midpoint ties, adjacent values and saturation. It tests the conversion primitives independently of device memory access.
* 0042 covers watch diagnostics. The extracted host harness passed 64 layers, gaps, slot boundaries, masked padding and double flush. Padded GPU scoring remains open.
* 0043–44 keep default x1, allow explicit FP8 x2 for decode and verification, preserve prompt K=2048 and isolate persistent identities. Rebuilt budget tests checked lengths through 1,048,576 and 1–256 rows. Ten rows require 20,560 or 41,040 cells. The host snapshot harness passed 864 transfers. Existing two-pass, KV floor, disk options and conversation store CPU tests passed again. See [host results](fp8/host.txt).

## Four-arm prefill comparison

The [upstream PR](https://github.com/jesdga95/basalt/pull/4468) is merged. Its head 5e4c1b736fa965be187946c3f5e9c30b6bcb47ed and base 00b2b5506894fc80a3cf561ae8d155cd894676af matched the original metadata. The newly fetched diff matched the archived upstream diff byte for byte. The tested arm is a local port with layout adaptations. Replayed stock, port and specialized sources matched, as did all 12 entries in prefill/binaries.sha256. Rehashed the full 32,537,724,296-byte STQ pack against [pins](prefill/packs.json). The NVFP4 pack path was access restricted, so its digest is historical.

Recalculated engine prompt tokens/s from the Dec 31 mirrored sequence. Each arm used two fresh processes and three warm passes per process after discarding one pass. All 192 requests had zero reused tokens. One slot, speculation off, NVFP4 KV, context 73,728, prefill chunk 8,192, seed 4468, all 10,240 experts resident. Stock means the same seven-patch engine for both packs. The specialized prefill build predates the shared N64 decode study and excludes 0008.

| Actual tokens | NVFP4 | STQ | PR port | SM120 | SM120 vs PR |
|---:|---:|---:|---:|---:|---:|
|159|4543|790|5714|5927|+3.73%|
|549|8646|2264|13021|13125|+0.80%|
|2110|26937|6933|21313|21716|+1.89%|
|8353|36424|10962|23162|23422|+1.12%|
|16676|42891|13072|23761|24023|+1.10%|
|66617|41988|15226|23612|23852|+1.01%|

SM120 led at the two shortest lengths. NVFP4 led at all four longer lengths. STQ saved 1,772 MiB of expert cache. The PR provides most of the STQ gain. Two launches and millisecond timing give limited confidence in small differences. Archived generic and specialized parity logs each include 52/52 invariance passes. The specialized FP64 comparison peaked at reported RMS 9.13e-4. W16 N64 uses PAIR1 decoding and FP16 MMA, with W18 fallback. These tests cannot establish cross-pack fidelity. Recompute from prefill with `python3 audit.py .` and `python3 report_abba.py .`.

## CompileIQ and next experiment

Isolated CPython 3.12.14, CompileIQ 1.1.0, NVCC and PTXAS 13.5.79. Imports, native runtime and search-spaces-2026.11.10 resolved for PTXAS 13.3 and 13.5 and NVCC 13.5. Explicitly select 13.5. One offline PTXAS sample was accepted by --apply-controls on the shared four-warp translation unit. No objective ran. Reuse test.acf for reproducibility because sampling again may change it. Set PATH and CPATH to the CUDA merged bin and include directories and run `bash replay.sh /tmp/opencode/starfire/stq4468 /tmp/new-starfire-replay` with a fresh output path.

| Minimum blocks | Controls | Registers | Spill stores / loads (bytes) |
|---:|---|---:|---:|
|6|default|80|56 / 68|
|5|default|96|44 / 56|
|4|default|127|0 / 0|
|6|CompileIQ sample|77|0 / 0|

The shared bands kernel retained 12,336 bytes shared memory. The sampled text section grew from 369,408 to 388,480 bytes and the rows device kernel gained 4/4 bytes of spills. These are compiler statistics. No speedup or accuracy claim follows. Prefer an isolated comparison of the saved sample against default at six blocks before relaxing occupancy. See [screen](screen.csv), [default](default.log) and [sample](sample.log).

## Outstanding gates

Require explicit GPU authorization and a downtime limit. Snapshot current FOXFIRE executable, arguments, service and health, verify queue recovery and independent deadline before interruption. Restore on every exit and verify original state, clocks, readiness and a live inference response. Do not promote.

First test FP8 x1/x2 against decoded FP32 references, padded segments, graph replay, snapshots and sanitizer. Separately compare shared N64 default and sampled builds on the 154/199-group plans and held-out routes. Reject any unexpected output drift or fallback regression. Measure matched boost blocks, committed tokens/s, p95 latency, power and memory. Require independent coding and long recall holdouts and matched KLD/top-1 before cross-pack conclusions. The 1/4/8/16-lane and 32K–256K matrix remains open.

A clean replay reproduced the resource counts. Generated anonymous symbol names and PTX and cubin hashes changed across builds. See repeat.txt and build.sha256. Bind any new GPU results to the exact tested binary.
