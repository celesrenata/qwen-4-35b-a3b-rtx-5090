# FOXFIRE 55 — randomized long-context evaluation

Two randomized synthetic ledgers per task and context, tested with off and low reasoning on the same comparison executable. Each arm uses the same token IDs per prompt. Budgets change FP8 decode and verification only. Prompt selection stays at 2,048 cells. The engine logs confirm 40,960 resident KV cells, DFlash2 width 8 and 16 slots with one active request. Each window reserves 512 tokens with a 480-token generation limit. Cold GEN probes use the deployed tokenizer, template and parser. They do not exercise HTTP grammar enforcement or execute external tools.

| Decode cells | Effort | Ordered triples | Two hops | Three hops | Exact calls | Content | Strict | Output tokens |
|---|---|---|---|---|---|---|---|---|
| 4096 | off | 7/8 | 8/8 | 4/8 | 8/8 | 27/32 | 13/32 | 1440 |
| 4096 | low | 8/8 | 8/8 | 8/8 | 8/8 | 32/32 | 16/32 | 2913 |
| 2048 | off | 6/8 | 8/8 | 3/8 | 8/8 | 25/32 | 15/32 | 1644 |
| 2048 | low | 8/8 | 8/8 | 8/8 | 8/8 | 32/32 | 17/32 | 2832 |

An ordered triple requires exactly the three requested six-digit values in order. Hop answers require the correct bin as the only distinct six-digit value. Conflicting answers fail even if later corrected. Tool scoring requires a single parsed call with the right name and complete typed arguments. Strict also requires a JSON array of strings, bare six digits or a call without prose as applicable.

The stock check uses one seed with reasoning off at 4K and 256K across all four tasks. It is excluded from the table. See audit.txt for token parity, summary.txt for paired changes and trials.csv for visible answers. The small sample, fixed budget order and different ledgers across lengths limit generalization. No production changes.

## Decision

Retain 4,096. Low effort corrected every content error on this set at both budgets. At 4,096 cells it used 2,913 generated tokens versus 1,440 with reasoning off. At 256K each budget scored 7/8 off and 8/8 low. The identical 256K content miss was a conflicting three-hop answer. No three-hop trial returned only six digits. Tool calls were exact in all 32 trials across eight distinct tasks. These data support testing structured outputs separately before any routing change.

The queue succeeded on attempt one. All 136 requests stopped normally, 15,806,464 prompt tokens with no reuse. The stock control matched 8/8 token for token. Service stopped once and started once. See restored.txt for the original configuration and streaming check.
