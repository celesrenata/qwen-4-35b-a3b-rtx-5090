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
| #2434 prefix batching (issue #2429) | 42b23672e | pending (FEAT-003) | `up2434-prefix-batching` | no | separate attr `basalt-crown-rc2-pc` if reproduced |
## GPU jobs (state and verdict file read)
| job | state | verdict file | parts |
|---|---|---|---|
| 20261212-132126-crown-rc2-tier0 | unsuccessful | fail | hash, parity, eq, pack, serve, prefix, pytest, live pass; csuite fail on c08 only (`tiered.same_E2`): E2 is an expected HTTP 400 refusal and identity_guard rightly refuses an equal error pair as identity. Harness defect: c08 now grades E2 by both servers refusing with the same 400 context-window message (crown-up3 basin_matrix.py 9573075). |
| 20261212-132137-crown-rc2-validate | succeeded | pass | not accepted as #2436 evidence: cancelled reads stopped 5 tokens before the end (25879 of 25884) and no loan ran (a read with room keeps own buffers). cancel_probe fixed (dc379af). plan and cap parts are valid (below). |
| 20261212-171849-crown-rc2-tier0b | succeeded | pass | hash, parity (incl. prefill_cancel_stream_sync_test PASS), eq, pack, serve, csuite native/dflash x pool 0/16384 (4 sub-verdicts pass), prefix (+ guard: 30 steps, 0 incomplete), pytest, live all pass |
| 20261212-171849-crown-rc2-validate2 | unsuccessful | fail | plan pass, cap pass (both infeasible_by_accounting, recorded). cancel failed on a grader defect: it looked for "a read lends cache slots", a line beside_loan skips. Offline regrade of the stored runs (loan evidence = server line exp=beside_loan=1, engine "the prompt path borrows N cache slots", no "lends no cache slot"): rc2 native pass (10 mid-prefill cancels), rc2 dflash pass (9), crown-rc dflash pass (9), **crown-rc native fail**: `kv_stream: reset: an illegal memory access was encountered`, engine exited, round-5 survivors HTTP 503. |
| 20261212-192720-crown-rc2-cancel | unsuccessful | partial (| 20261212-192720-crown-rc2-cancel | unsuccessful | partial (| 20261212-192720-croader: rc2 native pass (11 cancelled reads stopped at <= 80%, 14 survivor records identical to solo and complete), rc2 dflash pass (9), crown-rc native pass (10), crown-rc dflash pass (8). No CUDA error in rc2 in either run. |

#2436 under concurrent elastic inference (BASIN tiered KV 20,480 hot cells, 16 GiB host pool, expert-cache loan forced with `--exp beside_loan=1`, 2 decoding survivors, 2 abandoned ~109K-token prompts per round, 6 rounds): rc2 passed 4 of 4 runs. crown-rc failed 1 of 4 (an illegal memory access in the KV stream reset after a mid-prefill cancel, the class of race #2436 drains); it did not reproduce in the rerun, so this is one observation, not a reproduced rate.

Greedy identity (eq part, tier0b): rc2 equals crown-rc for text, code, reasoning, json, tool at spec0 and dflash8, conc 1 and 6, every record complete under identity_guard (finish_reason, completion_tokens > 0, no error).
## #2415 result
Engine `--gpu-plan` JSON `spec` (validate job, both engines): with prompt lookup on (`--suffix-draft 3`) rc2 plans `--spec 2/4/6/7/8` as 4/6/8/8/8, crown-rc as 2/4/6/7/8; with `--suffix-draft 0` both equal `--spec`. It only changes the planned verifier width reported by `--gpu-plan`. The 32x256K DFlash2 capacity probe (flags of 20261211-195932-crown-mem-r10-cap-d32x256k-dflash) is unchanged: both engines `infeasible_by_accounting`, predicted 9,723 expert slots, surplus -871.1 MiB. #2415 does not close that deficit.
