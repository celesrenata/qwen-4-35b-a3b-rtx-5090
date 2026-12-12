# CR-04B: upstream expansion II (Amendment II section 7)

Basalt 0.7.3 and newer upstream PRs, audited for applicability and acquired as switchable patch dirs for RECLAMATION. Tier 0 only (build, load,
changed-component tests, finite outputs, minimal end to end). No performance matrix. Upstream figures are hypotheses. CROWN is not rebased onto 0.7.3.
Branches: basalt `crown-up2` (repo `/Users/celes/work/basalt-up`, off `crown-up` a3511f016), flake worktree `.worktrees/crown-up2` (off crown-up, flake attrs `basalt-crown-up2`, `basalt-crown-up2-tests`).
Heads fetched 2026-12-12: origin/main `35b7a4bb4291dcfa26a311eb4f254dc009988467`, v0.7.3 `d569c5ced7a43baa8f12f4cbddf7a01e9a1a8718`.

## Announcement (FEAT-001, #2284)

**#2284 applies to crown-up and is ported.** Patch dir `patches/crown/up2284-dflash2-ownership` (2 patches), flake list `crownUp2 = crownUp ++ [ up2284-dflash2-ownership ]`,
attrs `basalt-crown-up2` and `basalt-crown-up2-tests`. Other tracks stack it by appending that dir after `up2232-gdn-fork`.
Basalt branch `crown-up2` commits: `d8f1f2c95` (port of 9b7e43d1e) and `28eae267f` (port of 1462fd587). FEAT-002 stacks on this branch state.
GPU verdict: job 20261212-010946-crown-up2-ownership state `succeeded`, verdict file `pass` (hash, eq, basin all pass).

## Items

| PR | researched head | current head | own commits (merge-base 640358202) | dependencies | applicability verdict | local changes | patch dir |
|---|---|---|---|---|---|---|---|
| #2284 DFlash2 proposal ownership | 1462fd58737b6c7505f437e1c786839dbbba3527 | 1462fd58737b6c7505f437e1c786839dbbba3527 (unmoved) | 9b7e43d1eb7db00ad148edd556ed294b18d9a632 (fix), 1462fd58737b6c7505f437e1c786839dbbba3527 (test) | none beyond the 210 v0.7.2..v0.7.3 commits; none needed | applies (see mechanism) | see "Port notes" | `up2284-dflash2-ownership` |

### #2284: mechanism and applicability

The drafter keeps drawn proposals (top-k ids and probabilities, plus the drafted ids) in device banks that the verify window later reads to do rejection sampling.
In crown-up (same code as v0.7.2 here):

- The banks `q_ids_`/`q_p_`/`ids_` are indexed by the **compact launch position** `out0 + i` of the current `draft_batch` call (`Dflash2Drafter::draft_pass`), and
  `QfnSession::drawn_idx_` stores that launch position (`qfn_session.cpp`, `drawn_idx_ = ci`). `slot_windows` (`batch.cpp`) hands `batch_q_ids_dev(drawn_idx)` to the sampler.
  A later `draft_batch` launch, whose sessions start again at compact position 0, overwrites a pending proposal that a session still owns.
- The solo `draft()` writes `ids_`/`q_ids_`/`q_p_` at index 0, the same memory as the batch bank of compact position 0, and `solo_window` reads `last_ids_dev()` with no check which
  session drew them (`solo_drawn_n_` is cleared only on solo leave).
- `take_batch(i)` reads `h_ids_` row `i` of whatever launch ran last, with no launch identity; `take` and the batch copy ignore CUDA errors.
- In the verifier, `sample_rows` rebases a drawn row with `sp.drafts + j` of the slot's own `drafts` pointer and does not check that the row has a successor in its segment (bonus row, `j + 1 < n`).

Our tree differs from the PR's base in three ways that narrow the trigger: it has a single chain (no `ch`/`dc` chains, one `ver`), no batch-draft CUDA graph (`df_batch_graph`),
and no `phase_` think-temperature override in `sample_rows`. The overwrite therefore needs a second `draft_batch` or a solo draft between a session's draft and its verify window
(solo enter/leave, a draft for fewer sessions in the next round, the check-mode solo redraft), not the two-chain interleave of the PR's test. The defect is real in the code, the concrete trigger is
narrower here, and no wrong-output sample has been observed (greedy decoding does not read the banks). Sampled (temperature > 0) DFlash2 decode is the affected path.
The PR's fix binds each bank to the **physical slot** (`slot_q_ids_dev(s.b_)`, plus a separate solo bank), versions every launch (`launch_gen`, `take_batch(gen, ...)`), records the proposal's
owner/position/anchor/length on the session (`drawn_valid_`, `drawn_pos_`, `drawn_anchor_`, `drawn_n_`) and clears it on every state change (trim to 0, restore, prefill, copy cells), gives the verifier
`bind_batch_drawn_row` (the next staged token, segment-local q row, nothing on the bonus row), and checks CUDA errors in `draft`, `draft_pass`, `take`, `take_batch`.

Evidence (PR test against crown-up): `tests/models/qwen4exp/dflash2_proposal_test.cpp` calls `Dflash2Drafter::batch_plan_valid`, `bank_offset`, `bind_draw_bank` and `bind_batch_drawn_row`; none exists in crown-up,
so the test cannot build against it (the test target is a compile failure on crown-up by construction, not a behavioural failure). On crown-up2 it builds and passes (ctest below).
The behavioural claim above rests on the code reading, not on a reproduced wrong sample.

Qualification tools: the E-series scorers and KLD tools score from logits and do not read the drafter's banks (greedy or non-speculative); no independent numerical evidence is invalidated by #2284.
(#2384, the KLD diagnostic correction, is audited in the FEAT-003 section below: not affected.)

### Port notes (conflict resolutions, all in favor of local behavior)

- Renames: upstream `Session`/`Engine` are `QfnSession`/`QfnEngine` (`qfn_session.cpp`, `qfn_solo.cpp`, `qfn_vision.cpp`); the PR's `session.cpp`, `solo.cpp`, `vision.cpp` hunks were re-applied by hand.
- `dflash2.hpp/.cpp`: dropped the PR's batch-draft graph capture (`emit_draft_pass`, `BatchGraph`, `draft_pass` graph path), which crown-up does not have; kept bank layout, `launch_gen`, `retire_scratch`, `batch_failed_`, `draft_ok` checks. `draft_pass` stays one function with the local `ctx_send`/`map_` vocabulary path (PR used `vocab_map_`).
- `verify/batch_execution.cpp`: only `bind_batch_drawn_row(sp, t, j, n, tok_)`; the `phase_` think-temperature line is not in crown-up and was not added.
- `batch.cpp`: `commit_settle` keeps `ver.commit_slots_end` (no chain object) and records `df_settle_failed_gen_`; `draft_batch` in `qfn_session.cpp` drops the PR's `dc` chain argument and `e_.chain(chain_).v0->stream()` (`e_.ver.stream()`).
- `CMakeLists.txt`: both new test and the existing `qwen4exp_draft_list_test` entries kept.
- First build failed on a rename slip of mine (`ModelQfnSession`), fixed and the commits regenerated; the logged failure is gremlin-4 `loop-002925`.

## Engines

| engine | store path | bin/basalt sha256 (re-hashed on esnixi) |
|---|---|---|
| crown-up (control) | /nix/store/51wdmzm2bsqs6kmyig9b90acj8522dj0-basalt-qwen4-crown-up-0.7.2 | 057e3f0fc90d9a401993c104edfb88859b079b1f21ec1a8e5e83c0b4dede20cb (job hash gate) |
| crown-up2 | /nix/store/mnm623ihd43dwmwv83dz1a26126qxiqr-basalt-qwen4-crown-up2-0.7.2 | 207d4ea1060c8e158a95c5dc3e2748ae1c00bb62a0c172724cd677eff401b0e8 |
| crown-up2-tests | /nix/store/zgm44qm50abjdf6i1cqrzwblkixv3wsi-basalt-qwen4-crown-up2-tests-0.7.2 | ctest 135/135 on gremlin-4 (`qwen4exp_dflash2_proposal_test` passed); mid_chain_parity sha256 6b7574fd146b3d7bb645ed28b6ef866b687527ec28f795999c27436bbe356aec |

Built with `tools/infra/sched.py build` on gremlin-4 (tests, loop-004725, 1135 s) and the engine through the same script; the GC-root step was refused (`MAX_GB=60` over all roots), the store paths are valid on gremlin-4 and were shipped to esnixi with `nix-store --export | ssh root@192.168.133.3 nix-store --import`.

## GPU jobs

| job id | state | verdict |
|---|---|---|
| 20261212-010946-crown-up2-ownership | succeeded (attempt 1; `state` file read) | `verdict` file: pass. Parts read from run dir `/var/lib/foxfire/crown/up2/run-20261212-010946-crown-up2-ownership`: hash pass, eq pass, basin pass (lv01_smoke resident vs streamed `VERDICT pass`) |

Job parts (script `tools/crown/jobs/job_crown_up2.sh`): hash gate (crown-up2, crown-up, arm F, tests binaries), greedy equivalence crown-up (ctl) vs crown-up2 (new) over spec0 and dflash8, kinds text,code,reasoning,json,tool, conc 1 and 6,
BASIN resident vs streamed. The grader reads `probe.json` fields built from the engines' own server log lines (`session is up (engine 0.7.2)`, `acc=` lines): both arms loaded in both modes, both dflash8 arms show 46 speculative windows with acceptance > 0.
Greedy output hashes (sha256 prefixes) are identical between crown-up and crown-up2 for all five kinds in both modes (text b1c2c209, code fe927bb4, reasoning 1140dadb, json b64e0afb, tool 935f5ab7), and spec0 equals dflash8 inside each arm.
dflash8 acceptance read 79.7% (crown-up, 4.68 tokens/window) and 78.9% (crown-up2, 4.56 tokens/window) over the same 46 windows; the output tokens are equal, so the difference is in which drafts were proposed per window under concurrency 6, not in verified output. It is not a performance claim and was not repeated.
The job does not exercise sampled (temperature > 0) decode, the path #2284 changes; sampled correctness rests on the host test (ctest) and the code reading above. Re-hash on esnixi after the job: crown-up2 bin/basalt 207d4ea1060c8e158a95c5dc3e2748ae1c00bb62a0c172724cd677eff401b0e8.

## FEAT-002: #2385, #2387, #2331, #2322, #2323, #2380 (RECLAMATION acquisitions)
Re-fetched 2026-12-12: every PR head is unmoved from the researched head. origin/main moved from `35b7a4bb4291dcfa26a311eb4f254dc009988467` to `b6436f835468378d1444f9f62e68b134ca8d4bda` (no effect on these items: each PR was ported from its own head).
All six PRs sit on main after v0.7.3; crown-up is v0.7.2-based. Ported with `git cherry-pick -x` onto basalt branch `crown-up2` (after FEAT-001's `28eae267f`), one patch dir each, stacked in `crownUp2` after `up2284-dflash2-ownership`.
### Items
| PR | head (current = researched) | own commits | prerequisites ported (cherry-pick -x) | default | switch | patch dir (basalt commits) |
|---|---|---|---|---|---|---|
| #2385 wide-window HC8/HC_FP8 | 83efb33005c130338c49269f18eabea003912b08 | 83efb3300 | 9724cb601 (hc read: stream-route combine once a feature, 2-token windows defer their combine; its message reports 2212704/2212704 identical values) and 56bd3f2cf (wide-window hc8 path in hc_fused_read, which #2385 rewrites); without them #2385 conflicts in hc_fused.cu | on (exact) | none | `up2385-hc-wide-window` (f8f9f2f28, de0d06857, 9ee6abafe) |
| #2387 fused BF16 router/shared-expert gate | 78446da3870d4ee8e4dedfcb76f457a728198ef7 | 78446da38 | none (clean) | on (exact) | none | `up2387-bf16-router-gate` (2fdf164ca) |
| (gates) | - | - | - | - | defines `BASALT_QWEN4_COST_DEPTH`, `BASALT_QWEN4_PREFILL_YIELD`, `BASALT_QWEN4_REPLY_REUSE` (`include/basalt/models/qwen4exp/up2.hpp`, `=1` only) and one start-up log line per gate that is on | `up2gates-env` (e0b7649b6) |
| #2323 cost-aware speculative depth | 86a606e459ac5854a3b9aca94abc527d19572b4c | 86a606e45 | none | off (policy) | `BASALT_QWEN4_COST_DEPTH=1` | `up2323-cost-aware-depth` (4c84edce9) |
| #2331 interruptible long-context prefill | fe7225b8f688d62247f2f8f10fb6b3b034e049cf | fe7225b8f | none | off (policy) | `BASALT_QWEN4_PREFILL_YIELD=1` | `up2331-interruptible-prefill` (e6d1d6e85) |
| #2380 committed reply reuse | 351db7932d1580f7181fd79d65f7020318ba20a0 | ef6252fe7 (code), 351db7932 (docs) | none | off (policy; output equality with the default path not measured) | `BASALT_QWEN4_REPLY_REUSE=1` | `up2380-reply-reuse` (44a5927c9, 7e4144b81) |
| #2322 solo DFlash2 graph reuse | 283634b33aad1164197d6eb936e013f03e238612 | 283634b33 | **blocked by dependency** | - | - | none |
### Applicability, local changes and conflicts
- **#2385** changes only `hc_fp8_mix.cu`, `hc_fused.cu` and their parity test (plus the prerequisites' `record_moe.cpp`/`record.hpp` hook for the deferred combine). No local CROWN patch touches these files: AS-03 PAD+HALF and #2230/#2232 live in `mid_chain.cu`, `attn_chain_kernel.cuh`, `record_layer.cpp`, which none of the three commits touch. Applied without conflict once 9724cb601 and 56bd3f2cf are in. Exact by its own parity programs (job below); on by default.
- **#2387** touches `src/kernels/cuda/native_bf16.cu` and `mmvf_multi_parity.cpp` only (the x2048 pair kernel keeps the single-row FMA and reduction order; RB chosen per occupancy wave). No local patch touches them. On by default.
- **#2322** routes the solo draft through `draft_batch` so it reuses the batch draft's captured CUDA graph. That graph capture is upstream cc674b300 (`emit_draft_pass`, `BatchGraph`, `destroy_batch_graphs`, 143 lines in `dflash2.cpp`) plus d670e483e (gqa warm-up before capture). FEAT-001's #2284 port deliberately left cc674b300 out, and cc674b300 conflicts with the #2284 port in `dflash2.hpp/.cpp` (`retire_scratch`, `launch_gen_`, `draft_ok` error checks against the graph's unchecked copies). Without the capture, #2322 changes only who calls `draft_batch` and gives no reuse. Blocked by dependency on cc674b300 (and d670e483e); acquiring it is a separate port that would have to re-establish #2284's error checks inside captured graphs. Not ported, no patch dir.
- **#2323** applies to the solo DFlash2 path: upstream turns the cost-aware `DraftRule` on by default for DFlash2 (`solo_rule_on_ = !reproducible && (df_on && !dm_on || mtp_rule)`), and `own_window` then picks the window by expected tokens per ms using the drafter's bin table. That is a policy change of draft depth, so the local port puts the DFlash2 term behind `BASALT_QWEN4_COST_DEPTH=1`; with it off, `solo_rule_on_` is `mtp_rule` as in crown-up. Conflicts resolved by hand in `qfn_engine.hpp` (kept #2284's `clear_solo_proposal`, `solo_drawn_slot_`, plain `bool read_others_`; added `solo_last_b_`) and `qfn_solo.cpp` (kept #2284's `take` error path; added `update_solo_rule` as `QfnEngine::`). The `draft_cum.hpp` changes (NaN guards in `draft_cum_acc`; `draft_rule_chance` now clamps `hist` to [0.02, 0.98]; `skip_drafts` and `window` refuse a rule that is off or has non-positive costs) are in the shared header and unconditional. `draft_cum_acc` changes only for NaN or negative input; the `DraftRule` functions are reached only when the rule is on (`--exp mtp_rule=1` or the gate), where the `hist` clamp can change MTP window choices relative to crown-up. The AS-04 switches (`SPEC_ROWS`, `LANE1_WS`, native window rows) are untouched. #2323's `DraftRule` window and #2284's ownership binding both act in `solo_draft_block`: the port keeps the ownership record first.
- **#2331** applies: crown-up reads a lone admission as one part (`prefill_alone_rows() == 0`). The PR reads it in 65536-row parts (`kAloneRows`), none under 16384 (`kAloneMinRows`, `prefill_alone_min_rows`, `plan_prompt_grid`), so a shorter request can make it give way (BYIELD) between parts. That changes scheduling policy and, per the PR's own doc, can change rounding where a part is short; so both `prefill_alone_rows` and `prefill_alone_min_rows` return the crown-up values unless `BASALT_QWEN4_PREFILL_YIELD=1`. The local port adds one log line per part (`alone: the prompt read goes in parts; part A..B of N tokens`) as evidence. **Local interaction:** the production FOXFIRE switch `BASALT_QWEN4_PROMPT_WHOLE=1` makes `QfnSession::prefill_window_rows()` return 0, and #2331's alone grid is `prefill_window_rows() > 0 ? 65536 : 0`; under PROMPT_WHOLE=1 #2331 is inert even with its switch on. RECLAMATION must unset PROMPT_WHOLE (reads beside running slots then go in 8192-row chunks again) to use #2331. `prompt_window.hpp`, `session_engine.cpp`, `adapter.hpp` changes are generic and keep crown-up behavior with `alone_min_rows == 0`. Conflict only in `qfn_session.hpp` (rename).
- **#2380** applies: when a conversation's next turn is admitted to a slot other than the idle slot that holds it, crown-up copies only that slot's turn checkpoint (prompt end) and reads the reply again; the PR copies the slot's committed end (cells plus running state, `copy_idle_end`) when the suffix is within `--short-read` (64) rows and the slot's next pick matches. Eligibility (`idle_copy_limit`) excludes DFlash2, DMTP, peers, layer splits, multi-GPU and every KV other than `int8`, and needs MTP batch speculation; the port also requires `BASALT_QWEN4_REPLY_REUSE=1`. Off, `idle_copy_limit()` returns 0 and `idle_tail` is false, so `copy_from_slot` gets the checkpoint as in crown-up. Applied without conflict (rename of `Session::` to `QfnSession::` only). Not applicable to the NVFP4-KV and DFlash2 production configuration as written.
- **crown-mem (read only, branch `crown-mem`, not merged):** `git merge-tree` of crown-up2 with crown-mem conflicts in `src/models/qwen4exp/serve/batch.cpp` from FEAT-001's #2284 commit onward, and also in `src/models/qwen4exp/serve/qfn_serve.cpp` from the gates commit onward (the `init_slots` tail where the gate log lines sit). `session_engine.cpp`, `state.hpp`, `request_restore.cpp`, `qfn_session.cpp`, `qfn_session.hpp`, `qfn_slots.cpp`, `qfn_engine.hpp`, `adapter.hpp` auto-merge. Unmerged, expect conflict in batch.cpp and qfn_serve.cpp.
### Build
Flake worktree commits: `b9e726b` (crownUp2 list, tests attr installs `hc_fp8_mix_parity`, `hc_fused_parity`, `mmvf_multi_parity`), `ddc6106` (gate log lines), `415d3cb` (#2331 per-part line). Built with `tools/infra/sched.py build` (engine on gremlin-3, 277 s; tests on gremlin-4); GC-root step refused (`MAX_GB=60`), paths valid on the builders, shipped to esnixi with `nix-store --export | nix-store --import`.
`basalt-crown-up2-tests`: ctest **135/135 passed** (117.2 s), including `draft_cum_test` (#2323) and the `batch_plan_test` cases of #2331 (core and program suites).
| engine | store path | sha256 (re-hashed on esnixi after the job) |
|---|---|---|
| crown-up2 (FEAT-002) | /nix/store/dgxhhnar8b93rc7vqvmajarzmgm00k3n-basalt-qwen4-crown-up2-0.7.2 | bin/basalt 8319db9b5c57d5368e4eb7dc198b5018f1b5dbe33f1d89cbc6ff4259537277df |
| crown-up2-tests (FEAT-002) | /nix/store/hpbrckjxqhar03mbk2ks1jdhs1jq6jjs-basalt-qwen4-crown-up2-tests-0.7.2 | hc_fp8_mix_parity 6587ad89..., hc_fused_parity 107bcd35..., mmvf_multi_parity 84aa0ca2..., mid_chain_parity 8c762fbc..., dec_moe_parity c3e4b8a8..., kv_stream_parity 6ba96d3b... |
| crown-up (control) | /nix/store/51wdmzm2bsqs6kmyig9b90acj8522dj0-basalt-qwen4-crown-up-0.7.2 | 057e3f0fc90d9a401993c104edfb88859b079b1f21ec1a8e5e83c0b4dede20cb |
Superseded first build (not evidence): /nix/store/7nqphzxg2xf4w3kzhplx2xhriifblc40-basalt-qwen4-crown-up2-0.7.2 (sha256 5b37dc4c...), built from the stale loop-014441 stage that predates the gate log lines.
### GPU jobs (FEAT-002)
Script `tools/crown/jobs/job_crown_up2.sh` with `tools/crown/probe_up2.py`; env `/var/lib/foxfire/crown/up2/jobs/crown_up2.env` (FEAT-001's kept as `crown_up2.env.feat001`). Parts: hash, par, eq, basin, depth, yield, reply; the job verdict is pass only if all seven are pass.
| job id | state | verdict | parts and cause |
|---|---|---|---|
| 20261212-020426-crown-up2-items | unsuccessful | fail | hash, par, eq, basin pass; depth, yield, reply fail: the binary (5b37dc4c) was the stale first build, without the gate log lines (harness/build defect) |
| 20261212-052606-crown-up2-items2 | unsuccessful | fail | hash, par, eq, basin, depth pass; yield fail (a lone first request ran solo, not as a slot admission), reply fail (turns stayed in their own slot, no cross-slot copy) |
| 20261212-065644-crown-up2-items3 | unsuccessful | fail | hash, par, eq, basin, depth pass; yield fail (the job's `BASALT_QWEN4_PROMPT_WHOLE=1` zeroes the grid, see #2331), reply fail (same slot again) |
| **20261212-082809-crown-up2-items4** | **succeeded** (attempt 1, 10:47:19-10:53:08) | **pass** | hash pass, par pass, eq pass, basin pass, depth pass, yield pass, reply pass |
Evidence in job 20261212-082809-crown-up2-items4 (run dir `/var/lib/foxfire/crown/up2/run-20261212-082809-crown-up2-items4`; stdout and `probe.json` files read):
- par (#2385, #2387): exit status 0 for all three programs; `hc_fp8_mix_parity: 0 window/token mismatches (must be 0), checksum 91c88491db79ce2e`, `wide T=81..256 vs T=1: 0 mismatches (must be 0)`; `mmvf_multi_parity` last line `PASSED`; `hc_fused_parity 20 1 8 --check-only --stress 200` no stuck reads.
- eq (defaults, all gates off, #2385/#2387 on): greedy hashes equal crown-up in spec0 and dflash8 for text b1c2c209, code fe927bb4, reasoning 1140dadb, json b64e0afb, tool 935f5ab7 (conc 1 and 6); dflash8 46 windows in both arms (acceptance 78.7% crown-up, 79.5% crown-up2).
- basin: lv01_smoke resident vs streamed `VERDICT pass`.
- depth (#2323, `BASALT_QWEN4_COST_DEPTH=1`, dflash8 solo): engine line `up2: BASALT_QWEN4_COST_DEPTH=1, cost-aware draft depth active for solo DFlash2`; two 256-token requests, finite text; server lines `acc=62% dl=2.8` and `acc=49% dl=2.4`.
- yield (#2331, `BASALT_QWEN4_PREFILL_YIELD=1`, PROMPT_WHOLE unset, spec0): engine lines `alone: the prompt read goes in parts; part 0..65536 of 88038 tokens`, `slot 1's read gives way at 65536 of 88043 tokens`, and the resumed read `65536 reused + 22507 read`. The same three requests with the switch off show no part or up2 line; all three outputs (long1, long2, short) are byte-equal between switch on and off (reported as info).
- reply (#2380, `BASALT_QWEN4_REPLY_REUSE=1`, mtp3, int8 KV): engine line `slot 2 gave back 1983 tokens of this conversation (all it holds) in 6.5 ms` (1964 prompt + 19 reply tokens), then `prompt 2001 tokens = 1983 reused + 18 read`. Output equality against the switch-off path was not measured.
Probe tok/s (single short probes, not a performance claim): spec0 text conc 1 262.1 (crown-up) vs 262.6 (crown-up2); dflash8 text conc 1 364.7 vs 360.8.
Not covered: sampled (temperature > 0) decode; #2323/#2331/#2380 under the full production configuration (PROMPT_WHOLE, NVFP4 KV, DFlash2) together; #2380 output equality on/off.

## FEAT-003: reviews, #2384 audit, summary
### #2384 (distribution_agreement KLD): no affected dependency
The PR fixes `tools/distribution_agreement.py`, which guarded its KLD term with `pk > 0 and qk > 0` on log probabilities (never true), so it printed `KLD: mean 0, max 0`. No engine change.
- Local copy: `tools/wildfire/upstream_tools/distribution_agreement.py` is the unfixed byte copy from PR #1292 (sha256 `f41b17ef8f2408deef5fa7808b2bc6545fc57aa6f7ce9a7653223149eab200a6`; the guard is at lines 141-143). It is not patched.
- Local users: `tools/wildfire/agreement_parse.py` already documents this exact defect (its header, lines 7-9) and computes the KLD itself on `exp(logprob)`; the wildfire cells use that `kld()`. A search of `docs/crown`, `tools` and the `/var/lib/foxfire/crown` job scripts found the vendored tool only as copied files in basalt-tree snapshots and as a file name in the crown-mem prefix `plan.json` listings; no job script invokes it and no CROWN document cites a KLD printed by it.
- CROWN's KLD evidence (E1-E3, CR02, qualification) comes from the engine's `--kld` / forced-score logits and `forced_score_agreement.py`-style scoring, not from this tool. The `|dlogprob|` line the tool prints was already correct.
- Verdict: **#2384 does not affect any CROWN tool or number; no evidence is invalidated.** Optional hygiene (not done, outside this step): re-vendor the tool at the fixed commit and update its recorded sha256.
### Basalt 0.7.3 tensor-core attention versus BASIN and higher-precision KV
Sources read: 0.7.3 (`d569c5ced`) `qsa_dec_attn_body.inc`, `kv_stream.cu`, `verify_kernels.cu` against crown-up2 (v0.7.2-based). `git diff --stat v0.7.2 v0.7.3` over `src/models/qwen4exp` and `src/kernels`: 116 files, 3839 insertions, 1426 deletions; attention files `qsa_dec_attn_body.inc` (166 lines), `qsa_dec_fused_body.inc` (32), `kv_stream.cu` (97), `qsa_select.cu` (23).
What 0.7.3 adds (commits 631600e40, 9e0ab9b19, cc48d62c6, a4851c19e):
- `verify_attn` (the MMA kernel) gets an `FP4` template flag (0.7.3 `qsa_dec_attn_body.inc:878`). A resident NVFP4 pool's solo and batch decode windows read the raw 144-byte rows (8 blocks of 18 bytes, `NV4_ROWB`, line 768) with `cp.async` into a shared tile (`VSmem4`, line 815-823, stride `NV4_SROW = 160`), decode each 32-value block once to FP16 (E2M1 value times its E4M3 scale, `nv4_expand_block`, line 776; `e2m1x8_f16x2` and `nv4_scale_pair` now in `fp4_cvt.cuh`), and feed MMAs. Dispatch: `mode == 6 && G == 8` goes to `verify_attn_launch<false, true>` (line 1303) and the segment form `verify_attn_launch<true, true>` (line 1402-1403). `verify_attn_merge` turns the head back with `fwht256_regs` when pools are rotated. A new arch-specific library holds `qsa_dec_attn.cu`, and `fwht256.cuh` is split (46 lines).
- Streamed (BASIN) slots: `copy_seg_kernel` selects `runs_q4` for NVFP4/Q4_0 slots (0.7.3 `kv_stream.cu:253-262`) so streamed NVFP4 slots share batch windows, and resolve runs on parallel blocks with PDL linking (`resolve_part`, `resolve_kernel` grid `(chunks, queries)`, new `m.ctl[10]`/`ctl[12]` counters).
crown-up2 today (same as crown-up):
- `kv_mode_of` (`qsa_dec_attn_body.inc:1131-1139`) maps pools to modes 0 FP16, 1 INT8, 5 Q4_0, 6 NVFP4 (`p.kv_fp4`); K8V5 pools (`k_q80`) are not a mode there, they return -1.
- INT8 windows with `G == 8` already take the MMA `verify_attn` (lines 1307, 1402 region). NVFP4 windows take the scalar FP32 `attn_chunk_v2<6, true>` kernel, which stages the packed blocks into int8 rows (lines 1319-1322). That is the gap 0.7.3 closes.
- K8V5 attention is separate scalar code: `kv_mode = 7` in `qsa_decode_attn_body.inc:278,358` and `qsa_dec_fused_body.inc`; 0.7.3's MMA path has no K8V5 or Q8_0-K mode either (no `k_q80` reference in its `qsa_dec_attn_body.inc`).
- BASIN streaming copies bytes: `runs_k8v5`, `runs_int8` and `runs_q4` (`kv_stream.cu:39-68`, `copy_seg_kernel` at 235-244, already with `runs_q4` in the crown-up2 tree) copy whole pool runs (codes and scales) from the pinned host copy into slots with `copy_misses`; there is no transcoding. The resolve change in 0.7.3 reorders which thread claims which miss and which slot is chosen, not the bytes copied.
Answers:
1. Formats read by the new path: NVFP4 (raw E2M1 plus E4M3 scale blocks) only. INT8 already runs on the MMA path in crown-up2; Q4_0 does not use the FP4 flag; K8V5 and the CROWN-built Q8_0-K are not read.
2. Streamed reads preserve codes and scales exactly: yes, in both versions (byte copies of the same runs). The 0.7.3 attention kernel then decodes E2M1 times E4M3 scale to FP16, which is exact per element (the commit message states this).
3. BASIN mapping: residency and streaming map onto the new kernel unchanged, because the kernel reads the slot pool (`QsaAttnPools::k_q4`/`v_q4`), and BASIN fills that pool. The segment form (`SEG`) reads each row's own slot. No BASIN code needs to change for NVFP4; K8V5 would need a new FP-tile decode of Q8_0 K and Q5_1 V blocks and its own parity program, and would not be a port.
4. Exact? No. The scalar FP32 `attn_chunk_v2<6>` accumulates in FP32; the MMA kernel accumulates FP16 tiles with FP32 MMA accumulation and a different reduction order. 0.7.3 itself says "close to the FP32 reference" (`qsa_verify_attn_parity` mode 6). Outputs would not equal crown-up bit for bit, so it is a numerics change and, under Tier 0 rules, would have to be opt-in with a KLD/greedy-equivalence gate.
5. Small? No. It spans the FP4 template (about 90 lines in the body), `fp4_cvt.cuh`, the `fwht256` split, the arch-specific library move in `qwen4exp.cmake`, and `verify_attn_merge`, on top of the two-chain and compact-row context that the 0.7.3 tree around it assumes. Combined with point 4 it fails both "exact" and "small".
**Verdict: no port.** The 0.7.3 NVFP4 tensor-core attention is applicable to BASIN (same pools, byte-exact streaming) and is a RECLAMATION candidate only as its own opt-in item with a KLD and greedy-equivalence gate against crown-up; it does not serve K8V5 or INT8 higher-precision KV. 0.7.3's streamed-NVFP4 batch-window sharing is already present in crown-up2's `copy_seg_kernel`; its parallel resolve is a performance-only change that alters `KvStreamMap::ctl` use and was not taken.
### Issue #2343 (pre-resolved PLE slice): decision
The issue (RTX PRO 5000, C=16/32, `pc=0`, DFlash2) lists three optimizations: a BM=64 weight-cached HC `mix_up` kernel, a 4x16 BF16 GEMV for `cols == 2048`, and per-window host PLE slice pre-resolution. The first two are what #2385 (HC wide window) and #2387 (BF16 router/gate GEMV) acquired, so they are already in crown-up2. The third pre-resolves RAM PLE shard base slices once per verify window, removing per-token hash/table lookups in the host gather.
Local PLE path: `PleTable::gather_rows` and `gather_batch` (`src/models/qwen4exp/kernels/ngram.cpp:633-712`) issue the direct-read tickets or gather from RAM, and the acc patch `patches/crown/acc/0001` (#2224, `--exp ple_file=`) reads the BF16 safetensors table in place. Our table path is direct SSD reads (default `--ple-io direct`), not the issue's RAM shards with a map lookup per token, so its mechanism differs.
Profile search (docs/crown, docs/aftershock, tools/crown, esnixi `/var/lib/foxfire/crown`): the only measurement of host PLE time on the critical path is LV-04, `docs/leviathan/LV04_CAKE_PLE.md` (job 20261210-014906-lv04-ple, `state` file `succeeded`, `verdict` file `pass`; engine `ple_trace:` lines). Deployed DFlash2 c1: gather mean 213.4 us per window against about 9.3 ms per window (bound 2.3%, 4.2% under a STREAM load); `--ple-io ram` mean 24.8 us (+1.0-1.2% at c1, nothing at c6). Native batch c6: 97.6 us per window against about 12 ms, under 1%. `ple_async` was closed as negative on that evidence. AS02 (`docs/aftershock/AS02_LAUNCH_AHEAD.md:41`) shows the PLE host gather only as a launch-ahead refusal reason, not a timing. CR10 (`CR10_RECLAMATION.md:20`) records `--ple-io ram` as excluded for host RAM, with "nothing shows a decode cost".
No profile covers C=16 or C=32 with BF16/Q8_0 PLE; LV-04 stops at c6. **Decision: no investigation and no port.** Nothing shows the PLE lookup on the critical path at the batch sizes the issue targets in our configuration, the closest measurement bounds it at 1-2.3%, and the issue's measured gains come from the other two items which are already acquired. Reopen only if a profile at c>=16 shows the gather above run-to-run noise (0.3-2%); the LV-04 `ple_trace:` lines are the instrument.
### Summary of items
| item | head SHA | dependencies | applicability | local changes | patch dir / switch | gpuq job (state, verdict file) |
|---|---|---|---|---|---|---|
| #2284 DFlash2 proposal ownership | 1462fd58737b6c7505f437e1c786839dbbba3527 | none | applies (code reading; sampled DFlash2 path) | PR's batch-graph and chain parts dropped; renames | `up2284-dflash2-ownership` (on, exact for greedy) | 20261212-010946-crown-up2-ownership: succeeded, pass |
| #2384 KLD diagnostic | not fetched as a branch (page read) | none | not applicable: vendored tool unused for CROWN numbers | none | none | none |
| #2385 wide-window HC8/HC_FP8 | 83efb33005c130338c49269f18eabea003912b08 | 9724cb601, 56bd3f2cf | applies | none beyond ports | `up2385-hc-wide-window` (on, exact) | 20261212-082809-crown-up2-items4: succeeded, pass (par, eq) |
| #2387 fused BF16 router/gate | 78446da3870d4ee8e4dedfcb76f457a728198ef7 | none | applies | none | `up2387-bf16-router-gate` (on, exact) | items4 (par, eq) |
| #2331 interruptible prefill | fe7225b8f688d62247f2f8f10fb6b3b034e049cf | none | applies; inert while `BASALT_QWEN4_PROMPT_WHOLE=1` | gate; per-part log line | `up2331-interruptible-prefill`, `BASALT_QWEN4_PREFILL_YIELD=1` (off) | items4 (yield): succeeded, pass |
| #2322 solo DFlash2 graph reuse | 283634b33aad1164197d6eb936e013f03e238612 | upstream cc674b300 (batch-draft graph) + d670e483e, conflicts with #2284 port | blocked by dependency | none | none | none |
| #2323 cost-aware depth | 86a606e459ac5854a3b9aca94abc527d19572b4c | none | applies (solo DFlash2 policy) | DFlash2 term behind gate; `draft_cum.hpp` guards unconditional | `up2323-cost-aware-depth`, `BASALT_QWEN4_COST_DEPTH=1` (off) | items4 (depth): succeeded, pass |
| #2380 committed reply reuse | 351db7932d1580f7181fd79d65f7020318ba20a0 | none | applies only to MTP batch spec + int8 KV; not the NVFP4/DFlash2 production config | gate | `up2380-reply-reuse`, `BASALT_QWEN4_REPLY_REUSE=1` (off) | items4 (reply): succeeded, pass |
| gates | - | - | - | `up2.hpp` env gates and start-up log lines | `up2gates-env` | items4 |
| 0.7.3 tensor-core attention | v0.7.3 d569c5ced7a43baa8f12f4cbddf7a01e9a1a8718 | FP4 template, fp4_cvt, fwht split, cmake library | applicable to BASIN NVFP4 only; not exact, not small | none | no port | none |
| #2343 PLE slice | issue page read | none | not supported by any profile | none | no port | none (LV-04 job 20261210-014906-lv04-ple: succeeded, pass, cited for evidence) |
Jobs 20261212-020426-crown-up2-items, 20261212-052606-crown-up2-items2, 20261212-065644-crown-up2-items3: state `unsuccessful`, verdict `fail` (harness or build defects, fixed and resubmitted; see GPU jobs (FEAT-002)). Every state and verdict above was read from `/var/lib/foxfire/gpuq/jobs/<id>/state` and `verdict` on esnixi during FEAT-003.
| engine | store path | bin/basalt sha256 |
|---|---|---|
| crown-up2 (final) | /nix/store/dgxhhnar8b93rc7vqvmajarzmgm00k3n-basalt-qwen4-crown-up2-0.7.2 | 8319db9b5c57d5368e4eb7dc198b5018f1b5dbe33f1d89cbc6ff4259537277df |
| crown-up2-tests | /nix/store/hpbrckjxqhar03mbk2ks1jdhs1jq6jjs-basalt-qwen4-crown-up2-tests-0.7.2 | ctest 135/135 |
| crown-up (control) | /nix/store/51wdmzm2bsqs6kmyig9b90acj8522dj0-basalt-qwen4-crown-up-0.7.2 | 057e3f0fc90d9a401993c104edfb88859b079b1f21ec1a8e5e83c0b4dede20cb |
The FEAT-001 engine `207d4ea1...` (`/nix/store/mnm623ii...`) is superseded by the final engine. Final checks: `nix eval --raw .#packages.x86_64-linux.basalt-crown-up2.outPath` in the flake worktree (HEAD 64e69e2) returns the final store path above, and the tests attr returns the tests path; `nix path-info` on esnixi lists both paths; `sha256sum` on esnixi of both `bin/basalt` files matches the table. The flake worktree was not changed in FEAT-003, so no rebuild was needed.
Handoff for the RECLAMATION merge: basalt branch `crown-up2` (`/tmp/wt-crown-up2`, tip `7e4144b81`) and flake branch `crown-up2` hold everything; not merged into overclock. crown-mem will conflict in `serve/batch.cpp` and `serve/qfn_serve.cpp` (see FEAT-002).
