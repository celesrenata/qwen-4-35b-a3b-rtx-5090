# CR-08 prefix reuse (FEAT-003)
Engine `/nix/store/ni50hbaq2a5wlk2jm3g1yb0fil0x3fp9-basalt-qwen4-crown-mem-0.7.2`, `bin/basalt` sha256 `1f210cba261d365725b9ee5c25655953072023a7b02a903377351a0b652da063` (Basalt `crown-mem`, patches `patches/crown/mem` 0001-0011). Pre-CR-08 reference: the FEAT-002 engine `/nix/store/66dgk7lbwcyszh5isk26c80rj5yvm50d-basalt-qwen4-crown-mem-0.7.2`, sha256 `626c2b1aad4a2ab7d8e27df7af5f3eb52d852a1891ab16d076a9edb3abd59191`.

## What landed
- **#2167 delta** (`src/program/serve/prefix_anchor.hpp`, `request_restore.cpp`): `kRespellMax` (131,072) removed; the walk over held ids is linear and stops at the first differing byte. `Request::respell_prompt()` also offers the live chain's checkpoints, so a client fork reaches the turn-end checkpoint after a respelled reply. The #1519-equivalent `meet_held` was already present and was not re-ported. The respell line now says `H held ids, P of them past the first difference`.
- **PrefixKey** (`include/basalt/core/conversation_cache.hpp`): model, tokenizer, K/V representation, rope, control vector, picture keys, running-state length. `ConversationCache::put`/`put_slot` stamp it; `best(..., &key)` never matches an image taken under another build key. `prefix_key_mismatch` names the first field that differs (CPU test per field).
- **Shared immutable host chunks** (`HostKvPool::share` with `writable_from`, `HostKvPool::unshare`, `qsa_kv_host_share`/`qsa_kv_host_unshare`): `slot_copy_cells` (a fork resumed from another slot's checkpoint) maps the source's whole host chunks below the cut and copies the chunk that holds the cut. The GPU indexer rows are still copied, the hot map is reset, and the running state is restored from the checkpoint as before. Write guard: restores and `prefill_chunk` give the slot private chunks before writing below a shared boundary. Refcounts free a chunk with its last mapping. One engine line per reuse: `host K/V share: slot T reuses N positions of slot S's checkpoint: l of L layers shared, C chunk mappings without a copy, M MiB of boundary copied, pool ...`. Without the pool (or with the whole `pinned` backend) the copy path is unchanged.

## Resumed vs whole-prompt divergence (a pre-existing property, not a CR-08 defect)
A resumed conversation runs its last rows through the decode path; a cold read runs them through the prompt path, and the two round differently. AFTERSHOCK measured this (as01-state2, a06-eqstate) on every engine, c072w included. Greedy continuations of the same request with reuse on and reuse off can therefore differ. The CR-08 workload shows it on the CR-08 engine and, identically, on the pre-CR-08 engine `626c2b1a` (job `20261211-190549-crown-mem-r7c-prefix-base626`: every reuse-on reply hash equals the CR-08 engine's in job `20261211-185541-crown-mem-r7-prefix-bench`; both leave the reuse-off replies from step A1 on).

### CR-08 acceptance (owner directive, 2026-12-11)
1. Reuse on with the pool on is byte-identical to reuse on with the pool off.
2. Reuse-on output on the CR-08 engine is byte-identical to reuse-on output on the pre-CR-08 engine `626c2b1a` for the same workload (`tree_hash`, seed, scale) and checkpoint points.
3. The c-suite's resident-vs-tiered byte identity is unchanged (basin_matrix c01..c25).

### Guard against real corruption
`tools/crown/prefix_guard.py` (tests `test_prefix_guard.py`, including cases where the guard fails). The reuse-off control asks for the cold run's top-2 log probabilities. For every step whose warm reply differs from the cold one, the guard records the first divergent byte, the cold token that holds it, the cold top-2 gap there and the cold runner-up. A divergence passes only if
- it is a near-tie under the cold logits: top-2 gap below 0.5 nats (`--near-tie`), or
- the warm text equals the pre-CR-08 engine's warm text for that step.

Any other divergence fails the bench (`guard_every_divergence_near_tie_or_pre_cr08`). If the build refuses log probabilities beside other slots, the bench records `logprobs_refused` and only the second clause can accept a divergence.

## Tools
`tools/crown/prefix_workload.py` (seeded, repository context cut only from the public Basalt tree, tool calls, two concurrent forks, compaction, repeated context, respelled replies, a history past 131,072 tokens), `prefix_bench.py` (modes off / on_pool_off / on_pool_on, avoided prefill from the engine's own `prompt N tokens = R reused + X read` lines, prefill kept apart from decode, TTFT from the client), `prefix_log.py` (parsers pinned to the C++ format strings by `test_prefix_log.py`), basin_matrix cases c21..c25, and gpuq wrappers in `tools/crown/jobs/` (`job_crown_mem_prefix_{native,dflash,bench,base626}.sh`).

## Results
See the job table below (filled from gpuq states and the jobs' own outputs).
