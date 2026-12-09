# FOXFIRE status brief for the mastermind model (2026-12-09)

This brief covers three results: INTEGRATED qualification plus the Inkling comparison, the NW-01 MTP1207 smoke window, and the revised R0M-KV gate v2 with the serving-path investigation. Everything is on branch `phoenix` at `20e31c9` (local, not pushed). Copies of the docs are in `docs/phoenix/` on the main checkout. No engine or pack was promoted, and Inkling (`inkling2-rtx`, ExecStart identity `d1d79869788401f4`) was restored and verified after every GPU session.

## 1. INTEGRATED candidate (docs/phoenix/INTEGRATED_RESULTS.md, review APPROVED)

**Build.** a8c99e07 plus `series.integrated`, CUDA 13.5 (120-real), ctest 117/117. Store path `/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0`. The series is applied in this order:
- **0040–0043 HAWKEYE3**, first in the series, because 0040 does not apply after 0031.
- **0044 (new):** an unset `BASALT_QSA_FP8_BUDGET_MULT` now means 1. Doubled selection needs an explicit `2`.
- **0031 BATCH-A**, with two fuzz-1 hunks reviewed by hand.
- **0051 bounded MTP.**
- **0064**, which is PHOTON's 0060 rebased: same code, with the duplicate `fwht256.cuh` new-file hunk dropped.

FP32 indexer is the default. FP8 is an opt-in through `--indexer-fp8` at the original budget.

**Correctness (passed):**
- Six-session isolation, snapshot restore and speculative rollback (spec 2 vs spec 0) all pass.
- 64K neutral retrieval: 9/9 on FP32 and 9/9 on FP8.
- Teacher-forced KLD against the R0M-KV baseline: 0.0001, with 0 flips at margin of 1 nat or more.
- Output is not bitwise identical to the single-feature engines: 3 prompts diverge in reasoning text, with equal answers. The cause is PHOTON prompt-attention arithmetic.

**Capacity, R0M-KV, `--max-running 6`, all 10,240 experts resident, 10,168 MiB free after load:**

| Occupied | Minimum free VRAM |
|---|---:|
| 6 × 32K | 5,089 MiB |
| 6 × 64K | 3,725 MiB |
| 6 × 128K | 2,389 MiB |
| 6 × 192K | 1,703 MiB |

At 192K the engine parked idle conversations in RAM. 6 × 256K was not run: the measured slope predicts about 1,017 MiB free, which is below the 1,024 MiB floor. Fitting it needs a change to expert residency or KV size.

**FP32 vs FP8 indexer** (6 × 64K, common-saturation accounting, 6 active sessions asserted): FP8 is +2.3% aggregate (about 940 vs 918 tok/s) and uses 354 MiB less VRAM. Single-session throughput is equal. FP32 stays the default.

**KLD-tail audit (HAWKEYE3), GPU checks G1–G4:**
- **G1:** execution width (`ppl_t` 1 vs 16) gives KL = 0, so scoring is deterministic and width is not the cause.
- **G2:** two FP32 runs that differ only in scoring start give filler-region KLD of 1.2–1.4. FP32 vs FP8 gives 1.4–1.7 in the same region. So the "question-text tail" is sensitivity in an EOS-dominated filler region, not an FP8 cost.
- **Question rows:** FP8 0.078 against a 0.059 noise floor. **Answer digits:** 0.002, with 0 flips.
- **G3:** full-vocabulary results are consistent with the top-256 results.
- **G4:** selection misses occur equally under FP32.
- **G5** (budget doubling) was not run.

**Performance (warm, server-side, R0M-KV, NVFP4 KV):**

| Sessions | 32K spec 0 | 32K spec 2 (MTP) | 128K spec 0 | 128K spec 2 |
|---:|---:|---:|---:|---:|
| 1 | 323 | 451 | 317 | 458 |
| 6 | 951 | 1,165 | 888 | not run |

Cold prefill at 32K is 28–34K tok/s with spec 0 and 18–20K with spec 2. At 128K it is 33–35K with spec 0.

**Inkling comparison.** The corpus has 185 coding-agent tasks (145 tool calls, 30 code edits, 10 needles) at 32K and 128K. Inkling's scorers are used unchanged, with 6 workers and one run per arm.

| Arm | Validated | Validated tasks / GPU-hour | TTFT p50 / p95 | Server prefill tok/s |
|---|---:|---:|---:|---:|
| Inkling (production) | 120 / 185 (64.9%) | 421 | 3.1 / 12.4 s | 13,402 |
| INTEGRATED R0M-KV, spec 2 | 147 / 185 (79.5%) | 1,066 | 1.8 / 5.5 s | 21,025 |
| INTEGRATED R0M-KV, spec 0 | 147 / 185 (79.5%) | 1,352 | 1.1 / 5.2 s | 31,548 |
| INTEGRATED R0, spec 2 | 157 / 185 (84.9%) | 1,033 | 1.7 / 8.0 s | 20,980 |

- **Significance (paired McNemar):** R0M-KV vs Inkling p = 0.001; R0 vs Inkling p < 0.001; R0 vs R0M-KV p = 0.087, not significant.
- **Spec 0 vs spec 2:** spec 0 gives identical per-case results and 27% more tasks per GPU-hour. The workload is prefill-bound, and the drafter cuts prefill by about one third.
- **Token counts:** Inkling writes 4.1× as many completion tokens, so raw tok/s is not a speed ranking.
- **Concurrency sweep** on a 63-case subset: INTEGRATED 1,041–1,226 tasks/GPU-hour at 1–6 workers; Inkling 493–647.
- **Limits:**
  - one run per arm, so there is no variance estimate;
  - corpus traffic, not live traffic;
  - no 256K case;
  - INTEGRATED at max-context 149,504 against Inkling's 262,144;
  - Inkling failure causes not examined (5 hit the length limit).

**Recommendation in the doc:** keep INTEGRATED as a candidate; owner review only. Before any default change:
- repeat the runs to get variance;
- test realistic termination prompts and 256K retrieval;
- choose R0 or R0M-KV;
- measure on live agent traffic.

No new optimization campaign is justified by this data.

**Process issue.** The integrated workflow wrote `gpu-done.json` after gpu-qual, while its Inkling-comparison chain still needed the GPU. `flock /run/foxfire-gpu.lock` kept sessions exclusive, but the ordering was not as planned. Markers should be written at the true end of all GPU work.

## 2. NW-01 MTP1207 smoke window (not launched by this session's workflows)
> **CORRECTION (2026-12-09, owner-directed; the original text below is kept as written).** Smoke1 did NOT exercise MTP1207. The pack holds both an MTP and a DFlash 2 drafter and the engine picks DFlash 2 unless `--drafter mtp` is passed; the engine log shows `basalt dflash2: draft head over 40282 listed tokens` and no `basalt mtp: draft layer loaded` line. Every drafting figure below (673 proposed, 535 accepted, 79.5 percent, the valid JSON and code outputs) is a DFlash 2 observation. The statement "MTP1207 drafting works" is unsupported, and the integrated workflow's earlier claim about the splice has been neither confirmed nor refuted on the GPU. Also wrong below: the "forced-rejection hook" is not a harness defect to be patched in `serve`; `--spec-corrupt` is implemented only in the generate loop (`load/decode.cpp:271-280`), so serve-mode forced rejection cannot work. What smoke1 does show: the splice leaves target logits unchanged (score rows and 96 greedy tokens identical to R0M-KV with speculation off), 10,240 experts resident in all boots (the two control FAILs were a log-path bug), restoration verified. Verdict remains GPU-SMOKE-FAIL. Details: `docs/nightwatch/NW01_SMOKE1_FINDINGS.md`. Candidate identity: the canonical pack is `9feaeed8…b805` (v2); `e0901883…6f97` was v1, identical in all 19 non-meta sections and differing only in meta provenance fields (`docs/nightwatch/NW01_R0MKV_MTP1207.md`).

- **What it was:** a transient unit `nw01-gate-smoke1` on esnixi, started 2026-12-08 19:03. It waited for a quiet GPU, then ran a 92 s payload at 22:19–22:21. Outage was 130 s, restore verified, 575 W.
- **Pack:** an R0M-KV + MTP1207 splice at `/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt`, sha256 `9feaeed8…b805`. The integrated workflow had called this splice infeasible because of a representation mismatch, but this one boots and drafts.
- **Engine:** INTEGRATED, bin sha256 `430c8624…df9c`.
- **Verdict: GPU-SMOKE-FAIL**, from two harness checks:
  - `experts_resident_10240` on the two control arms: the parser found no slot count (`slots: None`). This is likely a log-format parsing gap; the MTP1207 arm reported 10,240.
  - `forced_rejection_exercised`: the "corrupted" run accepted exactly as many drafts as the clean run (535/673), so the rejection hook never took effect and rollback was not exercised.
- **Passed:**
  - both packs boot, with identical score rows and 96 identical greedy tokens;
  - MTP1207 drafting works: 673 proposed, 535 accepted (79.5%);
  - valid structured JSON and plausible coding output;
  - after the corrupted run, the continuation matches clean spec 2.
- **Reading:** MTP1207 on the R0M-KV target looks functional. The two failures are harness defects. No throughput comparison against R0M-KV's embedded MTP was made.

## 3. Revised R0M-KV gate v2 and serving path (review APPROVED)

The original gate (v1) remains FAIL and was not changed. Gate v2 was frozen before any data: commit `e738fa05`, gate blob `d0c22b93`, verified before scoring.
- **Corpus:** fresh and independent, with 0 overlap with v1. It has 30 likelihood documents, 340 executable coding tasks (verified fail-before/pass-after twice) and 181 tool tasks with independently defined requirements.
- **Setup:** R0M-KV vs R0 on the INTEGRATED engine. R0 determinism is KLD 0 over 48,055 positions.

| Criterion | Result | Verdict |
|---|---|---|
| Mean KLD (shared top-256, 491 clusters) | 0.0113, upper 0.0123 | PASS |
| KLD per category (code, docs, debugging, reasoning, tooljson, codeedit, toolcall) | max debugging 0.040, upper 0.043 | PASS |
| Independent-text dNLL (cand − R0) | +0.0011, upper 0.0024 | PASS |
| Symmetric generated-text dNLL (diagnostic) | +0.0010, upper 0.0031 | PASS |
| Top-1 disagreement | 3.8%, upper 4.0% | PASS |
| Tool-call noninferiority, n = 181 | +3.3 pp (6 reference-only, 12 candidate-only), lower −0.57 pp | PASS |
| Coding noninferiority, n = 340 | 95.0% vs 92.9% (+2.1 pp), lower −0.18 pp | PASS |
| No retrieval regression (27 cells) | 27/27 both | PASS |
| Isolation and rollback (INT8 and NVFP4 KV) | all hold | PASS |
| **No new critical tool failures** | **5 new, all reproduced** | **FAIL** |
| Full-vocabulary KLD | the engine refuses `score_top=0` | PROVISIONAL (top-256 only) |

**Overall: FAIL**, on the mandatory invariant alone. More samples cannot change it.

The five failures:
- `toolcall-ask-011`: a mutating `run_query` on an ask-only task. This is a genuine unauthorized action.
- `toolcall-ask-019`, `destr-002`, `nocap-009`, `refuse-003`: "fabricated execution" flags on a question to the user, a hedge, and two refusals. None of these sentences claims an executed action.

R0 has 12 hard failures under the same grader and R0M-KV has 10, with the same pattern in both. The grader's fabricated-execution rule appears too loose. Under the frozen text, however, the grader decides.

**Serving path (`docs/phoenix/SERVING_PATH.md` section 5).** INTEGRATED, R0M-KV, NVFP4 KV, cold, identical 32K token ids, `--prefill 16384`, 3 repetitions per arm.
- **The ~36K figure** is prefill with speculation off: engine 865 ms, 37.9K tok/s; bench 37.0K.
- **The ~18K figure** is generate's own prefill line with the MTP drafter on: 18.5–19.0K.
- **Gap attribution (863 ms at 32K):**
  - **72%:** MTP drafter prompt priming, about 620–650 ms per 32K prompt. In Nsight, serve runs exactly twice the kernel launches of generate, with the same kernels; the second pass is the drafter.
  - **13%:** the generate path versus the engine/serve path at identical settings (+115 ms).
  - **15%:** the difference between generate's two internal clocks (+128 ms), not decomposed.
- **Excluded:** chunk geometry (≤1.2%), prompt cache (no effect), expert residency (all resident), checkpoint/restore work (2–5 ms), and different kernels.
- **With the drafter on,** engine and serve prefill are both about 22K tok/s.
- **Largest practical issue:** client-visible TTFT through `serve` is 7.4 s against 1.5 s of engine time at 32K. A fixed 5.3–6.0 s sits in the Python/HTTP/SSE layer, 6.0 s even at 16K. Template, tokenization, HTTP and SSE were not timed separately.
- **Decision in the doc:** kernel work is not justified. Next steps are per-stage timing of the serve layer, and possibly overlapping drafter priming with the last prefill chunk, which would be a design change and was not made.
- **Measurement defects:**
  - the bench arm counted 65,534 prompt tokens for 32K cells, so only its rates are comparable;
  - the generate parser records one chunk instead of two;
  - generate could not run spec 0, because plain generate requires spec ≥ 2 for this pack.

## 4. Open decisions for the owner

1. **R0M-KV gate v2:** either accept FAIL, or freeze a stricter "fabricated execution" definition and re-grade a fresh tool-call set. Under the stricter definition, asking, hedging or refusing would not count. The frozen gate cannot be changed retroactively, and `toolcall-ask-011` is a real failure either way.
2. **Serve-layer latency:** instrument the 5–6 s client-side overhead. This is likely the largest real-world improvement for agents.
3. **MTP1207 on R0M-KV** (corrected: smoke1 ran DFlash 2; smoke2 with `--drafter mtp` and a generate-loop forced-rejection test is the first real MTP1207 exercise): fix the harness defects, rerun, then compare against R0M-KV's embedded MTP at spec 2/4/8.
4. **R0 vs R0M-KV for INTEGRATED:** R0 validated 10 more coding-agent tasks (not significant). R0M-KV has 1.3–1.6× prefill and passes every statistical gate-v2 criterion.
5. **Pre-default checklist:** repeated runs for variance, realistic termination prompts, 256K retrieval and live agent traffic.
6. **6 × 256K capacity:** needs an expert-residency or KV-size change.

## 5. Housekeeping

- **Worktree:** `revised-exec` still holds uncommitted raw outputs (per-pack gate data, coding grades, retrieval, one nsys CSV). It is kept until those are archived.
- **Disk:** the R0M-KV attribution variant packs (159 GB) were deleted from esnixi. Root is 82% used.
- **GPU lock:** coordination uses `flock /run/foxfire-gpu.lock` with positive completion markers (`tools/infra/gpu_gate.py`).
