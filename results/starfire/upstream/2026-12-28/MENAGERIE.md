# STARFIRE • Basalt upstream review • 28 December 2026 Pacific

This is a research handoff. Production and GPU state were left alone. All speed and quality deltas below come from upstream. Local evidence comprises source inspection, a CPU header probe and a read of the active model's metadata. The nested checkout contains experiments and is not a binary attestation. See basalt.json for GitHub links, PR head and merge SHAs, and the recorded pack metadata digest. Use the merge SHA for landed work, not a stale PR head. Review changes in isolation against the production patch series.

## Protect the baseline first

[PR 1811](https://github.com/jesdga95/basalt/pull/1811) explains the measured startup threshold. The local helpers.cpp scales 2048 by 50 / measured GB/s and rounds up in 1024-token increments (cap 16384). At 25 GB/s the threshold is 4096. Slightly below 25 it becomes 5120. S0.13 recorded 28.3–28.4 vs 24.0. This is a plan change, not proof of a faulty branch. [Issue 2116](https://github.com/jesdga95/basalt/issues/2116) also saw fresh-read variation with speculation disabled. PRs 3906 and 4283 explain why fixed cost estimates alone cannot guarantee repeatability.

Keep the S0.13 threshold comparison gate. For diagnosis cross 4096/5120 with native/depth 8 on the same build, hold profile, initial slot mapping, PCIe fraction and swaps fixed, and capture actual chunk T, ring, source availability, selected path and per-layer routing. Use visible lengths immediately around 4096, 4100 and 5120, forcing consistent chunk boundaries. Compare first-token logprobs and all greedy token IDs, including under slot reuse. Vary only the threshold first. The QSA issue below could interact with near-boundary behavior but the same width code ran on both sides of S0.13.

## Accuracy and correctness

1. [5202](https://github.com/jesdga95/basalt/pull/5202) merged, linked to [5189](https://github.com/jesdga95/basalt/issues/5189). Local include/basalt/models/qwen4exp/kernels/qsa.hpp still caps count at budget + 3. prefill/run.cpp uses 2048, decode/layer.cpp and decode/verify/common.hpp use 4096 with FP8. width_probe.cpp compiles directly against that header. At visible counts 2052 and 4100 the widths are 2051 and 4099 instead of 2048 and 4096. At 4103 both widths for decode agree, but a low-ranked tail can still disappear. Only the width comparison was executed locally.
   
   Split maximum allocation stride (2051/4099) from active count. Rank 512/1024 complete blocks respectively and retain every visible tail cell independently of score. Audit all uses of qsa_selection_width(kTopkMaxCells, s) for allocations, captured step writes, segmented slots, two-pass and streamed paths. Do not copy a 2048-only guard into FP8 decode. Require exact ID lists vs an independent complete-block oracle on all tail lengths, ties, adversarial low tails and wrap/rollback. Upstream's 5090 selector went from 114/210 wrong cases to zero. Paired suite KLD delta +0.00003485 ±0.00005618 and top-1 −0.00584 ±0.00846 pp do not establish better task quality. Keep this numerical change separate from exact speed work and under the existing no-regression policy.
2. [5234](https://github.com/jesdga95/basalt/pull/5234) merged. Local hc_fused.cu cn_maps still uses cache.find(qdown). Reuse requires checking all six operand addresses. Port the changed-injection and absent-then-present fixture before any HC storage work. Upstream reproduced a sign flip with synthetic switches. No evidence this occurs on FOXFIRE's static pack. [5190](https://github.com/jesdga95/basalt/pull/5190) repairs a KV test bound only. [4553](https://github.com/jesdga95/basalt/pull/4553) addresses compiler load ordering. Inspect SM120 SASS before assigning numerical impact.
3. [4722](https://github.com/jesdga95/basalt/issues/4722) motivates noisy multilingual extraction with confusable numbers, exact quotes and IDs scored separately at extraction and synthesis. Compare 35–50K prompts with the frozen short suite. The follow-up's clean synthetic test did not reproduce the real PDF loss. [2748](https://github.com/jesdga95/basalt/issues/2748) also has negative replication evidence. Use INT8 as a capacity-matched diagnostic where possible. Keep production NVFP4.

## Speed and drafting order

| Source | Evidence | FOXFIRE experiment |
|---|---|---|
| [4057](https://github.com/jesdga95/basalt/pull/4057#issuecomment-8128339424) merged Dec 27 | Maintainer's 400 W 5090 measured +6.0% chat, +7.1% JSON, +6.0% prose with identical tokens for the combined merge. | Start with dyn_conv2_add_norm_pack. Local decode/dflash2.cpp still calls dyn_conv2_add then norm_pack separately at 1031/1033 and 1196/1197. Test captured draft and commit graphs separately, then GDN/router. Measure acceptance, useful tokens/window, graph hits, extra VRAM, first-capture stalls and rollback. Preserve #2284 slot ownership and #1970 locking. Exclude proposals omitted from the merge, including draft voting. |
| [3663](https://github.com/jesdga95/basalt/pull/3663) merged | 5090 600 W, resident NVFP4 pack, +0.61–3.54% across seven workloads. | Local src/kernels/cuda/moe_tile.cu still dispatches GateUpSmall. Compare bulk TMA thresholds at observed expert-pair counts. Keep S3 off. Measure 1/4/16 concurrent mixed and structured workloads. |
| [3248](https://github.com/jesdga95/basalt/pull/3248) merged | 5090 C4 × 240K resident NVFP4 KV +3.81%, C8 × 240K streamed INT8 +0.08%, C12 × 32K INT8 −0.53%. | Local qsa_select.cu uses CL_MAXQ=16. Replay query row and depth histograms, especially 20/40/64/96. Check cluster width 8/4/2, resident vs streamed, identity and fallback. Above 40 queries one-wave dispatch can lose. Do not choose by configured maximum context alone. |
| [5135](https://github.com/jesdga95/basalt/pull/5135) open | GB10 +2.65–4.52% prefill, only 30 scored positions. | Live pack taps 19/23/27/31/35, so layer 39 is not tapped. Verify every other final residual consumer before skipping. Keep KV, indexer, recurrent updates and warm seed where present. Test every chunk boundary and prefix reuse. |
| [3236](https://github.com/jesdga95/basalt/pull/3236) merged | Independent 5090 rerun reduced summed short prompt time 0.71%. | Local prefill/routing.cpp still guesses next routes. Skip only when current layer map proves all next-layer experts present after prompt loans. Low priority. |

Do not sum these percentages. #1843 batch graphs are an older dependency to check against the local PI-DF2 port. Test canonical order only after choosing the drafting slots. Avoid re-running closed #2361 alone. For all speed trials keep AD1 disabled initially, use one delta per matched ABBA, measure actual dispatch, and reject drift, text divergence, memory pressure, capacity loss or accuracy regressions. No C16 or C12 gain is established.

## Defer or narrow

- #4986 merged and #5027 open extend long-prompt scoring. #5027 reports about +15% at 256K on GB10. Both use a float pooled-key interface. Local FP8 supplies idx_pooled_fp8 instead. Prove compatible input and fast-path hits before benchmarking. No second full float cache.
- #5132 open changes FP32 reductions. Its fused gate requires n_rows × KV heads ≥ 2 × SMs. With 2 KV heads and 170 SMs it needs 170 rows, beyond a simple 16 × 8 round. Inspect actual verifier rows. #4963 has a new head against corrected QSA but assumes FP32 keys and a companion. B01 remains excluded alongside B11 and S5.
- #4992 is now merged with a layer-specific stage_pool fix. Use the final merge for any port. Count RAM-to-device misses and time for the first 32 outputs. Published disk-read savings do not predict host-backed improvement. #5273/#4998 reduce short-slot pinned host backing, with unchanged full-length allocation and possible later refusal. Check existing VMM mapping growth first. #5073 may queue work under contention. #5251/#4551 target spilled experts. #5017 targets a newer stats path.
- #4933 addresses sampling bias, outside greedy serving. #4634's draft screen requires a compatible head and vocabulary. #5094 concerns solo graph admission and requires that graph first. #4154 closed unmerged. #5259 is a Windows v0.12.0 report, not proof of a Linux failure.

## Reproduce the local check

From this directory, set B to the absolute work/starfire/basalt source directory. Check header.sha256 on esnixi, then run

    g++ -std=c++17 -O2 -I"$B/include" width_probe.cpp -o /tmp/foxfire-width-probe
    /tmp/foxfire-width-probe | diff -u widths.csv -

The probe records old behavior and tests the range of count differences, not physical selected IDs. No upstream code was installed.

