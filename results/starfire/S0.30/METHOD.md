# STARFIRE S0.30 on esnixi

## Scope

Compare the installed PHX FP8H 0.7.2 executable with an isolated build from ../S0.14/base. The six-file patch separates the routed gate/up and down projection timestamps, shortens the sampling interval under profiling, and changes tile lookup for the verifier. With distinct top-8 experts per token and no empty groups, at most one tile per group is needed when the number of rows fits the tile. Larger calls end the prefix scan once the warp has located the requested tile. Callers without a row bound use the original lookup. Extra experimental kernel choices stay disabled in the selected build. No S0.29 draft changes are folded into this comparison.

## Reproduction

Use a clean copy of ../S0.14/base at /tmp/sf30-celes/engine. Apply foxfire-s030.patch with patch -p1 from that tree. Use compile.sh one directory above engine inside the pure nix-shell of the stock derivation in binaries.txt. Also build moe_ffn_parity with ninja -C obj. Run only on the reserved GPU with the production service stopped. The launcher passes an open read-only model descriptor 8 to campaign.sh and runs as celes. The harness records the argument vector and engine handshake per process. The screen uses the default prefill 8192. Full matched runs use PF=4096 and the minimum effective 40960 cells with FP8 indexing. Replays require fresh case names. The binary paths and the pack symlink are local to the test host.

## Measurements

The input ladder contains three synthetic tasks per length. Slot and rotation digits vary in the filler. Greedy DFlash2 uses spec 8 and all 10240 expert slots, NVFP4 KV, 16 slots, a 48 GiB host KV budget and disabled prompt reuse. Benchmark-only context 263168 permits 262144 input tokens plus output and guard. The standard service limit is 262144 including output. The harness checks actual input lengths and zero reuse and requires overlapping decode intervals across all streams.

Each full pass warms 16 streams, then measures 42 waves and 217 sequences. Each single-stream cell pools three prompts. Each concurrent cell measures one mixed wave with a 192-token limit per stream. Throughput equals all tokens emitted after final admission divided by time from final admission to last token, pooled by summing numerator and denominator. It includes the tail after early stops. Wall time spans submission through final completion, including serial prompt loading. Per-request prefill times are engine-reported milliseconds. These are engine tests without HTTP, production traffic or a semantic accuracy suite.

Run python3 -B analyze.py stock index pw gate overlap base for the 1K screen. The wide screen terminated early. The incomplete production pass is also excluded. Both reported a lane 1 allocation failure. The stock PF=8192 baseline already failed with the effective KV floor, so a kernel-specific cause is unproven.

Detailed --profile instrumentation perturbs scheduling and disables overlap. profile.py reports shared verify timing for slot zero and averages the GPU stage groups between slot-zero completions, dropping the first report after each transition. Stage samples include tail windows. C1 has no separate batch-stage breakdown. Only uninstrumented passes contribute headline throughput. The FFN parity fixture exercises generic kernel arithmetic. Matched generated token IDs test the new path end to end.
