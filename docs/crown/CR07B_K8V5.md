COMPLETE: K8V5 inside elastic BASIN passed Tier 0 (parity, c-suite native and DFlash2, byte identity, nvfp4 regression) on engine /nix/store/2gbbr806idjyc1dwzma7dnifcsgcb7m8-basalt-qwen4-crown-k8v5-0.7.2 (bin/basalt sha256 7f15a8b17edbeaee5648b4f896acfc0685658ffc1dee21bd64da7acaedd6a8cd, tests /nix/store/5g2d64hh08pqm8nygcc73wwx1p7x2cr0-basalt-qwen4-crown-k8v5-tests-0.7.2), and the full 16x256K + 4x1M capacity run passed.

# CR-07B: K8V5 KV inside elastic BASIN (CROWN, 2026-12-12)

## Status
- **Works.** `--kv k8v5` runs with `--kv-resident N|auto` and `--kv-ram-pool-mib M`. That covers the host-backed tier, the demand-committed pool, eviction and migration through the slot pool, conversation snapshots, shared prefixes (CR-08) and speculative rollback. Every job below compares tiered K8V5 with resident K8V5 and found them identical.
- **int8** passes the native c-suite on the same engine. It needed no engine change.
- **NVFP4** code paths are unchanged. The nvfp4 sections of `kv_stream_parity` and `kv_nvfp4_parity` pass, and the nvfp4 c-suites (native and DFlash, pool 16384) pass on the new engine.
- **Not done.**
  - The K8V5 capacity run, job `20261212-054246-crown-k8v5-r2-cap-m8m-dflash`, ran and passed (see the capacity table). No lower rung was needed.
  - The int8 DFlash c-suite and int8 capacity were not run.
  - The header comment in `include/basalt/models/qwen4exp/kernels/kv_k8v5.hpp` still says "mode 0 only: no KV streaming and no ring". Fixing it would change the patch and the store path of the engine that was tested, so it was left as is.
- **Behavioural qualification.** K8V5 accuracy belongs to the qualification track (CR02). This document covers storage correctness and capacity only.

## How to enable
- Engine: flake attr `basalt-crown-k8v5`, tests `basalt-crown-k8v5-tests` (stack: `crownMemPatches` plus `patches/crown/k8v5` 0001-0003).
- Flags: `--kv k8v5 --kv-resident N|auto --kv-ram-pool-mib M`. Nothing changes without `--kv k8v5`.
- Code:
  - Basalt branch `crown-k8v5` (`/tmp/wt-crown-k8v5`, base `crown-mem` `05b28adc4`).
  - Qwen branch `crown-k8v5`, rebased onto `overclock` (crown-mem `1f2b751` is in overclock) and fast-forwarded into `overclock` at `5be803b`.
  - Nothing was pushed.

| Artifact | Store path | sha256 |
|---|---|---|
| Engine (r2, tested) | `/nix/store/2gbbr806idjyc1dwzma7dnifcsgcb7m8-basalt-qwen4-crown-k8v5-0.7.2` | `bin/basalt` `7f15a8b17edbeaee5648b4f896acfc0685658ffc1dee21bd64da7acaedd6a8cd` |
| Tests (r2) | `/nix/store/5g2d64hh08pqm8nygcc73wwx1p7x2cr0-basalt-qwen4-crown-k8v5-tests-0.7.2` | `kv_stream_parity` `1207bb0e…`, `kv_nvfp4_parity` `bdc8d83f…`, `kv_k8v5_parity` `a51402ed…`, `conversation_snapshot_test` `6364af11…`, `prompt_split_state_test` `c4a2da21…` |
| Engine (r1, superseded) | `/nix/store/ll36jx63i83zd7hsxznndybvbww0z0pq-basalt-qwen4-crown-k8v5-0.7.2` | `00e65d36…` (patches 0001-0002) |

- The rebased `overclock` flake evaluates to the same two r2 output paths. The fast-forward therefore needed no rebuild or re-test.
- Both attrs were built on the Gremlins: the engine on gremlin-2 and the tests on gremlin-4. The tests attr ran CPU ctest in its check phase.
- esnixi has `/var/lib/foxfire/crown/k8v5/jobs/crown-k8v5.env`; `crown-k8v5-r1.env` records r1.

## Engine changes (`patches/crown/k8v5`)
1. **0001.**
   - `conversation_snapshot.cpp` accepts a streamed K8V5 state (`kv_mode 1`) and still refuses the draft ring (`kv_mode 2`). The snapshot copies the authoritative host arrays byte for byte.
   - `basin_report` names the format `k8v5` instead of `other`, so the graders can read its counter lines.
   - The help text no longer says K8V5 cannot be used with `--kv-resident`.
   - Tests: the snapshot fixture gains host arrays for format 5 and runs mode 1 through the round trips. `host_kv_pool_test` gains a K8V5 layout (2,176 B K, 1,536 B V per block) for commit, share, boundary copy, trim and close.
2. **0002.** `kv_stream_parity` gains the `k8v5`, `seg-k8v5` and `union-k8v5` sections. The existing sections and their output are unchanged.
3. **0003.**
   - **What changed.** In `decode/verify/record_qsa.cpp`, solo K8V5 windows now take the fused K/V and query prelude (`qsa_dec_kv_post`/`qsa_dec_q_post`). Batch windows already did, and so do INT8 and NVFP4.
   - **Why.** On r1, `c09_concurrent`, `c18_mixed_ceilings` and `i02_identity_4x256k` (pinned) showed tiered output different from resident output, while every single-session case matched.
     - The resident server decoded all sessions batched.
     - The tiered server, which is slower, had sessions decoding alone.
     - Alone, K8V5 used the unfused path (`fwht256` + `kv_append_k8v5_step`), so a row's codes depended on whether its window was solo or batched.
   - **Effect.** Resident K8V5 solo decoding now produces slightly different numbers from earlier engines. Accuracy evidence gathered on K8V5 before this change (for example `t1-w6-dq8-kv-k8v5`) used the old solo path.

Codes and scales are never requantized:
- The host copy is authoritative and every append writes it.
- The resolve, staging, ring and snapshot paths copy whole blocks.
- The parity job checks the selected blocks byte for byte against their host copies, and checks that the ring save is byte-equal to the host copy.

## Measured bytes per cell
The engine's own `load: kv slot` lines and `KV ledger:` lines come from probe boots on the r2 engine with 20,480 hot cells, `--indexer fp8` and reserve 128 MiB.

| Probe (gpuq) | Ceiling | Slot bytes (engine) | Model prediction | Hot MiB per slot (ledger) | Expert slots |
|---|---|---|---|---|---|
| `20261212-023730-crown-k8v5-r2-probe-4x256k-native` | 4x256K | 343,778,048 | 343,806,400 | 181.25 | 10,240 |
| `20261212-023730-crown-k8v5-r2-probe-16x256k-dflash` | 16x256K | 343,778,048 | 343,806,400 | 181.25 | 10,240 |
| `20261212-023730-crown-k8v5-r2-probe-1x1m-dflash` | 1x1M | 603,300,608 | 603,331,960 | 181.25 | 10,240 |

- Hot K/V is 181.25 MiB / 20,480 cells = 9,280 B per cell (928 B x 10 layers). The host copy is the same 9,280 B per token.
- `data_gpu_model.json` `kv.k8v5` (928 B/cell/layer, 51 B meta) predicts the slot bytes within 0.01%, so no refit was needed.
- `kv.int8` (1,056 B/cell/layer) is still nominal.
- These probe jobs read "unsuccessful" in gpuq only because the capacity wrapper grades `status == pass` and a probe reports `status == probe`. The probes ran and wrote `result.json`.

| Format | Host bytes/token | Hot bytes/cell incl. 51 B meta | Host for 8,388,608 tokens |
|---|---|---|---|
| nvfp4 | 5,760 | 5,811 | 45.0 GiB |
| k8v5 | 9,280 (measured) | 9,331 | 72.5 GiB |
| int8 | 10,560 (nominal) | 10,611 | 82.5 GiB |

## Capacity
| Rung | Job | State |
|---|---|---|
| 16x256K + 4x1M, dflash8, RES 20480, POOL 76,800 MiB | `20261212-054246-crown-k8v5-r2-cap-m8m-dflash` | succeeded, verdict pass. 20 sessions decoding at once, all exact, ledger max committed 8,386,396 tokens of 8,388,608 logical, held 8,388,448; min_expert_slots 10,240 of 10,240; no pool waits, overflow 0; peak VRAM 31,983 MiB; host min available 23.93 GiB (server RSS 0.35 GiB, the pool is outside RSS); PCIe rx mean 9,085 MB/s, max 13,794 MB/s; expert hit 75.86%; decode 1,244 tok/s total; boot 12.6 s, wall 850 s |
| 16x256K + 4x1M native, 3x1M, 2x1M, 1x1M, 16x256K | wrappers in `tools/crown/jobs/job_crown_k8v5_cap_*.sh` | not submitted |

## gpuq jobs
States were read with `gpuq status`. Each verdict comes from the job's own python reading the programs' result lines or `matrix.json`.

| Job | Engine | State | Notes |
|---|---|---|---|
| `20261212-010957-crown-k8v5-t0-parity` | r1 | succeeded | all five binaries exit 0; k8v5, seg-k8v5 and union-k8v5 have 0 failures; rejected tail, ring restore and ring save are identical; `conversation_snapshot_test` 4,626 checks |
| `20261212-011009-crown-k8v5-c-dflash-pool16384` | r1 | unsuccessful | c09 `same_p1`, c18 `same_P1` |
| `20261212-011009-crown-k8v5-c-dflash-pool0` | r1 | unsuccessful | c09 `same_p1`, `same_p2` |
| `20261212-011009-crown-k8v5-c-native-pool0` | r1 | unsuccessful | c09 |
| `20261212-011009-crown-k8v5-c-native-pool16384` | r1 | unsuccessful | c09, c18 |
| `20261212-011010-crown-k8v5-identity-vmm` | r1 | succeeded | |
| `20261212-011010-crown-k8v5-identity-pinned` | r1 | unsuccessful | i02 `same_p3` |
| `20261212-011010-crown-k8v5-int8-c-native-pool16384` | r1 | unsuccessful | c17 only: the 320 MiB pool was sized for NVFP4 and refused both int8 prompts (fixed in `basin_matrix.py`: the pool scales with bytes per token, still 320 MiB for nvfp4) |
| `20261212-011010-crown-k8v5-nvfp4-c-dflash-pool16384` | r2 | succeeded | nvfp4 regression |
| `20261212-011010-crown-k8v5-nvfp4-c-native-pool16384` | r2 | succeeded | nvfp4 regression |
| `20261212-023718-crown-k8v5-r2-t0-parity` | r2 | succeeded | same lines as r1 |
| `20261212-023718-crown-k8v5-r2-c-native-pool16384` | r2 | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-dflash-pool16384` | r2 | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-native-pool0` | r2 | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-dflash-pool0` | r2 | succeeded | |
| `20261212-023718-crown-k8v5-r2-identity-vmm` | r2 | succeeded | i01 1x64K, i02 4x256K |
| `20261212-023718-crown-k8v5-r2-identity-pinned` | r2 | succeeded | |
| `20261212-030854-crown-k8v5-r2-int8-c-native-pool16384` | r2 | succeeded | `--kv int8` |
| `20261212-023730-crown-k8v5-r2-probe-*` (3) | r2 | unsuccessful (probe-only, see above) | bytes per cell |
| `20261212-054246-crown-k8v5-r2-cap-m8m-dflash` | r2 | succeeded | capacity |

## Reproduce
- **Build** from the qwen repo root:
  `.venv/bin/python tools/infra/sched.py build $PWD/.worktrees/overclock basalt-crown-k8v5 basalt-crown-k8v5-tests`
- **Jobs.** Wrappers are `tools/crown/jobs/job_crown_k8v5_*.sh`, run on esnixi from `/var/lib/foxfire/crown/k8v5/jobs`. The c-suite runner is `basin_matrix.py --kv k8v5|int8|nvfp4` and the capacity runner is `basin_capacity.py --kv`.
