# CR11 FEAT-002: correctness, acceptance and matched corpus on the DFlash2 accuracy pack
Engine `basalt-crown-rc-k8v5` `/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2`, bin/basalt sha256 `7ff2705f...c62c4`. New pack `crown-final/R0-dense-q8-dflash2.basalt` sha256 `28e5f841...b509a`. R0M-KV `713ac2fb...f646c`. Job ids, states and verdicts: `job_reads.txt`. Raw per-run files: `t0/`, `corpus/`.

## Correctness (job cr11-t0, attempt 1 unsuccessful; cr11-t0b succeeded)
| Part | Result | Evidence |
|---|---|---|
| hash gates | pass | engine, rc control, proposal test, new pack, R0M-KV and 24K list sha256 re-read in the job (`t0/*/hash.txt`) |
| greedy spec0 vs dflash8, new pack, 5 kinds, single and 6 concurrent | pass at int8, k8v5 and nvfp4: 35 of 35 items equal each, all complete (finish_reason and token counts) | `t0/run-...124626-cr11-t0/eq/<kv>/probe.json`, banner `kv=<kv>` and `drafter=dflash2` in each server.out |
| BASIN c-suite on the new pack, native and dflash, pool 0 and 16384, k8v5 and nvfp4 | 8 of 8 pass (snapshot, speculative rollback, prefix, cancel, slot reuse, exhaustion, concurrency cases) | `t0/run-...124626-cr11-t0/csuite/*/verdict` from matrix.json |
| #2284 ownership: `qwen4exp_dflash2_proposal_test` | pass (exit 0, no FAIL line; the test prints only failures) | `t0/run-...161801-cr11-t0b/proposal.out`; the conc-6 dflash8 equality above also passes |
| rc vs rc-k8v5 on R0M-KV, spec0 and dflash8 | 70 of 70 items equal, so the K8V5 patches are inert without `--kv k8v5` | `t0/run-...124626-cr11-t0/inert/` |
Attempt 1 of t0 failed two parts for harness defects, both fixed and rerun in t0b: (1) the acc grader treated the engine's refusal of `--draft-vocab` as a load failure; (2) the proposal grader demanded output from a test that prints only failures. Attempt 1's eq, csuite and inert parts passed and were not rerun.

## Acceptance and committed tokens per window (dflash8, depth 8; engine `acc=` and `dl=` from `done` lines)
| Pack, KV | Draft vocabulary | acc | tokens/window |
|---|---|---|---|
| new, int8 | whole vocabulary (default) | 79.0% | 4.62 |
| new, k8v5 | whole vocabulary (default) | 79.5% | 4.62 |
| new, nvfp4 | whole vocabulary (default) | 78.9% | 4.63 |
| new, any KV | 24K | not applicable: the engine refuses it: `error: dflash2: --draft-vocab: this head scores the whole vocabulary` | |
| R0M-KV, nvfp4 | listed head (40282 rows) | 79.2% (79.0% and 79.6% in two other runs) | 4.65 (4.62, 4.64) |
| R0M-KV, nvfp4 | 24K | 78.7% | 4.61 |
The new pack has no listed draft head (the engine's log has no `draft head over N listed tokens` line, and reserves 8 MiB for the draft head against 4 MiB on R0M-KV). The existing drafter's acceptance on the Q8_0-target pack equals its acceptance on R0M-KV, so no drafter mismatch shows. Each run covers 76 requests with speculation.

Short-prompt probe throughput (4K prompt, 256 tokens, mean aggregate tok/s, dflash8 vs spec0): new pack nvfp4 c1 469 vs 259, c6 606 vs 493; int8 472/262, 652/499; k8v5 415/226, 571/440. R0M-KV nvfp4: c1 517-524, c6 799-838. Against R0M-KV the new pack is about 9% slower at c1 and about 24% slower at c6 under DFlash2, with equal acceptance. This is the cost the whole-vocabulary head and the Q8_0 dense path put on speculative decode.

## Matched 185-task corpus, DFlash2 d8 (`corpus/summary.json`; every arm 185 graded rows, banner `drafter=dflash2 spec=8` and the intended kv, pack and engine sha256 read from the run)
| Arm | Pack, KV | Job | Validated | Wall s | Validated tasks/GPU-hour |
|---|---|---|---|---|---|
| D | R0M-KV, nvfp4 | 20261212-161813-cr11-corpus-D | 145/185 | 389.8 | 1339.2 |
| A | new, int8 | 20261212-161813-cr11-corpus-A | 156/185 | 516.6 | 1087.0 |
| A repeat | new, int8 | 20261212-182113-cr11-corpus-A-r2 | 154/185 | 531.7 | 1042.6 |
| B | new, k8v5 | 20261212-161813-cr11-corpus-B | 170/185 | 635.9 | 962.4 |
| C | new, nvfp4 | 20261212-161813-cr11-corpus-C | 162/185 | 508.2 | 1147.6 |
A was within 2 tasks of 157 (156), so it was repeated once (154). The repeat did not reach 157. B and C reached at least 157 in their single run. Counts differ by up to 15 tasks across arms and by 2 between repeats of A, so single runs carry noise of a few tasks.
