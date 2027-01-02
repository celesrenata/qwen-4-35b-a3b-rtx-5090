# Split24 residual accuracy on shared N64

**Hold physical 24-bit packing.** Split24 preserved the 258,048-token output and all 48 scored task responses, but introduced drift against both the protected and packed 28-bit controls. This was a simulation in FP32 storage. No memory benefit was measured or claimed.

## Matched 16K results

Each row compares the simulated writer with a frozen control on the same seven streams, 64 next-token predictions per stream and 248,320 log probabilities per position. Exact counts cover the complete row. KL is from the reference to split24. Perplexity changes are relative to the reference.

| Suite | Reference | Exact rows | Same top pick | Mean KL | PPL change |
|---|---|---:|---:|---:|---:|
| Original | Protected | 211/448 | 406/448 | 0.265407 | −4.82% |
| Original | Packed 28 | 211/448 | 406/448 | 0.265407 | −4.82% |
| Original | Stock N64 | 144/448 | 405/448 | 0.268496 | −5.16% |
| Assistant | Protected | 104/448 | 441/448 | 0.000391 | −0.14% |
| Assistant | Packed 28 | 104/448 | 441/448 | 0.000391 | −0.14% |
| Assistant | Stock N64 | 104/448 | 442/448 | 0.000358 | −0.13% |

Both controls produced identical score files and were checked separately. All 4,570 sampled prefill sets of 512 complete blocks matched both controls and stock. The first added score differences occurred at zero-based step 2 on original novel code and step 3 on assistant debugging. The first changed top picks occurred at steps 4 and 22 respectively. Only the prefill block IDs were captured. The results are consistent with rounding affecting FP32 decode ranking, without localizing a specific changed decode block.

Original targets are inside user messages. On these raw streams split24 hit 164 targets versus 159 for each protected control. On assistant continuations all three hit 377 targets. These small samples show a loss of fidelity without a demonstrated drop in task accuracy. See the [per-stream summary](summary.txt) and [paired measurements](results.json).

## Greedy generation

| Input length | Protected matches | Packed 28 matches | First difference vs either | Stock matches | First difference vs stock |
|---|---:|---:|---:|---:|---:|
| 32,768 | 252/256 | 252/256 | 29 | 253/256 | 31 |
| 131,072 | 188/256 | 188/256 | 188 | 256/256 | None |
| 258,048 | 256/256 | 256/256 | None | 20/256 | 19 |

These are aligned token counts with zero-based steps. The 258K divergence from stock was inherited. At 128K split24 followed stock exactly, while at 32K it produced a third value for BASE_38. The file continuations have no correctness labels. [All four token streams and decoded text](long-output.json) are retained.

All four arms gave identical tokens on every graded prompt. Each passed 12/12 direct lookups, 7/12 two-step lookups (31/36 labels), 12/12 single-record coding tasks and 12/12 distributed coding tasks. Each coding task checked 203 inputs. The same five retrieval failures remain. See [clean](clean-output.json) and [distributed](distributed-output.json) results.

## What ran

The [CPU reference](../../../tools/starfire/indexer_precision_review.py) and [host compilation of the writer arithmetic](offline.py) agreed on 3,538,944 finite patterns. BF16 rounding matched. Maximum displacement was 129 FP32 word steps. The writer bypasses nonfinite inputs. Finite values whose rounded high word is infinity are reconstructed using the integer anchor, so the largest finite values map to signed infinity for zero residual. This is the specified reference behavior, and needs an explicit deployment decision before using a physical encoding. See [output](offline.txt).

The [isolated simulation](simulation.patch) applies integer reconstruction after the protected policy, including spare copies. It changes only two CUDA writer units and their include files. Live tail, dead vector, FP32 pool layout, all readers, scoring order, allocation and shared N64 overlays stay unchanged. The binary built successfully. There was no deployment. The [queue job](queue.txt) succeeded after the user authorized a new test window.

## Synthetic cutoff

For one nonzero query head with weights 1 on dimensions 0 and 1, use 511 blocks scoring 2, two candidates and the remaining 3,583 scoring zero. Candidate A has components (1 + 128 × 2⁻²³, 0). Candidate B has (1, 2⁻²³). Both vectors are ordinary prompt keys as read during decode. Every remaining product is zero. The protected and packed 28-bit policies preserve both vectors. A wins the final slot. Split24 reconstructs A's leading component as exactly 1 because its residual is below the half-step of 129. B remains unchanged and wins. This is additional drift from encoding in a synthetic test without a tie. It is not a measured error rate on the model.

## Matched model controls

[Replayed controls](controls.json) contain exact distribution counts, top picks, KL, perplexity ratios, first differences per fixture and generated-token comparisons. Each suite has 448 full-vocabulary rows.

| Comparison | Suite | Exact | Same top pick | Mean KL | PPL ratio |
|---|---|---:|---:|---:|---:|
| Shared N64 → protected | Original | 334 | 447 | 0.0027144 | 0.996405 |
| Shared N64 → protected | Assistant | 379 | 447 | 0.0000565 | 1.000122 |
| Protected → packed 28 | Original | 448 | 448 | 0 | 1 |
| Protected → packed 28 | Assistant | 448 | 448 | 0 | 1 |

Protected and packed 28 matched all 4,570 sampled sets, all 48 task outputs and all three 256-token file continuations. The 258,048-token file continuation first changed versus stock at step 19 in both variants. The existing controls store selected IDs, tokens and distributions, without the original pooled keys or query tensors needed to replay a new precision policy.

Run python3 -I ../../../tools/starfire/indexer_precision_review.py and python3 -B offline.py from here for the CPU tests. The latter requires NumPy and g++ with C++20. The original raw run root is /tmp/opencode/starfire/stq4468/runs. Running analyze.py with that directory replays controls. A second argument pointing to a completed split24 job enables separate comparisons against protected, packed 28 and stock. The sibling longfix16k/grade.py evaluates generated answers in the confirm and distributed task directories. Run bash verify.sh to check the archived run without using a GPU.

FOXFIRE resumed with the same engine, startup arguments and context size. The live smoke request returned OK. See [health](after.json).
