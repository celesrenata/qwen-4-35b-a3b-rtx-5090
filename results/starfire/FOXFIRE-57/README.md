# FOXFIRE 57 — streaming structured output qualification

## Decision

Keep grammar enabled. All 45 JSON and 45 tool requests returned directly usable, exact values with grammar. Without it, all calls were correct but only 12 JSON responses parsed directly. All 33 other responses gave the right object inside a Markdown fence. Replays replicated the scores. This is a formatting difference in these seeded ledgers, not evidence of improved underlying recall. No production defaults changed.

## Design

An isolated loopback instance of the deployed Basalt OpenAI-compatible server on esnixi served /v1/chat/completions with streaming and usage reporting. No external provider or tools were invoked. Same executable, model, 16 slots, 262144 context per slot, 8192 prefill, NVFP4 KV, DFlash2, 4096-cell FP8 decode selection and low reasoning in both arms. The on arm supplies response_format.json_schema for JSON and enables the server tools grammar. Off uses the same text asking for JSON without response_format, identical tool definitions, required tool choice and --no-grammar. The engine supports constraints in both launches. The actual request enforcement is selected by the server. Logs show grammar activity in the on arm alone. Each pair had matching prompt counts.

Fresh seeded ledgers use ordered triple lookup, three-hop JSON, direct and multi-hop calls. All expected values were independently reconstructed. Scores require HTTP 200, SSE completion through DONE, correct finish reason, directly parseable structure, strict string fields and exact values or a single named function with exact typed arguments and no prose. Schema validity alone does not establish correctness.

90 unique inputs per arm. One fresh and one immediately repeated request each. Each single-stream cell averages two sequential waves, one JSON and one tool. Larger waves use equal mixes. Wall times start at the first client send and end at the last SSE completion. Peak overlap uses first through last nonempty output chunks, including reasoning. These intervals do not establish simultaneous execution of each GPU kernel. First passes had no reused tokens. All repeats re-read one to four tokens per request. These are immediate identical replays, not cache retention under unrelated traffic.

## Main results

| Window | Streams | On fresh s | Off fresh s | On repeat s | Off repeat s |
|---|---:|---:|---:|---:|---:|
| 4K | 1 | 0.753 | 0.787 | 0.152 | 0.170 |
| 4K | 4 | 1.301 | 1.300 | 0.449 | 0.451 |
| 4K | 8 | 2.248 | 2.341 | 0.619 | 0.697 |
| 4K | 16 | 4.041 | 4.072 | 0.904 | 0.981 |
| 64K | 1 | 2.355 | 2.388 | 0.177 | 0.205 |
| 64K | 4 | 9.187 | 9.220 | 0.460 | 0.544 |
| 64K | 8 | 19.669 | 19.648 | 0.881 | 1.020 |
| 64K | 16 | 38.162 | 38.055 | 1.837 | 1.909 |
| 256K | 1 | 10.891 | 10.848 | 0.375 | 0.408 |
| 256K | 4 | 41.931 | 41.774 | 1.165 | 1.163 |
| 256K | 8 | 83.832 | 83.911 | 2.534 | 2.604 |
| 256K | 16 | 175.099 | 175.599 | 12.070 | 12.649 |

Across the main matrix the on arm took 403.47 seconds fresh versus 403.97 off, and 22.33 seconds for repeats versus 23.58 off. Generated token counts differed (9518 vs 9621 per pass). Treat these as observed end-to-end costs. There was only one cold wave per larger cell, grammar on first. Small differences do not establish a speed advantage or isolate pure masking cost.

At 16×256K, all 16 output intervals overlapped. Each arm reused 4,181,888 of 4,181,949 prompt tokens. JSON median repeat latency was 2.08 s on and 2.05 s off. Tool calls took 11.74 s and 12.27 s respectively. The large gap occurred with both settings and has no established root cause here. This is the next profiling target.

## Operations

The original trial hit the existing 768 MiB free-memory guard at 662 MiB. The queue restored production. A subsequent retry stopped before launch on the prior STOP marker. After the user freed VRAM, the complete run used the original production memory settings. Both preliminary attempts are excluded. The complete run and reverse-order short check shared a single offline window. Files in partial retain the aborted trial. See service.txt for the timeline and restored.txt for production verification.

Run python3 validate.py, python3 score.py --final, python3 compare.py, python3 details.py and python3 warm.py for the retained results. requests.csv and waves.csv cover the primary comparison. The repeat directory is a separate 4K timing check with reversed arm order, three warm waves and a contradiction probe.

The reverse run scored 120/120 on and 88/120 off with repeated inputs. Warm 4K median wall deltas for on versus off at 1, 4, 8 and 16 streams were −8.97%, +3.43%, −4.57% and −6.87%. The four-stream pairs had mixed signs. The enum probe returned the schema-only value with grammar and the literal user value without it. Successful jobs peaked at 82.11 °C and retained at least 1,154 MiB free. Original production arguments, readiness and streaming through DONE passed.
