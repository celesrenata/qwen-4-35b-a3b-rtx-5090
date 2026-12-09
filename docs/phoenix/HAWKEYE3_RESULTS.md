# HAWKEYE3: FP8 indexer neutral-needle qualification

Branch `hawkeye3`. Owner text: `.agents/tasks/foxfire-photon/upstream-delta-1208.md` (HAWKEYE section). Raw data and per-step notes: `.agents/tasks/foxfire-hawkeye3/` (`build.md`, `probe.md`, `gpu.md`, `results/`). Result files are git-excluded; this document and the commit messages are the tracked record.

## Decision

1. **FP8 indexer: eligible, arm B (original budget), as an opt-in for further use. Not promoted, not made default.**
   - The integrated plan's rule (WC-4 in `CONVERGENCE_RESULTS.md`) was to use FP8 only if it matches FP32 on retrieval. On a neutral needle it does: A, B and C each retrieved 27/27 exactly (3 seeds x depths 10/50/90 x 64K/128K/256K), in both retrieve and watch mode, with 0 refusals and 0 wrong digits.
   - That removes the W5 confound as a reason to hold FP8. The W5 FP8 misses (3 of 9) were refusals to state a credential-like value, not retrieval failures. On a needle with no secrecy wording, no refusal occurred in any arm.
   - Open quality flag: FP8 changes the next-token distribution on the 64 question-text positions before the answer (KLD mean 0.5 to 0.6 nats against a zero noise floor, see below). Answers did not change in any measured case (0 target flips), but this is not equivalence. KLD at 256K was not measured.
2. **Doubled decode/verify budget (arm C): not needed.**
   - Exact retrieval is already 27/27 at B. C raises needle-block membership by about 1 to 2 points but every 256K case still has a layer outside the doubled budget in some window. KLD is no better than B. Single-session throughput is unchanged within noise (about 3%). Workspace cost is about 4 MiB per added session over B (38.4 vs 34.4 MiB). Six-agent totals are equal within noise.
   - C costs little, so it is a safe option if longer contexts or other needles show misses that matter. The measurements here give no reason to prefer it.
3. **Scaled-FP8 work: not started**, as instructed. Nothing here shows the simpler options failing.

Scope limits: one needle format, 3 seeds, single-fact retrieval, 64K to 256K. No measurement at 512K or beyond (where upstream reported FP8 failures), no multi-needle or reasoning-over-context task.

## 1. #1739 diff analysis

#1739 old head `7a3cd03d5f808405e2a478617f3e6c776e3898dc` (base `361919eab9421a1b979d9beb1cb95d44289b10d1`). New head `9443fc74107cfd448c674fb1777a6f968342f93e`, rebased onto main `9510bba660ce8d43bca713ea77b2b203edc31d9b`. The old head is not an ancestor of the new one (204 commits differ). The five old commits were rebased (22c56f33b, 5fc580e63, 9b63cf3e7, edfbd8c79, fda3c68fb) and their changed lines are identical to patch 0040, checked line by line. Four commits are new.

| Piece | Upstream commit | In patch 0040? | Carried as |
|---|---|---|---|
| `--indexer-fp8` pooled E4M3 allocation, `idx_pooled_fp8` pointer, score kernels | e9633b6e1 / 22c56f33b | yes | 0040 |
| Snapshot stride and zeroing for one-byte rows (snapshot restoration) | 5e879bda8 / 5fc580e63 | yes | 0040 |
| Spare-key recode on caller's stream | 31df609c4 / 9b63cf3e7 | yes | 0040 |
| Grouped range, docs, scores parity follow one-byte rows | 9964cdc3f / edfbd8c79 | yes | 0040 |
| BF16 scorer lazy opt-in covers both fp8 instantiations | 7a3cd03d5 / fda3c68fb | yes | 0040 |
| `BASALT_QSA_WATCH_BLOCK` (and `BASALT_QSA_WATCH_SCORES=1`) | 2b0024155 | no | 0042 |
| FP8 decode/verify budget doubling (2048 to 4096 cells; streamed-KV floor 20480 to 40960), narrowed by 9443fc741 to decode/verify only (prefill keeps 2048) | 8df53be4a, 9443fc741 | no | 0042 |
| Scores parity tests for BF16/3xTF32/two-pass/wide readers over fp8 rows | e78744842 | no | not carried (tests only) |
| Run-time budget selector `BASALT_QSA_FP8_BUDGET_MULT` | local, not upstream | n/a | 0043 |

Answer to the owner's question: the pooled allocation, FP8 pointer, snapshot restoration and spare-key recode were already in 0040. Score-parity handling for one-byte rows is in 0040 too; only the extra parity tests (e78744842) are not carried. New work is 0042 (watch instrumentation plus the budget doubling) and 0043 (selector so one binary can run arms B and C).

## 2. Builds

- Source `a8c99e072946458da9744423202cb2d3795cefa9` plus `patches/basalt/series.up07-hawkeye3` (= `series.up07-hawkeye2` + 0042 + 0043). Patch 0042 is the net of fda3c68fb..9443fc741 minus docs/models and tests; the docs/configuration hunk and the two watch call sites (verify/execution.cpp, verify/lifecycle.cpp) were adapted by hand. It applies after 0004, 0020-0023, 0040, 0041, checked on a fresh a8c99e07 tree.
- CUDA 13.5, `mkCandidate` (120-real), built on gremlin-4 via `tools/infra/sched.py build` in 765.7 s.
- Engine: `/nix/store/gf3xv41lv97kymnzcyswp33hcac0q947-basalt-qwen4-up07-hawkeye3-0.7.0`, `bin/basalt` sha256 `418b58dba03da82fcd74beba3eb12ab6266e68d34bbb5a0aae3179c3ae05ee7b`. cpu-tests: ctest 117/117 passed (the new patches add no ctest). The engine was copied to esnixi and verified (`nix-store --verify-path` rc 0, hash equal to the builder's).
- Arms use one binary: A no `--indexer-fp8`; B `--indexer-fp8` with `BASALT_QSA_FP8_BUDGET_MULT=1` (decode width 2051 cells); C `--indexer-fp8` with `BASALT_QSA_FP8_BUDGET_MULT=2` (width 4099 cells). The logged width matched the arm in 27/27 cases per arm. Prefill width is 2051 in all arms.
- Run on esnixi: `--kv nvfp4 --spec 0 --greedy`, pack qwen4-radixark-nvfp4-text, one RTX 5090. Not built: GPU test programs (`qsa_scores_parity`, `conversation_snapshot_test`); the HAWKEYE2 build covers the unchanged 0040 code.

## 3. Neutral-needle retrieval vs the CONVERGENCE W5 refusal confound

W5 (`CONVERGENCE_RESULTS.md` section 5) found FP32 9/9 and FP8 6/9. All three FP8 misses were refusals ("I'm not going to repeat that value", "I'd rather not repeat it back") to a credential-like note. W5 said it could not tell an indexer-selection difference from a refusal threshold, and that a refusal-free needle would separate them.

HAWKEYE3 probe (`tools/wildfire/neutral_needle_probe.py`, 7 CPU tests): needle `INVENTORY NOTE: The storage bin label for shipment LOT-<k> is <six digits>.`, no secrecy wording (a test asserts it). Placed between whole filler blocks at depth 10/50/90 %; code and lot derived from sha256 of (seed, ctx, depth). Every arm gets a byte-identical prompt (`prompt_sha256` in the manifest) and the same question, temperature 0, `--max-new 32`. Scoring separates `exact`, `wrong_digits` and `no_number` (refusal or evasion).

| Arm | Retrieve mode | Watch mode | Refusals | Wrong digits |
|---|---|---|---|---|
| A (FP32, original budget) | 27/27 | 27/27 | 0 | 0 |
| B (FP8, original budget) | 27/27 | 27/27 | 0 | 0 |
| C (FP8, doubled decode/verify budget) | 27/27 | 27/27 | 0 | 0 |

Per context each arm is 9/9 at 64K, 128K and 256K. The task saturates, so retrieval does not separate the arms. Reading for the W5 confound: with the refusal trigger removed, FP8 at 128K and 256K retrieved every needle. This supports the W5 misses being refusal behavior and not indexer failure. It does not prove it: the W5 note and these needles differ in more than the secrecy wording, and W5 used one seed.

## 4. Sparse-selection fidelity (`BASALT_QSA_WATCH_BLOCK`)

Decode/verify rows, 10 watched layers, 9 cases per row. Rank median and p90 are medians over cases; max is the worst record. Margin is needle-block score minus cutoff score (negative means outside the selection).

| Arm | Context | Member fraction | Cases with a missed layer | Rank median / p90 / max | Margin min / median |
|---|---|---|---|---|---|
| A | 64K | 0.986 | 9/9 | 20 / 110 / 1656 | -11.3 / 33.9 |
| A | 128K | 0.982 | 9/9 | 21 / 124 / 2316 | -13.9 / 32.4 |
| A | 256K | 0.977 | 9/9 | 21 / 156 / 7989 | -21.9 / 29.3 |
| B | 64K | 0.989 | 7/9 | 20 / 102 / 1459 | -11.0 / 33.3 |
| B | 128K | 0.978 | 9/9 | 20 / 135 / 4729 | -18.7 / 32.5 |
| B | 256K | 0.972 | 8/9 | 21 / 159 / 16354 | -30.2 / 30.3 |
| C | 64K | 0.998 | 4/9 | 20 / 90 / 2350 | -8.7 / 40.8 |
| C | 128K | 0.992 | 6/9 | 20 / 129 / 3929 | -12.3 / 39.3 |
| C | 256K | 0.992 | 9/9 | 21 / 154 / 5468 | -13.8 / 37.2 |

- Prefill-row membership is 1.000 in every arm and context.
- A (FP32) also misses the needle block in some layer and window in every case, so a miss is not specific to FP8. The model answered exactly anyway.
- B is within about 0.5 point of A on member fraction (0.972 to 0.989 vs 0.977 to 0.986) and has a worse worst-case rank at 256K (max 16354 vs 7989).
- C lifts membership by about 1 to 2 points over B and reduces the number of cases with a miss at 64K and 128K, but every 256K case still has a layer outside the doubled budget. This matches upstream's observation that doubling does not fully fix selection.
- Probe assumption: the watched block comes from a calibrated needle position and can be a neighbour of the digit block (the six digits span two blocks).

## 5. KLD vs arm A

Teacher-forced on the expected digits, top-256 alternatives, 9 cases per context (64K, 128K). Scored: the 6 answer digits (54 positions) and the 64 question-text positions before them (567 positions). Not run at 256K.

| Arm | Context | Answer digits, mean / max | Question-text positions, mean / median / p90 | Target flips |
|---|---|---|---|---|
| A rerun | 64K, 128K | 0 / 0 | 0 / 0 / 0 | 0 |
| B | 64K | 0.00092 / 0.0129 | 0.500 / 0.048 / 1.36 | 0 |
| B | 128K | 0.00061 / 0.0050 | 0.614 / 0.049 / 2.17 | 0 |
| C | 64K | 0.00137 / 0.0099 | 0.593 / 0.053 / 1.86 | 0 |
| C | 128K | 0.00053 / 0.0049 | 0.611 / 0.046 / 1.95 | 0 |

- The A rerun matches A exactly, so the engine is deterministic and the noise floor is zero. Any nonzero KLD is a real effect of the FP8 indexer.
- Answer digits agree closely in both FP8 arms.
- The question-text positions differ much more: medians near 0.05 nats, but means of 0.5 to 0.6 and p90 of 1.4 to 2.2 come from a heavy tail. The budget doubling does not help.
- This is the main reason FP8 is "eligible as opt-in" and not "equivalent".

## 6. Decode throughput (64K context, serve mode)

Active session count was asserted from the client streams (all sessions have a first token before any ends, common interval above zero).

| Arm | 1 agent, server t/s | 6 agents active | 6 agents, server t/s per session | 6 agents, client t/s total |
|---|---|---|---|---|
| A | 324.2 (327.3 and 337.6 in repeat runs) | 6 | 9.6 to 13.6 | 220 |
| B | 330.0 (330.9 and 339.1) | 6 | 9.5 to 18.0 | 222 |
| C | 329.5 (331.0 and 338.5) | 6 | 9.6 to 12.3 | 215 |

- Single session: no cost from FP8 or from the wider budget. Run noise is about 3%.
- Six agents: the measured interval (6.5 to 7.7 s) overlaps the other sessions' 64K prefill, so per-session rates are low in every arm. Use them only to compare arms. Totals are equal within noise.
- Not measured: 128K or 256K throughput, more than six agents. The wider budget's cost could differ at longer contexts, where it selects a larger share of work.

## 7. VRAM and workspace per session (64K)

Workspace per added session is the slope of the engine's free VRAM after load, from `--max-running 1` to `--max-running 6` (5 added sessions).

| Arm | Free after load, 1 / 6 sessions | Workspace per added session | nvidia-smi peak, 1 / 6 sessions |
|---|---|---|---|
| A | 10842 / 10668 MiB | 34.8 MiB | 24922 / 27650 MiB |
| B | 10846 / 10674 MiB | 34.4 MiB | 24862 / 27296 MiB |
| C | 10838 / 10646 MiB | 38.4 MiB | 24870 / 27318 MiB |

- B adds no workspace over A (-0.4 MiB). The reported "about 8 MiB per session" for FP8 is not reproduced.
- C adds about 4 MiB per session over B.
- Peak columns include KV growth of six 64K conversations and are not workspace. The probe's early `loaded_used_mib` sample was taken before allocation finished and is not used.
- The W5 occupancy figures (FP8 left 384 MiB more free at six 64K sessions) are a separate whole-cell measurement and were not repeated.

## 8. Run record and caveats

- Sessions S0 to S6 on esnixi under `flock /run/foxfire-gpu.lock` with a deadman armed; `inkling2-rtx` was restored and verified after each (ExecStart identity `d1d79869788401f4`, `/v1/models` answers, 575 W, no leftover units).
- S4's throughput attempt crashed on a probe bug and produced no data. Probe fixes (engine-log watch parse, decode-only width check, throughput `ok` key) are in commit `7394df8`.
- Process slip: S6 was submitted without first checking that R0M-KV had finished. No R0M-KV unit or lock waiter was present at the time, so no run was disturbed.
- Not measured: KLD at 256K, throughput at 128K and 256K, more than six agents, contexts beyond 256K, other needle formats.
- No push, no promotion, no persistent NixOS or driver change.
