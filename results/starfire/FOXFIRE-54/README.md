# FOXFIRE 54 — long-context retrieval

## Decision

Keep production unchanged. This is a small synthetic diagnostic of numeric retrieval and two-hop lookup. It does not establish general long-context accuracy, a change from previous benchmarks, or a need to alter the indexer. The main observed difference between factual correctness and API-ready output was extra prose or Markdown.

| Context budget | Input tokens | Correct bin | Six digits only | Median prefill tok/s |
|---|---:|---:|---:|---:|
| 4K | 3,584 | 9/9 | 6/9 | 18,129 |
| 64K | 65,024 | 9/9 | 7/9 | 31,591 |
| 128K | 130,560 | 8/9 | 6/9 | 30,360 |
| 192K | 196,096 | 9/9 | 6/9 | 29,029 |
| 256K | 261,632 | 9/9 | 6/9 | 27,904 |
| 256K low | 261,632 | 9/9 | 4/9 | 27,461 |

All rows except the last use reasoning off. The 45 primary trials produced 44 correct bins, 31 exact. Single fact 15/15 correct, 13 exact. Selection among nine shipments 15/15 correct and exact. Two-hop shipment to hub to bin 14/15 correct, 3 exact. The low-effort rerun uses the same nine tasks and a different template effort setting. It does not supply nine independent new questions.

## Failure analysis

The 128K shipment at 50% mapped to a hub whose bin appeared at 5%. Off returned 258113, a distractor at 25%, instead of 413773. Separate queries over the same ledger body recovered hub 9279 and bin 413773. Low effort recovered the combined result with Markdown. This suggests a binding error in the combined task. These probes cannot identify an internal mechanism. Length alone did not predict this failure.

## Protocol

The deployed Basalt 0.7.2 executable and model pack ran in an isolated text harness via GEN with 16 configured slots, one active request, 262144 context, 8192 prefill, FP8 indexer, NVFP4 KV, DFlash2 width 8, greedy decoding and no prompt cache. The live HTTP path was checked separately before and after. The prompts used the deployed template with synthetic service logs, token-position inserts and no external data. Each task used one seeded ledger per depth (10%, 50%, 90%) repeated across budgets. In two-hop tasks the corresponding second record was at 55%, 5%, 45% respectively. The depths use different records, so location and content are confounded. Each main case reserves 512 tokens and allows 480 generated tokens.

Factual scoring requires the expected value to be the only distinct six-digit number in the visible answer. Exact scoring requires just those digits after stripping terminal markers and whitespace. The audit rederives the expected bin from the ledger, verifies prompt hashes and checks the engine's read and reuse counters. The follow-up in links uses the same ledger bodies with separate questions and two additional low-effort combined checks. It is exploratory and excluded from the primary rates.

Run python3 audit.py --final from this directory for the primary summary. The compressed inputs, manifest, raw engine logs, output IDs, scored answers, checksums and job IDs are retained here. See links for follow-up data. No production configuration was changed.

## Completion

All 10 isolated link queries and both low-effort combined follow-ups returned the correct value. All 66 requests processed 10,816,475 prompt tokens with zero reuse. Both jobs succeeded on attempt one. Peak sampled temperature was 81.29 °C and minimum free VRAM was 907 MiB. The service journal shows one stop and one start across both jobs. The initial closeout request in close.log preceded readiness. After loading, restored.txt verifies the original command hashes, readiness and streamed OK through DONE. The closeout helper now waits for readiness.
