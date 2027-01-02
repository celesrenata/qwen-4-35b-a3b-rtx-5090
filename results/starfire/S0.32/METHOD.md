# STARFIRE S0.32 • esnixi • 2026-12-29

## Scope

Compare installed PHX FP8H Basalt 0.7.2 against an isolated candidate from ../S0.14/base with foxfire-s032.patch. Use patch -p1 in a clean copy under /tmp/sf32-celes/engine or regenerate via python3 -B adaptive.py from this directory. port.py applies S0.31 graph and memory support first. export.py generates the unified diff. Build from /tmp/sf32-celes with compile.sh and ninja -C obj -j 10 basalt moe_ffn_parity inside the stock derivation's pure Nix shell. See binaries.txt for exact hashes. No candidate deployment.

## Policy

The S0.32 scheduler checks the exact graph and commit graph under the active doorbell mode. For multiple decoding slots it estimates each eligible draft tail's value from joint draft confidence and observed per-slot acceptance. It compares up to three successive removals, retaining anchors and protecting prompt, grammar and lookup rows. The selected policy keeps an existing exact shape and otherwise prefers nearby cached shapes within a concurrency-dependent loss budget. On misses above 16 rows it can round down to two- or four-row boundaries. The single-slot path keeps the existing width rule.

The adaptive arm loads the S0.31 heat4.txt list (30 shapes) with startup memory guards. It retains on-demand DFlash2 prompt mapping, with graph reclamation on allocation failure and a decaying usage bonus for eviction. No hard count cap, forced static bucketing or experimental router packing. These results cover the combined scheduler and prewarming. They do not isolate gains against the S0.31 static policy.

Run under the GPU lock with production offline. The transient probe passes the same read-only model as descriptor 8 to bash campaign.sh pilot, then bash campaign.sh 1. The launcher runs as celes. Use a separate clean results directory for a new trial. The driver reuses completed markers on interruption. Pilot logs have SF32_TRACE enabled. Mode 2 permits trimming exceptionally weak tails on an exact hit. Its pilot decisions matched mode 1, so the conservative mode 1 was selected. The initial pilot launcher failed before model startup because the driver did not forward fd 8. That was corrected before the measured runs.

## Matrix

Seven input lengths, four concurrency levels, two builds, one fresh engine per cell per build. Order descends from 256K and 16 streams, alternating the starting build by context and concurrency. Each process submits the same request wave three times. Cold is the first wave after READY. Transition is the second. Warm is the third, with reused engine state and possibly some new graph captures. There is no prompt cache reuse, even on warmed repetitions. The process cache, OS cache, GPU state and sampling workloads are not artificially reset beyond fresh process launches. Warm does not mean a KV prefix hit.

The synthetic token ladder is inherited from S0.30, using rotation zero in every main cell. Single-stream measures one prompt. Higher concurrency mixes three tasks with distinct slot digits. Input lengths range from 1024 to 262144 tokens per stream, with up to 192 generated tokens. The benchmark context ceiling of 263168 accommodates a full 262144 input plus output and guards. Production retains the 262144 total limit. Both arms use greedy DFlash2 spec 8, prefill 4096, 10240 experts, 16 slots, FP8 indexer, NVFP4 KV and a 48 GiB host KV budget. Per-process arguments and engine handshakes are recorded.

The harness verifies full input accounting, zero reused prompt tokens, overlapping stream intervals, completion status and emitted lengths. analyze.py verifies hash equality and compares every token ID. Aggregate decode equals tokens after final admission divided by time to the last token, pooling by summed counts and seconds. Wall spans submission through final completion. Total adds measured launch-to-ready time to the first wave. batch counts runtime batch captures excluding startup prewarming. captures includes additional verifier graph types. These are single observations per cell and state. Small differences can reflect temperature, other desktop GPU activity or clock variation. Greedy equality on these requests is not general model quality validation.

Run python3 -B analyze.py and python3 -B totals.py to regenerate the comparison. All artifacts stay on esnixi.
