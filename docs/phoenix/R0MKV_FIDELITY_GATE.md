# R0M-KV prospective fidelity gate (frozen)

Status: **frozen before any new corpus evaluation.** This file is committed alone, before any evaluation script output exists. Its git blob hash (`git rev-parse <commit>:docs/phoenix/R0MKV_FIDELITY_GATE.md`) and sha256 are recorded in the task evidence and in the qualification document. Any later change to a threshold or protocol rule requires a new commit that states the change and invalidates verdicts produced under the old text.

Candidate: R0M-KV (community pack K, `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` @ `3d7ac37200e3fd38219cca163f1fd4c3261b807d`, sha256 `713ac2fb...646c`) on the FOXFIRE engine. Reference: R0 (`6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`), same engine, same KV mode, same token ids. R0 and R0D are immutable and are only read.

R0M-KV is approved as the preferred modernization candidate, not yet the default inference pack. This gate decides whether the fidelity evidence supports promotion. It does not set the default.

## 1. Thresholds (from the directive, section 2, verbatim)

- Mean shared-top-256 KLD: <= 0.04, preferred <= 0.02.
- Mean delta NLL: <= 0.01 nats, preferred <= 0.005.
- Mean KLD per workload category: <= 0.06.
- Top-1 disagreement: <= 10%, with margin analysis.
- No critical tool-call regressions.
- No retrieval regressions on the qualification suite.
- No isolation or rollback failures.
- Coding-task noninferiority within 5 percentage points.

Also from the directive: report paired confidence intervals and retain a provisional verdict if sample size is insufficient. Investigate high-confidence top-1 flips with reference margins >= 1 nat and extreme delta-NLL positions. Record covered probability mass. Use full-vocabulary scoring on a representative subset if practical. Do not require bitwise identical greedy continuations across different model representations.

Definitions used by the thresholds:

- **KLD** per position: KL(P_ref || P_cand) over the token ids present in both runs' top-256 logprob lists, each distribution renormalised on that shared set (the method of `results/afterburner/modern-pack/scripts/compare.py`). "Mean KLD" is the mean over scored positions.
- **delta NLL** per position: NLL_cand(teacher token) - NLL_ref(teacher token), in nats, from the full-vocabulary logprob of the forced token. Mean delta NLL is the signed mean. The threshold applies to the signed mean.
- **Top-1 disagreement**: fraction of positions where argmax of the candidate differs from argmax of the reference.
- **Workload category**: the categories of the recovered corpus: `toolcall`, `codeedit`, `needle` (retrieval), plus the secondary repo-text streams `prose` and `python`. The category threshold applies to every category with at least 1,000 scored positions. Smaller categories are reported and are PROVISIONAL.
- **Critical tool-call regression**: a tool-call case that R0 passes and R0M-KV fails (wrong tool, malformed or unparsable call, wrong required argument), judged by the corpus scorer. Any such case is investigated; the gate fails if two independent repeats of the case on R0M-KV both fail while R0 passes both, or if the net pass-rate difference interval (section 4) excludes zero on the negative side.
- **Retrieval regression**: a retrieval cell that R0 passes and R0M-KV fails on both of two repeats.
- **Isolation failure**: any cross-request or cross-slot contamination in the concurrent-request check (section 8). **Rollback failure**: any mismatch after speculative rollback or snapshot restore (section 8).
- **Coding noninferiority**: pass rate of R0M-KV minus pass rate of R0 on the same code-edit cases; noninferior if the lower bound of the 95% paired interval is >= -5 percentage points.

## 2. Corpora

1. **Primary: the recovered corpus, Qwen4 rendering.** Branch `ascension-c-corpus` @ `00ed812`, rendering manifest `results/phoenix/ascension-c/corpus/qwen4-corpus-manifest.json` sha256 `708865c8e66d61aaa42414053a148e91628881a77bf6fb96cb0b47d4e3720c08`. 185 prompts (toolcall 145, codeedit 30, needle 10) rendered with the Qwen4 tokenizer and chat template, graded by the original scorers. The S1-20A (151 prompts, 32K group) and S1-20B (34 prompts, 128K group) plans define the two context groups. **183 of 185 cases are paired** with their Inkling originals by `semantic_key`; `toolcall-32-021` and `toolcall-32-093` are unpaired and are reported but excluded from any Inkling-paired statement. Both R0 and R0M-KV are run on all 185 for the within-Qwen comparison.
2. **Secondary: repo-text streams.** The six streams of the AFTERBURNER fidelity run (3 prose from repo docs, 3 Python from repo tools, 2,046 scored positions each) are re-run unchanged so that the new numbers are comparable to the AFTERBURNER section 6 numbers. These streams are never the sole basis of a PASS.
3. **Representative coding-agent workloads and tool calls.** The toolcall and codeedit categories of corpus 1, plus the S1-19 firebreak workloads where a runner exists.
4. **Retrieval at 64K, 128K and 256K.** Passkey/needle cells at depths 10%, 50% and 90%, three distinct needles per cell, on both packs, two repeats. The 32K and 128K needle cases of corpus 1 are part of the qualification suite.

Teacher-forced scoring: both packs score the same token ids (the reference's rendered prompt plus a fixed continuation). The continuation for each corpus prompt is the corpus oracle answer rendered with the chat template where one exists, otherwise the first 512 tokens of R0's greedy answer, fixed once and reused for both packs. Prompt positions are scored for the repo-text streams only.

## 3. Sample size and what counts as insufficient

The verdict for each mean-based threshold uses the 95% confidence interval from section 4.

- **PASS** for a threshold: the entire interval of the statistic lies on the passing side of the threshold.
- **FAIL**: the point estimate fails, or the entire interval lies on the failing side.
- **PROVISIONAL**: the point estimate passes but the interval contains the threshold. Equivalently, the CI half-width on mean KLD and on mean delta NLL must exclude the threshold, otherwise the verdict is PROVISIONAL.
- A category with fewer than 1,000 scored positions, or fewer than 20 paired task cases for a pass-rate comparison, is PROVISIONAL regardless of its interval.
- The "preferred" levels (KLD 0.02, delta NLL 0.005) are reported as a separate column with the same rule. They do not change the PASS/FAIL verdict.
- The overall verdict is PASS only if every threshold is PASS. It is FAIL if any is FAIL. Otherwise it is PROVISIONAL, and the report lists which thresholds need more samples and how many.

Planned minimum: all 185 corpus cases with at least 512 teacher-forced positions each, plus the six repo-text streams. If the corpus yields fewer than 1,000 positions in a category, that is stated and the category stays PROVISIONAL.

## 4. Paired confidence intervals

- **Per-position statistics (KLD, delta NLL, top-1 disagreement):** paired bootstrap over positions, **clustered by stream/task** (resample whole streams or tasks with replacement, keep their positions together), **10,000 resamples**, **fixed seed** (recorded in the script and the result), **95%** percentile interval. Same resampled clusters for both packs by construction because the statistic is a per-position paired difference or per-position divergence.
- **Per-category means:** same procedure within each category.
- **Pass-rate differences (coding, tool calls, retrieval):** paired Newcombe (Wilson-score) interval for the difference of two paired proportions, with the exact McNemar test (two-sided binomial on discordant pairs) reported alongside. For fewer than 10 discordant pairs only the exact McNemar interval is quoted.
- Intervals, point estimates, n positions, n clusters and the seed are written to the result JSON and to the verdict file.

## 5. Margin analysis, extremes, covered mass

- **Top-1 flips by reference margin.** For each top-1 disagreement, the reference margin is logprob(top-1) - logprob(top-2) in the reference run. Report flip counts and rates in buckets [0,0.1), [0.1,0.25), [0.25,0.5), [0.5,1), [1,2), >=2 nats, and the fraction of all positions in each bucket. **List every flip with margin >= 1 nat** (position, stream/task, reference token, candidate token, margin, candidate logprob of the reference top-1).
- **Extreme delta NLL.** List the top 20 positions by |delta NLL| and all positions with |delta NLL| >= 3 nats, with the same identifiers and context text.
- **Covered probability mass.** Per position, covered mass = min(za, zb), where za and zb are the total probability mass of the top-256 sets of the two runs. Report mean and 5th percentile, overall and per category. Positions with covered mass below 0.9 are listed by count and excluded from nothing; they are flagged.
- **Full-vocabulary subset.** A representative subset of at least 200 positions per category with at least 1,000 total (stratified by category and by reference margin bucket, fixed seed), scored with full-vocabulary logprobs where the engine can return them. Report full-vocab KLD against the top-256 shared-set estimate for the same positions, and the gap. If the engine cannot return full-vocabulary logprobs, state that and use the highest top-k supported, marked PROVISIONAL.

## 6. Reference set

- **R0 is the primary reference.** All thresholds are evaluated against R0.
- **BF16 reference** where a runner exists: report R0 vs BF16 and R0M-KV vs BF16 on the same positions for context. If no runner is available within the GPU window, the BF16 comparison is recorded as not done, with the reason. It does not affect the verdict.
- R0 determinism is re-measured in the same session (R0 against R0 must give KLD 0 and zero disagreement). A nonzero result invalidates the session.
- The U (upstream GPTQ) pack, if run, is context only.

## 7. Greedy continuations

Greedy continuations are **not required to be bitwise identical** across different model representations. Identical-continuation counts are reported (AFTERBURNER: 11 of 14) as descriptive data and are not a gate criterion. Task correctness is judged by the corpus scorers.

## 8. Isolation and rollback checks

Run on R0M-KV with the FOXFIRE engine:

- **Isolation:** N >= 4 concurrent distinct requests with distinct canary strings; every response must reference only its own canary and match its solo-run answer on the scorer, for both INT8 and NVFP4 KV.
- **Rollback:** speculative decode (MTP) with forced draft rejection, and snapshot save/restore, followed by a continuation compared with a non-speculative run of the same tokens at the logprob level (KLD between runs <= the R0 determinism floor plus the numerical tolerance documented in the report).
- Any crash, hang, contaminated answer or divergence beyond tolerance is a failure.

## 9. Operational rules

- GPU runs under `flock /run/foxfire-gpu.lock` on esnixi, after the CONVERGENCE GPU-done marker exists, with `inkling2-rtx` stopped and then restored (`systemctl reset-failed inkling2-rtx && systemctl start inkling2-rtx`, verified active, ExecStart identity `d1d79869788401f4`, `/v1/models` answers), a transient deadman performing the same restoration, at least 1,024 MiB free VRAM, 575 W power limit unchanged, sessions about 45 minutes or less and at least 10 minutes apart.
- Results go to `results/r0mkv/` with a sha256 manifest. Nothing in this protocol changes R0 or R0D.
- Failures are reported as failures. A threshold is never loosened after seeing data. A later reinterpretation is a new, labelled analysis and does not replace the verdict.
