# PHOENIX FEAT-002: prefill architecture comparison
Tags: [V] verified by source read, API output or file read in this step; [M] measured, by the source named; [C] calculated here; [H] hypothesis; [U] unknown.
Source classes: maintainer, contributor, source-derived, untested. CPU only; nothing was built or run. No prefill number in this document was measured by this workflow.
## Sources
- Basalt baseline `a8c99e072946458da9744423202cb2d3795cefa9` (source read in `/tmp/ph-f2`); prior pins `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` (control) and `bd2629131020bb88677af5a065a3d0046126d9ba` (UP).
- Commits cited (all on the baseline's history): `8d0062afc7883f036431dde53345302e82b637c0` (v0.7.0 prefill change that introduced the scratch overlap), `97c10413a41a014a9163adab86623cc8c01d2a07` (its fix), `8529ada96fd71836c6a5958c328819d65d02f86f` (dense projections dequantized once per chunk on old-form packs), `1189d31a578479235d27aaf3efc3bc859aab6b6d` (16,384-token single-card chunk cap only when every expert sits in VRAM), `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` (pooled indexer layout), `fb84181134ca9bf6c6e4843ebd7823327952fe67` (MMQ groups read experts in place).
- PR #1494 head `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9`.
- Our evidence: `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 2, `docs/WILDFIRE2_PREFILL_AUDIT.md`, `docs/COMBUSTION_CAMPAIGN_R_RESULTS.md`, `docs/CAMPAIGN_H_RESULTS.md`, `docs/TENSORFIRE_DISPATCH_REPORT.md`, `docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md`, `docs/phoenix/LOCAL_PATCH_COMPATIBILITY.md`.
- Inkling (read-only, not modified): `/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090/patches-prefill/` (`README.md`, patch `0201-inkling2-prompt-attention-block-scaled-FP8-QK-and-PV-BASALT_PROMPT_ATTN.patch`).
- Other engines: survey records D-09 to D-19 in `docs/phoenix/UPSTREAM_DISCOVERY.md` (fetched 2026-12-06). I did not read their prefill code in this step.
## 1. Our two prefill numbers are not the same experiment [V from our docs]
| | 14,598 tok/s ("historical optimized") | 3,400 to 3,800 tok/s ("current conservative") |
|---|---|---|
| Where | Campaign O step `pf32K_B2` (`OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 2): 32K coding prompt, CUDA 13.5 engine UP135 (`e631ccfc`); the CUDA 13.3 arm A2 on the same prompt gave 13,171 tok/s (2,449 ms) | Campaign H cells (`WILDFIRE2_PREFILL_AUDIT.md` section 1): 3.5k at 8K, 3.7k at 32K (F-05b), 3.4k at 128K |
| Chunk | `--prefill 4096` | `--prefill 256`, inherited from FIRST LIGHT launch flags |
| KV | **`--kv fp16`** (`tools/wildfire/gen_campaign_o.py:82` builds every step with `kv="fp16"` by default and `:160-163` builds `pf32K` with that default; the results doc lists the 8K flags as `--kv fp16 --spec 2 --prefill 256`) [V] | `--kv nvfp4` (the GRIDLOCK and Campaign H cells; Campaign R `cr-01-kv-nvfp4-smoke`) |
| Native FP4 prompt experts | eligible (chunk 4096 is at least `FP4_MIN_TOKENS` = 1,024) | **not eligible**: every chunk is below 1,024, so every chunk ran integer-Tensor-Core MMQ (`mul_mat_q`) [source-derived and Campaign R trace] |
| Output | identical greedy ids across arms (8K 128 tokens, 32K 64 tokens); outputs at other chunk sizes differ from token 4-20 (R) and token 5-8 (O, held-out 8K) | not compared |
| Task quality | never measured; "c4096 is not promoted" | n/a |
So the 14,598 / 3,400 gap is mostly chunk size and the native FP4 expert path (Campaign R at 32K: 3,636 at c256, 9,782 at c1024, 13,187 at c4096, 14,434 at c8192 [M, ours]), plus a CUDA 13.5 toolchain gain of about 9% [M, ours]. The two numbers also differ in KV format. A claim that the engine regressed between them is not supported (`WILDFIRE2_PREFILL_AUDIT.md`: "same chunk, same rate"). The 14,598 figure was never measured with NVFP4 K/V, so it says nothing about NVFP4 prompt attention cost [V].
## 2. What the baseline engine does by default [V source]
| Element | Baseline behavior (file) | Consequence for R0/R0D |
|---|---|---|
| Chunk size | with no `--prefill`, `prefill_auto` with `prefill_auto_max = 65536` (`Q4/cli/options.cpp:38-42`); on one card `1189d31a` caps a bare auto chunk at 16,384 **when the GPU cache holds every expert byte** (the case for Qwen4 packs with experts in VRAM), else 65,536 | our `--prefill 256` is an explicit override; dropping it gives 16K chunks, which are native-FP4-eligible |
| Native FP4 experts | `T >= FP4_MIN_TOKENS` (1,024) (`Q4/prefill/layout.cpp:210-235`); FP4 fused flat from `stream_all_min()` | unchanged since the pin; patch 0003's default 1,024 equals it |
| MMQ fallback scratch | sized for `FP4_MIN_TOKENS - 1` rows (`layout.cpp:231-249`) | same as UP (PR #1227's change) |
| Dense projections of an old-form pack | native Q6_K/Q8_0 blocks dequantized to FP16 **once per row slice per chunk** (`8529ada9`); before, once per 1,024-token pass | R0/R0D are old-form (`hc_bf16`, no `dense_i8`): this commit targets them. Maintainer: older pack with experts in VRAM, 5090, 32K: 19.55K to 20.30K tok/s [M, maintainer, commit message; KV int8, `--ple-io ram` for the Qwen4 rows, ABBA in one hold] |
| Hyper-connection read in the MoE half | `97c10413`: `layout_fits` forbids writes into spans the read still needs | mandatory for R0/R0D; see section 5 |
| Pooled indexer keys | `c4beef52`: share the session's K/V range | memory only; no prefill speed claim for it except the maintainer's aggregate at C=64 |
| Chunk and quality interplay | prompt-tail loss in v0.7.0 occurred above about 2K tokens; `--prefill 512` was a workaround | any measured R0 prefill rate from before `97c10413` that was run on `8d0062af` is void; ours predates it |
## 3. Comparison table
| Approach | What it does | Evidence | Applies to R0/R0D on a 5090? |
|---|---|---|---|
| Ours, UP + `--prefill 256` (control) | all chunks run MMQ | 3.4-3.8k tok/s [M, ours] | the current conservative setting; known to be a launch-flag inheritance, not an engine limit |
| Ours, UP135 + `--prefill 4096`, fp16 KV | native FP4 prompt experts, fused flat above 6,144 | 14,598 tok/s [M, ours] | measured on R0; fp16 KV only; quality gate open |
| Baseline engine defaults (no `--prefill`) | 16K chunk, native FP4, once-per-chunk dense dequant, `97c10413` | maintainer: 20.3K tok/s at 32K on the older pack, 5090 [M, maintainer]; no figure for R0 on our 5090 [U] | yes; must be measured |
| Patch 0003 (ours) | env-var threshold for FP4 min tokens, default unchanged | no measurement | only if a chunk below 1,024 should use FP4; `fp4_policy.hpp`; applies cleanly to the baseline [V, LOCAL_PATCH_COMPATIBILITY] |
| Patch 0005 GHOSTWIRE (ours) | skips the prefill D2H copy of 4.8 GiB | -2.2% prefill at c1024 on the old engine [M, ours] | applies; at the baseline `prefill/routing.cpp:77` still downloads before `cpu_select` [V]; needs its own A/B on the new path |
| #1494 NVFP4 prompt attention v3 | warp kernel with `cvt.rn.f16x2.e2m1x2`, gated entry rotates q and output in-kernel | pp16384 2,244/2,266 ms to 1,580/1,586 ms (1.42x), RTX PRO 4500 200 W, nvfp4 KV [M, contributor]; int8, fp16, q4_0 outputs bit-identical, NVFP4 v3 error 2.4e-3 abs at 200K vs bound [M, contributor] | relevant only to `--kv nvfp4`; not on our fp16-KV 14,598 path; not reproduced; our patch 0010 would need redoing; see NVFP4_BATCHING_PR_COMPARISON.md |
| Inkling patch 0201 | block-scaled **FP8** QK and PV (`mma kind::mxf8f6f4`), per-row E4M3 Q scale amax/448, K/V E4M3 unit scale, P = E4M3(256 p), V transposed; for Inkling 2 full-attention layers with E4M3 or NVFP4 caches; `BASALT_PROMPT_ATTN=fp8` | "Never run on a GPU" (README) | no: `src/models/inkling2/` code on Basalt `6035661e`, a different model; its numerics round Q and P to E4M3, which differs from #1494's exact-in-FP16 K decode [H on consequences] |
| flashinfer | v0.7.6.post1; QSA tracking issue #6803 targets SM80-SM90, top-k determinism issue #10391 on SM120 | D-10 to D-12 | no kernel replaces Basalt's SM120 prompt path; ideas only |
| vLLM | open recipe PR #72244 runs the RadixArk NVFP4 checkpoint on one 5090 with native NVFP4 KV and MTP; #72110 GB10 FP8 hyper-connection kernels | D-13, D-14 (contributor, no throughput read) | different engine; no transfer claim |
| SGLang | `qwen4` branch stack on an RTX PRO 6000 (SM120): GDN verify 8-column tiles, DFlash 2 token-map | D-16 to D-19 (decode-side, not prefill) | no prefill result |
| TensorRT-LLM | no Qwen4-35B-A3B work found | survey section 6 | none |
| ninfer-all | Qwen4 NVFP4 checkpoints as stored, W4A16 expert banks on BF16 MMA, PDL chains | decode only (D-09); prefill not read | see TENSORFIRE_NINFER_ANALYSIS.md |
## 4. Chunking, scratch layout and where they meet [V source, from FEAT-001 plus this step]
- Chunking decides three things at once: whether FP4 prompt experts run (chunk >= 1,024), how much expert cache the prompt path borrows (0.31 GiB at c256 to 2.12 GiB at c8192 on the old engine [M, ours]; the loan is refilled by DMA), and whether the hc read's scratch overlap is reachable (`8d0062af`; prompts above about 2K tokens).
- The scratch bug sits in the hc read of the MoE half and does not depend on the expert kernel choice (`UPSTREAM_CORRECTNESS_AUDIT.md` section 4.2). `97c10413` adds a `layout_fits` check; a layout test sweeps BF16 hc.
- `native_dense` (`8529ada9`) changes the number of dequantization passes, not the bits ("same bits" per its message) [maintainer claim; not checked here].
- #1494's prompt kernel changes the prompt attention only; the chunk-wide scratch is not touched by it (`prefill/qsa.cpp` hunk is about the q rotation and dispatch). The overlap fix and #1494 are independent in the source [V], so no overlap interplay is expected, but combining them is untested [U].
- Our `--prefill` default for any new qualification should not be assumed to be 256; the engine default is 16K for resident experts [V].
## 5. Correctness interplay with the FEAT-001 overlap fixes
1. Every R0/R0D prefill rate measured before `97c10413` was on engines that do not contain the bug (`bd262913` and `53aa09a6` do not contain `8d0062af`). It also means none of them describes the 0.7.0-line prefill path [V, UPSTREAM_CORRECTNESS_AUDIT.md].
2. The tail-instruction probe at 3K/8K/19K/41K tokens and needles at 128K-298K (recommended in that audit) are the qualification for the new prefill path, with and without `--prefill 512`. Those runs are not defined here.
3. Prefill speed claims for the new path must be paired with the probe, not with a throughput number alone: the bug lost prompt tail content while still reporting prefill speed [V, issue #1540 text as summarized in FEAT-001].
## 6. What this implies for the next steps (hypotheses, not decisions)
- H-A: the largest available prefill gain on R0/R0D is no longer a patch. It is running the baseline engine at its default chunk (16K) instead of 256 [H; maintainer's 20.3K at 32K on an older pack gives the order, not a prediction for our pack/PLE/KV combination].
- H-B: with `--kv nvfp4`, prompt attention is a distinct cost that our 14,598 figure never included. #1494's contributor measurement says it was about 30% of a 16K prefill on its card (664 ms of 2,244 ms) [C from contributor numbers, not our 5090]. Whether that is the case on our setup is [U] and would be settled by one A/B of NVFP4 vs fp16 KV at the same chunk.
- H-C: patch 0003 is only needed to push FP4 below 1,024-token chunks; once the default chunk is restored it is dead code for our use [H].
- Do not combine a chunk change, a toolchain change and a PR in one cell (the plan in `WILDFIRE2_PREFILL_AUDIT.md` rule: one change per candidate against a matched control).
## 7. Limits
- Other engines' prefill code was not read. Their rows come from the survey records.
- The Inkling patch applies to a different model and Basalt revision; it was read, not applied. Its README says it has not been run on a GPU.
- Maintainer prefill figures in commit messages were taken from the commit text, not re-measured.
