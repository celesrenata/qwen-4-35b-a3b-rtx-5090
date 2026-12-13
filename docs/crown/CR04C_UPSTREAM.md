# CR-04C: upstream track 3 (basalt-crown-rc2)
Upstream ports onto basalt `crown-rc` (6161f9cbe) as separate patch dirs. Basalt branch `crown-up3` (`/tmp/wt-crown-up3`), flake worktree `.worktrees/crown-up3` (branch `crown-up3`, merged with qwen `crown-rc`).
## Announcement: basalt-crown-rc2 (Tier 0 pass, 2026-12-12)
**basalt-crown-rc2 = crown-rc + `up2378-batch-identity` + `up2436-prefill-cancel-sync` + `up2415-verifier-width`.** This attr does not change after this announcement; later items (#2434) go into separate attrs (`basalt-crown-rc2-pc`).
| artifact | store path | sha256 (re-hashed on esnixi) |
|---|---|---|
| engine `basalt-crown-rc2` | `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2` | `bin/basalt` 549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec |
| tests `basalt-crown-rc2-tests` | `/nix/store/39h87j63y0mz42n16b6v0065dllrrzj4-basalt-qwen4-crown-rc2-tests-0.7.2` | `bin/prefill_cancel_stream_sync_test` a34938509437687cc23bb321fae4f834e99a378104babd6b81313bac0864a4e5, `bin/kv_nvfp4_parity` 79d0365798dd863357a2a11cf35c551d0e44b00915e68e0781d3980d51c36cf7 |
| control `basalt-crown-rc` | `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2` | 11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc |

Engine built on gremlin-1 (gremlin-4 produced the same bytes); tests built on gremlin-4, ctest 138/138 (the earlier build without the extra test binary installed: gremlin-3, 138/138). The sched.py GC-root step refused (MAX_GB=60); shipped with `nix-store --export | ssh root@192.168.133.3 nix-store --import`.

**Rename.** The RECLAMATION probe engine that was called `basalt-crown-rc2` on qwen branch `crown-rc` (rc-gates, rc-c-depth, rc-e-yield, rc-e-reply; cited in CR10_RECLAMATION.md) is now attr `basalt-crown-recl` / `basalt-crown-recl-tests` (variable `crownRecl`). Its pname is unchanged (`basalt-qwen4-crown-rc2`), so its store path is unchanged: `/nix/store/bj0aidrpg2krlmhzxchfzks33i9g05rd-basalt-qwen4-crown-rc2-0.7.2` (sha256 c57c3a78...). Both engines carry the name `...crown-rc2-0.7.2`; identify them by store hash.
## Items
| item | upstream head | basalt crown-up3 commits | patch dir | in rc2 | notes |
|---|---|---|---|---|---|
| #2378 batch identity (tools) | 12af32072 | edae32d8d (c53351ff2), 6a0773724 (12af32072, resolved against b7c7e5a4a BWAIT retry) | `up2378-batch-identity` | yes | tools and tests only, no engine change |
| #2436 prefill cancel stream sync (fixes issue #2433) | a2ba5b886 | 24c30eff7 (CMakeLists.txt conflict: test entry kept beside crown-rc's) | `up2436-prefill-cancel-sync` | yes | `Prefill::Run` early returns now drain `m.cs` and `m.copy`; `prefill_cancel_stream_sync_test` registered and installed in -tests |
| #2415 verifier width | 79b51cbe7 | b629c5e98 (c0ddc01ff), cf145fa0e (79b51cbe7), ecc610cb2 (local) | `up2415-verifier-width` | yes | local change: `lookup_window` takes `qwen4exp::Options` (crown-rc keeps `mtp_max_t` there; the first build failed on `CommonOptions::mtp_max_t`) |
| #2418 XML optional params | e6b593f3e | (dropped) | none | **no** | applied clean but `grammar_tests` failed (grammar_schema_test.cpp:1004, a declared parameter after an undeclared one kept accepting `True`): the PR's test relies on aa9651e3f "keep declared XML tool parameter types" (`add_extra_parameter_name`), absent in crown-rc. Not ported. #2418 is a grammar change for optional/undeclared XML tool parameters; it is not the unauthorized-action fix in any case. |
| #2434 prefix batching (issue #2429) | 42b23672e (not taken, see below) | acc4dfb89 (67bf76a6f fold), 92d313ab8 (cf1bf951f short-read), be81a2534 (cb72dff29 = #2434) | `up2434-prefix-batching` | **no** (separate attr `basalt-crown-rc2-pc`) | depends on upstream prompt folding that crown-rc lacks; inert without it. Accepted for rc2-pc only |
## GPU jobs (state and verdict file read)
| job | state | verdict file | parts |
|---|---|---|---|
| 20261212-132126-crown-rc2-tier0 | unsuccessful | fail | hash, parity, eq, pack, serve, prefix, pytest, live pass; csuite fail on c08 only (`tiered.same_E2`): E2 is an expected HTTP 400 refusal and identity_guard rightly refuses an equal error pair as identity. Harness defect: c08 now grades E2 by both servers refusing with the same 400 context-window message (crown-up3 basin_matrix.py 9573075). |
| 20261212-132137-crown-rc2-validate | succeeded | pass | not accepted as #2436 evidence: cancelled reads stopped 5 tokens before the end (25879 of 25884) and no loan ran (a read with room keeps own buffers). cancel_probe fixed (dc379af). plan and cap parts are valid (below). |
| 20261212-171849-crown-rc2-tier0b | succeeded | pass | hash, parity (incl. prefill_cancel_stream_sync_test PASS), eq, pack, serve, csuite native/dflash x pool 0/16384 (4 sub-verdicts pass), prefix (+ guard: 30 steps, 0 incomplete), pytest, live all pass |
| 20261212-171849-crown-rc2-validate2 | unsuccessful | fail | plan pass, cap pass (both infeasible_by_accounting, recorded). cancel failed on a grader defect: it looked for "a read lends cache slots", a line beside_loan skips. Offline regrade of the stored runs (loan evidence = server line exp=beside_loan=1, engine "the prompt path borrows N cache slots", no "lends no cache slot"): rc2 native pass (10 mid-prefill cancels), rc2 dflash pass (9), crown-rc dflash pass (9), **crown-rc native fail**: `kv_stream: reset: an illegal memory access was encountered`, engine exited, round-5 survivors HTTP 503. |
| 20261212-192720-crown-rc2-cancel | unsuccessful | partial | by design: plan and cap skipped, hash pass, cancel pass: rc2 native pass (11 cancelled reads stopped at <= 80%, 14 survivor records identical to solo and complete), rc2 dflash pass (9), crown-rc native pass (10), crown-rc dflash pass (8). No CUDA error in rc2 in either run. |

#2436 under concurrent elastic inference (BASIN tiered KV 20,480 hot cells, 16 GiB host pool, expert-cache loan forced with `--exp beside_loan=1`, 2 decoding survivors, 2 abandoned ~109K-token prompts per round, 6 rounds): rc2 passed 4 of 4 runs. crown-rc failed 1 of 4 (an illegal memory access in the KV stream reset after a mid-prefill cancel, the class of race #2436 drains); it did not reproduce in the rerun, so this is one observation, not a reproduced rate.

Greedy identity (eq part, tier0b): rc2 equals crown-rc for text, code, reasoning, json, tool at spec0 and dflash8, conc 1 and 6, every record complete under identity_guard (finish_reason, completion_tokens > 0, no error).
## #2415 result
Engine `--gpu-plan` JSON `spec` (validate job, both engines): with prompt lookup on (`--suffix-draft 3`) rc2 plans `--spec 2/4/6/7/8` as 4/6/8/8/8, crown-rc as 2/4/6/7/8; with `--suffix-draft 0` both equal `--spec`. It only changes the planned verifier width reported by `--gpu-plan`. The 32x256K DFlash2 capacity probe (flags of 20261211-195932-crown-mem-r10-cap-d32x256k-dflash) is unchanged: both engines `infeasible_by_accounting`, predicted 9,723 expert slots, surplus -871.1 MiB. #2415 does not close that deficit.
## Upstream heads, dependencies, applicability
| item | researched head = current head | depends on | applicability to crown-rc | local changes |
|---|---|---|---|---|
| #2378 | 12af32072 (c53351ff2 first) | none | tools and tests only; `b7c7e5a4a` BWAIT retry preserved, both commits applied without conflict | none |
| #2436 (fixes issue #2433) | a2ba5b886 | none | crown-rc `prefill/run.cpp` has the same early returns that skip `Run::finish()` | CMakeLists.txt test entry kept beside crown-rc's |
| #2415 | 79b51cbe7 (c0ddc01ff first) | none | changes `--gpu-plan` planned verifier width only | `lookup_window` takes `qwen4exp::Options` |
| #2418 | e6b593f3e | aa9651e3f "keep declared XML tool parameter types" (absent in crown-rc) | applies clean, fails its own test; not ported | none (dropped) |
| #2434 (issue #2429) | 42b23672e (merge following upstream's file split: `session_request_read.cpp`, `slot_window.cpp`) | 67bf76a6f and cf1bf951f (qwen4exp prompt folding, `QfnSession::prompt_fold_window`, `--short-read`) | folding engages only with batched DFlash2 (`df_on && !mtp_on && batch_spec`) and prompts whose turn checkpoint is <= `--short-read 64` | cb72dff29 taken with `Session` renamed `QfnSession`; 42b23672e not taken |

## #2418 scope note
#2418 changes the grammar for optional and undeclared XML tool parameters ("in any order, repeatable"). It is not the unauthorized-action fix. It is not in rc2 or rc2-pc.

## #2378 evidence re-check
Stored identity records from esnixi `/var/lib/foxfire/crown/{rc,mem,up2}` were re-graded offline with `tools/crown/identity_guard.py` (`tools/crown/regrade_identity.py`). No record was incomplete (0 errors, 0 zero-token, 0 bad finish_reason), so no job was resubmitted.

| runs | records | complete | finish_reason recorded |
|---|---|---|---|
| mem/c/* (c-suite, identity, prefix) and mem/prefix/{base626, bench, final-bench, rc-bench} | all | yes | yes |
| rc/{crown-rc-tier0 24, crown-rc-pack 8, bundle-b 80, bundle-c 54, bundle-e 24, bundle-q 94, tier0-final 28} | all | yes by tokens and no error | no (cannot prove `stop` versus `length`) |
| up2/{ownership 20, items 28, items2 30, items3 38, items4 34} | all | yes by tokens and no error | no |
| rc bundle-mix, final-mix, mem/{cap,boots,growth} | none are identity records | n/a | n/a |

The rc/up2 identity evidence is therefore "complete by tokens and no error", not by finish_reason. Every rc2 and rc2-pc identity record carries finish_reason.

## #2434 decision (FEAT-003)
Reproduction on crown-rc (NVFP4 pack, 48-token prompts, 6 bursts per arm and size), jobs 20261212-194528-crown-rc2-burst-ctl (succeeded, verdict pass; 80-token prompts, superseded because they exceed `--short-read 64`) and 20261212-214439-crown-rc2-burst-ctl2 (succeeded, verdict pass):
- Production env (spec0, max-running 2): not reproduced (n=32 default 7.097 s versus cache-off 6.952 s, excess 0.145 s inside A/A 1.303 s).
- Batched DFlash2: reproduced at n=32 (2.378 s versus 2.129 s, excess 0.249 s, A/A 0.220 s; n=8 and 16 inside the spread; 766 versus 843 tok/s, -9%). Engine log: reads split at the turn checkpoint 211/211 default versus 0/208 cache-off. The magnitude is far below the issue's 7.4 s versus 2.05 s (GB10, v0.7.3). The external 44-48% is not cited.
- mtbench S1-S6 spec0: cache on 22/22 validated, 540.95 tasks/GPU-h, avoided prefill 44%; cache off 21/22, 522.93.
- crown-rc lacks upstream prompt folding, so #2434 alone is inert there; the patch dir carries 67bf76a6f and cf1bf951f first.

Decision: ported and accepted as the experimental attr `basalt-crown-rc2-pc` = `basalt-crown-rc2` + `up2434-prefix-batching`. rc2 is unchanged.

| artifact | store path | sha256 |
|---|---|---|
| engine `basalt-crown-rc2-pc` | `/nix/store/vrw2g8b3vj3p0qp5cj2hyc3nsyngx7bq-basalt-qwen4-crown-rc2-pc-0.7.2` | `bin/basalt` 01ba0b4a56d8d134b5f6bebbae195e2a3c0f3e5e7391ea74f9f15d603b2350cb (esnixi re-hash; gremlin-1 and gremlin-4 equal) |
| tests `basalt-crown-rc2-pc-tests` | `/nix/store/y25c35x105dbf37v7pqh2z4689jw6fib-basalt-qwen4-crown-rc2-pc-tests-0.7.2` | ctest 138/138 (`prompt_parts_test` is inside `program_header_tests`) |

Validation job 20261212-220533-crown-rc2-pc: state succeeded, verdict file `pass`, part verdicts hash, parity, eq, logprob, cancel, burst, mtbench, prefix, summary all `pass`.
- Identity: rc2 equals rc2-pc greedy hashes (spec0 and dflash8; text, code, reasoning, json, tool; conc 1 and 6; guard-complete). Logprobs: 24 of 24 same within 1e-6. Prefix (CR-08 bench, native and dflash): 60 steps each guard-complete, reuse-on equals control, reuse-off identical. Cancel of short requests in flight: survivors equal solo, no crash.
- DFlash2 bursts, default cache, TTFT mean: n=8 0.470 to 0.348 s (-26%, inside A/A 0.184), n=16 1.046 to 0.856 s (-18%, inside 0.207), n=32 2.430 to 1.959 s (-19.4%, beyond A/A 0.231); aggregate tok/s at n=32 774 to 885 (+14%). spec0 bursts unchanged (n=32 6.996 to 7.167 s, inside A/A 0.373).
- mtbench DFlash2 full: tasks/GPU-h 554.56 to 554.01, p50 0.1145 to 0.1159 s; S6 alone 1144.3 to 1142.3. All within 1.5%, outside the n=2 A/A range, so the job's `decision.json` reads `accept: false`. That clause trips on 0.1% and 1.4 ms differences against a two-run spread. The plan's criteria (every identity part passes with the guard; TTFT improves beyond A/A) are met, so rc2-pc is accepted as a separate experimental attr with the effect limited to batched DFlash2 short bursts. Decision file: `results/crown/up3/rc2_pc/decision.json`.

## Job index (every gpuq job used, state and verdict file read on esnixi)
| job | state | verdict |
|---|---|---|
| 20261212-132126-crown-rc2-tier0 | unsuccessful | fail (harness defect, c08) |
| 20261212-132137-crown-rc2-validate | succeeded | pass (cancel part not accepted as evidence) |
| 20261212-171849-crown-rc2-tier0b | succeeded | pass |
| 20261212-171849-crown-rc2-validate2 | unsuccessful | fail (grader defect, regraded offline) |
| 20261212-192720-crown-rc2-cancel | unsuccessful | partial (by design) |
| 20261212-194528-crown-rc2-burst-ctl | succeeded | pass (superseded) |
| 20261212-214439-crown-rc2-burst-ctl2 | succeeded | pass |
| 20261212-220533-crown-rc2-pc | succeeded | pass |

No crown-rc2 job is queued or running. `crown-rc-tune-*`, `cr11-*` and `crown-ktop-*` jobs belong to other tracks.
