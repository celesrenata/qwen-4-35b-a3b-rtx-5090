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
(#2384, the KLD diagnostic correction, is audited in FEAT-002/FEAT-003.)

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
