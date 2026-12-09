# Drafter comparison: R0M-KV's embedded MTP, MTP1207 and DFlash 2 at depths 2, 4, 8
GPU queue jobs `20261209-034626-drafter-matrix` (run 1) and `20261209-042317-drafter-matrix2` (run 2, identical flags; run 1's tool-call identity check hashed the server's random call ids, so run 2 normalizes calls to name and arguments). Raw `results/nightwatch/drafter-matrix/` and `drafter-matrix2/`. INTEGRATED engine (bin sha256 `430c8624…df9c`), `--kv nvfp4`, FP32 indexer, one session, `--max-running 1`, prefill chunk 256, greedy, 400 new tokens at most, one fresh server per cell, one warm-up then three repetitions of three prompts: a coding task, a multi-step reasoning task, a two-city tool call (tools in the request). "Old MTP" and DFlash 2 run on the R0M-KV pack (`kaushikvira-3d7ac372`, DFlash 2 section equal to the official one); MTP1207 is the splice `9feaeed8…b805`. Speculation-off baselines were measured per pack and agree to 1 percent (coding 338 tok/s, reasoning 337, tool call 344 to 348).

## Evidence that each cell ran the drafter it names
Every speculative cell was graded on engine lines: an MTP cell has `basalt mtp: draft layer loaded` and no `basalt dflash2: draft head`; a DFlash 2 cell the reverse; 10,240 of 10,240 experts resident in all 11 cells. Text identity: in run 2, for all 9 speculative cells and all three prompt kinds, all 3 repetitions equal the same pack's speculation-off text (tool calls compared by name and arguments). Committed output does not depend on the drafter or the depth.

## Throughput, mean of the two runs (tok/s, speedup over speculation off, acceptance, committed tokens per window)
| cell | coding | reasoning | tool call |
|---|---|---|---|
| speculation off | 338 | 338 | 344 to 348 |
| old MTP, depth 2 | 529, x1.56, 92 %, 2.10 | 511, x1.51, 87 %, 2.00 | 653, x1.90, 90 %, 3.00 |
| old MTP, depth 4 | 578, x1.71, 80 %, 2.70 | 550, x1.63, 79 %, 2.50 | 682, x1.99, 76 %, 3.40 |
| old MTP, depth 8 | 573, x1.69, 77 %, 2.73 | 544, x1.61, 78 %, 2.50 | 776, x2.26, 75 %, 3.90 |
| MTP1207, depth 2 | 502, x1.48, 88 %, 2.00 | 493, x1.46, 89 %, 1.90 | 653, x1.88, 90 %, 3.00 |
| MTP1207, depth 4 | 653, x1.93, 86 %, 3.40 | 605, x1.79, 81 %, 3.10 | 841, x2.41, 96 %, 4.50 |
| **MTP1207, depth 8** | 713, x2.11, 70 %, 4.20 | 701, x2.08, 71 %, 4.07 | **951, x2.73, 96 %, 6.00** |
| DFlash 2, depth 2 | 661, x1.95, 89 %, 3.40 | 622, x1.84, 83 %, 3.20 | 554, x1.61, 73 %, 2.87 |
| DFlash 2, depth 4 | 827, x2.44, 85 %, 4.37 | 757, x2.24, 78 %, 4.00 | 596, x1.73, 59 %, 3.20 |
| **DFlash 2, depth 8** | **916, x2.71**, 83 %, 5.07 | **842, x2.49**, 79 %, 4.60 | 684, x1.99, 67 %, 3.70 |
The two runs agree within 1.5 percent in every cell (the brackets in the raw output).

## Reading
- **MTP1207 against the old MTP at the same depth:** worse at depth 2 (-5 % coding), better from depth 4 (+13 % coding, +10 % reasoning, +23 % tool call) and clearly better at depth 8 (+25 %, +29 %, +22 %). The updated drafter's gain appears with depth: it accepts more tokens per window (4.2 against 2.7 at depth 8 on coding). The old MTP gets nothing from depth 8 over depth 4 on coding and reasoning; MTP1207 keeps improving to 8.
- **DFlash 2 against MTP1207 at depth 8:** +28 % on coding and +20 % on reasoning; **-28 % on the tool call** (684 against 951 tok/s, acceptance 67 against 96 percent). The ranking is workload dependent, not global: DFlash 2 wins free text, MTP1207 wins structured tool-call output.
- **Best single session throughput**: DFlash 2 depth 8 for coding and reasoning (916 and 842 tok/s, 2.5 to 2.7 times native), MTP1207 depth 8 for tool calls (951 tok/s, 2.7 times native). No configuration is best on all three.
- Acceptance falls with depth for MTP (coding 88 → 86 → 70 percent) while tokens per window rise; the decode rate keeps rising because the verified window grows faster than acceptance falls.

## Limits
One session, one prompt per kind, 400-token outputs, a single run pair, greedy. Not measured here and required before a default: concurrency (the adaptive-speculation probe shows speculation's gain falling to negative at six sessions for MTP; DFlash 2's batched behaviour is the PI-DF2 question), prefill cost of each drafter (drafter priming per uncached token; DFlash 2's was not measured), long contexts, and agent-length prompts. The earlier CONVERGENCE finding for MTP1207 on the R0 target (3.66 committed tokens per window at depth 8) is consistent in direction with the 4.2 here on R0M-KV. Nothing here changes a default.
