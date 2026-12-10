# Operation LEVIATHAN — FOXFIRE heterogeneous inference and speculative throughput (owner directive, recorded 2026-12-10)

Recorded from the owner's message; the requirements below are the owner's, quoted or closely paraphrased. Operating rules:
`docs/OPERATING_POLICY.md` (gpuq for conflicting GPU work, Gremlins for builds, no maintenance windows, quiet periods, artificial VRAM
floors or repeated owner authorizations; fix recoverable harness/build/execution failures and resubmit; accurate reporting).

## Mission
Transform FOXFIRE from a single-GPU VRAM-bound engine into a heterogeneous-memory inference engine that scales beyond current context
and concurrency limits. Implementation campaign, not research-only. Use gpuq; parallelize implementation/builds across the Gremlins;
keep implementing while GPU jobs run; never sit idle on a benchmark. Finish AS-06 and preserve its results; LEVIATHAN work may start
immediately. Use short decisive GPU experiments; do not rerun whole suites after every edit; do not write extensive docs for
hypothetical candidates before implementing; close negative experiments once justified; do not wait for owner responses.

## Baseline
RTX 5090 SM120a 32 GiB; 128 GB DDR4; PCIe 4.0 x16 28.3 GB/s H2D; CUDA 13.5; Basalt 0.7.2-derived FOXFIRE; R0M-KV, calibrated NVFP4
routed experts, INT8 dense/head, FP8 HC, IQ4_NL PLE; all 10,240 target experts resident; DFlash2 depth 8; deployed ~1,566 validated
tasks/GPU-hour (pending AS-06); native decode ~320 tok/s; six 262,136-token DFlash2 sessions shown experimentally (FP8 indexer,
memory switches, 128 MiB reserve); gate v1/v2 FAIL; BF16 reference acquired. Use completed AS-06 evidence to pick the actual baseline;
do not discard successful AFTERSHOCK changes.

## LV-00 Upstream acquisition
Resolve current upstream main; inspect changes since the OVERCLOCK and AFTERSHOCK acquisition points with git directly (not GitHub
search summaries): new/updated PRs, issues, forks and commits on qwen4exp, DFlash2, QSA, NVFP4, GDN, memory allocation. Record full
SHAs and actual source differences. Do not blindly rebase; acquire independently useful changes, or evaluate a clean updated upstream
candidate if justified. Known: issue #2155, PR #2149, PR #2148, issue #2101, PR #2090, PR #2156 (jesdga95/basalt). Do not re-acquire
AFTERSHOCK's resolved items unless their implementations materially changed.

## LV-01 BASIN: full-history tiered sparse KV (highest architectural priority)
Start from docs/aftershock/AS04_TIERED_KV.md, AS04_MEMORY.md, the existing selection trace implementation and raw results; do not
repeat AFTERSHOCK's research. External: vLLM HiSparse design (https://docs.vllm.ai/en/latest/design/hisparse/) and its actual source
(coordinator, host pool, device manager, residency resolver, runtime, speculative row-union handling); llama.cpp discussion #34013
and https://github.com/Tsukabe-Admin/llama.cpp/tree/feat/qsa-ram-kv (GPU-managed cache planning, mapped host memory, compacted PCIe
misses, deterministic CPU reference; follow-up revision f1b0226); basalt issues #2107, #2126; sglang PR #37771. Check licenses
before borrowing code.
- LV-01A storage: opt-in tiered cache keeping all target routed experts in VRAM; full-history sparse indexer in VRAM; FP32 or FP8
  indexer independently configurable; exact NVFP4 K/V codes and scales in a host-backed pool; bounded GPU hot working set;
  GPU-resident recurrent state; correct raw indexer history and rotary state. No discarding old context, no change to sparse selection
  semantics. The host tier keeps the complete logical history. Do not call total GPU memory O(1) (the resident indexer grows with
  context). Fully resident bypass when the whole context fits.
- LV-01B GPU cache: device-resident block lookup and miss resolution. Investigate mapped pinned host memory; vectorized direct GPU
  gathers; batched DMA as an independent alternative; compact metadata; GPU-managed LRU or second-chance eviction; per-layer cache
  ownership; slot and generation ids; reuse across speculative verification rows; dedup of selected cold blocks; alignment and
  contiguous placement. Pick geometries from AFTERSHOCK's 4/16/64-cell traces and measured hit rates. Prefer reusing existing sparse
  attention kernels through physical-row indirection. No CPU synchronization per QSA layer.
- LV-01C speculation and correctness: native first, then DFlash2. Speculative verification resolves the union of all selected
  physical rows of a round; never evict a row another query of that round needs. Correct ordering of host writes, cache publication
  and logical committed state. Tests: resident vs host-backed byte identity; forced rejection; partial acceptance; snapshot save and
  restore; prefix reuse; cancellation; slot reuse; context exhaustion; concurrent distinct requests; eviction under pressure; host
  allocation failure; stale entries and ownership changes. No cache aliasing across requests. A pinned host buffer is never released
  while device work references it.
- LV-01D capacity: real configurations beyond six sessions, starting 1x512K, 1x~1M, 2x512K, 8x256K, 12x256K, 16x256K where measured
  allocations permit; then larger based on actual GPU and host memory. Do not allocate blindly; account for host PLE, page cache,
  pinned allocations, indexer, GDN state, verifier buffers, allocator overhead, OS. Assert exact occupied context, active overlap and
  all 10,240 experts resident. Measure actual transfer overhead (AFTERSHOCK's 3-6% is an estimate). A working full-history NVFP4 host
  tier is the primary deliverable even if it needs tuning.

## LV-02 Speculative verification and expert reuse (primary throughput investigation)
Need substantially more aggregate decode throughput, not another 1% kernel gain. Instrument real DFlash2 verification windows on the
winning engine: per-layer expert selections, rows per expert, unique expert union, weight bytes read, L2 hit rates, window width,
per-slot accepted/committed lengths, padded/wasted rows, dispatch overhead. Real current workloads, not historical 1.3-1.9 rows/expert.
- LV-02A scheduler audit: does verification already group rows optimally by expert? No duplicate routing/sorting stage. Investigate
  request scheduling/admission that exposes expert reuse without changing any token's routed experts (reordering independent tokens
  does not change the union). Measure whether choosing which ready requests verify together helps. Fairness, no starvation.
- LV-02B adaptive DFlash2 depth per slot: acceptance history, committed tokens/window, verification cost, concurrency, context
  length, expert multiplicity. Fixed vs adaptive. Success = committed tokens per GPU ms and validated tasks/GPU-hour, not acceptance.
  No multi-drafter residency without new evidence.
- LV-02C specialized expert kernels: FlashInfer b12x and W4A16 paths, SM120 fused expert implementations
  (github.com/flashinfer-ai/flashinfer; vllm docs/features/quantization/b12x.md; flashinfer issue #5561;
  github.com/kekzl/imp docs/internals/SM120.md; gist SSHdotCodes/475514b8c7b293ac1b09e40e751e7a28). Exact Qwen4 dims, captured
  activations, existing NVFP4 codes/scales, current multiplicity distributions. Do not repeat TENSORFIRE's losing generic TC
  implementations; determine whether newer fused techniques or routing geometry move the crossover. Native narrow and wide speculative
  rows separately. Keep the current path. Integrate only if it beats the engine control at relevant geometries with correctness.

## LV-03 New speculative drafters
https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2, https://huggingface.co/dymoo/Qwen4-35B-A3B-DFly2, collection
dymoo/qwen4-35b-a3b-open-speculative-and-quantization-suite. Is there a usable trained DFlash2 checkpoint? Resolve revision, license,
target identity, hidden-state taps, projection dims, objectives, draft vocab, attention architecture, sliding window, draft length,
converter compatibility. Do not assume RadixArk compatibility. If compatible, attach to an independent copy of R0M-KV (every target
tensor unchanged); if not, assess differences and implement support if mature and proportionate. Compare with RadixArk DFlash2 on
matched coding, reasoning, tool calling, structured output, prose, long-context agent workloads: acceptance, committed length, draft
cost, verify cost, VRAM, end-to-end productivity. If none usable: investigate training/fine-tuning a drafter only from locally
captured target hidden states, with a realistic resource and dataset estimate before expensive training; never train on the
evaluation corpus. Do not reopen DMTP or old MTP comparisons without new evidence.

## LV-04 CAKE and QSA execution
FlashInfer CAKE sparse NVFP4 attention (flashinfer.ai/releases; vllm blog 2026/12/04 qwen4-35b-a3b; flashinfer repo) vs our
PHOTON-derived QSA: sparse GQA vs MLA, prefill vs decode, native NVFP4 vs dequantized FP16, Qwen4 head geometry, selection order and
partial rotary, weight/cache rotation, query and probability quantization. Does CAKE support the exact Qwen4 op and numerical
contract? Standalone captured-input comparisons. Replace nothing for theoretical TC throughput; a candidate must improve real decode,
long-context attention or verifier execution. Also: PLE path vs vLLM async embedding lookup; is our IQ4_NL host PLE lookup fully
overlapped with preceding GPU compute? If not, implement async prefetch with exact lookup and convolution semantics.

## LV-05 Numerical quality and serving correctness
BF16 reference from AFTERSHOCK; targeted checks during development, larger evaluations for viable candidates only. Investigate the FP8
corpus regressions: key rounding, changed selection at the cutoff, score accumulation, pooled indexer layout, snapshot/lifecycle,
different prompt execution paths. Do not reopen 4-bit indexer quantization. Add long-context tests that distinguish FP32 from FP8.
Investigate upstream #2155 (sampled continuous-batch corruption) before enabling sampled execution widely. Acquire applicable
incomplete-tool-call and allowed-tools fixes. Preserve independent execution-boundary permissions. Gate v1/v2 stay FAIL.

## LV-06 Homelab workload feedback
Read the metadata-only telemetry; does traffic support adaptive depth, per-request native execution, context-aware scheduling, >6
concurrent agents, full-residency vs tiered preference, prefix reuse improvements? Metadata is not replayable or gradable. If replay
data is needed, an explicitly scoped local capture with sensitive-content handling; never export private prompts or responses.

## LV-07 Integration and promotion
Integrate successful changes only. Compare the completed AFTERSHOCK baseline against individual LEVIATHAN candidates and their
combination on the 185-task corpus, plus a separate long-context/concurrency stress workload for BASIN. Measure validated tasks/GPU-hour,
committed output throughput, prefill, TTFT and end-to-end latency, fairness, actual simultaneous occupancy, expert residency, device
and host memory, PCIe traffic, cache hit/miss, numerical fidelity. No extrapolation from configured limits. Experimental deployment is
authorized when justified. Keep a fully resident execution profile.

## Stretch objectives (not promises)
More than six simultaneously active 256K agents; useful 1M-token inference with exact full-history sparse KV; toward 2,000 aggregate
useful decode tok/s and 2,000 validated tasks/GPU-hour; resident experts, numerical and state correctness, current prefill preserved.

## Hardware amendment (source of truth for esnixi)
NixOS 27.05, kernel 7.3.7; Ryzen 9 3900X Zen 2 12C/24T, four CCXs x 16 MiB L3, one NUMA node, AVX2/FMA/BMI2/SHA-NI, no AVX-512;
powersave governor; THP madvise; 128 GiB DDR4 (~125 usable), four dual-rank 32 GiB mixed-kit DIMMs at DDR4-3533; theoretical 56.5
GB/s; measured STREAM-style: 4 threads triad 32.3 GB/s, copy 27.2 GB/s, no gain from 8-24 threads (~43 GB/s physical incl. write
allocate); source ~/tmp/bw.c, binary ~/tmp/bw. GPU: RTX 5090 SM120a 170 SMs, 32,607 MiB, ~1.8 TB/s, driver 620.85.02, 3090 MHz max SM
clock, 14001 MHz memory, 575 W, PCIe Gen4 x16 (28.3 GB/s H2D measured).
Implications for BASIN: host DRAM and PCIe are shared finite resources; isolated PCIe numbers do not hold under simultaneous PLE
lookups, host KV reads and CPU activity. Keep experts resident; prefer GPU-managed sparse-block lookup and miss resolution; compare
mapped-pinned gathers vs async DMA staging; avoid intermediate host copies; bounded worker pools (STREAM saturates at ~4 threads);
investigate CCX-aware placement without unnecessary affinity restrictions; compare powersave vs performance governor for host dispatch
and cache management. Measure simultaneous PLE traffic, cold KV reads, GPU->host KV publication, H2D misses, CPU memcpy and GPU
execution; account logical payload, DRAM traffic and PCIe traffic separately. Reusable host pools; do not pin all RAM or duplicate the
whole backing store in staging. Count complete authoritative host K/V in capacity even when blocks are also cached on GPU. Grow
context configurations from measured memory. Example (feasibility only): eight 1M sessions ~45 GiB complete NVFP4 K/V backing plus PLE
and runtime; at 5% hot K/V residency, historical FP8 indexer + GPU K/V ~6.78 GiB excluding other GPU allocations. Do not assume the
95% offload from 248K traces transfers to 1M contexts. Implement and measure; do not turn this into a standalone benchmark campaign.
