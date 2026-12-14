# Capacity frontier (engine `basalt-phx-fp8b` / `fp8h`, one RTX 5090)

Status: all frontier runs complete.

Terms: **demonstrated** = a run that held the stated occupancy and decoded; **qualified** = demonstrated plus corpus, E4 and tool checks; **deployed** = active in the NixOS profile.

| Configuration | Accounting (engine) | Run | Result | Level |
|---|---|---|---|---|
| F8-H 16×262,144 | feasible | `lv-cap-h-fp8` | 4,194,176 tokens exact, 16 decoding at once, 10,240 experts, no loans in the 238K-token reads, host MemAvailable min 76.7 GiB | demonstrated; corpus 148 ×3, E4 704/720 |
| F8-20 20×262,144 | feasible | `lv-f8-20x256k` | 20 sessions exact, 5,242,720 tokens, 20 decoding at once at 1,482.6 tok/s aggregate, 10,240 experts, peak 31,233 MiB, host min available 70.4 GiB, 20 of 21 reads lend, free after load 1,893 MiB | demonstrated only |
| F8-24 24×262,144 | infeasible: surplus −1,007 MiB, 9,643 expert slots | none (probe only) | not run | not feasible on GPU |
| F8-32 32×262,144 | infeasible: 7,572 expert slots | none (probe only) | not run | not feasible on GPU |
| mixed 16×262,144 + 4×1,048,576 | infeasible: 9,944 expert slots | none (probe only) | not run | not feasible on GPU |
| F8-12M 12×1,048,576 | passes GPU accounting (10,240 experts, surplus 901 MiB); needs 67.5 GiB pinned KV, exceeds pool 65,536 MiB | `lv-f8-12x1m` (POOL=70000, job 20261214-000512) | passed: 12 sessions exact at 1,048,576, 12,582,816 tokens held, 12 decoding at once (634.5 tok/s aggregate), 10,240 experts, peak 30,787 MiB, host min available 29.6 GiB, wall 793.6 s | demonstrated only |

F8-36 was not probed separately because F8-32 already fails the expert-slot requirement. Nothing above 20 sessions at 262,144 is deployable without cutting resident experts, which the campaign forbids.

## 12M outcome
The first attempt (pool 65,536 MiB) failed the host check: 12×1M needs 67.5 GiB of pinned KV. With POOL=70000 the run passed all checks (all_exact, overlap_all_sessions, experts_10240, no_pool_waits, no_crash, overflow_zero). Pinned KV leaves only 29.6 GiB of host MemAvailable at the minimum, and 12M was run once, GEN=3000, with no corpus, E4 or retrieval qualification. It is a demonstrated capacity, not a qualified or deployed one. Host RAM, not VRAM, bounds this configuration. Prefill-limited wall time (793.6 s) makes it a capacity profile only.

