> **Correction (OVERCLOCK OC-04, 2026-12-09):** the GPU-idle figures here come from a node-level trace. A graph-level capture shows the idle is one gap per token between decode graphs, 173 to 201 us on INTEGRATED, almost all of it `cudaGraphLaunch` latency (178 us) rather than host synchronization (23 us). The activation-quantize "+187 us" is a fair-share figure: removing those launches (OC-03) saved kernel time but not critical path. See `docs/overclock/OC02_OC03_OC04_KERNELS_AND_IDLE.md`.

# ASCEND-02: where R0M-KV's native decode regression against R0 comes from

## Result in one table
Native decode, one session, spec 0, INTEGRATED engine, NVFP4 KV, greedy, three prompts times three repeats, 512 new tokens, server-reported rate (`tg=` t/s) turned into microseconds per token. Repeat spread within a pack is at most 10 us. All packs were hash-checked: R0 and R0M-KV by their pack sha256, the five variants rebuilt from them by `build_variants.py` and every section compared with the hash record kept when they were first built (`results/ascend/a02/variants/V*.sections.cmp.json`: V1 to V4 identical in all 14 to 15 sections; V13 is new, its sections other than the two it adds are asserted byte-equal to R0's by the builder).

| pack | change from R0 | us per token | delta vs R0 | GPU busy (nsys, union of kernel time) | GPU idle (gaps) |
|---|---|---|---|---|---|
| R0 | none | 2,739 | | 2,737 | 196 |
| V1 | + `dense_i8` (INT8 dense projections) | 2,965 | **+226** | 2,935 | 231 |
| V2 | HC: `hc8` replaced by `hc_fp8` | 2,778 | +39 | 2,794 | 243 |
| V3 | + `head_i8` (INT8 lm_head) | 2,865 | +125 | 2,811 | 226 |
| V4 | PLE Q8_0 replaced by IQ4_NL | 2,800 | +61 | 2,732 | 220 |
| V13 (new pair) | V1 + V3 | 2,990 | +251 | 2,938 | 346 |
| R0M-KV | V1 + V2 + V3 + V4 | 2,947 | **+208** | 2,980 | 249 |

The regression to explain is +208 us per token here (the earlier figure was 221; same order, different prompt set; 7.6 percent of the token). Native rate: R0 365 tok/s, R0M-KV 339 tok/s; the 400 tok/s target is 2,500 us per token, 447 us below R0M-KV today.
Nsight Systems numbers carry the profiler's own overhead and are used for composition (what overlaps with what), not for deltas under about 50 us; the plain column is the untraced measurement.

## The effects are not additive
- The four single effects add to +451 us; the whole pack costs +208. Interaction: **-243 us** (54 percent of the sum).
- V1 + V3 alone: singles add to +351, the pair measures +251 (interaction -100).
- Adding the HC and PLE changes to V13 does not add their +39 and +61: R0M-KV (+208) is 43 us *faster* than V13 (+251). In the presence of INT8 dense and INT8 head, FP8 HC and IQ4_NL PLE together save time; alone they cost time.
Ranking single factors therefore does not say what to fix. What the kernel timeline says is below.

## What the timeline shows (R0 against R0M-KV, microseconds per token)
Per-token kernel time summed over kernels is 4,912 (R0) and 6,025 (R0M-KV), yet the GPU is busy only 2,737 and 2,980: kernels run on five streams and overlap by 1,300 to 1,430 us per token. Summed kernel time is therefore not the critical path. Two views of the same trace (component rules by kernel name in `tools/ascend/a02_attrib.py`; a sweep over kernel intervals gives each component's exclusive time, when it alone runs, and its fair share of busy time, when components overlap):

| component | kernel-time sum R0 / R0M-KV | exclusive R0 / R0M-KV | fair share R0 / R0M-KV (delta) |
|---|---|---|---|
| GDN (30 layers, `mkmid_a3b::k_mid`) | 823 / 904 | 497 / 633 | 660 / 756 (+96) |
| experts (gate/up, down, routing) | 1,121 / 1,302 | 68 / 104 | 366 / 438 (+72) |
| hyper-connections (HC) | 923 / 1,738 | 312 / 321 | 618 / 648 (+30) |
| activation quantization (`native_quantize_q8_1`, `w8a8`) | 29 / 459 | 0 / 2 | 14 / 201 (+187) |
| dense projections and shared experts | 1,359 / 974 | 206 / 73 | 641 / 459 (-182) |
| lm_head | 262 / 324 | 262 / 324 | 262 / 324 (+62) |
| attention (QSA, merge, scores, top-k) | 375 / 304 | 60 / 58 | 147 / 123 (-24) |
| PLE, sampler, copies | 31 / 31 | 31 / 31 | 31 / 31 |
| busy total | | | 2,737 / 2,980 (+243) |
| GPU idle between kernels (host sync, launch gaps) | | | 196 / 249 (+53) |

- **INT8 dense is faster as a kernel and costs time anyway.** Dense falls 182 us (fair share). The experts (+72), GDN (+96, the same kernel, 27.4 us a call against 30.1) and HC (+30) rise although their weights and kernels are unchanged: they run beside different kernels, so contention and overlap change, an interaction no per-component timing in isolation would show. This is why V1 alone is the largest effect (+226): in V1 the GDN fair share is +119, HC +170 and experts +53 over R0.
- **The FP8 HC path replaces one kernel with four.** R0's `hc_fused_kernel` is one launch per site (81 per token, 11.4 us, 923 us per token in all). R0M-KV's FP8 path is `grouped_up` + `combine_stream_down` + `bf16_f32_mmvf_pair` + a separate activation quantize (launched 81 times per token against 40), about 2,200 us of kernel time per token (HC 1,738 plus 430 more of quantize). Overlap hides most of it (+30 fair share, +39 us alone in V2, with the quantize kernels' fair share +141 offset by HC -167 in V2), but the quantize launches are the single largest added component (+187 us fair share).
- **The INT8 head is at the memory roofline.** `prefill::i8::gemv_kernel` reads 508 MB per token and takes 324 us, 1.57 TB/s of the card's 1.79 TB/s (88 percent); R0's screening head takes 262 us. It is on the critical path with no overlap (exclusive 324 us). A replacement kernel cannot win here; only reading fewer bytes can (the PI-I8HEAD exact single-copy scoring idea), worth at most the 62 us difference.
- **GPU idle** (host synchronization, graph launch gaps) is 196 us per token in R0 and 249 in R0M-KV (V13: 346, so the INT8 dense plus INT8 head combination costs 150 us of added idle on its own). It is 6.7 to 7.7 percent of the traced token (10.5 percent in V13) and the largest single non-kernel item.
- **GDN is the largest exclusive item**: 497 (R0) to 633 us (R0M-KV) per token with nothing running beside it. Its launch is 170 blocks of 512 threads at 128 registers (one block per SM, 30 calls per token at 27 to 30 us). It is the biggest demonstrated serial cost, and it is not a quantization matter: R0 and R0M-KV run the same kernel.

## Where 208 us (and then 447) could come from, ranked by evidence
1. **HC activation quantization and the four-kernel FP8 path**: fuse the quantize into the preceding kernel or into `grouped_up`, 41 fewer launches per token; the component's fair share rises 187 us over R0. A fused HC kernel (R0 style) would also remove the 8 percent idle that more launches bring. Candidate, not built.
2. **GDN mid kernel** (633 us exclusive): needs a kernel-level look (occupancy 1 block per SM, 30 serial layers); candidate for the work toward 400 tok/s because it also exists in R0.
3. **GPU idle** (249 us): a launch-topology and host-sync question (ASCEND-03 reads the speculative drafter side of it; single-session DFlash 2 windows are idle only 63 of 1,235 us per committed token, 5 percent).
4. **Head**: at most 62 us, only by reading fewer bytes.
5. **NVFP4 or MXFP4 HC weights**: not supported by this evidence. HC reads about 325 MiB of FP8 weights per token (190 us at the card's bandwidth); NVFP4 would read 182 MiB (107 us), a bound of 83 us saved if the kernels were bandwidth-bound, but they are at about 2,200 us of kernel time per token (HC 1,738 plus 430 more of quantize), so launch structure and overlap, not weight bytes, set their cost; and the numerics are 3 times worse (ASCEND05_HC_PRECISION.md).
No replacement kernel was written: the rule was to write one only for a demonstrated bottleneck, and the two demonstrated ones (HC quantize launches, GDN mid) each need a source-level study and an engine build (about 7 minutes on a Gremlin) plus a gpuq validation, which this session did not reach. Nothing here is a fix; it is the map.

## Limits
- Streams are not matched token for token. The packs' greedy outputs diverge after 40 to 190 characters, so the timing compares equal-length greedy decodes of the same prompts, not identical teacher-forced streams. Per-token time moves under 0.3 percent across the three prompt kinds, so content sensitivity is small, but it is not zero. A teacher-forced decode-time protocol does not exist in the engine's stdin protocol (`run_tf.py` scores teacher-forced tokens as a prompt, which is prefill, not decode).
- The Nsight capture uses one prompt (a coding request), 3 x 256 tokens per pack; Nsight Compute was tried and failed on the first kernel ("Unknown error on device 0", the decode graphs use host-mapped flags and wait kernels that cannot be replayed), so there are no per-kernel occupancy or throughput counters, only durations and launch shapes.
- Component rules are kernel-name patterns; `grouped_up_kernel` and `native_quantize_q8_1` were assigned to HC and activation quantization from launch counts (81 per token matches R0's `hc_fused_kernel`), not from source. One run per capture.
- The variants were rebuilt, measured and deleted (`packs-candidates/r0mkv-variants` holds only the section records again; pack hashes of each rebuilt variant are in `results/ascend/a02/variants/*.pack.sha256`).
