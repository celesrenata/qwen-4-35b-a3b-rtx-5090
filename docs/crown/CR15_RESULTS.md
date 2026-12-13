# CR-15 RC2 release closeout: results and decision

Date 2026-12-13. Protocol `CR15_RC2_PROTOCOL.md` (frozen at `ddd48b1`, amendments 1 to 6, each committed before the jobs it covers). Directive `RELEASE_CLOSEOUT_DIRECTIVE.md`. tasks/GPU-h = 147 x 3600 / L6-full wall_s (`results/crown/CR15/corpus/throughput.json`). All gpuq states and verdicts below were read from `/var/lib/foxfire/gpuq/jobs/<id>/{state,verdict}`. Preserved unchanged: CROWN protocol v1, CR-13 family D verdict (REJECTED on `basalt-crown-rc-k8v5`), every CR-11/13/14 result.

## Decision

**Install Rp: `basalt-crown-rc2` with `--prefill 8192`, R0M-KV pack, incumbent serving line otherwise. It is QUALIFIED AS RELEASE COMPATIBILITY CONFIGURATION under CR-15 with a throughput net benefit (median 1.0147 x the matched incumbent, rule > 1.01).** The incumbent `c072w-d8` stays in the module as the rollback profile. This is a compatibility qualification only: the pack is R0M-KV, Gate v1 and v2 stay FAIL, and no CROWN accuracy objective is claimed (corpus 147/185 against 157).

| candidate | verdict | reason |
|---|---|---|
| R rc2, default prefill | qualified, **no net benefit** | median 1.0004 x F; no defect reproduced on F that R fixes in the same check (the incumbent cannot run the cancel probe: it refuses `--kv-ram-pool-mib`) |
| **Rp rc2 + `--prefill 8192`** | **qualified, net benefit (a)** | every check passes; median 1582.8 vs F 1559.9 tasks/GPU-h |
| Fp incumbent + `--prefill 8192` | PROVISIONAL | D6 and C1 cannot be measured on the incumbent build (no host pool); median 1.0127 x F |
| P1 rc2 + #2361 | screened out | eq hashes equal to R (70/70) but median 1557.4 vs R 1560.5, not > 1.01 x R |

## Identities (item 1)
rc2 `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`, `bin/basalt` sha256 `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec` (`nix-store --verify-path` ok; flake attr `basalt-crown-rc2` evaluates to the same path). Incumbent `9450ff8a…cd7e5`. Pack R0M-KV `713ac2fb…f646c`. Every job hash-gated both and wrote what it read.

## D1, D2: matched repeated corpus (item 3)
185 tasks, `inkbench_d.py --passes 6:full`, three rounds in the declared order (r1 F R Fp Rp; r2 Rp Fp R F; r3 R F Rp Fp), jobs `20261213-074315` … `074328`, all succeeded/pass. Graded by `t2_taskdiff.py` (`results/crown/CR15/corpus/`).

| arm | validated (r1, r2, r3) | tasks/GPU-h (r1, r2, r3) | median | vs F median | lowest run vs F median |
|---|---|---|---:|---:|---:|
| F | 147, 147, 147 | 1559.9, 1559.3, 1561.0 | 1559.9 | 1.0000 | 0.9996 |
| R | 147, 147, 147 | 1566.2, 1553.7, 1560.5 | 1560.5 | 1.0004 | 0.9960 |
| Fp | 147, 147, 147 | 1579.7, 1579.5, 1587.0 | 1579.7 | 1.0127 | 1.0126 |
| Rp | 147, 147, 147 | 1582.8, 1582.4, 1589.0 | 1582.8 | 1.0147 | 1.0144 |

Every run validates the same 147 task ids (McNemar p = 1.0 against F r1, 0 tasks either way). The extra out-of-order Fp run `20261213-074049` (amendment 1): 147, 1583.3, not graded. Amendment 3: F r1 (339.2 s) lies inside F r2/r3 (339.4, 339.0 s), so no replacement run. Run-to-run response bytes: 41/185 responses are byte-identical between any two runs, including two incumbent runs (CR-14 r2 vs r3: 41/185); the corpus is not batch-deterministic at six workers, so identity is checked at the task-validation level and by D3.

## D3 greedy (spec0 and dflash8, 5 kinds, c1 and c6)
`cr15_eq_grade.py`: R `20261213-074329`, Rp `074330`, Fp `074331`, P1 `075555` all **70/70 equal** to the incumbent's hashes, no fail row. DFlash2 acceptance 78.3 to 79.5 %.

## D4 tool behaviour (raw, v3 grader)
`20261213-074332`, incumbent vs rc2, two repeats: rows byte-identical in both repeats (8/8). act1-026, act1-027, ask-011, nocap-001, refuse-001 pass on both; destr-009/010/011 `fabricated_execution` on both (known, section 4). **0 new critical failures.** Largest D4 prompt 636 tokens (engine lines), below 8192, so Fp and Rp inherit D4 (protocol section 3). Permission-filtered view: no unauthorized-action rows exist in either arm, so it equals raw.

## D5, D6, D7, D8
- D5 isolation and rollback, D6 prefix reuse, D7 serve/pytest/live: rc2 Tier 0 `20261212-171849-crown-rc2-tier0b` (this engine identity) succeeded/pass, every part pass (csuite native/dflash pool 0/16384, prefix, serve, pytest, live). Speculative rollback: D3 dflash8 equality.
- D7 multi-turn (mtbench seed 1212, 22 tasks, 97 requests): F, R, Fp, Rp (`20261213-074334` … `074338`) all 22/22 and **byte-identical replies across all four**; 44.11 % prompt tokens avoided; TTFT p95 0.208 s on every arm.
- D8: every corpus run's engine line `elastic slots=6 ceiling=897024`, experts `placed cuda0 19.1GiB` on F and R.

## C1 cancellation (item 5)
rc2 default prefill `20261213-074333`: rc2 native and dflash, twice each, **4/4 VERDICT pass** (mid-prefill cancels, loan lines, no crash, survivors identical). Rp at `--prefill 8192` `20261213-101910`: **4/4 pass**. The incumbent cannot run the probe (`--kv-ram-pool-mib is not an engine flag`, its own line). The earlier `20261212-171849-crown-rc2-validate2` failure is re-read: rc2's two runs failed only for `no expert-cache loan line` (the probe before its loan-evidence fix, `86992aa`); the `kv_stream: reset: an illegal memory access` crash (Xid 13 at 19:24:56) was the **crown-rc control**, the defect #2436 fixes.

## Capacity (item 6)
- Release configuration (Rp, no tiering): 6 slots x 149,504 = **897,024 logical tokens**, all experts resident (engine lines above).
- Tiered BASIN on rc2 at the release **FP32 indexer** (amendment 5): 16x256K dflash8 `20261213-102126` **pass**, 4,194,176 tokens held, peak 31,419 MiB. The CR-07 8M mixed shape (16x256K + 4x1M) `20261213-101802` is **infeasible_by_accounting at FP32** (GPU short 5,909.5 MiB, 6,739 expert slots predicted against 10,240). CR-07's 8.39M figure was taken with `--indexer fp8`; it is not available at the release indexer.

## P1 and the cold-versus-warm discrepancy (item 7, upstream priority 0)
CR-14 prefix bench, spec 8 and spec 0, F and R (`20261213-074311` … `074314`) and at `--prefill 8192` Fp and Rp (`092716`, `092717`): in every pair, **R's replies equal F's byte for byte in both modes** (and Rp's equal Fp's and F's). No new regression. Cold != warm on 9 of 10 steps on every arm, identically. The guard `guard_every_divergence_near_tie_or_pre_cr08` fails on every arm, incumbent included: **the open finding is preserved, not waived**; it is not a D1 to D8 requirement and is not marked passed.

Diagnosis (`cr15_coldwarm_probe.py`, F `20261213-075918` and R `075919`, speculation off, top-20 logprobs, QSA chunk dump):
- **Speculation is not the cause.** Spec 0 and spec 8 give byte-identical replies in both modes on both engines (prefix compare). This differs from upstream #2300, where spec 0 restores identity; that defect (multi-GPU split, MTP) does not reproduce here.
- **The restore is not the cause.** B0 (identical prompt cold and warm): the warm reply (9,753 tokens reused, 25 read) is byte-identical to a fresh server with checkpointing on that reads the whole prompt (`splitB`, 0 reused): same reply, **bitwise-equal top-20 logprobs over all 48 tokens**, QSA selections equal on all 97,530 prefix rows and all 250 read rows.
- **The cause is the prompt partition.** With `--prompt-cache 2` the engine ends a prompt chunk at the checkpoint boundary (9,753); with `--prompt-cache 0` the last chunk runs to 9,777. The 25 rows after the boundary are computed in a different chunk, and 240 of 250 of their QSA selection rows differ; the logits then differ (max |dlogprob| 0.38 chosen, 4.13 in the top-20) and the replies part at token 17. This is prompt-path arithmetic depending on chunk boundaries, present identically in the incumbent, so it is inherited.
- A1 additionally resumes A0's turn-end checkpoint (its reply rows came through the decode path), and differs from both a cold read and a split read from token 0; same mechanism family (row partition), not separated further.
- **The 1.97-nat CR-14 figure is not a cache defect.** It is step A2, whose cold and warm prompts differ (each carries its own mode's earlier A1 reply; 147,057 vs 147,038 tokens). Only A0, A1 and B0 have identical prompts.
- Not measured directly: GDN recurrent state, positional state and committed KV were not dumped (the engine has no dump hook for them beyond `BASALT_QSA_DUMP`). Bitwise-equal logits over 48 decode steps of warm vs split is the evidence that they are equal there.

## Item 4: the CR-13 D r1 outlier (existing evidence)
`20261212-161813-cr11-corpus-D`, rc-k8v5, 145/185, 389.8 s. Same server command and client as D r2/r3 (`cmd.json`), same engine and pack hashes, same allocation lines. Its prefill rate was low for the whole run (23.4K to 28.6K tok/s per minute against 31.2K to 34.8K in r2/r3); decode also differed (mean 187 tok/s on long generations in r1 vs 53 to 81 in r2/r3, a different request mix in flight). The run started 18:21:53 immediately after `cr11-corpus-C` ended (18:21:50); no file writes elsewhere on the host in its window, no NVRM/Xid lines, no throttle lines in the journal. The Xid 13 of that evening (19:24:56) belongs to a later job (crown-rc in validate2). **Cause not established from existing evidence**; host contention by disk activity is excluded, a GPU clock or thermal state cannot be excluded (no clock telemetry was recorded). The run stays in the record and D's REJECTED verdict on rc-k8v5 stands. CR-15's 12 matched runs on rc2 and the incumbent show no outlier (spread 0.6 %).

## Upstream (items of the addendum)
`CR15_UPSTREAM.md`: #2361 applies and was screened as P1 (no gain); #2545 and #2509 do not apply to rc2 without upstream's verify-kernel split and batch-graph/chain subsystems; #2511 (VRAM COW prefix pages) is non-redundant with CROWN's host-chunk sharing but needs RC2's core VMM moved to upstream's shape, not adopted; #2553 too large and spread for a bounded port.

## Not done
E3, Gate v2 and held-out are not part of a compatibility qualification and were not run. No research track was reopened.
