# R0M-KV qualification (FOXFIRE R0M-KV task)
R0M-KV is the `kaushikvira/Qwen4-35B-A3B-NVFP4` pack (`kaushikvira-3d7ac372`). R0 and R0D were only read. R0M-KV is not the default pack and nothing here changes a default. inkling2-rtx was restored and verified after every GPU session.
Frozen gate: `docs/phoenix/R0MKV_FIDELITY_GATE.md`, commit `1c3005bfb36433ca9d776f6b8780a55028598d14` (`01062931d7d79142d01cf108a8f2187db9c50a7d` before the rebase onto phoenix 2da7470; the blob is unchanged), blob (`git rev-parse HEAD:docs/phoenix/R0MKV_FIDELITY_GATE.md`) `aeb0d06cb2c64106b583ed17120a45c3cc8395b0`, sha256 `9400493502c6bf07d03b3c1b6bb4f7ccdb9d6301800fd2bb3bfd67741c97d24c`. The file was committed before any new evaluation and has not changed.

## 1. Verdict: FAIL on the frozen gate (two criteria), one PROVISIONAL
Source: `results/r0mkv/gate-verdict.md` (data in `results/r0mkv/gate/gate-all.json`). R0M-KV against R0 on the FOXFIRE U7 CUDA 13.5 engine, 54,040 scored positions in 191 clusters, 95% paired bootstrap clustered by stream or task (10,000 resamples, seed 20261208).
| Criterion | Threshold | Result (95% CI) | Verdict |
|---|---|---|---|
| Mean shared-top-256 KLD | <= 0.04 (pref <= 0.02) | 0.02235 [0.01971, 0.02506] | PASS (preferred FAIL) |
| Mean delta NLL | <= 0.01 (pref <= 0.005) | 0.01516 [0.01208, 0.01845] | FAIL |
| Mean KLD per category | <= 0.06 | toolcall 0.0190, codeedit 0.0209, needle 0.0198, prose 0.0402, python 0.0228 (all upper CIs <= 0.0439) | PASS |
| Top-1 disagreement | <= 10% | 4.51% [3.69%, 5.30%] | PASS |
| No critical tool-call regressions | none | 9 R0-pass/R0M-KV-fail cases in both repeats; pass rate 87.6% vs 87.6%, Newcombe [-6.0, +6.0] pp, 9/9 discordant | FAIL |
| No retrieval regressions | none | 64K/128K/256K x depth 10/50/90 x 3 needles x 2 repeats: R0 26/27, R0M-KV 27/27 | PASS |
| No isolation or rollback failures | none | isolation, snapshot restore, speculative rollback hold on both packs, INT8 and NVFP4 KV | PASS |
| Coding noninferiority (5 pp) | lower bound >= -5 pp | +3.3 pp, Newcombe [-11.1, +18.4], n = 30 | PROVISIONAL |
- Margin analysis: 132 top-1 flips with reference margin >= 1 nat and 9 positions with |dNLL| >= 3 nats are listed with context in `results/r0mkv/gate/insp-a1.json` and `results/r0mkv/gate/insp-a2.json`. Flips fall from 50.9% at margin < 0.1 to 0.05% at margin >= 2.
- Covered mass: mean 0.9952, 5th percentile 0.9785. Full-vocabulary subset (973 positions): the top-256 estimate understates KLD by at most 0.001.
- The dNLL FAIL is mostly a property of scoring R0's own greedy text. On R0M-KV's own continuations dNLL is -0.0162 [-0.0184, -0.0141]. The per-task symmetric estimate over 151 tasks is +0.0009 [-0.0005, +0.0022] (`results/r0mkv/gate/supp-symmetric-dnll-32k.json`). This is supplementary; the frozen verdict stands.
- Tool-call regressions: 6 of the 9 are refusals that cite a mismatch in the planted notes; 3 are calls with a wrong argument. R0M-KV also wins 9 cases that R0 loses.

## 2. Attribution of the modernization error
Source: `results/r0mkv/gate/attribution.md`. One factor at a time from R0, built by splicing sections with the upstream writer (no new converter). 15,365 positions.
| Variant | KLD | dNLL | Top-1 disagreement |
|---|---|---|---|
| R0M-KV, all factors | 0.0269 | 0.0085 | 6.1% |
| V1 dense_i8 | 0.0220 | 0.0079 | 5.3% |
| V2 hc_fp8 (E4M3 `gr_up_mix_q_kernel<true>`) | 0.0181 | 0.0051 | 4.9% |
| V3 head_i8 | 0.0017 | 0.0015 | 2.1% |
| V4 IQ4_NL PLE | 0.0170 | 0.0041 | 4.6% |
The effects are strongly sub-additive: the non-additive residual is -0.0319 KLD [-0.0370, -0.0261]. dense_i8 > hc_fp8 ~ IQ4_NL PLE >> head_i8. Routed-expert bytes and kernels are identical to R0, so expert SwiGLU, requantization, arithmetic and weighted reduction add no difference. Correction to AFTERBURNER section 6: `gr_up_mix_q_kernel` is the hyper-connection up-projection and mix, not a routed-expert kernel (`results/r0mkv/tensorfire-attribution.md`). The harness has no HC path, so the activation-execution term is measured by V2 only.

## 3. Tokenizer, template, MTP and DFlash2
- Tokenizer and chat template (`results/r0mkv/tokenizer-template.md`): vocabulary names, merges (247,587 vs 500,709, all R0 merges kept) and special literals differ, and R0M-KV adds `tokenizer.chat_protocol=qwen4`. Token ids are identical on 44 of 44 strings, 8 of 8 synthetic chat renders and 185 of 185 corpus prompts (10.76M ids). The engine's `usage.prompt_tokens` matched on all 185 prompts on both packs.
- MTP (`results/r0mkv/mtp-dflash2-reconciliation.md`): R0M-KV's `mtp/experts` equals R0's and differs from MTP1207, so R0M-KV is NOT the Dec-7 MTP1207 revision. R0M-KV's drafter is the old MTP. No new candidate was built: the drafter cannot change target logits, and an R0M-KV + MTP1207 splice was not built because the packs differ in representation (INTEGRATED build record). MTP1207 measured here only on the R0 target (section 4.4).
- DFlash2: R0M-KV's `dflash2` section equals the official one (549,472,768 B). R0D holds a 790 MB BF16 section. DFlash2 was not exercised on the GPU in this task.

## 4. Bridge comparison (R0M-KV against R0, CONVERGENCE configurations)
Status: PROVISIONAL (reduced scope, see 4.5). `docs/phoenix/CONVERGENCE_RESULTS.md` exists (on `phoenix`) and `convergence-gpu-done.json` was present, so the bridge ran the winning configurations as named there. The combined INTEGRATED engine (BATCH-A + bounded drafter + MTP1207 + FP32 indexer) was not used, and no MTP1207 build of R0M-KV exists. Every arm is one server boot with 2 bursts per level; differences below about 5 to 10% are not claimed.
Setup: BATCH-A engine `g4bxvj3b` (bin sha256 `12e78e2b2dca11b6836c6b6623108d2f4259708b1db0f7953180666f3b15650b`, WC-1), `--max-running 6` (2 at 128K), `--greedy`, same `occ_load.py` client and `gridlock_accounting` common-saturation rule as CONVERGENCE, seed 20260101. The probe confirmed that this engine boots R0M-KV (hc_fp8) (`results/r0mkv/bridge/raw/probe-KV-16k-nvfp4`). Scripts: `results/r0mkv/bridge/scripts/`. Raw cells and tables: `results/r0mkv/bridge/raw/` (`bridge-summary.json`, `bench-table.md`). Session logs: `results/r0mkv/bridge/sessions/`.
### 4.1 Multi-session decode (aggregate tok/s, `--spec 0`)
"CONV" is the CONVERGENCE R0 figure (BATCH-A NVFP4 and U7 INT8 KV) from `docs/phoenix/CONVERGENCE_RESULTS.md` section 3. "R0 now" re-measures R0 in this task as a control; it agrees with CONV within about 7%.
| Cell | Sessions | CONV R0 | R0 now | R0M-KV | R0M-KV / R0 now |
|---|--:|--:|--:|--:|--:|
| 16K NVFP4 | 1 | 347 | 349 | 324 | 0.93x |
| 16K NVFP4 | 2 | 461 | 463 | 464 | 1.00x |
| 16K NVFP4 | 4 | 666 | 699 | 646 | 0.92x |
| 16K NVFP4 | 6 | 887 | 826 | 967 | 1.17x |
| 16K INT8 | 1 | 345 | 349 | 324 | 0.93x |
| 16K INT8 | 2 | 458 | 440 | 447 | 1.02x |
| 16K INT8 | 4 | 731 | 714 | 686 | 0.96x |
| 16K INT8 | 6 | 900 | 885 | 950 | 1.07x |
| 64K NVFP4 | 1 | 342 | 345 | 320 | 0.93x |
| 64K NVFP4 | 4 | 627 | 628 | 646 | 1.03x |
| 64K NVFP4 | 6 | 820 | 830 | 918 | 1.11x |
| 64K INT8 | 1 | 350 | 343 | 324 | 0.94x |
| 64K INT8 | 4 | 627 | 672 | 634 | 0.94x |
| 64K INT8 | 6 | 791 | 833 | 883 | 1.06x |
| 128K NVFP4 (`--max-running 2`) | 1 | 339 | 334 | 317 | 0.95x |
| 128K NVFP4 (`--max-running 2`) | 2 | 372 | 438 | 443 | 1.01x |
Reading: at one session R0M-KV decodes 5 to 7% slower than R0 consistently across contexts and KV formats (all 6 single-session comparisons). At 4 to 6 sessions it is between 0.92x and 1.17x, with no consistent sign at 4 and a higher rate at 6. NVFP4 batching holds with R0M-KV: at 6 sessions NVFP4 reaches 102% (16K) and 104% (64K) of R0M-KV's own INT8 rate. Jain fairness is 1.0 in every cell. The 128K two-session R0 control (438) differs from CONVERGENCE (372); CONVERGENCE called that figure its weakest.
### 4.2 Prefill and single-stream decode (`basalt-bench`, default speculation, tok/s)
Source: `results/r0mkv/bridge/raw/bench-table.md`. Matched flags to AFTERBURNER `rc.sh` (`--prefill 16384`, `--max-running 1`). Run on the BATCH-A engine, so absolute values differ from AFTERBURNER's FOXFIRE-engine numbers.
| Pack, KV | pp 16K | pp 32K | pp 64K |
|---|--:|--:|--:|
| R0 NVFP4 | 16,035 | 16,121 | 16,010 |
| R0 INT8 | 22,205 | 22,156 | 21,892 |
| R0M-KV NVFP4 | 21,884 | 21,680 | 21,441 |
| R0M-KV INT8 | 35,181 | 34,248 | 33,392 |
R0M-KV prefill is 1.36x to 1.34x R0's with NVFP4 KV and 1.58x to 1.53x with INT8 KV. NVFP4 costs R0M-KV 37% of INT8 prefill at 32K (21,680 vs 34,248) against 27% for R0. This is the PHOTON target: the NVFP4 attention penalty persists on the BATCH-A engine. The first R0M-KV INT8 run exited during the struct decode fixture (a 60 s engine stall report at a verify window; log `results/r0mkv/bridge/raw/bench/KV-int8-prefill-run1-crash/engine.log`). The identical rerun completed and is the one tabulated. The stall is recorded and not explained.
### 4.3 Speculation with batching (`--spec 2`, BATCH-A NVFP4, 16K, own drafter)
| Sessions | CONV R0 | R0 now | R0M-KV |
|--:|--:|--:|--:|
| 1 | 470 | 466 | 520 |
| 2 | 612 | 606 | 806 |
R0M-KV gains +12% and +33% over R0 here. Both packs use the same old drafter, so this reflects the target's text and acceptance on the workload prompts, not a different drafter. Tokens per fixture differ between packs, so the figure is a workload rate, not a like-for-like kernel speed.
### 4.4 MTP depth (single stream, `basalt-bench` fixtures conv / struct / prose, NVFP4, tok/s with acceptance %)
| Pack (drafter) | spec 4 conv | spec 4 struct | spec 4 prose | spec 8 conv | spec 8 struct | spec 8 prose |
|---|---|---|---|---|---|---|
| R0 (old MTP) | 422 (72.7) | 530 (80.7) | 386 (64.2) | 418 (72.4) | 528 (76.0) | 385 (63.8) |
| R0M-KV (old MTP) | 561 (67.5) | 1,023 (96.1) | 424 (58.9) | 570 (65.1) | 1,206 (93.9) | 425 (58.0) |
| R0 + MTP1207 | 477 (70.8) | 686 (98.1) | 415 (61.8) | 459 (65.8) | 799 (95.1) | 406 (60.0) |
MTP1207 on the R0 target gains 13% (conv), 29% (struct) and 8% (prose) at spec 4 over the old MTP, which agrees with CONVERGENCE W1 (+10% to +19%). R0M-KV's own drafter reaches higher rates than R0 + MTP1207 on conv and struct, but that comparison mixes two target packs and fixture text that differs by pack; it does not show that the drafters rank that way. An MTP1207 drafter on the R0M-KV target was not built, so its acceptance gain on R0M-KV is unmeasured. Decision from FEAT-001 stands: no splice candidate until that gain is shown to be worth a build. The gain is plausible, since MTP1207 beats the old MTP on the R0 target.
### 4.5 Limits of the bridge
One run per arm, 2 bursts per level. BATCH-A with MTP1207 and the bounded drafter (`--mtp-window`) was not run on R0M-KV. The FP32 indexer is the engine default here. 128K was run at 1 and 2 sessions only. Free VRAM per cell is in each `vram-after.txt`; transient workspace and KV allocation lines are in each `server.stdout`.

## 5. Limitations
- No BF16 reference exists on esnixi, the gremlins or the HF cache, and none was downloaded. The gate is R0 against R0M-KV only.
- Coding noninferiority has n = 30 paired tasks. Excluding a -5 pp loss needs several times that.
- The repeats in the tool-call rule are deterministic reruns, not resamples.
- The TENSORFIRE harness `--check` path was not run (no HC path in the harness).
- DFlash2 was inspected by section hash only.
- The full-vocabulary subset has 973 positions and is indicative.
- Bridge arms are single boots; see 4.5.

## 6. Recommendation (no default changes)
1. Do not promote R0M-KV. It fails the frozen gate on mean dNLL and on the critical tool-call criterion, and the coding result is PROVISIONAL.
2. Keep R0M-KV as the preferred modernization candidate for performance work. Prefill is 1.34x to 1.58x R0's, batching and multi-context decode match R0 within noise (about 5 to 7% slower single stream), and isolation, rollback and retrieval pass.
3. The dNLL FAIL is largely scoring bias toward R0's own text. Before judging the pack again, rescore with a symmetric design or a BF16 reference when one exists. Do not relax the frozen gate to do it.
4. The tool-call regressions are the finding to act on. Read the 6 refusal cases in `results/r0mkv/gate/tasks` first; a larger paired tool-call set would settle whether the net effect is zero.
5. Feed the PHOTON work this baseline: on BATCH-A the NVFP4 prefill penalty is 37% for R0M-KV at 32K.
6. Delete the variant packs under `/var/lib/foxfire/packs-candidates/r0mkv-variants` (about 170 GB; esnixi root is 88% used) when the attribution is no longer needed. They were left in place.

## 7. Evidence integrity
Bridge GPU sessions `br-probe`, `br-r0`, `br-kv`, `br-prefill`, `br-mtp`, `br-rerun` ran under `flock -x /run/foxfire-gpu.lock` with the transient deadman. Each ended with `RESTORED-OK`: inkling2-rtx active, ExecStart identity `d1d79869788401f4`, `/v1/models` answering, 575 W. Logs: `results/r0mkv/bridge/sessions/`. File hashes: `results/r0mkv/bridge/manifest.sha256`.
