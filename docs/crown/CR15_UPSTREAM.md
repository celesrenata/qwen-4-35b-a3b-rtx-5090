# CR-15 upstream review (release closeout addendum, priorities 1 and 2)

Date 2026-12-13. Basalt clone `/Users/celes/work/basalt-up`; PR heads fetched as `up-<n>`. RC2 = Basalt `crown-rc2` (flake `crownRc2`, store path `x0rs6pki…`, unchanged by everything below; `nix eval` of `basalt-crown-rc2.outPath` after the flake edit still gives `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`).

All five PRs are based on an upstream `main` that is 584 to 608 commits ahead of RC2's upstream base (RC2's base on `main` is the 0.7.2 line, `c696074aa`). Between the two bases upstream changed `src/models/qwen4exp/` by 205 files, +23,144 / −18,689 lines, including the split of `verify_kernels.cu` into role files (`cc2da3ef4`).

## Priority 1: performance bundle

| PR | own commits | applies to RC2 | finding |
|---|---|---|---|
| #2361 one ring-write launch per layer for a DFlash2 batch commit | `d8103e666` (2 files, +46) | **yes, clean** | uses `attn_qk_prepare_segs`, which RC2 already has (`src/kernels/cuda/dense_ops.cu`). Upstream states the same bits as the per-slot launches; a single-slot commit and overlapping windows keep the old path |
| #2545 `--exp gdn_fold` deferred GDN state commit + lazy GPU waits | `01f42f7fd`, `a7d30fdba`, `3c70f66ba`, `c5a25a914` (+ #2361) | **no** | first commit conflicts in `cmake/core_libs.cmake`, `cmake/tests_runs_kernels.cmake` and `src/models/qwen4exp/kernels/verify_kernels_gdn.cuh`, a file that exists only after upstream's split `cc2da3ef4`. Porting means porting the kernel restructure under a recurrent-state change; not done (risk to GDN state and rollback correctness, beyond "small bundle") |
| #2509 SpecPolicy on full-draft batch rounds, cold-capture exclusion | `7cdbec288`, `3ff54e788` | **no** | conflicts in 6 files; the change hooks into upstream subsystems RC2 does not have: per-slot-set batch draft graphs (`df_batch_graph`, `BatchGraph`), the two-chain window pipeline (`Chain`, `PipeGate`, `slot_windows_s1`) and renamed serve files (`serve/engine.hpp`, `serve/session.cpp`). Its measured gains are in low-acceptance, spilled-expert, high-temperature regimes; its greedy all-resident C=8 case was −0.40 % (upstream's table). The release configuration is greedy, all experts resident, 67 to 74 % acceptance |

Result: the compatible part of the bundle is #2361 alone. It is built as a separate candidate `basalt-crown-rc2-p1` (flake commit `13801c7` on `overclock`, patch dir `patches/crown/up2361-dflash2-batch-commit`), screened as described in `CR15_RESULTS.md`, and qualified under `CR15_RC2_PROTOCOL.md` in full only if the screen shows a gain. RC2's record is not replaced.

## Priority 2: memory implementation comparison

CROWN's implementation (CR-07, CR-08, in RC2): BASIN tiered KV with a host pool (`HostKvPool`, `--kv-resident`, `--kv-ram-pool-mib`); `HostKvPool::share`/`unshare` map a source slot's immutable **host** chunks below a fork cut into the destination slot, copy the chunk holding the cut, copy GPU indexer rows and restore running state from the checkpoint; write guard and refcounts. It is active only with tiered KV (`--kv-resident` plus the pool).

| PR | mechanism | overlap with CROWN | applies to RC2 |
|---|---|---|---|
| #2511 COW physical KV prefix pages | shares immutable **VRAM** pages of the CUDA VMM `ElasticArray`/`KvArena` across slots copy-on-write; privatize on write through `graph_room_side()` (reclaims expert cache), `Status::Refused` on OOM | not redundant: CROWN shares host chunks of the tiered path; #2511 shares the GPU-resident elastic KV, which is what the release configuration (`--max-context 149504 --max-running 6`, no `--kv-resident`) uses | **no**: the first commit (`b5bedc0c4`, core VMM and `ElasticArray`) conflicts in 4 files, 7 hunks, against RC2's core memory code; three more commits touch qwen4exp and serve |
| #2553 share session prefixes across concurrent requests | 14 commits over 108 files (+5,326 / −279), most for other model families; serve-level coalescing of long prompt flights and checkpoint-source reuse | partly overlaps CROWN's checkpoint reuse (CR-08, 69 % of prompt tokens avoided on the long fork workload) | not attempted beyond inspection: size and spread exceed a bounded port |

Conclusion: #2511 is a real, non-redundant idea for the release configuration (VRAM page sharing for concurrent slots with a common prefix), but it is not a straightforward change on RC2: it needs RC2's core VMM and elastic-array code moved to upstream's current shape first, which is the memory subsystem the directive says not to rewrite. The release workloads also give it little to save: the corpus has 0 % shared prefix, and the long-fork workload already avoids 69 % of prompt tokens through checkpoints. Not adopted. Recorded as future work for the next upstream rebase.
