# CR-04 upstream ports (FEAT-002 serve, CPU and draft-vocabulary PRs; FEAT-003 GPU PRs and validation)

Ported by hand-free `git cherry-pick` into the basalt crown-up tree (base 8d517bca) and exported as `patches/crown/up<N>-<name>/` in the flake worktree (branch crown-up). Head SHAs were fetched with `git fetch origin pull/N/head`; every head equals the researched SHA.

| PR | Researched head (DIRECTIVE §7) | Current head (fetched 2026-12-11) | Own commits | Verdict | Patch dir | Local changes |
|---|---|---|---:|---|---|---|
| #2252 monitor buffering | f63e9fa361cd3b5b8ab033149a7876469880a8fe | f63e9fa361cd3b5b8ab033149a7876469880a8fe (equal) | 1 | accepted | up2252-monitor | none; applies clean |
| #2219 FIFO cancellation | 2c37496d09459efc118aff877816e6d27c83ec22 | 2c37496d09459efc118aff877816e6d27c83ec22 (equal) | 2 | accepted | up2219-fifo-cancel | none; applies clean beside our Responses/allowed_tools edits (different files: service.py vs api/responses.py, handler.py) |
| #2253 worker synchronization | 87b1b2a70fd06b6bd92566a214fbe0ab2faaff3c | 87b1b2a70fd06b6bd92566a214fbe0ab2faaff3c (equal) | 2 | accepted | up2253-worker-sync | none; our tree has `cpu_warm.cpp`, `idle_start` and `pool_stress` as the PR expects. Read: slice jobs never wait, share jobs wait for `ready` and are claimed only after every slice job (index-order claims), `stop` ends the wait. `idle_start` takes a job count and defaults to the old one-per-worker count. |
| #2251 grammar CPU optimization | d88765e05c07cc8f0198e2b6298f9b6de4ff0418 | d88765e05c07cc8f0198e2b6298f9b6de4ff0418 (equal) | 1 | accepted | up2251-grammar | none; applies clean. Output identity is covered by the PR's added grammar_test/grammar_guard_test cases (grammar_tests passed). |
| #2177 runtime draft vocabulary | 84b5380cb1d99cba1ce3a96b8208da3906142f15 | 84b5380cb1d99cba1ce3a96b8208da3906142f15 (equal) | 10 | accepted with local changes | up2177-draft-vocab (12 patches) | (1) `help.cpp` conflicts resolved by keeping our `--drafter` text and the PR's final `--draft-vocab` text. (2) The PR edits `load/engine_run.cpp`; in this tree that code is `load/qfn_run.cpp`, picked up by git's rename detection. (3) `dflash2_listed_rows` (in the PR's context) does not exist here and was left out. (4) Patch 0011: the PR makes the DMTP head refuse a given list through `vocab_`, but this tree's `DmtpDrafter` has no list, so it got a `list_given` flag set from `srcs.mtp_draft_vocab.held` in `sessions.cpp`; the first build of the PR as picked failed at `dmtp.cpp` (`vocab_` undeclared). (5) Patch 0012: the refusal in 0011 sat after the int8 top-k head's early `return true`, so `--drafter dmtp` with the int8 head accepted `--draft-vocab` and ignored it. `DmtpDrafter::bind` now asks `dmtp_list_refusal(list_given)` (dmtp_checks.hpp) first, so every DMTP head refuses a given list. |
| #2230 SM120 mid-chain staging | 6ed0c1afc2e184b3e8e1f1ba58403688f3384826 | 6ed0c1afc2e184b3e8e1f1ba58403688f3384826 (equal) | 1 | accepted | up2230-midchain-staging | none; `git cherry-pick` applied clean on our AS-03 PAD+HALF `mid_chain.cu`/`attn_chain_kernel.cuh` (see the synchronization review below) |
| #2232 GDN lazy-commit fork | 71995133d91a2f2a571c1702c711e4aece8cfb85 | 71995133d91a2f2a571c1702c711e4aece8cfb85 (equal) | 1 | accepted | up2232-gdn-fork | none; applies clean (record_moe.cpp, record_layer.cpp, dec_moe_host.cuh, verify_kernels.cu, dec_moe_parity.cpp) |
| #2194 24K draft vocabulary | 601a78cd2f81785b5485975e98e05dd7a0070171 | 601a78cd2f81785b5485975e98e05dd7a0070171 (equal) | 1 | accepted as a second list | up2194-draft-vocab-24k | The PR rewrites `data/draft-vocab/qwen4-mtp.txt`. Here the new list is added as `data/draft-vocab/qwen4-mtp-24k.txt` and the default `qwen4-mtp.txt` (106,056 ids) is unchanged. |

No PR rejected.

## What `--draft-vocab` does here

* The file is int32 ids (the converter's `--draft-vocab` form), not the `.txt` in `data/draft-vocab/`. `tools/crown/draft_vocab_bin.py IN.txt OUT.bin` writes it and applies the engine's `draft_list_check` rules (ids in range, none twice, at most two ascending runs, at most n_vocab - 1024 ids). Results: `qwen4-mtp-24k.txt` -> 24,000 ids, 96,000 bytes, sha256 `30f10720df944a7ab3d9ec924788bafc78053cac9e7c77620d090a9fa71e911e`; `qwen4-mtp.txt` -> 106,056 ids, sha256 `abf73ea2085b82c1df846868c2e98dcd659ebf6103de694edbc544f6a43a4fbe`.
* The list only chooses which rows the draft head scores. The verifier still scores every token with the target. A head that scores the whole vocabulary (screened or Q4, the dflash2 and DMTP block heads) refuses a given list at bind instead of ignoring it. The DMTP drafter has no list of its own in this tree, so it refuses a given list for every head (the int8 top-k head included, since patch 0012). With the default DMTP drafter `--draft-vocab` is therefore refused; use `--drafter mtp` (or dflash2 where its head is listed) with it.

## Checks (commit 33549bb and 0011 fix)

* pytest `serve/tests/test_monitor.py test_queue_keepalive.py test_responses.py`: 56 passed.
* Scratch worktree at c696074a: `git am` of the 24 base patches and the 17 crown commits succeeded and the tree equals basalt crown-up HEAD.
* `basalt-crown-up-tests`: ctest 134/134 (new: `qwen4exp_draft_list_test`; `pool_stress` 21 s, `grammar_tests` pass), tests output `/nix/store/hz9mky1i6mcj6lnywdmpz6n8q6y7q10k-basalt-qwen4-crown-up-tests-0.7.2`.
* `basalt-crown-up`: `/nix/store/d7yhbxrfpr389846244daq1bpp4az290-basalt-qwen4-crown-up-0.7.2`, bin/basalt sha256 `118bc80a1db431f86e8b619f0913f11e60ff410502bcb22753d099cd3d881f6d` (hashed on gremlin-4; not yet on esnixi).
* GPU validation (spec equivalence, `--draft-vocab` loading and refusal runs) belongs to FEAT-003.

## FEAT-003: #2230 and #2232 (GPU)

Heads fetched again on 2026-12-11: #2230 `6ed0c1afc2e1`, #2232 `71995133d91a`, both equal to the researched SHAs, one own commit each (`git log $(git merge-base origin/main pr/N)..pr/N`). Basalt commits on crown-up: 79d2b4356 (#2230), 001283827 (#2232). Flake worktree commits acb44bc (patch dirs, crownUp, tests attr installs mid_chain_parity and dec_moe_parity) and the diagnostic attr `basalt-crown-up-no2230-tests` (crown-up without #2230).

### #2230 synchronization review (against our AS-03 PAD+HALF kernels)
* What changes: the out phase stopped staging the recurrence's q8_1 rows (`P.lyq`) into shared memory with a bulk copy (`hop_copy`: `spin_ge` on `C_REC`, `fence.proxy.async.global`, `mbar_expect_tx` + `bulk_g2s` on `P.oxbar`, then `MW(&P.oxbar, PB_OX)`). It now does `spin_ge(&c[C_REC], R_HV)` on thread 0, `cbar()`, then all 512 threads copy with plain 16-byte loads and stores, then `cbar()`.
* Producer to consumer, across CTAs: the rec CTAs write `lyq` with generic stores, `cbar()`, then thread 0 does `redrel(&c[C_REC])` (a release). The out CTA's thread 0 does `ld.acquire.gpu` in `spin_ge`, and `bar.sync 1, 512` hands that acquire to the CTA's other threads. The plain loads that follow come after the acquire and the barrier. The removed `fence.proxy.async.global` was only needed because the old reader was the async proxy (the bulk copy). Generic loads need no proxy fence.
* Shared-memory hazard: the stores to `sm + P.geo.ox` are followed by `cbar()` before any reader (the `xsm` reads in the tile loop). The region was the bulk copy's destination before, so the layout is unchanged. Before the stores, `cbar()` after `spin_ge` orders them after earlier users of the CTA's smem in the same pass. The `ox` region sits below `OFF_PERM` by the same `oxs` test as before, so it does not overlap the `MPerm` tail or the slot ring.
* Barriers: `oxbar` was used only by `hop_copy`. The PR removes its `mbar_init`, its `MPerm` field and the `PB_OX` parity bit, and renumbers `PB_OW` from 9 to 8. Our tree has no other user of `oxbar`, `PB_OX` or `hop_copy` (grep over src/), and `PB_OW` is used only through `MW(&P.ofull, PB_OW)`. The parity register therefore stays consistent. The non-`oxs` path (reads `lyq` through L1) keeps the same wait as before: the `spin_ge` was in its `else` branch and is now shared.
* PAD+HALF indexing: our AS-03e changes are in the pair and tile phases (`xf.d8[...]` reads of `xd` with `oxs`) and are not touched. The staged bytes and their offsets (`T * nb32 * kQ81` from `P.geo.ox`) are the same as the bulk copy's, so the readers see the same layout. The PR's `static_assert` (an x row is whole 16-byte words) holds for `O_NIN` here.
* GPU evidence: `mid_chain_parity` exit 0 with `mid_chain_parity: bitwise` in jobs 20261211-052840-crown-up-validate and 20261211-072018-crown-up-validate2. synccheck (1 iteration): `ERROR SUMMARY: 0 errors`, 90 parity lines all `0 differing bytes`, 12 in-place lines all 0 (job 20261211-074908-crown-up-san). Under the tool the program then stops in its bench section (`Q6_K triple, T=3`), the same with and without #2230.
* racecheck: it does not finish in 3000 s (1 iteration) on crown-up or on crown-up without #2230 (job 20261211-074908-crown-up-san). It reports hazards on both arms: 1 site with #2230 and 18 without. The crown-up site is write `+0x2f20` against reads `+0x86a0...` in `k_mid<2,14,14,14,false>`. In the SASS (cuobjdump 13.3), `+0x2f20` is `UBLKCP.S.G` (the slot ring's bulk weight copy) and the reads are `LDS.U16` after `SYNCS.PHASECHK.TRANS64.TRYWAIT` on the same mbarrier (`+0x17c00`). That is the mbarrier-completed bulk copy pattern, which racecheck does not model. It is unrelated to #2230's plain-load staging, and #2230 removes one such bulk copy. racecheck is therefore not a gate. synccheck and bitwise parity are the gates.
* Verdict: accepted on bitwise parity (`mid_chain_parity: bitwise`), synccheck with 0 errors, and the SASS reading above. Limit: racecheck never finished (3000 s) on either arm, so the statement that the reported hazard is the UBLKCP/mbarrier pattern rests on reading SASS, not on a completed dynamic race run. #2230 is not shown race-free by a tool. It is shown not to change any output byte in the parity program and to leave synccheck clean.

### #2232 ordering review (against our AS-04 SPEC_ROWS / HAWKEYE verifier)
* What changes: in `Verifier::WindowRecorder::post(l)` the fork of `gdn_commit_lazy` for layer l+1 (event `lz_fork_` on `cs`, wait on `lz_s_`, `cudaEventRecord(lz_join_, lz_s_)`, `lz_open = true`) moves from before the routed-expert launches to after them, inside `if (dm)` after the side streams are joined (`ev_join_`, `ev_ring_join_`). Its grid is capped at `max(1, fin_blocks_ / 2)`. `pre(l)` sets `ra.xq = nullptr` on tile layers in the ring-beside path, and `dec_moe_route` then launches one block when `mode == 1 && xq == nullptr && sh_gw == nullptr` (plan only).
* Joins are unchanged and still cover every reader: `pre(l+1)` does `cudaStreamWaitEvent(cs, lz_join_)` for a lazy layer before its mid chain or GDN read (record_layer.cpp), and refuses to record the mid chain beside an open branch (`mid_ok && lz_open`). `run()` joins an open branch after the last layer (record.cpp), before the head, the layer-split hand-off and the drafter taps. The destructor synchronizes `lz_s_`. The fork is recorded later on `cs` than before, so it depends on strictly more work, and the join points are the same.
* Rollback and checkpoint restore: these are recorded after `run()` returns, on `cs`, so they sit behind the final join. SPEC_ROWS and HAWKEYE change which rows the verifier window has, not this stream structure. `lazy` is off for batch windows (`!v_.batch_rec_ && cs == v_.cs_`), as before.
* `ra.xq = nullptr`: in this path the tile layers read `mixed_` (gate_up_tile on `v_.mixed_`), and `rp` (the ring copy) is taken from `ra` before the change, so the ring still gets `xq`. The PR adds a check to dec_moe_parity (`plan-only route T=`), and it passed.
* GPU evidence: `dec_moe_parity --nvfp4` and `--a3b` exit 0 with `dec_moe_parity: all bitwise equal`, 11 `plan-only route` lines all bitwise equal (job 20261211-072018-crown-up-validate2). Greedy hashes equal crown-base for every kind in spec0 and dflash8.
* Verdict: accepted. Its throughput claim (~9.5% native on RTX PRO 6000) was not measured here. See the probe below.

## Engines
| Engine | Store path | bin/basalt sha256 (re-hashed on esnixi) |
|---|---|---|
| crown-base | /nix/store/5ms3px5pgws39l4yw54gdq4bn86wyvxs-basalt-qwen4-crown-base-0.7.2 | 421d9556c7c614cc4995866433b154a8321ff7b20e629c4d5bf8f165c10f0942 |
| crown-up (all 8 PRs, patch 0012; flake bff5f71) | /nix/store/51wdmzm2bsqs6kmyig9b90acj8522dj0-basalt-qwen4-crown-up-0.7.2 | 057e3f0fc90d9a401993c104edfb88859b079b1f21ec1a8e5e83c0b4dede20cb |
| crown-up-tests | /nix/store/aq6w5yq09gi1m6irkq38q81yrcydmddj-basalt-qwen4-crown-up-tests-0.7.2 | ctest 134/134 (gremlin-4, `source_to_closure.sh`; `qwen4exp_draft_list_test` passed with the new DMTP refusal cases); mid_chain_parity 7ced3daa..., dec_moe_parity 03d8cdc9... |
| crown-up-no2230 (engine, probe arm) | /nix/store/820dx1r6gh2y12q6fwbk3qjf4fmda6gz-basalt-qwen4-crown-up-no2230-0.7.2 | 998a6281bcd44ec7f93e608fd723443d0c5f7da9aaa0573f87a32cedd1091c28 |
| crown-up-no2230-tests (diagnostic) | /nix/store/mni2a9cyyg766vxm7v7aamspjk42cmcn-basalt-qwen4-crown-up-no2230-tests-0.7.2 | ctest 134/134 |

The FEAT-002 engine d7yhbxrf (sha256 118bc80a) and tests hz9mky1i are superseded. So are x6i90b9k (sha256 4e369808) and 25l42y2r, which were validated in validate3 and replaced by 51wdmzm2 and aq6w5yq0 after patch 0012.

## GPU validation jobs (gpuq, esnixi)
| Job | State | Verdict | Parts |
|---|---|---|---|
| 20261211-052840-crown-up-validate | unsuccessful | fail | hash, eq, vocab dflash8 (both lists), basin, serve pass; mid_chain_parity bitwise; harness defects: dec_moe_parity run without a mode argument (usage, exit 2), DMTP refusal probe on a pack with no dmtp section, racecheck timeout |
| 20261211-072018-crown-up-validate2 | unsuccessful | fail | hash, parity (mid_chain + dec_moe --nvfp4/--a3b), eq, basin, serve pass; vocab failed only on the DMTP probe (pack has no dmtp section); sanitizer failed on the racecheck timeout |
| 20261211-074908-crown-up-san | succeeded | pass (diagnostic) | racecheck/synccheck crown-up vs crown-up-no2230, see the #2230 review |
| 20261211-122104-crown-up-validate3 | succeeded | pass | final gate, every part pass: hash, parity (mid_chain bitwise, dec_moe --nvfp4/--a3b all bitwise equal, 11 plan-only lines), synccheck (0 errors, 90/90 parity lines 0, 12/12 in-place 0), eq (spec0 and dflash8, all five kinds equal to crown-base), vocab (default and 24K lists load, all five hashes equal crown-up spec0), basin (`VERDICT pass`), serve (56 tests OK) |

| 20261211-172457-crown-up-validate4 | succeeded (empty) | none | submitted by mistake with no script file; it ran nothing and is not evidence |
| 20261211-172506-crown-up-validate5 | succeeded | pass | final gate on the rebuilt crown-up 51wdmzm2, every part pass: hash (crown-up, crown-base, arm F, no2230), parity (mid_chain bitwise, dec_moe equal), synccheck (0 errors, 90/90 parity lines 0, 12/12 in-place 0), eq, vocab, basin, perf, serve (56 tests OK) |

Graders in validate5 (`tools/crown/jobs/job_crown_up.sh`): engine identity is the binary's own `--help` (crown-up names `--draft-vocab` twice, crown-base never) plus each server's `session is up (engine 0.7.2)` line and the cmd. The list in use is the engine's `draft vocabulary: 106056 tokens from <file>` or `24000 tokens from <file>` line, plus `draft head over 40282 / 24000 listed tokens`. The default list logs `draft head over 40282 listed tokens` with or without the flag, so only the first line proves the flag was read. Speculation ran: dflash8 with the default list 16 windows, acceptance 81.0%, 4.78 tokens per window; with the 24K list 16 windows, 81.3%, 4.77; the eq runs 46 windows, 77.9% (crown-base) and 79.4% (crown-up). The graders require windows > 0, acceptance > 0 and more than 1 token per window.

Greedy spec0 hashes for crown-base and crown-up are identical for every kind (validate2 and validate3): text b1c2c209a1, code fe927bb4b6, reasoning 1140dadb91, json b64e0afb20, tool 935f5ab742. dflash8 hashes are equal between the engines. dflash8 with `--draft-vocab` gives the same five spec0 hashes with the default list and with the 24K list. The engine's own lines show the lists in use: `draft vocabulary: 106056 tokens` / `draft head over 40282 listed tokens`, and `draft vocabulary: 24000 tokens` / `draft head over 24000 listed tokens`. Acceptance was 81.4% with the default list and 80.9% with the 24K list (validate3; 78.0% and 79.5% in validate2). BASIN resident vs streamed: `VERDICT pass`. Serve unittest (test_monitor, test_queue_keepalive, test_responses): 56 tests OK.

The DMTP refusal of a given list (#2177 patches 0011 and 0012) is tested on the host in `draft_list_test` through `dmtp_list_refusal`, the function `DmtpDrafter::bind` calls first (no list given: nothing refused; list given: refused). No test runs `bind` itself calling it: that needs a DMTP drafter and a pack with a dmtp section, and the candidate pack has none. The call in `bind` is checked by reading and by the build.

### Native decode probe, validate5 (spec0, conc 1, text, 8 requests, 2 alternating rounds; a probe, not a matrix)
| engine | round 1 | round 2 | mean tok/s |
|---|---:|---:|---:|
| crown-base | 266.0 | 264.5 | 265.2 |
| crown-up without #2230 | 264.5 | 265.2 | 264.9 |
| crown-up | 267.1 | 266.8 | 267.0 |

In this probe crown-up is 0.7% above crown-base and 0.8% above crown-up without #2230, about the size of the 1.5 tok/s spread between rounds of one engine. The 1 to 3% deficit seen in validate2 and validate3 (below) did not reproduce, so it is not attributed to #2230 or #2232. #2232's claimed ~9.5% gain is not visible on this card at spec0 c1 either. Decision: keep both PRs. Neither costs decode speed here, and #2232 is not shown to help. The final engine's qualification should measure it with a real sample size.

### Earlier probe (validate2 and validate3, one short run, not a matrix)
These figures come from the equivalence runs: spec0 and dflash8, text, 4 requests per concurrency, 256 max tokens, ~160-line prompts.
| | spec0 c1 | spec0 c6 | dflash8 c1 | dflash8 c6 |
|---|---:|---:|---:|---:|
| crown-base tok/s (validate2 / validate3) | 265.0 / 263.5 | 518.9 / 510.5 | 379.0 / 371.3 | 592.7 / 582.4 |
| crown-up tok/s (validate2 / validate3) | 262.8 / 256.5 | 509.0 / 497.4 | 377.9 / 354.5 | 621.4 / 602.9 |
Native single-session decode is 1 to 3% lower on crown-up in both runs. With 4 requests this is a probe, not a measurement. A small decode regression from #2230 or #2232 on this card is possible and should be checked in the final engine's performance qualification. The ~9.5% gain from #2232 does not show up on this card in this probe.

## Cross-FEAT integration check (2026-12-11, flake commit c178f46)
Superseded for crown-up by the iteration-2 rebuild at flake commit bff5f71 (patch 0012; store paths and hashes in the table above, validate5 for the GPU result). The crown-base paths and hashes below still hold. Not repeated in iteration 2: the scratch `git am` tree comparison.
* Rebuilt from the committed flake worktree: `basalt-crown-base` (gremlin-2) -> 5ms3px5p, `basalt-crown-up` (gremlin-2) -> x6i90b9k, `basalt-crown-base-tests` (gremlin-4) -> rmz9qjiw, `basalt-crown-up-tests` (gremlin-4) -> 25l42y2r. Every output equals the path above, so the tested and validated builds are the ones this commit produces. The build logs (`nix log`) give ctest 133/133 for crown-base-tests and 134/134 for crown-up-tests (`qwen4exp_draft_list_test`, `grammar_tests`, `pool_stress` passed).
* Scratch `git am` onto v0.7.2 `c696074a` of all 44 patches in flake order (asF, lv01, lv05up, then the 8 crown dirs) gives tree `fcf7ae31`, equal to the basalt crown-up HEAD tree (001283827).
* bin/basalt sha256 re-read on esnixi: 421d9556 (crown-base) and 4e369808 (crown-up), equal to the table and to esnixi `crown/up/crown_up.env`.
* Job scripts: the committed `tools/crown/jobs/job_crown_base.sh` and `job_crown_up.sh` are byte-identical to the scripts gpuq ran in 20261211-042659-crown-base-tier0 and 20261211-122104-crown-up-validate3 (gpuq `cmd`, after its export line).
* Every gpuq job named here and in CROWN_BASE.md was read with `gpuq status` and its `verdict` file: crown-base-tier0 succeeded/pass, crown-up-validate unsuccessful/fail, crown-up-validate2 unsuccessful/fail, crown-up-san succeeded/pass, crown-up-validate3 succeeded/pass.

## Not applied here
* #2224 (external BF16 PLE), #2179 (butterfly indexer), #2173 (shared host KV pool), #2167 (long-context prefix reuse), #2246 (LuckySpec CoPrune): owned by other CROWN tracks, not applied in crown-up.
  Their heads, fetched 2026-12-11: #2224 be525d9b8a3b (= researched), #2179 b613f886f396 (= researched), #2246 cec218a74b90 (= researched), #2173 b7b7718fa611 (researched 0d1441595d33, moved), #2167 d348fe0a606b (researched cf6d1fa21c95, moved). The owning tracks must use the current heads.
* #2156: not revisited.
