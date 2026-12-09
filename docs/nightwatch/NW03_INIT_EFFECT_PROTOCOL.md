# NW-03: the verification-stream initialization effect (upstream #1960), measurement protocol
Status: patch written and built (CPU only, gremlin-4); nothing has run on a GPU. Tags: [V] verified from source or the upstream thread, [C] calculated, [H] hypothesis, [U] unknown.

## What upstream reports [V]
Basalt #1960 (merged at `a9a9b0d8`, 2026-12-08 14:20 -0700) is a swap-round change. Its author's thread comment (2026-12-08 19:36 UTC) adds an unexplained side effect, measured as time per decode window, one replay per variant, the same expert-cache size (6,827 slots), identical replies, base `1ec8dd7ce`, 360 W power limit:
| Work on the verify stream at `dm_init`, before the warm-ups capture the window graphs | ms per window |
|---|---|
| the PR's two table-put kernels (launched empty) | -0.099 |
| an 80 KB `cudaMemsetAsync` into a fresh buffer | -0.094 |
| a 40 KB `cudaMemsetAsync` of the residency table | -0.096 |
| a 4-byte `cudaMemsetAsync` | -0.000 |
| a `cudaEventRecord` | -0.001 |
| a 2 MiB `cudaMalloc`, no stream work | about 0 |
| the same two kernels after the warm-ups | about 0 |
The author concludes that SM work on the verify stream before its first graph capture is what matters, not which kernel or buffer, rules out module loading, memory layout, clocks, cache size and `CUDA_DEVICE_MAX_CONNECTIONS`, and finds the effect absent under Nsight Systems. The mechanism is unknown. Single replays, one GPU class and power limit, a non-resident expert configuration.

## Why transfer to this engine is uncertain [V from source]
- `a9a9b0d8` is not in our integrated base (`a8c99e07` + `series.integrated`), and its table-put and ranking changes do nothing here: `Verifier::dm_init` returns at once with "every expert is resident" (`expert_resources.cpp:77-92`), so `dm_` is null and `dm_sync` never runs in our 10,240-slot configuration. The engine log of every integrated run carries that line.
- Therefore the "work before the first capture" that the upstream comparison toggled does not exist in our flow. Whether some other SM work already runs on `cs_` before the first capture (so the effect is already present, or already absent) is unknown [U]. Variant A below measures exactly that baseline.
- Windows here are about 2.9 ms at native decode (349 tok/s, `docs/phoenix/R0MKV_QUALIFICATION.md`), so -0.095 ms is 3.3 percent if it transferred [C]; for MTP windows of 4 to 5 ms (an assumption, not yet measured here) about 2 percent.

## The experiment hook
`patches/postint/NW03/0074-qwen4exp-nw03-init-effect-exp.patch` (branch `nightwatch`, commit `dc02a33`, flake attribute `basalt-pi-nw03`; built on gremlin-4 by `sched.py build` in 419 s with CUDA 13.5, `/nix/store/lp10yn76c10z8c4gfllyrxnfrdj6aq5k-basalt-qwen4-pi-nw03-0.7.0`, bin sha256 `70ec856ea641c802b6563885aa77dc030b0b9c48d37ccf499d0c0d48aea7af37`, narHash `sha256:0mnj3pg4pmrjybydd3da1j9r970d57qm4rcbbd9i1pk10hxc1pj2`, rooted on gremlin-4 as `pi-nw03` for 21 days; not imported to esnixi, which stays the owner's step), one patch over `series.integrated`, applies cleanly to the reconstructed integrated tree. It adds `--exp nw03_init=N` and nothing else; N = 0 is the default and changes no behavior:
| N | arm | what runs on the verification stream `cs_` |
|---|---|---|
| 0 | A | nothing (existing initialization) |
| 1 | B | one 80 KiB `cudaMemsetAsync` into a fresh buffer, before the first graph capture |
| 4 | B40 | the same with 40 KiB |
| 2 | C | the 80 KiB memset after the first capture has ended and synchronized |
| 3 | D | control: a 4-byte memset and an event record before the first capture |
The memset runs once per process, in whichever of `capture()` or `capture_batch()` the process reaches first, and logs a line `nw03_init=N: ...` that the run must show (absent at N = 0). One binary serves every arm, so there is no cross-binary difference. The scratch buffer is never read and is not freed (process lifetime).

## Protocol (fold into the post-integration session, no separate campaign)
- Every measurement is a fresh process start; no arm shares a process.
- Order: palindromic blocks, `A B B40 C D | D C B40 B A`, three blocks (30 starts, 6 per arm, each arm's mean position equal, so a linear drift cancels). Second-level check: the first and last A of each block are the drift gauge; if they differ by more than the noise floor measured below, the block is discarded and repeated, not averaged.
- Workload: the same coding prompt and same prompt-cache state for every start; greedy; `--reproducible`; `--kv nvfp4`; FP32 indexer; R0M-KV, R0M-KV-MTP1207 only after its smoke test, otherwise R0M-KV with its own old drafter. Two cells: `--spec 0` (windows are one token) and `--spec 4`. Per start: one warm-up request, then three measured requests of at least 1,000 generated tokens.
- Unprofiled: no Nsight, no CUPTI, no `--stage-timing`, no `--decode-timing`. `nvidia-smi` is read once before and once after each start (clocks, power limit, temperature), not sampled during the run.
- Metric: the engine's own "N generated in X ms" per request divided by the window count (tokens at `--spec 0`; windows from the serve log at `--spec 4`), in microseconds per window; also tok/s. Paired difference of each arm against A within its block, bootstrap over blocks.
- Validity gates, per start: the `nw03_init=N` line present exactly when N > 0; `captured the ...-token window` present; expert cache 10,240 of 10,240; identical generated token ids across all arms (the memset must not change output); no fallback lines.
- Noise floor first: the six A starts alone give the start-to-start standard deviation. Nothing smaller than about twice it is called an effect.

## Decision rule
- If B or B40 gives a gain whose paired 95 percent interval excludes 0 and is at least 1 percent of the window time, and C and D do not (the upstream pattern), the effect reproduces. It is then recorded as an unexplained initialization effect, not adopted: a performance gain that disappears under the profiler and has no known cause is a correctness-adjacent risk (it can move with driver, clocks, graph order). Adoption needs a second GPU class or driver and an explanation attempt.
- If none of B, B40, C, D differs from A, the effect does not transfer and the item closes.
- If D or C also gain, the cause is not "SM work before the first capture", and the upstream explanation is wrong for this engine.
- Never combine with any PI candidate in one binary.
- Any gain is attributed to the verification stream's startup state, not to ordinary native decode, and not to the MTP loop (NW-03 rule: do not attribute speculative-loop improvements to native decode).

## Cost and placement
About 30 starts at about 2 minutes each, roughly one hour of the GPU, as the last item of the post-integration queue (after PI1 to PI5), not before the integrated baseline. Build: one engine candidate, `basalt-pi-nw03`, on a gremlin via `tools/infra/sched.py build`.

## Result (2026-12-09): the upstream effect does not appear on this engine
Jobs `20261209-034051-nw03-abba` (arms A, B, B40, C, D) and `20261209-040424-nw03-c-rerun` (arms A, C, five double-blocks), engine pi-nw03, R0M-KV pack, `--kv nvfp4`, FP32 indexer, `--reproducible`, greedy, one 1,200-token coding prompt, one warm-up request then three measured requests per fresh server process, unprofiled. Raw: `results/nightwatch/nw03-abba1/`, `nw03-abba2/`. Microseconds per generated token (at `--spec 0` that is the time per decode window), mean over starts (sd across starts), and the paired difference against A within each palindromic block:
| cell | A | B (80 KiB before) | B40 (40 KiB before) | C (80 KiB after) | D (4 B + event) |
|---|---|---|---|---|---|
| `--spec 0` (run 1; C from run 2) | 3,012.8 (1.5) | 3,011.9 (4.3), paired -0.9 | 3,013.6 (4.8), paired +0.8 | 3,024.6 (4.3) against its A 3,026.1 (3.7), paired -1.5 | 3,010.3 (6.2), paired -2.5 |
| `--spec 4 --drafter mtp` (run 1; C from run 2) | 1,826.2 (5.0) | 1,826.7 (5.1), paired +0.5 | 1,827.0 (4.6), paired +0.8 | 1,837.3 (1.2) against its A 1,838.5 (1.2), paired -1.3 | 1,826.4 (3.3), paired +0.2 |
Upstream reported about -95 us per window for B and B40. Here every paired difference is within 2.5 us (0.08 percent of a window), inside the start-to-start spread of 1 to 6 us. The text of every start in a cell is identical (greedy, 10,240 of 10,240 experts resident, expected `nw03_init=N:` lines present in every B, B40, C and D start). The effect, whatever it is, is absent in the all-resident configuration. This agrees with the source reading above (no device-planned tail work runs before the first capture here). Closed: nothing to adopt, nothing to explain, no further runs.
A defect of mine, found and fixed on the way: in run 1 arm C was a no-op, because the hook's second call site in `capture()` was matched against the unpatched source text and the integrated tree wraps that line in `BASALT_SCHED_SYNC`; my replace did nothing and I had not asserted that it matched. Run 1's `init_line_ok: false` flagged it (no `nw03_init=2` line). The patch was corrected (`nightwatch` commit `8bc8042`, engine `d8djgk2z…`, bin sha256 `23696720f49500ee0fd3eb6b9a993eef2b23b1b833c07227b08c7089551ccd31`) and C rerun. The B, B40 and D arms of run 1 were not affected: they have a different call site and their log lines are present.
