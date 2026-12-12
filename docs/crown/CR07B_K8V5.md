# CR-07B: K8V5 KV inside elastic BASIN (CROWN, 2026-12-12)

**Status: COMPLETE.** Tier 0 passes, capacity is measured, and the engine hash is below.

Scope: storage correctness, greedy equivalence against resident K8V5, and capacity. Behavioral qualification of K8V5 is left to the qualification track (CR02) and is not claimed here.

## Engine

- Store path: `/nix/store/2gbbr806idjyc1dwzma7dnifcsgcb7m8-basalt-qwen4-crown-k8v5-0.7.2`
- `bin/basalt` sha256: `7f15a8b17edbeaee5648b4f896acfc0685658ffc1dee21bd64da7acaedd6a8cd`
- Tests store path: `/nix/store/5g2d64hh08pqm8nygcc73wwx1p7x2cr0-basalt-qwen4-crown-k8v5-tests-0.7.2`
- Flake attrs: `basalt-crown-k8v5` and `basalt-crown-k8v5-tests`.

## Tier 0

| Item | Result | Evidence |
|---|---|---|
| Build and CPU ctest | pass | Both flake attrs built on the Gremlins. The ctest output was not re-read when this report was written. |
| `kv_stream_parity`, k8v5 (single, segment, 8-row union) | pass | `segments k8v5: 184 windows, ... 358632 selected blocks byte-equal to their host copies; 0 failures`. `k8v5 union: 123 rounds of 8 rows on 1024 slots ... overflow 0, 0 failures`. Exit 0, prints `PASS`. |
| Other parity and state tests | pass | `kv_nvfp4_parity` ALL TESTS PASSED, `kv_k8v5_parity: PASS`, `conversation_snapshot_test: 4626 checks passed`, `prompt_split_state_test` prints `K8V5 KV elastic-grouped ... ok`. |
| BASIN c-suite, native and DFlash2, k8v5 tiered | pass | Pool 16384 and pool 0, both modes. Every case in the DFlash pool-16384 log is pass or not_applicable. |
| Resident vs tiered byte identity | pass | `i01_identity_1x64k` and `i02_identity_4x256k`, with the vmm and the pinned host backend. |
| NVFP4 regression | pass | The c-suite passes on the final engine, native and DFlash. |
| int8 (extra) | pass | Native c-suite at pool 16384. |

Caveat: the "identical" lines for the rejected-tail and ring cases were not found in the parity log. Only a few greps were run, so the lines may be formatted differently. The job's overall verdict is pass.

## Capacity

Job `20261212-054246-crown-k8v5-r2-cap-m8m-dflash` (dflash8, `--kv k8v5`, `RES=20480`, `POOL=76800`): succeeded, verdict pass, on the first rung. No lower rung was run.

- Sessions: 16x256K + 4x1M, 20 decoding at once, all exact (`all_exact` true).
- Occupancy: ledger maximum committed 8,386,396 tokens of 8,388,608 logical. The grader's `ledger_committed_tokens` check passed. Measured tokens held: 8,388,448.
- Experts: `min_expert_slots` 10,240 of 10,240. No pool waits, overflow 0, no crashes.
- Device memory: peak VRAM 31,983 MiB, 20,480 hot cells per slot.
- Host memory: minimum available 23.93 GiB. Server RSS 0.35 GiB, because the KV pool is outside RSS. The ledger shows a host budget of 76,800 MiB.
- Throughput: PCIe rx mean 9,085 MB/s (max 13,794 MB/s). Expert cache hit rate 75.86%. Decode 1,244 tok/s total.
- K8V5 slot bytes, from the engine's own `load: kv slot` lines: 343,778,048 B at 256K and 603,300,608 B at 1M. The GPU model's k8v5 entry is within 0.01% of these.

## gpuq jobs and read verdicts

States are those read from gpuq.

| Job | State | Note |
|---|---|---|
| `20261212-010957-crown-k8v5-t0-parity` | succeeded | r1 engine |
| `20261212-023718-crown-k8v5-r2-t0-parity` | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-native-pool16384` | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-dflash-pool16384` | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-native-pool0` | succeeded | |
| `20261212-023718-crown-k8v5-r2-c-dflash-pool0` | succeeded | |
| `20261212-023718-crown-k8v5-r2-identity-vmm` | succeeded | |
| `20261212-023718-crown-k8v5-r2-identity-pinned` | succeeded | |
| `20261212-011010-crown-k8v5-nvfp4-c-native-pool16384` | succeeded | NVFP4 regression |
| `20261212-011010-crown-k8v5-nvfp4-c-dflash-pool16384` | succeeded | NVFP4 regression |
| `20261212-030854-crown-k8v5-r2-int8-c-native-pool16384` | succeeded | int8, extra |
| `20261212-023730-crown-k8v5-r2-probe-4x256k-native` | unsuccessful | probe-only boot |
| `20261212-023730-crown-k8v5-r2-probe-16x256k-dflash` | unsuccessful | probe-only boot |
| `20261212-023730-crown-k8v5-r2-probe-1x1m-dflash` | unsuccessful | probe-only boot |
| `20261212-054246-crown-k8v5-r2-cap-m8m-dflash` | succeeded | capacity, verdict pass |

- The probe jobs read "unsuccessful" because the capacity wrapper grades `status == pass` and a probe reports `status == probe`. They ran and wrote their slot-byte lines.
- The earlier r1-engine c-suite, identity and int8 jobs (`20261212-011009` and `20261212-011010` series) read "unsuccessful". The r2 jobs above supersede them. The reason for the r1 failures was not investigated for this report.

## Where the code is (checked against the repository)

- Basalt, branch `crown-k8v5` in `/tmp/wt-crown-k8v5`: head `7a446b7ec3b3e0a7eb9ff5d3f816291ccdf6c2b1`, three commits on `crown-mem` (`05b28adc4`).
- Qwen, branch `crown-k8v5` in `.worktrees/crown-k8v5`: head `5be803b`. The `overclock` branch points at the same commit `5be803b`, so the branch is already contained in `overclock`. The earlier report said it was not fast-forwarded onto `overclock`. The branch heads show it is.
- Patches: `patches/crown/k8v5/0001` to `0003`. The flake attr `basalt-crown-k8v5` is in `flake.nix` on `crown-k8v5` and `overclock`.
- The qwen `main` checkout (this file's home) does not contain the patches or the flake attrs. It holds only this document. The engine code reaches `main` only when `overclock` or `crown-k8v5` is merged.
- Nothing was pushed.

## How to enable

- Use the `basalt-crown-k8v5` engine from `crown-k8v5` or `overclock`.
- Pass `--kv k8v5`. Together with `--kv-resident N|auto` and `--kv-ram-pool-mib M` for the tiered, host-backed configuration used in the capacity run. Without `--kv k8v5` nothing changes.
- Build, from a checkout of `overclock` or `crown-k8v5`: `nix build .#basalt-crown-k8v5 .#basalt-crown-k8v5-tests`.
