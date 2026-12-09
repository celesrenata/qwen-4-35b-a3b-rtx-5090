# FOXFIRE INTEGRATED candidate results
Date of measurements: 2026-12-08. Hardware: one RTX 5090 on esnixi, CUDA 13.5, power limit 575 W (unchanged). Branch `integrated`, from phoenix 2da7470. Inkling (`inkling2-rtx`) was stopped only inside GPU sessions and verified restored after every one (identity d1d79869788401f4, /v1/models OK, 575 W). R0, R0D and R0M-KV packs were not modified. Nothing was pushed.
Status: candidate. INTEGRATED and R0M-KV are **not** made the production default, and Inkling is **not** replaced. That is an owner decision, taken after this document.
Source notes (kept outside git under `.agents/tasks/foxfire-integrated/`): `build.md`, `kld-audit.md`, `gpu-qual.md`, `inkling-compare.md`. Raw evidence is gitignored (`raw/`) and covered by SHA-256 manifests: `raw/gpu-qual/manifest.sha256` (674 files), `raw/kld-audit/manifest.sha256` (183 files), `raw/inkling-compare/manifest.sha256` (134 files; `analysis.json` sha256 319903c8cd80c8edb9a9ea01892ee5e33b51528c377535a9d27ef4243bb7d9c8).

## 1. Build identity and patch composition
- Source `a8c99e072946458da9744423202cb2d3795cefa9` plus `patches/basalt/series.integrated`. Flake attrs `basalt-integrated`, `basalt-integrated-cpu-tests`. CUDA 13.5, `mkCandidate` (sm_120 real), built on gremlin-4 (745.8 s, 431 ninja steps).
- Engine: `/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0`, `bin/basalt` sha256 `430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c`, narHash `sha256-9IIuV7gHoDLxrrnSxf8WHD0KlqUHXHJv1rOxgp8JiWE=`. The esnixi copy verifies (`nix-store --verify-path` rc 0, same binary hash).
- CPU tests: ctest 117/117 passed (926 s on gremlin-2), same exclusions as HAWKEYE3 (`platform_cpu_test|model_layering|pdl_order`). No GPU test is in ctest; GPU behaviour is covered in sections 2 to 6.
- Series order: 0004; 0020-0023 (U7); 0040, 0041, 0042, 0043 (HAWKEYE/HAWKEYE3); **0044 (new)**; 0031 (BATCH-A); 0051 (bounded MTP); **0064 (new, PHOTON 0060 re-based)**.

| Patch | Role | Composition note |
|---|---|---|
| 0040-0043 | HAWKEYE3: FP8 indexer, watch instrumentation, selection width | First in the series, because 0040 does not apply after 0031 (`qsa_dec_fused_body.inc`). |
| 0044 (new) | `BASALT_QSA_FP8_BUDGET_MULT` unset now means 1 (pack budget); `2` is an explicit opt-in; other values abort; no effect without `--indexer-fp8` | Implements the owner's "do not enable doubled selection by default". |
| 0031 | BATCH-A | Applies after 0040-0043 with two fuzz-1 hunks (`batch_sessions.cpp`, `qsa_dec_fused_body.inc`), both reviewed by hand and both lines kept. |
| 0051 | Bounded MTP (`--mtp-window N`, 0 = unbounded) | One offset-32 hunk in `decode/layer.cpp`. |
| 0064 (new) | PHOTON prompt attention (0060 re-based) | 0031 already creates `fwht256.cuh`, so the new-file hunk is dropped and the file's two comment lines edited; code unchanged. |

All hunks applied with GNU patch 2.8.1 on a fresh a8c99e07 tree; no rejects, no `.orig`. Full log: `apply-gnu-offsets.log`.
- Defaults: FP32 indexer unless `--indexer-fp8`. With `--indexer-fp8` the decode/verify selection budget is the pack's 2,048 cells (width 2051). Confirmed on the built engine: width 2051 in all 16 KLD-tail watch runs.
- **MTP1207 pack: not built.** The section tool assumes R0's layout; R0M-KV stores MTP as an int8 `mtp/dense` with its own index and E4M3 `hc_fp8`. Splicing only MTP1207 experts would pair newer experts with older dense and hyper-connection rows. INTEGRATED therefore uses R0M-KV's own MTP drafter. A correct pack needs converter work that does not exist yet.

## 2. Correctness (gpu-qual cell a)
- Six-session isolation (6 distinct canaries, 400 new tokens, spec 2 and spec 0): own canary only, output equals solo. PASS. Six simultaneously active sessions is not asserted for this short run (the `live |` lines were not captured).
- Snapshot restore (25K-token prompt twice, second from checkpoint), speculative rollback (spec 2 vs spec 0; solo, six-way, snapshot): identical. PASS.
- 64K neutral retrieval, 3 depths x 3 seeds: FP32 9/9, FP8 (pack budget) 9/9, 0 refusals, 0 wrong digits.
- Teacher-forced KLD, INTEGRATED vs the R0M-KV baseline (157 streams, 44,950 positions): mean 0.00010 [0, 0.00032], dNLL 0.00001, top-1 disagreement 0.020% [0, 0.07%], 0 flips with margin >= 1 nat, 0 |dNLL| >= 3, per-category KLD <= 0.0002. Threshold 0.04: PASS with a large margin.
- **Not bitwise identical to the single-feature engines.** Against the R0M-KV baseline, HAWKEYE3, BATCH-A and mtpwin engines, greedy prompts 1-4 are identical. Prompts 5, 6 and the long snapshot prompt diverge in the reasoning text (character 4 or 40) with equal final answers. The four older engines agree with each other, so the difference comes from INTEGRATED-only code (the PHOTON prompt attention is not bitwise with the old path).

## 3. Capacity (gpu-qual cell b)
`--max-running 6`, max-context 264,192, spec 0, 10240/10240 experts resident, 10,168 MiB free after load, elastic KV pool. Six different prompts per level, decoding together.

| level | occupied cells | min free VRAM | peak used | experts resident |
|---|---|---|---|---|
| 6 x 32K | 193,496 | 5,089 MiB | 27,082 | 10240/10240 |
| 6 x 64K | 388,393 | 3,725 | 28,446 | 10240/10240 |
| 6 x 128K | 785,115 | 2,389 | 29,782 | 10240/10240 |
| 6 x 192K | 1,179,018 | 1,703 | 30,468 | 10240/10240 |

All sessions answered at every level. At 192K the engine moved idle conversations from VRAM to RAM while others prefilled, so that level is not six conversations resident in VRAM at once. **Six simultaneous 256K sessions were not run.** The measured slope (0.00174 MiB per occupied cell, 128K to 192K) predicts about 1,017 MiB free at 6 x 256K, below the 1,024 MiB floor and the 1,536 MiB headroom rule. With all experts resident this card does not fit it.

## 4. FP32 and FP8 indexer
Six agents, 64K occupied, common-saturation accounting (window = max decode start to min decode end; 6 active sessions asserted; overlap 0.85-0.88; warm bursts so no prefill in the window). Order A1, B1, B2, A2.

| arm | 6-session aggregate tok/s (warm bursts) | per-session server tok/s | 1 session tok/s | min free VRAM |
|---|---|---|---|---|
| FP32 | 912, 918, 915, 923 | 148-157 | 308-321 | 4,085 MiB |
| FP8 | 935, 940, 936, 943 | 153-161 | 313-324 | 4,439 MiB |

FP8 is +2.3% aggregate with 354 MiB less VRAM at 6 x 64K; single session is equal within noise. Cold burst numbers (547-648) include overlapping prefill and are not comparable. Retrieval: 9/9 for both arms at 64K (section 2); HAWKEYE3 earlier had 27/27 at 64K to 256K.
Decision (owner): FP32 stays the default; `--indexer-fp8` is an explicit opt-in at the original budget; `BASALT_QSA_FP8_BUDGET_MULT=2` was not run (G5 skipped by constraint). The throughput gain is small.

## 5. KLD-tail audit
Existing HAWKEYE3 evidence first (CPU, 18 cases x arms A/A2/B/C, 2,484 rows), then targeted GPU checks on the integrated engine (4 cases: c64k/c128k x d10/d90, seed 1).
- **Not a position-alignment artifact.** Rows and targets are identical across arms; A equals A2 bit for bit. The six answer rows carry the expected digits in 18/18.
- **The HAWKEYE3 "question-text" window was mostly not the question.** It held 63 rows (the doc said 64); only the last 35 are question and template. The first 28 rows (end of the filler code block and fixed text up to "Question:") carry 93% of the window KLD sum.

| Region (offline audit, arm B) | rows | mean / median / max KLD | share of window KLD |
|---|---|---|---|
| F1 filler tail | 234 | 1.20 / 0.40 / 14.5 | 44% |
| F2 fixed text to "Question:" | 270 | 1.13 / 0.23 / 13.7 | 48% |
| Q question and template | 630 | 0.075 / 0.005 / 2.5 | 7% |
| ANS answer digits | 108 | 0.0008 / 0.0003 / 0.013 | n/a |

- The FP32 reference is degenerate in F rows: mean 0.56 / 0.42 of its mass on token 248044 (taken as `<|endoftext|>`, not checked against the pack). KL between B and C (budget doubling only) is 0.569 against 0.557 for FP32 to FP8. Top-256 truncation leaves under 0.9 shared mass on 40% of window rows, which carry 78 to 83% of the KLD.
- GPU checks on the integrated engine (`raw/gpu-qual/kldtail-analysis.json`):

| check | result |
|---|---|
| G1 execution width, A `ppl_t=1` vs `ppl_t=16` | KL exactly 0 in every region (bit-identical scores). Width is not the cause; scoring is deterministic. |
| G2 scoring start, A `score=p-64` vs `p-128` (no quantization) | F1 1.43, F2 1.17, Q 0.059, ANS 0.0006. FP8: F1 1.22, F2 1.42, Q 0.045, ANS 0.005. |
| KL(A to B) FP32 vs FP8, score=p-64 | F1 1.37, F2 1.66, Q 0.078, ANS 0.0020 (0 flips) |
| G3 full vocabulary (no top-256) | F1 1.97, F2 2.46, Q 0.081, ANS 0.0021. Reference EOS mass F1 0.59, F2 0.40, Q 0.07. |
| G4 needle-block membership vs KLD (276 rows) | Rows where a layer missed the needle block: FP32 132 rows, mean KLD 1.84; FP8 129 rows, 1.86. Occurs equally under FP32 and in the same F region, so it does not isolate FP8. |
| G5 budget doubling | not run |

Reading: the F-region KLD is as large between two FP32 runs that differ only in where teacher forcing starts (1.2 to 1.4) as between FP32 and FP8 (1.4 to 1.7). The tail is mainly sensitivity of a degenerate, EOS-dominated region to state and position, not an FP8 cost. Question rows show a small FP8 effect (0.078 vs a 0.059 noise floor); answer digits 0.002 with no flips. The HAWKEYE3 headline "question-text mean 0.5 to 0.6" should not be quoted as an FP8 fidelity cost; quote the region-split numbers. This does not make FP8 equivalent to FP32, which is why it stays opt-in.
Not done: realistic code and tool-call termination prompts, 256K KLD, whether the first 28 teacher-forced rows after a long prefill are themselves unreliable beyond the G2 evidence.

## 6. Performance (gpu-qual cell d)
Server numbers, warm bursts, 768 new tokens max, decode-only synthetic prompts, spec 2 = bounded MTP.
Cold prefill (server `pp=` tok/s): 32K 28,455 and 34,130 (spec 0), 17,853 and 20,413 (spec 2); 128K 33,118 and 35,296 (spec 0), 28,291 and 29,388 (spec 2).

| sessions | 32K spec 0 | 32K spec 2 | 128K spec 0 | 128K spec 2 |
|---|---|---|---|---|
| 1 | 323 | 451 | 317 | 458 |
| 2 | 460 | 636 | 441 | 638 |
| 4 | 686 | 964 | 658 | not run |
| 6 | 951 | 1,165 | 888 | not run |

Aggregate tok/s in the saturation window. MTP acceptance 80 to 82%, 1.7 to 2.0 tokens per window. On decode-only prompts spec 2 beat spec 0 at every count up to 6 (1,165 vs 951). The coding-agent workload in section 7 reverses this (it is prefill-bound, and the drafter lowers prefill throughput by about a third). 128K at 6 sessions ran with 2,055 MiB minimum free. Not run: MTP1207 at spec 4/8, DFlash2.

## 7. Inkling comparison (coding-agent corpus)
Full detail in `inkling-compare.md`. 185 cases (151 at 32K, 34 at 128K; toolcall 145, codeedit 30, needle 10), unchanged Inkling scorers, a task validates only if every item scores 1.0, 6 workers, one run per arm. Prompts are rendered with each model's own tokenizer (mean 53,111 vs 52,775 tokens). INTEGRATED ran at `--max-context 149504`, Inkling at its production 262,144. No failures or timeouts in any pass.

| arm | validated | rate (95% CI) | wall s | validated tasks / GPU-hour | TTFT p50 / p95 s | server prefill tok/s | completion tokens | min free VRAM MiB |
|---|---|---|---|---|---|---|---|---|
| Inkling | 120 / 185 | 64.9% (57.8-71.4) | 1,026 | 421 | 3.1 / 12.4 | 13,402 | 296,095 | 4,716 |
| INTEGRATED R0M-KV, spec 2 | 147 / 185 | 79.5% (73.1-84.7) | 496 | 1,066 | 1.8 / 5.5 | 21,025 | 71,896 | 2,077 |
| INTEGRATED R0M-KV, spec 0 | 147 / 185 | 79.5% (73.1-84.7) | 391 | 1,352 | 1.1 / 5.2 | 31,548 | 71,896 | 2,805 |
| INTEGRATED R0, spec 2 | 157 / 185 | 84.9% (79.0-89.3) | 547 | 1,033 | 1.7 / 8.0 | 20,980 | 70,027 | 2,228 |

- Paired exact McNemar: R0M-KV spec 2 vs Inkling 46 vs 19 discordant, p = 0.001; R0 vs Inkling 48 vs 11, p < 0.001; R0 vs R0M-KV 19 vs 9, p = 0.087 (not significant). Spec 0 and spec 2 give identical per-case results.
- Decode and whole-request tok/s are not a model speed ranking because Inkling writes 4.1 times as many tokens. Compare tasks per GPU-hour and rate.
- Concurrency sweep on a 63-case subset (1, 2, 4, 6 workers): INTEGRATED 1,041 to 1,226 validated tasks/GPU-hour at every level; Inkling 493, 645, 647 and 543 (the 6-worker value is a separate rerun, 47/63).
- INTEGRATED leaves 2.1 to 2.8 GiB free at 6 workers; Inkling 4.7 GiB.
- Limits: one run per arm, no INTEGRATED variance estimate; corpus rather than live traffic; no 256K case; Inkling failure causes not examined (5 hit the length limit); spec 0 measured only at L6-full; FP8 indexer, DFlash2 and MTP1207 not in this comparison.

## 8. Recommendation
1. **Keep INTEGRATED as a candidate; do not make it or R0M-KV the production default, and do not replace Inkling.** The decision is the owner's. On the measured coding-agent corpus, INTEGRATED validated more tasks (79.5 to 84.9% vs 64.9%) and 2.5 to 3.2 times as many per GPU-hour as Inkling, with no failures. That is evidence for an owner review, not a switch.
2. If INTEGRATED is trialed for coding agents, use `--spec 0` for prefill-heavy traffic (27% more tasks per GPU-hour than spec 2 at identical outputs) and keep FP32 as the indexer. `--indexer-fp8` stays an opt-in worth +2% throughput and 354 MiB; do not enable doubled selection.
3. Plan for 6 x 192K at most with all experts resident. 6 x 256K does not fit with the required headroom; it needs a change in experts residency or KV size, not a flag.
4. Do not quote the HAWKEYE3 question-text KLD as an FP8 cost; use the region split in section 5.
5. Before any default change: repeat the INTEGRATED passes to get run variance, test realistic termination prompts and 256K retrieval, and decide on R0 versus R0M-KV (R0 validated 10 more cases, not significant). No new optimization campaign is justified by this data; the next measurement is on live agent traffic.

## 9. Process notes
- **GPU-done marker ordering.** `gpu-done.json` (R0M-KV gate) was written after the gpu-qual sessions only, while the Inkling comparison chain still needed the GPU. `flock /run/foxfire-gpu.lock` kept every session exclusive and Inkling was restored after each, but the ordering was not as planned. Recommendation: write the marker at the true end of all GPU work, not after the first consumer finishes.
- The `inkcmp` drivers and a Q7 command edit exist in the worktree but are not part of this document's commit.

## 10. Not done
6 x 256K sessions; MTP1207 pack; DFlash2 drafter; spec 4/8; G5 budget doubling; realistic termination prompts; 256K KLD; repeated Inkling-comparison runs; any push.
