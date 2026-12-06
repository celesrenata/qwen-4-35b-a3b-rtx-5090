# PHOENIX FEAT-001: upstream discovery since the last assimilation

Tags: [V] verified from gh/git/HF API output fetched 2026-12-06 (20:15Z to 21:10Z); [M] measured, by the source named; [C] calculated here; [H] hypothesis;
[U] unknown. Source class on every claim: **maintainer** (repo owner `jesdga95` for Basalt; repo maintainers elsewhere), **contributor** (a PR author or issue commenter),
**source-derived** (read from the diff or tree here), **untested** (a proposal or request with no measurement).
CPU only; nothing was built or run for this survey. "Our pin" means the prior assimilation points in `pins/upstream.lock`: control `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac`, UP `bd2629131020bb88677af5a065a3d0046126d9ba`, `p2_origin_main_at_fetch` `dd47fbf96f04c048f49e33a63097b27dd1a66fd5`; PHOENIX selected baseline `a8c99e072946458da9744423202cb2d3795cefa9` (UPSTREAM_CORRECTNESS_AUDIT.md).
The record fields requested by the task are, in order: repo, SHA, PR/issue, dates, merge status, hardware, model and weights, KV, workload boundary, claim, correctness evidence, dependencies, applicability, in-pin. Where the source does not state a field it says [U].
GRIDLOCK PR diffs (#1494, #1445, #1554) are surveyed here as records; the diff-level analysis is FEAT-002.

## 0. Reading guide: duplicates collapsed

- **Batch windows for resident NVFP4/Q4_0 K/V** is one independent claim implemented three times: #1494 (poakes28), #1445 (Phillis), #1554 (vadimxpzl-gif). Performance numbers appear only in #1494; #1445 and #1554 report parity tests. They overlap in scope and cannot all merge. Counted once.
- **A prompt-attention v3 kernel for NVFP4 (prefill)** and **the gated kernel** are specific to #1494; they are separate claims from batch windows.
- **Fused inverse Hadamard in the segment merge** is specific to #1554 (its alternative is #1494's/#1445's "rotate back, then gate per row").
- ninfer-all's and Basalt's NVFP4-checkpoint speedups are different engines with different code; they are different claims, but their numbers are not additive and not comparable with ours (different workloads).
- The community benchmark JSONs (`docs/community/runs/qwen4-35b-a3b/*.json`) are 39 contributor measurements on one preset; not an independent claim each.

## 1. jesdga95/basalt (the engine we build)

### D-01 Release v0.7.0
- Tag `v0.7.0` (tag object `3f98e342ebb7e30eeae0b89f7cdc56f34e9729fd`, commit `bf55f01d0fcaa512f683524e24eaae744f4209d8`), published 2026-12-06T01:29:13Z (commit 2026-12-05 20:26 -0500) [V]. Merge status: release line, merged back into main by `1de36a86323619e0ce24876bf5f27f67b70c3857`.
- Hardware: maintainer's own and community, 5090 included. Model/weights: Qwen4-35B-A3B; the 0.7.0 pack is 34.4 GB (calibrated experts, `dense_i8`, `head_i8`, `hc_fp8`, IQ4_NL n-gram); older packs "still run" (changelog).
- Claim (maintainer, changelog `docs/changelog/0.7.0.md`): int8 prompt GEMMs, captured graphs at load, DFlash 2 drafts every slot's block, continuous batching up to 64 slots from the KV pool (`--max-running`), `--dflash2-weights` removed, `--batch/--slots/parallel` removed. New-pack quality (suite v2) KLD 0.072 vs 0.089 for the old pack, top-1 93.7% [M, maintainer].
- Correctness evidence: changelog; known bug in the release: the prompt-tail loss on BF16-hc packs (D-02).
- Applicability: the engine of record for PHOENIX. **Not selected as baseline** (D-02). In our pin: no.

### D-02 Fix for the prompt-tail loss, commit 97c10413 (issue #1540, closed)
- `97c10413a41a014a9163adab86623cc8c01d2a07`; issue #1540 created 2026-12-06T02:50:09Z, closed 12:38:27Z; merged on main, not in v0.7.0 [V]. Source class: maintainer fix, contributor repros (RTX 5090/5090D/5070 Ti, Linux/WSL2/Windows).
- Claim: a scratch-region overlap in the hc read dropped the tail of prompts above about 2K tokens on packs with BF16 hc matrices; long-conversation KLD on such a pack 1.70 to 0.07 after the fix [M, maintainer comment]. Evidence: layout test sweeps BF16 hc; contributor retests on main `b5fdb985`: needles 8/8 at 298K and 24/24 on 8-14K text, where v0.7.0 scored 0/8 and 0/24 [M, contributor donnielrt, RadixArk-recipe pack].
- Applicability: **mandatory** for R0/R0D (they have `hc_bf16 = true`, UPSTREAM_CORRECTNESS_AUDIT.md 4.2). In our pin: no (also absent from v0.7.0).

### D-03 Qwen4 old-form pack path and prompt speed fixes after 0.7.0
- `8529ada96fd71836c6a5958c328819d65d02f86f` (a pack without `dense_i8` dequantizes each dense projection once a chunk), `4d4f67ac3c2ecbf9b8d78b78c62339b86d34fcf7` (incomplete-pack refusal), `1189d31a` (the 16384-token single-card chunk cap applies only when every expert is in VRAM), `7ab3c53faea269150599b65124732cf8d519026c` (graph choice after room, fixes the 48/64-request burst crash of #1566). Merged on main after v0.7.0 [V]. Source class: maintainer commits.
- Applicability: the first targets R0/R0D's pack form directly; numbers for it [U]. In our pin: no.

### D-04 Verify-window and pooled-indexer commits: 40c4079b, 8383c399, c4beef52 (and #1493, #1624)
- `40c4079b624c0bd80b9720c12a71e63d21abddf6` (int8-row verify projections: bits independent of width), `8383c399e7636c4691fd671799e72d4b31030602` (hc read tiling), `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` (pooled indexer keys share the session's K/V range; 106 to 78 MiB first backing of a slot at 1M context, `C=64` aggregate 4,885/4,980 to 6,132/5,988 tok/s [M, maintainer, commit message, ABBA, hardware [U] in the message]). Merged after v0.7.0 [V].
- #1493 (open, batch identity tests fail with experts in RAM tiers; with every expert resident IDENTICAL on `7e853f4c6` [M, contributor poakes28, RTX PRO 4500 32 GB]); #1624 (open, 64% slower 251K cold prefill on Windows 5070 Ti 16 GB 0.6.2 vs 0.7.0 [M, contributor, cause not isolated]).
- Applicability: 40c4079b/8383c399 act on int8-row and FP8-hc paths our packs do not have; c4beef52 applies to all packs and bears on six-session capacity. In our pin: no.

### D-05 PR #1494, "batch windows and the v3 prompt kernel for `--kv nvfp4`" (GRIDLOCK candidate)
- Repo jesdga95/basalt; PR #1494 by poakes28, created 2026-12-05T19:55:23Z, updated 2026-12-06T15:55:00Z; **open**, not merged; head `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9` (merge commit of main `7e853f4c6` into the branch), 28 files, +885/-255 [V]. `refs/pull/1494/head` fetched; merge-base with main `7e853f4c`, 6 commits ahead [V].
- Hardware: RTX PRO 4500 Blackwell 32 GB, sm_120, **200 W** power limit, CUDA 13.2, all experts in VRAM. Not an RTX 5090. Model: Qwen4-35B-A3B NVFP4 pack (experts/pack form [U], description says "the Qwen4-35B-A3B NVFP4 pack, defaults"). KV: `--kv nvfp4` (batch windows) and int8 comparison.
- Workload: `basalt-bench` conv/struct/prose, `--seed 1`, cold runs, nvfp4 ABBA; concurrency sweep on "the branch before rebasing, 4 slots". All measured in one session, before = main `bc79d96b`.
- Claims [M, contributor]: 1/2/4 concurrent streams 293/179/166 tok/s (before) to 286/335/428 (after) with nvfp4 (int8 328/296/423); 16 slots 717 vs int8 723 tok/s; 250K-token conversations resident at 16 slots 3 (int8) to 5 (nvfp4). pp16384 2,244/2,266 ms to 1,580/1,586 ms: the task text's "about 42% prefill improvement" is the throughput ratio 2,244/1,580 = 1.42 [C]; time falls 30%. Microbench: NVFP4 prompt attention 1,852 us per 2,048-query chunk (no before; the old test had no NVFP4 arm).
- Correctness evidence: `qsa_prompt_attn_parity` PASS at 1.5K/8K/32K/200K cells vs current kernel and an FP64 reference; int8/fp16/q4_0 outputs bit-identical to main (hash compare); NVFP4 v3 error 2.4e-3 abs at 200K vs bound 1.5e-3 x scale 4.45; `qsa_seg_parity`, `qwen4exp_kv_batch_test`, `kv_nvfp4_parity` pass; quality suite 410 conversations: KLD 0.08375 to 0.08356, top-1 93.03 to 93.02 (paired difference -0.0002 +/- 0.0004) [M, contributor]. The batch identity gate "could not gate" (#1493), so quality suite used. Known gap stated by the author: resident NVFP4 batch window runs gate and q8_1 tail per row.
- Dependencies: touches `fp4_cvt.cuh` shared with `expert_tile.cuh`; builds a separate sm_120a library for the NVFP4 kernel; docs. Applicability to us: the one-card, all-resident, NVFP4-KV case; **measurements are not our hardware or power limit** [H for transfer]. In our pin: no. Conflicts with our patch 0010 (F6 writer): FEAT-002.

### D-06 PR #1445, "batched decode windows for the resident rotated 4-bit K/V caches (nvfp4, q4_0)"
- PR #1445 by Phillis, created 2026-12-05T13:53:28Z, updated 2026-12-06T14:37:20Z; **open**; head `bb0270b3072124695c035294e596919919582046`, base main `a4c46abf`, 2 commits, 13 files, +276/-16 [V].
- Hardware: [U] in the PR body for performance (it argues from capacity: "7,680 B a position for nvfp4 against 12,493 for int8", an expert cache beside two 384K sessions on a 12 GB card). Weights/KV: Qwen4-35B-A3B and Flash-Next, nvfp4 and q4_0 resident. Workload: parity tests only.
- Claim [contributor]: slots share decode windows (as INT8 and K8V5 do since `7a554f26f`, #1347) instead of taking turns; new `qsa_decode_attn_seg_q4`. No throughput numbers.
- Evidence: `qsa_seg_q4_parity` bitwise, 160 cases (both formats, 1/2/5/8 segments); `qwen4exp_kv_batch_test` passes. The merge cannot gate: the caller rotates the output back and gates.
- Overlap: same scope as #1554 and the batch half of #1494. In our pin: no. Applicability: capacity argument uses 7,680 B/position; our own measured slope is 8,015 B/position including MTP [M, ours].

### D-07 PR #1554, "batch windows for rotated 4-bit K/V (NVFP4 and Q4_0)" with the inverse Hadamard fused into the merge
- PR #1554 by vadimxpzl-gif, created 2026-12-06T04:03:37Z, updated 19:43:41Z; **open**; head `12188917f1fd661dd59e5cf9653580fc773e1998`, base main `c4beef52`, 2 commits, 12 files, +214/-82 [V].
- Claim [contributor]: admit `q4_0` and `nvfp4` to the batch path (modes 5 and 6 in `qsa_dec_attn_seg`), and replace "rotate the output in a separate pass, then gate per row" by an in-merge inverse normalized Hadamard (`fwht256_regs`, one shared row and one barrier) followed by the gate in the same pass.
- Evidence: `qsa_seg_parity` bitwise on int8, fp16, q4_0, nvfp4 at S = 1, 2, 5, 8 segments, 24 windows each; `qsa_dec_attn_parity` bitwise; `qwen4exp_kv_batch_test` 11 checks. Throughput: **none stated**; the "segmented-attention improvement" in the task text is not a measurement in the PR body [V].
- Overlap: reuses `fwht256_regs` that #1494 also introduces (bitwise refactor), so those two conflict at the helper. Applicability and in-pin as D-05.

### D-08 Other open Basalt PRs and issues bearing on our objectives (not in our pin)
- #1490 (xyehya, open, head `988a38797a6a0ec76a2682b8b1abcd1c12d82cba`, +247/-54): the DFlash 2 commit runs beside the draft that follows it (decode latency). Evidence [U]. Partly overtaken by main's `7e84cb35` "solo window's DFlash 2 commit starts beside the head" (merged, ancestor of the baseline [V]).
- #1657 (issue, open, tjm8874, 2026-12-06T18:52Z): a "0-ULP certified NVFP4 proxy lm_head" (-84% head bandwidth) and a C=1 PDL graph, "+13% solo", from the reporter's own engine LeanSonic [contributor claim, no diff in Basalt, not verified, [U]].
- #1643 (issue, open): DMTP (MTP + DFlash 2 cascaded drafting) request; checkpoint `Piggy12/Qwen4-35B-A3B-dmtp` and an arXiv paper cited by the reporter [untested here].
- #1448 (issue, open): two bounded device-wait timeouts in the verify mid chain on an RTX 5090 at `cf6b0c9`, recovered by restart [contributor, one rig] [U on frequency].
- #1638 (issue, open): intermittent foreign-script tokens in generated text on two NVFP4 packs (v0.7.0 Windows, 5090) [contributor, cause unknown].
- #1658 (PR, open): read compressed-tensors NVFP4 experts (llm-compressor) in the converter route; #1511 (PR, open): convert Qwen4 Q8 GGUFs; #1257 (PR, open, head `f7d1c1af14a4394c23c0685234e369fb80d76144`): F32 PLE scale; its functionality is already in main via `de4fbc0d` (LOCAL_PATCH_COMPATIBILITY.md, 0001).
- Community benchmark JSONs for one RTX 5090 (10 single-GPU rows in `docs/community/runs/qwen4-35b-a3b/`, int8 KV, `--max-context 66661`, preset `community-1`): 16K prefill 11,810 to 30,654 tok/s, 64K prefill 14,664 to 31,662 tok/s, decode (conv/struct/prose mean) 593 to 924 tok/s, commits from `0a603b553c` to `bf55f01d0f` [M, contributors; pack form not recorded in the JSON, [U]]. These workloads differ from ours (mixed bench, int8 KV, 66K context, new or old pack unknown), so they are not comparable with 312.7/474.7 tok/s or 3,400-3,800 tok/s.

## 2. iamwavecut/ninfer-all (independent engine with Qwen4 support)

### D-09 PR #656 "NVFP4 checkpoints of Qwen4-35B-A3B as stored; dependent launches and side chains"
- Repo iamwavecut/ninfer-all, default branch `master`; PR #656 merged 2026-12-06T15:22:40Z, head `c29da12959f2fb4e783fdc3c251ab7ef5b132c59`, merge `0a557e24249e7d0fc3141054edcaf1e69eb1bed3`, +1873/-175 [V]. Release `2026-12-06.4` points at `a7482e79f37b3ef0d54aeb1224c4956c64cca3b8` (merge of #658), published 12:25Z, i.e. **before** #656 merged [V].
- Hardware: RTX 5090 32 GB, 600 W, driver 595.99.02, Ryzen 9 9950X3D, PCIe 5.0 x16, CUDA 13.4.3. Model: Qwen4-35B-A3B from a ModelOpt NVFP4 checkpoint with routed experts "as stored" (the RadixArk style), BF16 or Q8_0-row hyper-connections (HC8), Q8 dense, Q6 head. KV: [U] for the table (`--max-context 16384`).
- Workload: `ninfer-serve`, two-turn coding chat, thinking on, greedy, 256 tokens a turn, one measured pass after warm-up; decode tok/s turn 1/turn 2.
- Claim [maintainer-merged, contributor-measured]: BF16 hc, GPU experts, no drafts 204.5/204.2 to 319.2/318.4; automatic MTP 359.7/324.8 to 509.0/449.0; HC8: 337.9/336.7 without drafts, 524.4/503.0 with MTP; host experts 260/262.8 (430/414 with MTP); disk 236/235.
- Correctness evidence: the PR text says scaled expert banks run in the decode form "bit-equal to the staged kernels and to the CPU products", and that host/disk banks keep the integer kernels so CPU threads reproduce the GPU; the W4A16 device path is a rounding change versus the integer kernels (`--nvfp4-w4a8-int` returns to them, 312/497 tok/s); further evidence [U] (not read). Dependencies: its own runtime (not Basalt).
- Applicability: **a measured external reference on the same GPU and checkpoint family**: 319 native / 509 MTP tok/s versus our 312.7 / 474.7 (MTP2). Boundaries differ (16K context, two-turn chat, ninfer's MTP not our MTP2), so [C] only as order of magnitude, not as a ranking. No ninfer DFlash2 figure was found in this PR [U]. Not in our pin (we do not use ninfer). Ideas that map to Basalt: W4A16 expert banks on BF16 tensor cores for device banks, PDL dependent launches, side-stream chains.
- Also on ninfer: #651 (issue, closed 2026-12-06): intermittent `cudaErrorIllegalAddress` / Xid 31 in expert-pool prefetch on long prompts; fixed by #658 "a prefetch waits for the slot-pool call that last read its buffer" (merged 11:48:57Z, `06bb9c10d9962e4253b07eefb1c70be0c055dd34`) [contributor-class, one-line fix]. #660 (merged 16:43:46Z): host image pinning; open proposals #662-#666 (rank-local KV, range sharing between retained Qwen4 context images, GDN workspace sizing) [untested proposals].

## 3. flashinfer-ai/flashinfer

- Release `v0.7.6.post1` published 2026-12-04T01:34:05Z (ref object `a4ab5c9eea6e7447755b63361068a56b5a9d9bfe`), `v0.7.7rc1` 2026-12-03 [V].
- D-10 PR #10365 (open, head `37f451be339f7df0aeea115726431b0c46794a59`, +34/-9): ship "CAKE QSA" sources in release wheels (packaging only, no performance claim). D-11 issue #6803 (open): experimental tracking of QSA sparse paged attention over NVFP4, FP8 and BF16 KV caches, **SM80-SM90 only** [V]. D-12 issue #10391 (open): deterministic, graph-safe `top_k_ragged_transform` on SM120/SM121 (FilteredTopK needs 128 KiB shared memory) [contributor, untested here]. Applicability: SM120 top-k determinism matters to QSA block selection (cf. sglang #55813); no FlashInfer kernel replaces Basalt's. Hardware tested for D-11: not SM120. In our pin: no.

## 4. vllm-project/vllm

- Release `v0.34.0` 2026-11-16T23:22:00Z (tag object `0c57b4195da4a6b69a7725908e428053e51e51b8`) [V]; the Qwen4 work below is open PRs.
- D-13 PR #72244 (open, head `a47d2d01886611a7a794c4c89e149666b3b01b1b`): recipe for Qwen4-35B-A3B on one RTX 5090 with the RadixArk NVFP4 checkpoint (24.81 GiB on GPU, n-gram table in host RAM), native NVFP4 KV, MTP, 498,304-token window, room for 10 concurrent chats; competes with #71847 on the same lines [contributor; the PR body states the default command did not start on one 5090 for lack of memory after graph capture]. Applicability: shows another engine fitting our checkpoint on a 5090; no throughput figures read.
- D-14 PRs #72110 (open, head `ad8f766cbdd8dc78fc741c74d2503b96091d5288`, +713/-30) "FP8 weight-only HyperConnection kernels on GB10" and #72279 (open, head `7d6b06c81d3923e66f4e51973bde3d7745d3694a`) "let checkpoints quantize HyperConnection projections": the same direction as Basalt's `hc_fp8`/`hc8`; hardware GB10 (sm_121) for #72110 [contributor, not our GPU].
- D-15 PR #67740 (open since 2026-11-15, head `293d000a45062343c360e1b8ac54df75c1febc4a`): DeepGEMM FP8 QSA prefill scoring; #72086 (open): experimental "JetSpec++" speculative decoding (+4146/-13); #71939 (open): XPU NVFP4 KV cache and B60-tuned QSA config. None targets SM120 NVFP4-KV decode on Qwen4 except the recipe. In our pin: n/a (different engine).

## 5. sgl-project/sglang

- Release `v1.0.0` 2026-12-04T22:25:32Z (ref object `c7703591a5ac4b77e5d3b28ade902ee0458b2f71`) [V].
- D-16 PR #55182 "Qwen4 day-0 support" (open, head `1aa4540dc6805eb907f904d16592c15707f98b76`, +6241/-259), branch `qwen4`, with a stack of nine one-optimization PRs split from #55246 [V]. Hardware for the stack: **1x RTX PRO 6000 Blackwell (SM120, 188 SMs)**, model `RadixArk/Qwen4-35B-A3B-NVFP4`, bs=1 speculative decode (NEXTN verify 4 rows, DFlash verify 8 rows) [contributor].
- D-17 #55370 (merged into the `qwen4` branch 2026-12-06T16:34:52Z as `1aa4540d...`, head `1674f86f2938441ff857021474d57aca6b8632cb`): GDN target verify on SM120 uses 8-column value tiles (BV=8), "bit-identical to the 32-column tiles", 128 CTAs on 188 SMs with 32 value heads [contributor, kernel-level; end-to-end speed table not read]. Basalt counterpart: its own `dec_gdn` split-recurrence work (`3d7434bc`, merged on main).
- D-18 #55374 (open, head `2163f1c728af4868fb5dcd2d89aa61bc816ebb69`): restrict DFlash 2 draft candidates to `--speculative-token-map` (draft scores 248K-row lm_head, about 0.7 ms per step); accept length moves 3.31 to 3.21 at 8K [contributor]. Same idea as Basalt's `mtp/draft_vocab` + DFlash 2 head over the pack's draft vocabulary (`ef1803b2` in v0.7.0); our packs have **no** draft vocabulary [V].
- D-19 #55227 (open): hyper-connection decode combine/norm fusion and `hc_mix_splitk` extended to hidden 2048 on SM100 [contributor, not SM120]. #55815/#55813 (open): QSA block selection not run-to-run deterministic (JIT `fast_topk` returns indices in atomic order, breaks the k-th tie) [contributor; a correctness hypothesis for any engine using atomic-order top-k, not tested on Basalt, [U]].

## 6. NVIDIA/TensorRT-LLM

- Release `v1.4.0rc5` 2026-12-02T03:12:03Z (ref object `d4314fac700084dddd87118c0570dc5732df2e1e`) [V]. A search for `qwen4` since 2026-12-01 returned no Qwen4-specific PR; the nearest items are #23438 (open, Qwen3.8-Flash-Next MTP acceptance pin on GB300), #23418 (open, shared TRTLLM-Gen NVFP4 core) and #23337 (open, TRTLLM-Gen MoE route-map padding init) [V]. No Qwen4-35B-A3B development found; hardware GB300/Hopper-class. Applicability: none now; re-check on each baseline move.

## 7. NVIDIA/Model-Optimizer (the checkpoint producer)

- Release `0.49.0rc1` 2026-12-01T23:01:50Z, target `4d6566483885fe75781adc3a2026a6d4d5136c2a` [V].
- D-20 PR #3701 (open, head `22947b0b7d6e1c643ab311da2dee1dc402cb40a8`): calibrate MTP heads that the model forward skips (MTP quantization quality) [contributor]. D-21 PR #3744 (open, head `e2facf544beb83987fc63faff35bf12a86ec8b79`): convert large per-tensor FP8 weights to FP8 in row blocks on export (the n-gram table is FP8 per-tensor in the RadixArk checkpoint, and R0's PLE conversion read it as F8_E4M3 with one F32 scale [V, pack `meta.conversions`]). Neither changes the RadixArk checkpoint we hold; relevant only if a new export is produced. In our pin: n/a.

## 8. Hugging Face model repositories (metadata and file lists only; no weights read)

| Repo | Revision now (API `sha`) | In `pins/upstream.lock` | Last modified | Note |
|---|---|---|---|---|
| `RadixArk/Qwen4-35B-A3B-NVFP4` | `7d83fac3c8f038eebf69d6373e332853fb5001a7` | same | 2026-12-03T19:07:44Z | our R0 source; unchanged [V] |
| `RadixArk/Qwen4-35B-A3B-Dflash2` | `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` | same | 2026-12-03T23:08:15Z | our DFlash 2 tensors; unchanged [V] |
| `Qwen/Qwen4-35B-A3B` | `849378c8db0d4537b7c6731738147378729d8920` | `qwen4_849378c.manifest` | 2026-12-04T04:11:15Z | base checkpoint; unchanged vs manifest name [V] |
| `jesdga/Qwen4-35B-A3B-Basalt` | `8d5b27684bcfd9c4950f443ac727a8802716aa4d` (2026-12-06T15:45Z) | `5ce31031dfdbb3f7d3a1c04604162d2ec108caa8` | 2026-12-06T15:45:00Z | **moved**: commit history: `03fa7457` (old-form pack restored for main), `1b307022` "New pack: calibrated NVFP4 experts, int8 dense and head, FP8 hyper-connections" (2026-12-05T23:04:22Z), then n-gram table IQ4_NL with signed least-squares scale (`ff5ac569`, KLD 0.0721 to 0.0711, 2026-12-06T15:40Z), card update |
| `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` | `3d7ac37200e3fd38219cca163f1fd4c3261b807d` | `82f9c4ad6810cf1fea32dc97f7853e3412e8e187` | 2026-12-06T07:34:03Z | **moved** (a community Basalt pack with a `.prof`, `SHA256SUMS`) |

Consequences [V from the lock, HF API and the 0.7.0 docs]: the maintainer's new pack calibrates the routed experts with statistics, so it is **not** the RadixArk expert codes R0 preserves; using it would be a different model (needs its own qualification and cannot be called R0). It also sets `dense_i8`/`head_i8`/`hc_fp8`, which turn on the engine's int8 and FP8 fast paths. R0/R0D deliberately do not.
Not read: `Piggy12/Qwen4-35B-A3B-dmtp` (a DMTP draft checkpoint named in Basalt #1643) [U]; `sandpies/...Heretic...` and `MLXBits/...` community packs named in #1540 [U].

## 9. Ranking of independent claims for later FEATs (source-derived, not a promise)

1. Mandatory correctness: D-02 (97c10413). Included in the selected baseline.
2. NVFP4 KV batch windows (one claim, three implementations; D-05 to D-07): most relevant to GRIDLOCK because `kv_has_batch_kernels` at the baseline admits only int8, k8v5 and non-resident fp16, so nvfp4 slots take turns [V]. Which implementation, if any, to take: FEAT-002.
3. NVFP4 prompt attention v3 (D-05 only): prefill, +42% throughput at 16K in the contributor's pair [M, contributor, RTX PRO 4500].
4. Old-form pack prompt fix `8529ada9` (D-03), pooled indexer layout (D-04): capacity and prefill on R0/R0D.
5. External reference: ninfer-all 319/509 tok/s decode (D-09); sglang SM120 GDN verify tiles (D-17); DFlash 2 head over a draft vocabulary (D-18): ideas, with no transfer claim.
