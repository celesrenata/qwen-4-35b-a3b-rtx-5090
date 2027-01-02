# STARFIRE S0.26 | esnixi | 2026-12-28 Pacific

Keep DFlash2. The native single-session DSpine2 graph matches uninterrupted greedy output for the tested inputs, but FP8 is 23.0% slower at decoding than DFlash2. No deployment.

## Matched benchmark

RTX 5090, 10240 experts resident, one greedy GEN stream, 4096-token slot, 2048-token prefill, --short-read 0, NVFP4 target and KV, FP8 indexer, no suffix lookup, no prompt cache. Two warmups excluded. Each measured pass uses the same 28 synthetic prompts in seeded order, each generating 96 tokens. Short inputs, including 16 pattern-heavy examples and 12 more varied continuations. No output differences against the 2688-token stock greedy reference. A repeated pass does not add new prompts.

| Engine | Passes | Decode tok/s | Request tok/s | Accepted / offered | Varied decode tok/s |
|---|---:|---:|---:|---:|---:|
| Stock greedy | 1 | 313.36 | 270.67 | n/a | 312.03 |
| DFlash2 in patched build | 2 | 731.33 | 533.91 | 4192 / 5396 | 534.45 |
| DSpine2 BF16 | 2 | 517.62 | 411.40 | 4228 / 6791 | 358.77 |
| DSpine2 FP8 | 2 | 563.05 | 439.52 | 4223 / 6803 | 391.50 |

Stock DFlash2 before and after measured 732.43 and 719.68 decode tok/s. Decode uses total tokens over summed engine-reported generation milliseconds. Request throughput includes prefill and local GEN overhead, excluding engine startup. Recompute with python3 -B compare.py oracle flashA flashB spineB spine8 flashC. Names correspond to comparison.txt. Raw engine INFO, logs and responses are retained. The FP8 drafter accepted 31 more tokens than DFlash2 but offered 1407 more. It uses a fixed confidence placeholder for Basalt's window policy. Calibrated proposal confidence is a candidate for further work.

## Correctness and scope

The private build adds --drafter dspine2. It embeds Python once at startup to assemble Tencent's implementation and capture the graph. C++ launches the graph directly on the verifier stream, with device memory for K/V, hidden rows, boundary rows and post-commit GDN state. There is no per-window interpreter, file or socket bridge. The target commits its accepted prefix. The draft history copies only committed rows from eight staged positions. The BF16 and FP8 timed runs each matched 5376/5376 reference tokens. Recheck with compare.py and the stored JSONL files.

The rollback harness forces the first proposal block after the anchor to agree for 0 through 7 tokens and corrupts the next token when applicable. The final diagnostic executed 30 forced windows (two warmups and 28 test cases). Each committed exactly the intended prefix. The measured 28 continuations matched all 2688 reference tokens. Exclude all injected and traced runs from performance comparisons. The earlier diagnostic failed because adaptive width could shorten a forced window. Only the injected window now explicitly selects eight rows. Earlier initialization failures concerned the fused recurrent path skipping stride setup, and a missing optional FP8 backend. Stride setup now also runs in layer recording. scaled.py supplies a rowwise Triton FP8 operator with three reference checks and rejects relative norm error at or above 0.005.

Private experiment only. The graph stores a separate short history with 2048 positions, including generated tokens. It requires one complete prefill with at least three tokens before the anchor, and terminates on unsupported lengths or failed invariants. Use only the bounded suite. Dense pre-quantization K/V and committed GDN copies are used. The runtime is not certified for shared serving, eviction, long contexts, sampling, resumable sessions, multiple slots, or untrusted prompts. No projection to the production 16-slot profile is justified.

## Full C/D test

This separate experiment used DFlash2 and tail 846 on 16 × 262144, with the frozen S0.21 synthetic C/D inputs and the S0.25 retry policy. 241/310 low to 281/310 final, 40 gains and zero losses. 52 retries, 6 cancelled by server, 99.722% retry prompt reuse, 60.05 s retry cost including drain. No real tool dispatch. Compared with S0.24 uncapped, three fewer successes. See grades.txt and audit.txt. The first part overlapped CPU compilation. Keep the focus transform isolated from real tool data.

Production returned on DFlash2 after a single 20m31s systemd window. A transient expert count override was removed. See restored.txt and smoke.txt. No persistent service changes.


## Reproducing on esnixi

Use a private /tmp/sf26-celes directory owned by the testing user. The existing scratch copy may disappear on reboot. Build from a fresh copy of ../S0.14/base at engine/ under that directory. Apply basalt-dspine2.patch there with patch -p1. From the scratch directory run compile.sh in the same pure Nix derivation shell as S0.25 (store basename rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2). The patch and graph driver files here are the durable source. The working tree's original S0.14 base is unchanged.

The scratch directory needs ref/ at Tencent/DSpine da98bf5396d4305a3b2c456ae23630db2edabd47 and the tencent/Qwen4-35B-A3B-DSpine2-b8 config and model.safetensors at revision a548885901d0483d8ccf015593de2b10b2169a0d. Verified weights SHA-256 a2fce3be9c800aac4d8e429abcf5898e362614666bbd4d1337a045e5ee6b1af2. The target pack, tokenizer and offsets are specific to the S0.25 host. The script expects a read-only inherited descriptor 8 for that pack. In a fresh private result copy and an exclusive GPU window, run bash suite.sh with startup, force, bf16, fp8, flash and stock in sequence as an unprivileged user. This overwrites logs in the current directory. No downtime or service management is performed by suite.sh. For offline verification run python3 -B check.py and python3 -B grade.py in this directory. The 310-case screen used a separate loopback HTTP service and full.py.
