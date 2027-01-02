# Controlled refill at 8, 12, 14 and 16 active slots

## What changed

This is a client-side experiment on Basalt's continuous BGEN interface. The engine always has 16 configured slots. The driver admits only the first N slots and reuses a slot immediately after its BDONE event. The engine, weights and CUDA priorities stay fixed. This isolates the impact of changing admission order and maximum outstanding requests. There is no request preemption.

The [policy](policy.py) uses request class and arrival time only. At admission it selects the oldest eligible interactive request until three have been sent consecutively, then prefers one eligible background request. If the preferred class has no eligible work, the oldest waiting request goes next. Eligibility requires actual release and an arrival within 1.4 seconds of the oldest waiting request. That limits overtaking to one burst. It does not bound wall-clock wait. FIFO takes the oldest available entry. Both break ties by original index. This finite driver assumes backlog throughout refill and aborts if there is no eligible request before the last submission. A production scheduler would need idle wakeups, explicit priority labels, cancellation and backpressure.

## Traffic

Each cell reuses exactly the [previous mixed queue](../refill120/queue16.json) and frozen token IDs. The 128 requests consist of 64 fresh coding prompts marked interactive, 32 Python edits and 32 repetitive Python generations marked background. Fresh prompts include Python, Go, Rust and TypeScript. These are repeated synthetic requests. Initial backlog is 32. Six more groups of 16 arrive at 1.4-second intervals through 8.4 seconds. This intentionally tests overload. It is not a sample of live user traffic. Every prompt generates 256 tokens. No prompt tokens are reused.

## Replay and measurement

1. [Replay](replay.py) assigns the previous 16-slot adaptive refill service times to the same request IDs and simulates reordering. A fixed recorded service time cannot reflect changed batch composition. [Replay output](replay.txt) was used to screen streak limits, with zero representing FIFO and 128 effectively removing the streak limit. The selected 3-to-1 policy keeps opportunities for background work while reducing estimated interactive wait. [Protocol tests](test.py) also replay the earlier wire streams and exercise all caps with synthetic completions.
2. The [GPU job](run.sh) uses the frozen adaptive 8–16 lookup engine from the [previous experiment](../refill120/METHOD.md) on one RTX 5090. STQ 4.000 bpw, 10,240 resident experts, NVFP4 KV, context 4,096, prefill 2,048, greedy DFlash2 and prompt cache disabled. Each process runs all eight combinations. The first runs increasing caps, FIFO then priority. A fresh second process reverses both orders. Two excluded warmups per cap generate 64 and 96 tokens per request. All timed responses are real GPU generations.
3. [Validation](validate.py) replays new wire messages including admission tokens, checks slot reuse and requires 256 exact IDs per measured completion against the frozen reference. [Audit](audit.py) separately reconstructs eligibility, streaks and occupancy from timestamps. Run `bash verify.sh` here with the adjacent refill120 directory to reproduce the checks and regenerate tables in memory. The build and queue paths in run.sh refer to esnixi.

## Metrics

Times in [results](RESULTS.md) and [paired comparisons](PAIRED.md) are seconds. Waiting means scheduled arrival until dispatch. First token and completion use scheduled arrival as time zero unless labelled dispatch. Dispatch latency ends at completion and excludes queue time. First to finish measures streaming after first token. Outstanding is the time average from dispatch until completion. Drain time runs from queue launch through the final response. Rates pool all generated tokens over summed drain times including initial fill and tail. P95 uses nearest rank on pooled observations. Different quantiles cannot be added. Paired savings use FIFO minus priority for identical request indices in the same process. Only two process orders were tested. Small rate differences should be treated cautiously.

## Upstream

[Basalt PR 4753](https://github.com/jesdga95/basalt/pull/4753) discusses decode stream priorities and prefill pacing. [Issue 4551](https://github.com/jesdga95/basalt/issues/4551) reports interference from overlapping reads and generation on another GPU. Both motivate measuring time after dispatch separately. [PR 5642](https://github.com/jesdga95/basalt/pull/5642) concerns swapped slots waiting to resume, which differs from work awaiting its first admission. [Issue 1367](https://github.com/jesdga95/basalt/issues/1367) describes the cost of changing configured slots, so this test varies the active cap on one fixed server geometry. No upstream patches were added to the candidate.

[Two-second target counts](TARGETS.md) show how many completions or first tokens came in under two seconds. Each row covers 256 completions of which 128 are interactive. The prior throughput and latency goal used all requests measured **after dispatch**. Arrival-based timing additionally includes the wait behind other requests. Meeting the first-token goal alone does not imply a two-second completion.
