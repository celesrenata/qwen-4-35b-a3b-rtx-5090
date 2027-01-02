# Why the 258K continuation depends on the preceding request

**The verifier and commit path used different representations of the same pooled key.** A draft accepted in one window could see the E4M3-rounded key. When a rejection split the window, the next window could see the key rebuilt at higher precision. Changing the previous request changed which speculative path ran. This affected the protected policy and packed 28-bit as well as the revised 24-bit simulation.

## Step 132, layer 23, position 258179

The prompt is identical in both runs. The preceding 131,072-token request generated 1,024 tokens in the long history and 256 in the short history. Steps, layers and IDs are zero-based. All variants used the shared N64 model, a 512-block budget, greedy decoding, 4,096-cell prefill chunks and full 262,144-cell reservation. [Runner](trace.py) and [hash manifest](hist.lock).

| Writer and history | Block 1895 score (rank) | Block 64543 score (rank) | Selected |
|---|---:|---:|---:|
| Revised 24, long | 91.272812 (513) | 91.642883 (490) | 64543 |
| Revised 24, short | 91.272812 (512) | 90.788589 (535) | 1895 |
| Protected, both | 91.272820 (512) | 90.788574 (535) | 1895 |
| Packed 28, both | 91.272820 (512) | 90.788574 (535) | 1895 |

The six final queries have identical FP32 bits. Of the 64,545 full block scores in the two revised 24-bit runs, **only 64543 changed**. All 128 components of that key changed, with a maximum absolute difference of 0.11951. Rounding the short-history key to nearest-even E4M3 reproduces every component of the long-history key. Independently replaying the FP32 dot products, reductions and head accumulation with just that key substituted reproduced the entire opposite score vector and all 512 selections in both directions. See [counterfactual](counterfactual.py), [result](counterfactual.txt) and [all attempts](report.json).

## What happened

1. The session retained an adaptive draft policy across requests. The revised candidate's windows first differed in length at step 46. The first different proposal at step 128 used token 1194 versus 25199 immediately after anchor 1528. The different draft schedules alone did not change the accepted prefix through step 132.
2. Step 128 completed block 64543 (cells 258172–258175). The fused path wrote it through E4M3. In the long run, step 132 was row 4 of that same window. It saw the freshly written key. After commit, the next window saw the higher-precision version.
3. The short run rejected the proposal following the anchor, and again in the next window. The commit kernel restored the live tail and rebuilt accepted rows through the native append path. That path applied the 24-bit simulation without first rounding to E4M3. The committed prediction of step 132 was row 2 of the window starting at step 130. The earlier two evaluations belong to rejected drafts.
4. The trace at the start of the next long-history window confirmed that its rewritten key exactly matched the short-history key. This is a write-path discrepancy on a new decode block. The older prompt key was unchanged. The observed scores are reproducible directly from the captured query and keys.

The revised 24-bit histories first differed in generated text at step 236, with 466/1,024 equal token positions. The protected and packed 28-bit controls agreed exactly with each other within each history. Across histories, each control first changed selection at step 308, layer 27, and first changed output at step 343 (987/1,024 equal positions). We captured key vectors specifically around step 132 and make no separate key-level claim for step 308.

## Fixes and controls

I tested two independent changes in isolated binaries, keeping shared N64, the 512-block selection and the storage layouts fixed.

* [Draft-policy reset](fix/reset.patch) reconstructs the eight-row solo session policy at each request. The two revised 24-bit runs then used identical draft windows and produced identical selections and tokens. The first selection difference against the original controls was step 9. This experiment isolates cross-request draft-policy state as the trigger. It still leaves two different writers in place.
* [Consistent pooled writes](fix/uniform.patch) remove the extra E4M3 round trip from the fused writer, including spare copies. The commit path already writes at the simulation's native precision. The live tail and dead key remain FP32. Draft windows still differed between histories, but the 10,240 committed selection sets, query hashes and 1,024 generated tokens matched. This addresses the underlying dependence on how a window is split.

These are relative patches against the preceding experimental writers and the adaptive session source. The [build script](fix/build.py) also tests unmodified FP32 pooled writes (exact) and a [consistent packed 28-bit writer](fix/packed.patch). No changes were deployed. The 24-bit path remains a simulation.

| Comparison on the 258K target | Long history, same tokens | Short history, same tokens | First changed token (long / short) |
|---|---:|---:|---|
| Protected vs original packed 28 | 1,024 | 1,024 | None / None |
| Original revised 24 vs either original control | 434 | 1,023 | 236 / 1,021 |
| Draft-policy reset vs either original control | 439 | 440 | 343 / 437 |
| Consistent 24 vs either original control | 563 | 598 | 19 / 19 |
| Consistent 24 vs consistent FP32 | 1,024 | 1,024 | None / None |

The consistent writer changes the control policy itself. Comparisons at step 132 across policies with different input prefixes cannot isolate a key effect. Only the paired original runs were used for the key substitution test.

Consistent packed 28-bit matched consistent FP32 on every selection and token under both histories. Consistent 24 matched those two variants on all 1,024 tokens but differed on 466 of 10,240 selections in each run, starting at step 558, layer 35 (50180 → 60808). **Keep physical 24-bit packing on hold.** The consistent packed 28-bit path is a candidate for broader testing against consistent FP32. The experiment covers one target file with two preceding budgets and does not establish general accuracy or performance.

## Evidence

Replay with `python3 -B verify.py` using NumPy in this folder. The [extractor](extract.py) retains accepted rows and hashes their queries. The evidence directory also stores all attempted windows, the two keys, query and tail near step 132 and the full score vectors at that step. The [CPU replay](replay.py) starts each four-term product with lane component 1 and fuses components 0, 2 and 3. Starting instead with component 0 gave the same primary results but differed by one FP32 unit on a reset-control score. The saved GPU scores are authoritative. [Primary](queue.txt) and [follow-up](fix/queue.txt) jobs ran consecutively through the GPU queue, with [live inference verification](fix/after.json) after the second job.
