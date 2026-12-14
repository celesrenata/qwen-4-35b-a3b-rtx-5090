# PHOENIX executive summary

**No GPU was used and no engine binary was run. This workflow claims no performance.** Every throughput figure below is a prior measurement of ours, labelled as such. Tags: [V] verified in a cited document or output, [C] calculated, [M] prior measurement, [H] hypothesis, [U] unknown.

## Selected baseline and candidate state

- **Baseline: `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9`** (main, 2026-12-06T20:16:21Z). Fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`. The `v0.7.0` tag (`bf55f01d0fcaa512f683524e24eaae744f4209d8`) is rejected: it lacks `97c10413a41a014a9163adab86623cc8c01d2a07`, the fix for #1540, and R0/R0D have BF16 hyper-connection matrices, the pack class that bug hits [V, `UPSTREAM_CORRECTNESS_AUDIT.md` sections 1 and 4].
- **Candidate UP07-R0D** (baseline + patches 0004, 0020 to 0023, packs R0/R0D unchanged) compiled: CUDA 13.3 `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0`, CUDA 13.5 `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0`, host tests 117 of 117 on 13.3 [V, `LOCAL_PATCH_COMPATIBILITY.md` section 5]. Static SASS: 704 native FP4 `OMMA` instructions in the ten `sm_120a` cubins of both builds, none lost, none in `sm_120` cubins [V, `CUDA135_SM120_AUDIT.md` section 3]. Nothing was loaded or run.
- Eighteen local patches classified; four are incompatible with 0.7.0 and not carried (0014, 0016, 0018, 0019), so DFlash2 stage dumps and proposal identities are lost until redesigned [V, `LOCAL_PATCH_COMPATIBILITY.md`]. The decision for each is recorded (section 8): not carried and not ported, because their tap points and the draft-keep rule no longer exist and no stage-1 gate reads them; `--reproducible`, 0021 and 0022 stand in.
- **Gate S0-6 closed on CPU:** patch 0002 is dropped; the baseline's Qwen4 prompt ids equal the checkpoint's `encoding_qwen4.py` ids on 443 of 443 conversations for R0 and R0D, and the missing `chat_template.jinja` section does not matter [V, `LOCAL_PATCH_COMPATIBILITY.md` section 7, `results/phoenix/s0-6/`]. Engine-level prompt plumbing (`cut=`) is first exercised at the stage-1 server start [U].
- **Test status:** the 37 pytest failures and 3 collection errors of the FEAT runs are absent gitignored data, identical on clean HEAD; with the data read-only from the main checkout the suite passes, 1782 passed and 3 skipped [V, `PHOENIX_QUALIFICATION_PLAN.md` "Test evidence"].
- Drift (re-checked 2026-12-07): `origin/main` is `f60662b97e9365a857f99f57305cd41f6d209505`, 21 commits after the baseline; `c12e85b5` was only an intermediate head. No new correctness fix for Qwen4/R0D. Two commits (`b4c409f7`, `7cce35ab`) rewrite the `dense_tc` and `hc_fused` kernels on the hc-read path of R0/R0D (performance, "bitwise unchanged" by the maintainer's word, not reproduced); the rest is docs, community runs, server slot/restore handling, CPU and DeepSeek code. **Recommendation: the baseline stays `a8c99e07`** (fallback `7e84cb35`); if slot-restore fixes are needed, take `v0.7.1` (`7f065b40`) after a compile-only build and a token-identity rerun; do not take `f60662b9` without a numerical hc-read comparison. The series and candidates apply on both [V, `UPSTREAM_CORRECTNESS_AUDIT.md` section 9].

## Top findings

1. **R0/R0D should load without conversion** (container v2, old-form read path, `hc8` present) [V by source, `LOCAL_PATCH_COMPATIBILITY.md`]. Never run, so [U] until stage 1.
2. **GRIDLOCK is not explained.** At the baseline, NVFP4 KV slots take turns on solo windows because `kv_has_batch_kernels` admits only int8, k8v5 and non-resident fp16. Every concurrent GRIDLOCK cell we have is NVFP4 at 16K, so KV format and configured context are confounded and the A3 question is open [V, `GRIDLOCK_SOURCE_ANALYSIS.md` sections 1 and 4].
3. **#1494, #1445, #1554 are one admission idea implemented three times**; all open, unmerged, not stackable, none depends on the pack. Their throughput numbers come from other cards and were not reproduced [V, `NVFP4_BATCHING_PR_COMPARISON.md`].
4. **Six agents at 256K does not fit** with NVFP4 KV, MTP and R0 on this card: 12,801.7 MiB needed against 10,046 MiB free, 2,755.7 MiB short; a second method gives 2,391.6 MiB. The pool holds 1,211,854 to 1,316,091 positions, 4.6 to 5.0 contexts of 256K [C, `CONTEXT_MEMORY_MODEL.md` sections 4 and 5]. The 8,015 B/position slope reproduces; the baseline lowers it to 8,004 [C].
5. **The 14,598 and 3,400 to 3,800 tok/s prefill numbers are different experiments** (fp16 KV, 4,096 chunk against NVFP4 KV, chunk 256). The baseline default chunk is 16,384 with all experts resident [V, `PREFILL_ARCHITECTURE_COMPARISON.md` sections 1 and 2].
6. **CUDA 13.5 is statically clean**: nothing removed, 0.4% fewer instructions, but register use rises by up to 100 in the Q8 head kernel and 56 to 64 in `native_down_sub8_kernel`; `dm_peer_kernel` CAS scope goes from system to GPU (peer-GPU path only) [V, `CUDA135_SM120_AUDIT.md` sections 4 and 5].
7. **DFlash2:** the draft-keep rule changed upstream, so acceptance is not comparable with our 89 to 90%; R0D's BF16 drafter has no draft vocabulary and runs as stored [V, `DFLASH2_UPSTREAM_ANALYSIS.md`].

## Recommendations (ranked)

| # | recommendation | confidence |
|---|---|---|
| 1 | Run stage 1 numerical gates of `PHOENIX_QUALIFICATION_PLAN.md` on UP07-R0D before any speed work. Prior R0 qualification predates the 0.7.0 prefill path | high [V] |
| 2 | Keep R0/R0D as the reference packs; treat any new-form pack as a separate identity | high [V, `MODEL_PACK_COMPARISON.md`] |
| 3 | Answer KV against context first: U7 at {fp16, int8, nvfp4} x {8K, 16K}, 2 sessions, then test one PR at a time (graph order G1, G2, G3) | medium [H] |
| 4 | Plan capacity around about 200K tokens per agent at six agents; a bigger pool needs an engine byte change (FP8 indexer) that no candidate contains | medium [C] |
| 5 | Restore the default prefill chunk before writing prefill patches | medium [H] |
| 6 | Treat CUDA 13.5 as a toolchain A/B after stage 1, with a 13.5 `-cpu-tests` output first | low to medium [H] |
| 7 | Add the `requested=stored` rule to `dflash2_repr_check.py` before DFlash2 cells | high [V open item] |

## Open questions

Free VRAM at the baseline, granule size and batch-window allocation for NVFP4 turns (`CONTEXT_MEMORY_MODEL.md` section 7); #1638 foreign-script tokens, #1448 wait timeouts on a 5090 and #1493 batch identity (all open upstream).

All GPU work needs an owner-signed window and `docs/DEPLOYMENT_AND_ROLLBACK.md`; none is authorised. Details: `CANDIDATE_DEPENDENCY_GRAPH.md`, `PHOENIX_QUALIFICATION_PLAN.md`, `UPSTREAM_DISCOVERY.md`.
