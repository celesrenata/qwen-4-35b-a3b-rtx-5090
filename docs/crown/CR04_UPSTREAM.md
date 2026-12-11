# CR-04 upstream ports (FEAT-002: serve, CPU and draft-vocabulary PRs)

Ported by hand-free `git cherry-pick` into the basalt crown-up tree (base 8d517bca) and exported as `patches/crown/up<N>-<name>/` in the flake worktree (branch crown-up). Head SHAs were fetched with `git fetch origin pull/N/head`; every head equals the researched SHA.

| PR | Head (researched = current) | Own commits | Verdict | Patch dir | Local changes |
|---|---|---:|---|---|---|
| #2252 monitor buffering | f63e9fa3 | 1 | accepted | up2252-monitor | none; applies clean |
| #2219 FIFO cancellation | 2c37496d | 2 | accepted | up2219-fifo-cancel | none; applies clean beside our Responses/allowed_tools edits (different files: service.py vs api/responses.py, handler.py) |
| #2253 worker synchronization | 87b1b2a7 | 2 | accepted | up2253-worker-sync | none; our tree has `cpu_warm.cpp`, `idle_start` and `pool_stress` as the PR expects. Read: slice jobs never wait, share jobs wait for `ready` and are claimed only after every slice job (index-order claims), `stop` ends the wait. `idle_start` takes a job count and defaults to the old one-per-worker count. |
| #2251 grammar CPU optimization | d88765e0 | 1 | accepted | up2251-grammar | none; applies clean. Output identity is covered by the PR's added grammar_test/grammar_guard_test cases (grammar_tests passed). |
| #2177 runtime draft vocabulary | 84b5380c | 10 | accepted with local changes | up2177-draft-vocab (11 patches) | (1) `help.cpp` conflicts resolved by keeping our `--drafter` text and the PR's final `--draft-vocab` text. (2) The PR edits `load/engine_run.cpp`; in this tree that code is `load/qfn_run.cpp`, picked up by git's rename detection. (3) `dflash2_listed_rows` (in the PR's context) does not exist here and was left out. (4) Patch 0011: the PR makes the DMTP head refuse a given list through `vocab_`, but this tree's `DmtpDrafter` has no list, so it got a `list_given` flag set from `srcs.mtp_draft_vocab.held` in `sessions.cpp`; the first build of the PR as picked failed at `dmtp.cpp` (`vocab_` undeclared). |
| #2194 24K draft vocabulary | 601a78cd | 1 | accepted as a second list | up2194-draft-vocab-24k | The PR rewrites `data/draft-vocab/qwen4-mtp.txt`. Here the new list is added as `data/draft-vocab/qwen4-mtp-24k.txt` and the default `qwen4-mtp.txt` (106,056 ids) is unchanged. |

No PR rejected.

## What `--draft-vocab` does here

* The file is int32 ids (the converter's `--draft-vocab` form), not the `.txt` in `data/draft-vocab/`. `tools/crown/draft_vocab_bin.py IN.txt OUT.bin` writes it and applies the engine's `draft_list_check` rules (ids in range, none twice, at most two ascending runs, at most n_vocab - 1024 ids). Results: `qwen4-mtp-24k.txt` -> 24,000 ids, 96,000 bytes, sha256 `30f10720df944a7ab3d9ec924788bafc78053cac9e7c77620d090a9fa71e911e`; `qwen4-mtp.txt` -> 106,056 ids, sha256 `abf73ea2085b82c1df846868c2e98dcd659ebf6103de694edbc544f6a43a4fbe`.
* The list only chooses which rows the draft head scores. The verifier still scores every token with the target. A head that scores the whole vocabulary (screened or Q4, the dflash2 and DMTP block heads) refuses a given list at bind instead of ignoring it, so with the default DMTP drafter `--draft-vocab` is refused; use `--drafter mtp` (or dflash2 where its head is listed) with it.

## Checks (commit 33549bb and 0011 fix)

* pytest `serve/tests/test_monitor.py test_queue_keepalive.py test_responses.py`: 56 passed.
* Scratch worktree at c696074a: `git am` of the 24 base patches and the 17 crown commits succeeded and the tree equals basalt crown-up HEAD.
* `basalt-crown-up-tests`: ctest 134/134 (new: `qwen4exp_draft_list_test`; `pool_stress` 21 s, `grammar_tests` pass), tests output `/nix/store/hz9mky1i6mcj6lnywdmpz6n8q6y7q10k-basalt-qwen4-crown-up-tests-0.7.2`.
* `basalt-crown-up`: `/nix/store/d7yhbxrfpr389846244daq1bpp4az290-basalt-qwen4-crown-up-0.7.2`, bin/basalt sha256 `118bc80a1db431f86e8b619f0913f11e60ff410502bcb22753d099cd3d881f6d` (hashed on gremlin-4; not yet on esnixi).
* GPU validation (spec equivalence, `--draft-vocab` loading and refusal runs) belongs to FEAT-003.
