# 1,024-token continuation checks on shared N64

**Hold physical 24-bit packing.** The [revised simulation](../trace24/refinement/refine.patch) generated different tokens on both extended prompts and all four held-out files. Protected and packed 28-bit agreed on all 6,144 output tokens and 61,440 committed decode selection sets. Use packed 28-bit as the compression control. This experiment uses FP32 storage for the 24-bit simulation and measures no physical memory savings.

## Matched results

Steps, layer numbers and block IDs start at zero. Column four gives the first generated token that differs from either control. The last column counts equal tokens at the same absolute offsets. An earlier stop leaves unmatched positions. Code generation can take different valid paths, so this tests parity, not functional correctness.

| Prompt | First selection change (step, layer) | Out → in | First output difference | Matching positions / 1,024 |
|---|---|---|---:|---:|
| Original 131,072 | 251, 7 | 3665 → 15597 | 417 | 774 |
| Original 258,048 | 29, 39 | 5572 → 35197 | 236 | 434 |
| argparse.py 131,072 | 316, 15 | 6034 → 30118 | 321 | 329 |
| bench_main.cpp 131,072 | 60, 7 | 7578 → 9033 | 80 | 109 |
| tarfile.py 258,048 | 300, 15 | 1883 → 11693 | 321 | 338 |
| quality_suite.cpp 258,048 | 300, 11 | 64351 → 44475 | 395 | 406 |

Every first swap occurred at an identical query and token history. At 128K, the original simulation revision generated a different module name at step 417. At 258K, the number assigned to BASE_39 changed. In quality_suite.cpp, a loop became a conditional. The [examples](examples.txt) show the common prefix and both continuations. The simulation emitted a stop after 982 tokens on bench_main.cpp. All other primary cases reached 1,024.

The two controls reproduced every original 256-token prefix and selection. The candidate reproduced the 128K prefix. For 258K the first swap still occurred at step 29, but its trajectory differed from the previous 256-step experiment beginning at step 132, layer 23. Block 64543 displaced 1895 at an identical query in the extended comparison. We therefore cannot attribute the change at step 236 solely to the earlier swap at step 29.

## Protocol

The [frozen prompts](prompts.json.xz) contain the original 4K and 32K warmups and both original long inputs unchanged, followed by two Python and two C++ targets. [Input construction](inputs.py) takes the first half of each target from the local Python standard library or the Basalt source tree. Other files provide the preceding context without repeating the targets. The targets were held out from the previous trial. No claim is made about model training data. The [manifest](manifest.json) includes hashes, cut positions and source references. All three variants matched the same short source prefixes of 0, 10, 18 and 10 tokens. The remaining generated code is open-ended.

The [runner](trace.py) uses a 262,144-cell reservation, greedy generation, seed 4468, disabled prompt caching and adaptation, shared N64 and 512 blocks. [Compact tracing](trace.cu) saves IDs and queries after decode selection. [Extraction](extract.py) retains the final executed row at each position and layer, verifies the speculative prefix and input tokens, checks 512 intact four-cell groups plus the open tail, and records sorted IDs and SHA-256 query hashes. The [pairwise report](report.json) compares selections only while inputs agree, including the prediction of the first differing token. Later matching output positions do not imply recovered internal state.

## Replaying the first changed decision

For each prompt, the [diagnostic kernel](intervention/trace.cu) substitutes the protected IDs only at the first changed position and layer, after matching the exact input token, every query bit and every original cell ID in order. [Preparation](intervention/prepare.py) takes those IDs directly from the two runs. The modified run keeps the simulated key values. This is a diagnostic intervention requiring precomputed answers. It cannot be deployed as a fix.

| Prompt | First different token as run | First different token with one decision restored | Next changed selection step |
|---|---:|---:|---:|
| Original 128K | 417 | 961 | 745 |
| Original 258K | 236 | None through 1,024 | None through 1,024 |
| argparse.py | 321 | 636 | 566 |
| bench_main.cpp | 80 | 599 | 582 |
| tarfile.py | 321 | 816 | 807 |
| quality_suite.cpp | 395 | 579 | 544 |

The replay matched protected selections and queries through each targeted decision. The first output difference moved later in all six cases. The quality_suite.cpp replay stopped at 910. Each arm uses a single engine process, so earlier requests in the intervention arm can have different generated histories. The first extended 128K prompt follows identical warmups, making it the cleanest test of a single decision. A replay with earlier requests changed cannot isolate every causal contribution.

## Repeatability and interpretation

The original uninstrumented candidate binary from the previous experiment (SHA-256 beginning 047fa0dd) produced exactly the same tokens as the instrumented 24-bit run, including the 982-token stop. The trace hooks therefore did not change observed candidate outputs. The [diagnostic report](intervention/report.json) compares token IDs and committed selections against the controls. The arm named refine inside the intervention folder uses the single-decision substitution. The arm named plain uses the unmodified simulation.

The history arm used the same traced candidate binary and kept the 258K budget at 1,024, while changing only the preceding 128K generation budget to 256. This restored the earlier 258K prefix exactly, including its one differing selection at step 29. A new swap at step 308, layer 27 displaced block 64587 with 763. Output diverged at step 343 and 987/1,024 positions matched. With a 1,024-token preceding request, the two 258K runs first differed in selection at step 132 with bit-identical queries. This test shows sensitivity to the preceding request in these runs. It does not establish which runtime state or numerical path was responsible.

Investigate the step-132 score and key values under both request histories before considering a physical format. The first selection change alone is an insufficient predictor of when text will change. The 1,024-token tests rule out exact parity under both histories.

Run `python3 -B verify.py` here with NumPy to regenerate and verify both reports using archived evidence. [Primary queue result](queue.txt) and [follow-up queue result](intervention/queue.txt) record successful completion. [Final live check](intervention/after.json) records FOXFIRE readiness, original launch arguments and a successful chat completion.
