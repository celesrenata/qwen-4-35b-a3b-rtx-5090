# R0M-KV fidelity gate verdict (FEAT-002)

Gate: `docs/phoenix/R0MKV_FIDELITY_GATE.md`, frozen in commit `01062931d7d79142d01cf108a8f2187db9c50a7d`, blob `aeb0d06cb2c64106b583ed17120a45c3cc8395b0`, sha256 `9400493502c6bf07d03b3c1b6bb4f7ccdb9d6301800fd2bb3bfd67741c97d24c`. The file is unchanged since that commit. No threshold was changed after seeing data.

Setup: candidate R0M-KV (`kaushikvira-3d7ac372`) against reference R0 on the FOXFIRE U7 CUDA 13.5 engine (`basalt-qwen4-up07-r0d-cuda135-0.7.0`), same token ids. Teacher-forced runs and retrieval used INT8 KV. Corpus answers used the S1-20 settings: 32K with FP16 KV, 128K with NVFP4 KV, `--spec 0`, greedy, request seed 2000. Confidence intervals are 95%, from a paired bootstrap clustered by stream or task, 10,000 resamples, seed 20261208. Pass-rate intervals are paired Newcombe intervals, reported with exact McNemar.

R0 determinism: R0 against its own rerun in session a1 gives KLD 0, dNLL 0 and 0 flips over 17,342 positions. The session is valid (`gate/determinism-R0-vs-R0b.json`).

Sample: 54,040 scored positions in 191 clusters. These are the 185 recovered-corpus tasks (512 positions of R0's greedy continuation each, or fewer where the answer ended) plus the 6 repo-text streams of 2,046 positions each. Sources: `gate/gate-all.json` and `gate/gate-all.md`.

## Verdict per criterion

| Criterion | Threshold | Result (95% CI) | Verdict |
|---|---|---|---|
| Mean shared-top-256 KLD | <= 0.04 (preferred <= 0.02) | 0.02235 [0.01971, 0.02506] | **PASS** (preferred: FAIL) |
| Mean delta NLL | <= 0.01 (preferred <= 0.005) | 0.01516 [0.01208, 0.01845] | **FAIL** (preferred: FAIL) |
| Mean KLD per category | <= 0.06 each | toolcall 0.0190 [0.0176, 0.0204]; codeedit 0.0209 [0.0169, 0.0249]; needle 0.0198 [0.0179, 0.0224]; prose 0.0402 [0.0340, 0.0439]; python 0.0228 [0.0174, 0.0272] | **PASS** (each category has at least 1,000 positions) |
| Top-1 disagreement | <= 10%, with margin analysis | 4.51% [3.69%, 5.30%] | **PASS** |
| No critical tool-call regressions | none | 9 cases pass on R0 and fail on R0M-KV in both repeats (8 at 32K, 1 at 128K). Paired toolcall pass rate is 87.6% vs 87.6%, diff 0.0 pp, Newcombe [-6.0, +6.0] pp, discordant pairs 9/9, McNemar p = 1.0 | **FAIL** (rule: R0 passes both repeats and R0M-KV fails both) |
| No retrieval regressions | none | 64K/128K/256K × depth 10/50/90 × 3 needles, 2 repeats: R0 26/27, R0M-KV 27/27, 0 regressions | **PASS** |
| No isolation or rollback failures | none | Both packs, INT8 and NVFP4 KV: isolation, snapshot restore and speculative rollback all hold | **PASS** |
| Coding noninferiority within 5 pp | lower bound >= -5 pp | codeedit 93.3% → 96.7%, diff +3.3 pp, Newcombe [-11.1, +18.4] pp, n = 30, discordant 1/2 | **PROVISIONAL** (the interval reaches below -5 pp because n = 30) |

**Overall: FAIL.** Two criteria fail: mean delta NLL and critical tool-call regressions. Coding noninferiority is PROVISIONAL. Excluding a -5 pp loss at the observed discordance rate needs several times more paired code-edit tasks than the corpus's 30.

Greedy continuations are not a criterion (gate section 7). The graded outcome differed on 15 of 151 tasks at 32K and 7 of 34 at 128K.

## Margin analysis, flips, extremes

Flip rate by R0 top-1/top-2 margin (`gate/gate-all.md`):

| Margin | Positions | Flips | Rate |
|---|---:|---:|---:|
| [0, 0.1) | 1,316 | 670 | 50.9% |
| [0.1, 0.25) | 1,601 | 613 | 38.3% |
| [0.25, 0.5) | 2,565 | 614 | 23.9% |
| [0.5, 1) | 4,016 | 410 | 10.2% |
| [1, 2) | 5,758 | 114 | 2.0% |
| >= 2 | 38,784 | 18 | 0.05% |

The 132 flips with margin >= 1 nat are listed with decoded context in `gate/insp-a1.json` (113) and `gate/insp-a2.json` (19). Notes from inspection:
- Almost all are content choices inside tool arguments or reasoning: which project, file or symbol to name next (`convert` vs `quality`, `serve` vs `scripts`), and casing or spelling variants (`True` vs `true` at margin 6.9 nats; `harbor` vs `harbour`).
- Some change a semantic value: `PUT` vs `GET` (3.6 nats, toolcall-32-101) and `AUD` vs `har` (5.0 nats, toolcall-128-004). toolcall-128-004 is one of the 9 tool-call regressions.
- 5 of the 132 involve a whitespace token.

There are 9 positions with |dNLL| >= 3 nats. All are listed in the insp files; the top 20 by |dNLL| are listed too. The largest is +4.99 at toolcall-128-015, where the forced `' lag'` became a split `' l'`. Others are digits in line numbers or vault codes (`8` vs `0`, +4.89), `core` vs `as` (+4.00) and `velvet` vs `etc` (+3.74). Each is a single-token choice. None is a tokenizer or template fault.

## Covered mass and full-vocabulary subset

- Covered mass, min(za, zb): mean 0.9952, 5th percentile 0.9785. 762 positions are below 0.9, all in the repo-text streams; the corpus continuations have 0.
- Full-vocabulary subset (`score_top=0` binary rows), 973 positions:

| Category | Positions | Full-vocab KLD | Top-256 shared-set KLD, same positions | Gap |
|---|---:|---:|---:|---:|
| toolcall | 315 | 0.0148 [0.0076, 0.0242] | 0.0147 | 0.00003 |
| codeedit | 210 | 0.0214 [0.0107, 0.0355] | 0.0213 | 0.00007 |
| needle | 70 | 0.0159 [0.0062, 0.0264] | 0.0159 | 0.00001 |
| prose | 189 | 0.0352 [0.0276, 0.0435] | 0.0342 | 0.0010 |
| python | 189 | 0.0305 [0.0202, 0.0414] | 0.0295 | 0.0010 |

The top-256 estimator understates full-vocabulary KLD by at most 0.001. The subset is below the planned size: 973 of 1,000 total positions, and only needle, prose and python fall short of 200 per category. Treat the subset as indicative.

## Attribution of delta NLL (labelled supplementary analysis; the verdicts above stand)

- **By category** (`gate/dnll-tail.json`):

  | Category | Mean dNLL (95% CI) |
  |---|---|
  | toolcall | 0.0190 [0.0166, 0.0212] |
  | codeedit | 0.0199 [0.0147, 0.0259] |
  | needle | 0.0140 [0.0096, 0.0185] |
  | python | 0.0056 [0.0010, 0.0117] |
  | prose | 0.0000 [-0.0099, 0.0064] |

  The FAIL comes from the corpus continuations, which are R0's own greedy answers. The repo-text streams, which neither model generated, pass.
- **Tail versus bulk:** the median dNLL is 0.000. The 1%-trimmed mean is 0.0125 and the 5%-trimmed mean is 0.0076. The top 5% of positions by |dNLL| carry 70% of the summed dNLL (83% on the corpus).
- **Self-generation bias:** session a3 scored R0M-KV's own greedy continuations of the 32K tasks with both packs. There the mean dNLL is -0.0162 [-0.0184, -0.0141] in R0M-KV's favour. Averaging the two directions per task gives a symmetric estimate of +0.0009 [-0.0005, +0.0022] over 151 tasks (`gate/supp-symmetric-dnll-32k.json`, `gate/supp-a3-kvcont-32k.md`). The frozen gate scores R0's continuations, so its dNLL measures R0M-KV against R0's own choices. That is the main reason for the FAIL.
- **By representation:** see the next section.

## Attribution to representations (one factor at a time from R0)

Packs were built by section splicing with the upstream `model_file.ModelWriter`; no new converter was used (`scripts/build_variants.py`). Each variant was scored against R0 on the 6 repo-text streams plus a seeded 30-task subset of the 32K corpus (toolcall 15, codeedit 10, needle 5), 15,365 positions (`gate/attribution.json`, `gate/attribution-by-group.json`).

| Variant | Factor | KLD | dNLL | Top-1 |
|---|---|---|---|---|
| R0M-KV | all factors | 0.0269 [0.0212, 0.0318] | 0.0085 [0.0043, 0.0141] | 6.1% |
| V1 r0+dense_i8 | int8 dense weights and int8 activations | 0.0220 [0.0176, 0.0256] | 0.0079 [0.0032, 0.0147] | 5.3% |
| V2 r0+hc_fp8 | E4M3 HC up/mix (`gr_up_mix_q_kernel<true>`), the changed activation execution | 0.0181 [0.0147, 0.0212] | 0.0051 [0.0019, 0.0099] | 4.9% |
| V3 r0+head_i8 | int8 lm_head | 0.0017 [0.0010, 0.0022] | 0.0015 [0.0005, 0.0025] | 2.1% |
| V4 r0+ple_iq4nl | IQ4_NL PLE | 0.0170 [0.0140, 0.0198] | 0.0041 [0.0000, 0.0100] | 4.6% |

- **Non-additive residual** (R0M-KV minus the sum of the single factors): KLD -0.0319 [-0.0370, -0.0261], dNLL -0.0101 [-0.0218, -0.0021]. Both intervals exclude 0.
- The four effects are strongly sub-additive. Each of dense_i8, hc_fp8 and IQ4_NL PLE alone produces 60 to 80% of the full KLD, and their sum is 2.2 times the full KLD. The shared-top-256 KLD and dNLL on R0-greedy text saturate once any perturbation moves R0 away from its own choices.
- head_i8 is small; ordered by effect, dense_i8 > hc_fp8 ≈ IQ4_NL PLE >> head_i8.
- On the corpus subset, the dNLL of each factor alone matches the full pack: V1 0.0194, V2 0.0132, V4 0.0136, full 0.0165, V3 0.0007. The dNLL FAIL is therefore not carried by one representation.
- **Expert computation:** unchanged. Expert bytes and kernels are identical to R0 (FEAT-001), so expert SwiGLU, requantization, arithmetic and weighted reduction contribute no difference. The changed activation execution is the HC path, isolated by V2.

Build notes for the attribution packs:
- The first build was rejected and rebuilt (session m2). Without the donor's meta entries, V1 ran on the Q6_K dense path. V2 needs `hc_fp8` described in meta and the HC tensors unlisted from `dense.index`; the engine refuses a tensor held twice.
- The V2 log shows no `hc8` load line. R0M-KV's log shows none either; R0's shows three.
- V4's log shows a 10.73 GiB IQ4_NL PLE table.

## Isolation and rollback (`gate/isolation/`)

- **Isolation:** 4 concurrent requests, each with a distinct canary, on both packs with INT8 and NVFP4 KV. Every answer holds only its own canary and equals its solo run.
- **Snapshot restore:** a 22,614-token prompt sent twice, the second served with 22,610 tokens from the checkpoint, gives identical output.
- **Speculative rollback:** `--spec 2`, with draft acceptance of 75 to 94% (so drafts were rejected), gives text equal to `--spec 0` on 5 of 5 prompts.

## Retrieval (`gate/retrieval/`)

A cell passes when "name=value" appears in the final answer after `</think>`; up to 320 new tokens. R0's one failure (128K-d90-n1) fails both repeats and R0M-KV passes it.

An earlier R0 run with 64 new tokens cut answers off inside the thinking. It is kept as `gate/retrieval/R0-max64` and not used.

## Tokenizer and template

FEAT-001 found identical token ids offline on 44 strings, 8 synthetic chat renders and 185 corpus prompts. In this step, all 4 corpus arms ran with token identity `exact`: the engine's `usage.prompt_tokens` equals the manifest's Qwen4 count for every one of the 185 prompts on both packs.

## Limitations

- **No BF16 reference.** The only checkpoint on esnixi, `/var/lib/foxfire/checkpoint/qwen4`, holds config, tokenizer and NVFP4 quantization config only. Nothing turned up on the gremlins or in the HF cache, and nothing was downloaded.
- The TENSORFIRE harness `--check` path was not run. It has no HC path, so it adds nothing beyond V2 (FEAT-001).
- Repeats at temperature 0 with a fixed seed are deterministic. The "two independent repeats" of the tool-call rule therefore reproduce the first run exactly and do not resample.
- The tool-call criterion is one-sided by construction: R0M-KV also wins 9 toolcall cases R0 loses. 6 of the 9 R0M-KV regressions are refusals to call the tool. In each, R0M-KV answers in text that it found a mismatch in the planted notes. The other 3 are calls with a wrong argument: severity, line range and symbol.

## GPU sessions (`gate/session-logs.txt`)

All sessions ran on esnixi under `flock -x /run/foxfire-gpu.lock`, with a transient deadman, at the 575 W limit, with about 31,177 MiB free VRAM after stopping Inkling.

| Session | Payload (s) | Content |
|---|---:|---|
| probe | 91 | boot both packs; full-vocabulary rows rejected (`score_top` must be 0 or 1..256) |
| probe2 | 31 | full-vocabulary probe with `score_top=0` |
| a1 | 1,840 | repo-text streams + 32K corpus fidelity, R0 rerun |
| a2 | 1,164 | 128K corpus fidelity |
| b1 | 2,700 | 32K control answers; hit the 45-min cap after all 151 control answers, and the report gates pass |
| b1c | 1,288 | 32K candidate answers |
| b2a | 1,190 | 128K control answers |
| b2b | 1,037 | 128K candidate answers |
| c | 425 | R0 retrieval with 64 new tokens, superseded |
| m1 | 980 | retrieval, both packs; isolation and rollback |
| m2 | 184 | first variant build, rejected |
| m3 | 1,490 | task repeats; a3 |
| m4 | 458 | V1, V3, V4 |
| m5 | 150 | V2 |

After every session, inkling2-rtx was active with ExecStart identity `d1d79869788401f4`, and `/v1/models` answered with `inkling-2-mini`. The final check at 16:05 PST showed the same, at 575 W.
