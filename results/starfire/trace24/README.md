# Decode selection divergence and 24-bit precision trial

**Both first changes were rank reversals at the cutoff.** Split24 changed which historical prompt key ranked 512th. The query vectors matched bit for bit at both events. Neither pair of scores was tied. The protected and packed 28-bit controls agreed on every committed selection and generated token.

| Prompt tokens | First changed selection (step, layer, position) | Block out → in | First changed output step | Changed rows while inputs matched |
|---:|---|---|---:|---:|
| 32,768 | 25, 23, 32,792 | 2501 → 7675 | 29 | 20 / 300 |
| 131,072 | 24, 27, 131,095 | 3771 → 31969 | 188 | 881 / 1,890 |

Steps, model layers, positions and block IDs are zero-based. Step zero predicts the first output from the final prompt cell. Each block covers four cells. All four competing blocks were written during prefill. A change in selection can precede a token change by many steps. Later differences include changes propagated through the model.

## Scores at the first swap

The margin is the protected winner’s score minus its competitor’s score, measured in each run. Negative means the competitor entered the 512-block selection.

| Prompt | Protected | Packed 28 | Split24 | Revised simulation |
|---|---:|---:|---:|---:|
| 32K | +0.00006866 | +0.00006866 | −0.00012970 | +0.00009155 |
| 128K | +0.00004578 | +0.00004578 | −0.00020599 | +0.00003815 |

The original residual rounding preserves BF16, but the decode scorer uses FP32. At 32K, split24 lowered block 2501 from 95.910698 to 95.910568 while raising 7675 from 95.910629 to 95.910698. At 128K, 3771 fell from 104.744713 to 104.744415 and 31969 fell less, from 104.744667 to 104.744621. See [full scores and ranks](trace-results.json).

## Fix tested

The [new writer simulation](narrow.patch) keeps the protected writer policy and spends fewer exponent bits on common magnitudes. Exponents −8 through +6 use one sign bit, four exponent bits and 19 fraction bits. A reserved tag allows exponents −23 through −9 to retain 15 fraction bits. The last escape uses the BF16 exponent and seven fraction bits. Rounding is constrained to the original BF16 bin. Live tail and dead vectors, readers, operation order, shared N64 expert kernels and selection width stay unchanged.

This is a precision simulation in FP32 storage. No cache was packed or deployed. The [host arithmetic check](arithmetic.txt) covered both signs and every fraction at ten representative exponents. BF16 rounding was preserved. As with BF16, extreme finite values can round to infinity. Physical encoding, overflow policy, memory use, throughput and other workloads remain unqualified.

## Trace method

[build.py](build.py) links [trace.cu](trace.cu) after top-k selection and before attention in the shared N64 verifier and single-step path. The kernel records the device step, token, layer, query, cell IDs and complete block scores in a bounded buffer. Request completion flushes the buffer. This is an accuracy experiment. The instrumentation consumes additional VRAM and changes timing.

For each position, [audit.py](audit.py) keeps the final executed row at each layer, verifies the input token and the accepted prefix of its speculative window, and checks all 512 four-cell groups and the open tail. It compares runs only up to and including the prediction of the first different token. The first differing output itself has not yet entered that prediction's inputs. Each traced control reproduced its previously saved uninstrumented tokens. The [evidence archive](trace-evidence.npz) stores the selection trajectories plus queries, score vectors and IDs at both first changes. Rows are in step order and then model layer order 3, 7, …, 39. Raw temporary dump files include rejected drafts and are not needed for offline verification.

Run python3 -B verify.py with NumPy in this folder to replay the saved comparisons. The build scripts require the host's original Ninja tree, previous experiment objects and CUDA 13.5. The uninstrumented validation runner reused split24's filenames shared/split and shared-split. The [frozen hash](check.lock) identifies the revised writer binary. In the trace results, split denotes the old residual method and narrow denotes the revised simulation.

## Longer-context check and second trial

The first revision (narrow) recovered all 5,120 selections at 32K and 128K. Extending to 258,048 prompt tokens exposed a regression. Both controls gave block 64314 a three-unit lead over 236 in FP32 at step 97, layer 19, position 258144. The first revision produced a tie at 91.0601883 and picked 236. The generated tokens first changed at step 217, with 249 of 256 positions matching. The original split24 had matched all 256 at this length.

The [second simulation](refinement/refine.patch) uses 20 fraction bits for exponents −4 through +2, 16 for −16 through −5 and +3 through +5, and 8 elsewhere. The first range uses a sign bit and three exponent bits. An escape extends the exponent by four bits, with another escape for a full eight-bit exponent. The [CPU check](refinement/arithmetic.txt) found no BF16 changes in 184,549,376 patterns. It also found 32,768 finite extremes that overflow. Both trials simulate rounded values only. Neither tests storage of exceptional values in 24 bits.

[Replaying all three cutoffs](refinement/margins.json) with this second trial recovered the controls' winners at the two original reversals and at the new 258K tie. At the latter point the earlier query history had already included a different selection, although the query and input token prefix were identical. The [complete comparison](refinement/trace-results.json) found two other sensitive decisions.

| Prompt | First change in second trial | Block out → in | Selection rows matching each control | Tokens matching each control |
|---|---|---|---:|---:|
| 32,768 | None | — | 2,560 / 2,560 | 256 / 256 |
| 131,072 | Step 251, layer 7, position 131322 | 3665 → 15597 | 2,520 / 2,560 | 256 / 256 |
| 258,048 | Step 29, layer 39, position 258076 | 5572 → 35197 | 2,559 / 2,560 | 256 / 256 |

At 128K the margin went from +0.0000076294 to −0.0000076294. Of the 40 different selections, only the first had a bit-identical query. At 258K the controls had a tie, and 35197 gained one FP32 unit in the second trial. That was the only different selection. Both controls agreed on every query and selection at all three lengths. The [cutoff counts](refinement/cutoffs.json) use the spacing between consecutive FP32 values at the protected 512th score. Counts are cumulative. The updated [evidence archive](refinement/trace-evidence.npz) retains all selection sets and the first changed queries and scores for each trial.

## Independent accuracy checks

Both uninstrumented trials reproduced the protected and packed 28-bit full-vocabulary scores on the [original and continuation suites](refinement/summary.txt). Each suite had 448 exact rows, 448 matching top choices, zero mean KL divergence and a perplexity ratio of 1. The perplexities were 204.7093523 and 1.4982667. The [sampled prefill sets](refinement/selection.txt) matched in all 4,570 rows. The stock shared N64 FP32 indexer differed from the protected policy on these same inputs. Its exact row counts against the second trial were 334 and 379, with 447 matching top choices in each suite. This comparison separates policy effects from added encoding changes.

The [probes](probes/) use the same inputs as the earlier protected and packed tests. Frozen run manifests are in [check.lock](check.lock) and [refinement/check.lock](refinement/check.lock). The second trial uses the label refine in the analysis and shared-split in its uninstrumented job directory. To replay the evidence offline, run `python3 -B verify.py` with NumPy here and again in `refinement/`. The two sets of raw traces are host scratch data. The offline checks use the compact archives.

The [clean](refinement/clean.txt) and [distributed](refinement/distributed.txt) tests yielded identical token sequences across all 48 cases against both controls. Each trial passed 12/12 clean retrieval, 7/12 distributed retrieval and 24/24 coding cases. The five distributed retrieval failures also occurred under stock shared N64. None was recovered by changing precision.

## Decision

**Hold physical 24-bit packing.** The second trial fixes the observed output divergences. Exact decode selection parity still fails, including a change only five steps from the end of the 128K sample. Each long continuation exercises one file prompt for 256 steps and has no answer key. Matching tokens here leaves longer propagation and unseen workloads open. Packed 28-bit remains the stronger compression control on shared N64.

The next test should continue the 128K prompt well past step 251 and add held-out files at both long lengths. Measure whether keeping extra precision on the competing pooled keys restores the control decisions. A different tie-break alone cannot repair strict rank reversals. Rescoring the same rounded keys in FP32 cannot recover discarded bits.

The [uninstrumented rerun](refinement/extended.txt) confirmed 768/768 matching generated tokens against each control. All [initial](queue.txt) and [follow-up](refinement/queue.txt) jobs succeeded. FOXFIRE [resumed and answered a live request](refinement/after.json) with its original launch arguments, model and 262,144-cell context.
