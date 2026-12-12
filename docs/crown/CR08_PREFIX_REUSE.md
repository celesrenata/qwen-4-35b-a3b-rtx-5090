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

## Results (engine 1f210cba; gpuq states read with `gpuq status`, verdicts from each job's own output)
| Job | State | What it shows |
|---|---|---|
| `20261211-161330-crown-mem-r4-parity` | succeeded, pass | kv_stream_parity + kv_nvfp4_parity (binaries 6ba96d3b, 79d03657, unchanged) |
| `20261211-190843-crown-mem-r8-c-native-pool0` | succeeded, pass | c01..c15 as lv01 (pool cases not_applicable without the pool) |
| `20261211-190843-crown-mem-r8-c-dflash-pool0` | succeeded, pass | c01..c15 incl. c02/c03 |
| `20261211-190843-crown-mem-r8-c-native-pool16384` | succeeded, pass | c01..c19, c21, c22, c24, c25 pass; c02/c03/c20 need drafts; c23 not_applicable |
| `20261211-190843-crown-mem-r8-c-dflash-pool16384` | succeeded, pass | c01..c25, every case passes except c23 (not_applicable) |
| `20261211-185541-crown-mem-r7-prefix-native-cases`, `-r7-prefix-dflash-cases` | succeeded, pass | c21, c22, c24, c25 pass; c23 not_applicable |
| `20261211-191103-crown-mem-r9-prefix-bench` | succeeded, pass | the three CR-08 criteria and the guard, below |
| `20261211-190549-crown-mem-r7c-prefix-base626` | unsuccessful (a measurement job that writes no pass verdict) | the pre-CR-08 reference warm run (626c2b1a) |

c23 is not_applicable: this pack has no vision and the server refuses a picture (HTTP 4xx), so the image-key path cannot run here. The PrefixKey image field is covered only by the CPU test.

**Workload (r9; native, tiered, 40,960 hot cells, 2 slots, history up to 155,694 tokens):**
- reuse off: 964,709 prompt tokens, all read, prefill 28.9 s.
- reuse on, pool off: 668,671 of 967,659 tokens reused (69.1 %), prefill 12.0 s, decode 88.1 tok/s.
- reuse on, pool on: the same reuse, prefill 12.3 s, decode 84.9 tok/s; one share line, 20 chunk mappings without a copy.
- TTFT summed over the 10 requests: 33.6 s off, 21.1 s / 21.9 s on.
- (1) pool on == pool off in all 10 steps. (2) Both equal the pre-CR-08 engine's reuse-on replies in all 10 steps (same tree_hash, seed, scale). (3) The c-suite identity holds (r8 jobs).

**Guard.** 9 of 10 steps diverge from reuse off (all but A0). The cold top-2 gaps at the first divergent byte, in nats: A1 1.95, A2 0.51, A3 3.63, F1 1.44, F2 0.56, A4 0.20, C0 2.16, B0 0.79, B1 0.68. Only A4 is a near-tie (< 0.5). The other 8 pass only through the second clause (same text as the pre-CR-08 engine). These gaps are larger than the "small rounding" the property suggests: decode-path vs prompt-path rounding moves the first token's choice by up to 3.6 nats here. Five steps diverge at byte 0 or 1. This does not come from CR-08 (the pre-CR-08 engine does the same, byte for byte), but it is a real numerical difference between warm and cold. It is recorded for the accuracy track, not investigated here.
## Final engine 3d0d664d (r13, job `20261211-231435-crown-mem-r13-final-prefix-bench`: gpuq succeeded, verdict pass)
Engine sha256 `3d0d664d87ab9443ce7e7bcfd657bdcba68797c16df214e1a4330c3cfbf482fb` (patches 0001-0011 on crownBase), native, scale 1.0. Numbers are from the bench's own totals lines.
| Mode | Prompt tokens | Reused | Read | Avoided prefill | Prefill s | Decode s | Decode tok/s | TTFT sum s | TTFT max s |
|---|---|---|---|---|---|---|---|---|---|
| off | 964,709 | 0 | 964,709 | 0.0 % | 29.02 | 6.48 | 83.3 | 33.71 | 9.02 |
| on, pool off | 967,659 | 668,671 | 298,988 | 69.1 % | 11.64 | 1.85 | 291.8 | 21.34 | 9.10 |
| on, pool on | 967,659 | 668,671 | 298,988 | 69.1 % | 12.26 | 6.30 | 85.6 | 21.77 | 9.23 |
Reuse equals r9 (668,671 tokens, 69.1 %). Decode tok/s differs between modes because the decoded token counts differ (see the divergence note above); it is not a decode-speed measurement (r9: 88.1 and 84.9). Pool on costs about 0.6 s of prefill over pool off and changes nothing in reuse. The job verdict is pass. The r13 Tier 0 c-suite on this engine is in CR07_ELASTIC_MEMORY.md (4 jobs, all pass).
