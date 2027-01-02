# FOXFIRE 56 — constrained outputs and adaptive effort

Each policy ran the same 32 tasks, with two fresh seeds, four context budgets and four task types. JSON tasks required an ordered three-bin lookup or tracing a lot to its hub, bay and bin. Tool tasks required choosing among three synthetic functions with all three typed arguments, either by direct lookup or by following the shipment through a hub and bay. No functions were executed.

| Policy | Correct | Valid | Attempts | Generated | Mean tokens | Mean s | Median s | P95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| off | 31 | 32 | 32 | 1604 | 50.12 | 4.3907 | 3.5068 | 10.2892 |
| low | 32 | 32 | 32 | 3766 | 117.69 | 4.4707 | 3.7063 | 10.2844 |
| high | 30 | 32 | 32 | 5518 | 172.44 | 4.5392 | 3.7368 | 10.4298 |
| xhigh | 32 | 32 | 32 | 6627 | 207.09 | 4.62 | 3.8956 | 10.4732 |
| adaptive | 32 | 32 | 32 | 3573 | 111.66 | 4.4903 | 3.6583 | 10.421 |

| Budget | Effort | Correct | JSON | Calls | Mean s | Mean time to first generated token, s |
|---|---|---:|---:|---:|---:|---:|
| 4K | off | 8/8 | 4/4 | 4/4 | 0.342 | 0.261 |
| 4K | low | 8/8 | 4/4 | 4/4 | 0.370 | 0.239 |
| 4K | high | 7/8 | 3/4 | 4/4 | 0.383 | 0.190 |
| 4K | xhigh | 8/8 | 4/4 | 4/4 | 0.467 | 0.248 |
| 4K | adaptive | 8/8 | 4/4 | 4/4 | 0.415 | 0.291 |
| 64K | off | 7/8 | 4/4 | 3/4 | 2.359 | 2.260 |
| 64K | low | 8/8 | 4/4 | 4/4 | 2.509 | 2.270 |
| 64K | high | 8/8 | 4/4 | 4/4 | 2.601 | 2.268 |
| 64K | xhigh | 8/8 | 4/4 | 4/4 | 2.652 | 2.272 |
| 64K | adaptive | 8/8 | 4/4 | 4/4 | 2.472 | 2.238 |
| 128K | off | 8/8 | 4/4 | 4/4 | 4.731 | 4.626 |
| 128K | low | 8/8 | 4/4 | 4/4 | 4.814 | 4.604 |
| 128K | high | 7/8 | 3/4 | 4/4 | 4.877 | 4.562 |
| 128K | xhigh | 8/8 | 4/4 | 4/4 | 5.004 | 4.626 |
| 128K | adaptive | 8/8 | 4/4 | 4/4 | 4.836 | 4.636 |
| 256K | off | 8/8 | 4/4 | 4/4 | 10.131 | 10.016 |
| 256K | low | 8/8 | 4/4 | 4/4 | 10.190 | 9.960 |
| 256K | high | 8/8 | 4/4 | 4/4 | 10.295 | 10.002 |
| 256K | xhigh | 8/8 | 4/4 | 4/4 | 10.357 | 9.997 |
| 256K | adaptive | 8/8 | 4/4 | 4/4 | 10.238 | 10.031 |

## Interpretation and reproduction

Adaptive selects off for direct tool calls and low for other tasks based on known task class. It retries at the next level on incomplete or malformed output, implausible identifier formats, repeated bin codes or a mismatched lot. Selection has no answer-key access. This is a benchmark policy using known classes, not a deployed classifier.

Generated tokens include reasoning, terminal tokens and any retries. Timing starts at the engine request write and ends after parsing and checks, including prompt processing, generation and all attempts. It excludes input preparation, HTTP transport, loading and queue delay. The first generated token can be internal reasoning. Requests ran singly in shuffled order with fixed 4,096-cell decode and 2,048-cell prompt selection. K denotes 1,024 tokens. Each window reserves 1,536 tokens with a generation cap of 1,504.

Grammar was enabled in the production binary through its native GEN interface. A separate enum probe required a value absent from its prompt and is excluded from scored results. Every scored request used a schema or required tools grammar with actual masking checked in engine logs. Valid means a complete parsed object with exactly the required string fields or one recognized tool call with the required string fields and no surrounding prose. Correct also requires the exact expected values and tool and a normal stop. Different seeds and lengths use different ledgers. Each cell has only two seeds and one timing per question. No unconstrained control was run.

See trials.csv for answers, expected values and cost per request. summary.csv groups the same measurements by context and task. inspect_inputs.py verifies the ledger keys. evaluate.py --final audits reads and timing. replay.py re-parses the raw output with the deployed tokenizer using tok.sh. No production changes.


## Decision

Keep production unchanged. Fixed low was the simplest perfect-scoring option in this sample. Adaptive spent 5.12% fewer output tokens than low but averaged 0.44% longer, with no retries and 32/32 token-identical matches to the selected fixed runs. No conclusion about recovery after an invalid output is possible. Against maximum it saved 46.08% of generated tokens and 2.81% of elapsed time. All policies scored 8/8 at 256K. Three valid but incorrect outputs occurred across the other lengths, detailed in replay.txt.

The job completed in one offline interval. 160 scored trials read 18,268,160 prompt tokens with zero reuse. All stopped normally. Sampled peak 82.11 C and minimum free 1,049 MiB. Production readiness, original command hashes and streaming completion verified.
