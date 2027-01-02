# FOXFIRE 59 · Mixed scheduling

esnixi · 2026-12-30 · RTX 5090 · Basalt Qwen4 PHX FP8H 0.7.2

## Implementation

The FOXFIRE 58 continuation holds the native prompt across reasoning and the forced tool opening. It allows tool decoding to compete with unfinished constrained JSON responses. FOXFIRE 59 tracks active parallel Qwen4 grammar requests without tools on the same service. Before the first tool continuation, if at least four of these requests are active, it waits for that snapshot to drain. Later arrivals cannot extend the wait. Completion signals a condition variable. A monotonic 750 ms deadline and 25 ms cancellation checks bound the wait. The service keeps no prompt content in this scheduler. No shared GPU policy or grammar changes.

The clean combined.patch applies to the pinned service and engine adapter. scheduler.patch is the incremental change against FOXFIRE 58. In a patched build enable FOXFIRE_TOOL_CONTINUATION=1 and FOXFIRE_MIXED_JSON=1 for both changes. Leave the second flag unset to use FOXFIRE 58. Both features default off. The profile directory includes synthetic ledger instrumentation for the benchmark only.

## Method

The isolated streaming OpenAI-compatible server uses sixteen 262,144-token slots, a single loaded engine, greedy decoding, grammar enforcement, and the same instrumented wrapper for all variants. Each request batch starts at a client barrier. P warms the prompts with stock logic and is excluded from scored comparisons. A is stock, B is FOXFIRE 58, and C adds JSON priority. See plan.json for the exact order and case IDs.

The four model modes are off, low, high, and xhigh. The Qwen4 adapter maps medium to high and max to xhigh. Context labels refer to the target window with output headroom. Original requests allow up to 704 completion tokens. The extra shipment tools use 384. These are bounded structured-output tests, so results do not describe unrestricted long reasoning.

For each effort and context, prime the sixteen FOXFIRE 57 cases and reuse subsets for smaller widths. The 16-stream mixed workload has eight JSON and eight required tool calls. The 8- and 4-stream workloads split evenly. One stream uses separate JSON and tool trials. Each 16-stream mixed cell runs B C C B, extended to four repeats per arm at low 256K with a stock control. Each smaller width uses one wave per arm per cell. The low 256K tool-only control uses the FOXFIRE 58 all-tool inputs. Repeated inputs establish deterministic behavior on these fixtures. The smaller cells are screening observations.

Report client start to stream end in seconds, nearest-rank p95, and aggregate cached prompt tokens divided by prompt tokens. Capture raw output IDs and rendered prompt hashes on the server. Check API token counts and timing cache counts, exact tool names, unique argument keys and values, structured JSON, finish reasons, and complete HTTP streams. Compare C to B directly using paired.py. The parity column in matrix.csv uses the first observation in each group as reference, including P where applicable.

## Recheck saved observations

Run from the FOXFIRE-59 directory with Python assertions enabled. The analysis uses saved files only.

```sh
sha256sum --quiet -c inputs.sha256
python3 analyze.py --final
python3 paired.py
```

Run suite.sh for lifecycle, scheduling and server unit tests using the pinned environment. build59.py derives the candidate service from the adjacent FOXFIRE-58 tree with B set by path.sh. instrument.py builds the profiled service. For a new campaign use a separate output directory and update job.sh to point to that directory. Use the host GPU queue to isolate production.

## Execution and limitations

The first job completed the low-effort trials, then the recorder tried to read text from a token list on the first off-mode warm-up. Eight tool streams ended without their trailing usage record. The queue restored production automatically at 01:40:33 PST. The worker was verified and the remaining campaign was resubmitted at 01:40:55. This was an interruption to the requested continuous outage. attempt1/ retains the failed wave. observations.py takes exactly 532 complete low-effort observations from that job, excludes all sixteen requests of the interrupted warm-up, then takes the full resumed suite. Only the trace recorder and run selection changed. Neither the partial attempt nor priming contributes to the scored comparison.

The service's stable_tool_order remembers the first observed tool order. order.py and order2.py reproduce SHA-256 prompt hashes from the Qwen4 template. Low-effort FOXFIRE 59 first saw cancel_pickup, schedule_pickup, inspect_shipment. FOXFIRE 58 and the resumed server saw inspect_shipment, schedule_pickup, cancel_pickup. The separate replay/ job fixes that latter order at the client and compares every rendered prompt and output ID sequence to FOXFIRE 58. The workload also includes the prior stock code path. Use the controlled replay for the historical speed target.

## Main matrix

C matched B on 632/632 sequences including all 340 tool responses. JSON correctness was 292/292. Tool correctness was 337/340. In off mode, case 64-16-7 repeatedly chose inspect_shipment instead of schedule_pickup with the correct lot, bin and zone. This occurred on B and C in two 16-stream waves and one 8-stream wave per arm. The tool-only workload has one extra C repeat, accounting for 1,682 additional total C tokens. Across equivalent repeats, output costs match.

All client widths were launched concurrently. Off-mode forced tools resolve the prompt in Python under the startup lock, which separates JSON and tool decoding. In the main cached 256K 16-stream off-mode waves, peak simultaneous output streams were eight on both branches. Every thinking-mode wave reached the requested output overlap. The scheduler never delays off-mode or 1- and 4-stream trials in this matrix. Differences there are timing variation. The first measured B in a 16-stream cell can have more cache misses than the subsequent C. The speed differences are workload observations, not causal estimates for every cell.

Median client latency in seconds at 256K. Each arrow goes from FOXFIRE 58 to FOXFIRE 59. See changes.csv for all 97 comparisons, matrix.csv for p95, token counts, and reuse, and waves.csv for wall time and output overlap.

| Reasoning | Streams | JSON | Tool |
|---|---:|---:|---:|
| off | 1 | 0.132 → 0.118 | 0.382 → 0.391 |
| off | 4 | 0.216 → 0.198 | 1.063 → 1.047 |
| off | 8 | 0.350 → 0.343 | 3.007 → 3.077 |
| off | 16 | 0.796 → 0.635 | 11.523 → 11.466 |
| low | 1 | 0.252 → 0.227 | 0.300 → 0.288 |
| low | 4 | 0.710 → 0.712 | 0.749 → 0.758 |
| low | 8 | 1.189 → 0.987 | 1.275 → 1.421 |
| low | 16 | 1.890 → 1.552 | 2.058 → 2.321 |
| high | 1 | 0.338 → 0.341 | 0.424 → 0.420 |
| high | 4 | 0.760 → 0.741 | 0.927 → 0.903 |
| high | 8 | 1.268 → 1.084 | 1.588 → 1.601 |
| high | 16 | 2.191 → 1.754 | 2.628 → 2.795 |
| xhigh | 1 | 0.331 → 0.317 | 0.459 → 0.453 |
| xhigh | 4 | 0.891 → 0.959 | 1.029 → 1.085 |
| xhigh | 8 | 1.376 → 1.235 | 1.652 → 1.831 |
| xhigh | 16 | 2.266 → 2.031 | 2.890 → 3.017 |

## Controlled 16 × 256K replay at low effort

The three branches ran on one server in the order P A B C C B B C B C A for each workload. All 352 observations including primers matched the FOXFIRE 58 rendered prompts and raw sequences, were correct, and reached sixteen overlapping response streams. Aggregate p50 and nearest-rank p95 in seconds are below. The A sample has two measured waves and each of B and C has four.

| Metric | Stock A | FOXFIRE 58 B | FOXFIRE 59 C |
|---|---:|---:|---:|
| Mixed JSON median | 1.608 | 1.878 | 1.605 |
| Mixed JSON p95 | 1.861 | 1.990 | 1.771 |
| Mixed tool median | 9.201 | 2.083 | 2.247 |
| Mixed tool p95 | 10.109 | 2.283 | 2.396 |
| Mixed wave median | 9.768 | 2.215 | 2.288 |
| Tool-only median | 24.484 | 2.098 | 2.095 |
| Tool-only p95 | 25.327 | 2.564 | 2.560 |
| Tool-only wave median | 25.334 | 2.570 | 2.559 |

The JSON median returned to the stock level and fell 14.5% vs B. The 3 ms difference from stock is too small to claim a further gain. The cost was 164 ms per mixed tool call at the median and 73 ms per mixed wave. Tool-only latency retained the speedup at 11.69× over A with 99.999618% cache reuse. B and C are effectively tied on this workload. The unpinned low-effort control produced 10.59× and a different prompt hash. Treat 11.69× as specific to the matching fixtures. Output totals matched B and C at 7,564 mixed and 6,748 tool-only.

Use C only for mixed traffic where earlier JSON is worth the extra tool latency. At eight streams the tool median rose in 12/12 screening cells. No benefit is expected when fewer than four grammar-only requests are active. The figures include timing noise, a small number of waves and repeated synthetic tasks. Keep production unchanged.

Run the replay checks from this directory with the adjacent FOXFIRE-58 results available.

```sh
(cd replay && python3 evaluate.py --final)
(cd off && python3 evaluate.py --final)
```

## Separate experiment with reasoning off

Forced tool openings normally require a grammar boundary before generation. The baseline calls PromptText.resolve while preparing that boundary and converts the entire prompt to Python IDs. In off/native-opening.patch the native engine counts prompt tokens, the frontend encodes only the short forced opening and adds an explicit segment cut, and the engine wrapper sets the grammar boundary before decoding. The separate flag FOXFIRE_NATIVE_OPENING=1 enables this path in off/combined.patch. Do not stack that combined patch on top of the root combined.patch.

In off/ the B and D variants ran at all widths and contexts with reasoning disabled, using the FOXFIRE 58 tool order. Every D sequence matched its reference. Both versions produced 6,570 completion tokens across 138 scored requests each. Both got 135/138 correct, missing the same three instances of 64-16-7. At sixteen streams the observed medians in seconds were as follows.

| Context | B JSON | D JSON | B tools | D tools |
|---|---:|---:|---:|---:|
| 4K | 0.212 | 0.360 | 0.557 | 0.585 |
| 64K | 0.261 | 0.558 | 3.163 | 0.756 |
| 256K | 0.635 | 1.368 | 11.617 | 1.648 |

This is a 7.05× tool improvement at 256K with a substantial JSON penalty. D follows the stock primer before B in the 16-stream test, so it pays any residual cache warmup. This code is experimental and remains separate. The scheduler does not address the wrong function choice with thinking disabled. Prefer low reasoning for these tasks.

## Closeout

The matrix, controlled replay and separate off-mode experiment contain 1,504, 352 and 324 complete requests respectively. All include warmups. Additional diagnostics from the interrupted warmup are retained separately. Both clean builds passed the applicable 213 server tests with four skips, plus targeted checks. See suite.log, off/suite.log, test59.py and off/testoff.py. The code remains in the results tree only.

Systemd recorded production stopped at 01:32:24, started at 01:40:33, stopped again at 01:41:01, and finally started at 02:06:30 PST. No benchmark ran against production. The resumed matrix, pinned replay and separate off-mode test ran in one continuous outage. Peak GPU temperature was 82.29 °C and minimum free memory was 1,106 MiB across 1,863 samples. verify.py checked the original wrapper and engine argument hashes, 16 × 262,144 configuration, model, readiness and a live streaming response on port 18081. The service returned HTTP 200, OK, stop and [DONE]. See service.txt, restored.txt, health.csv and close.log.
