# Active-decode pacing on the RTX 5090

Use [the prior 16-slot priority protocol](../latency120/METHOD.md) as the control. [Offline replay](screen.py) reproduces slot order and exact tokens from both prior processes. Each measured queue has 128 requests, including 64 interactive Python, Go, Rust or TypeScript tasks, 32 Python edits and 32 repetitive generations. Of 64 background requests, four are part of the initial fill and 60 are refills. There are 32 arrivals at launch, then six groups of 16 every 1.4 seconds. Each request generates 256 tokens. The tests use repeated synthetic prompts, 4,096 context, greedy DFlash2, adaptive 8–16 verification, resident STQ 4.000 experts and no prompt cache.

## Why pace these requests

On the pinned Qwen4 engine, the 42–58 token fresh coding prompts can be read in batched decode windows. The 132-token edits and 425-token repetitions exceed the 128-row folding cutoff. The run keeps CUDA_MODULE_LOADING=LAZY, which rules out parallel read_beside in Engine::read_beside_ok. Session::prefill_beside_paced also returns false on this pin. This test targets short prompt admissions. It cannot establish the effect of GPU stream priority or chunk size on long prompt reads.

[Basalt PR 3936](https://github.com/jesdga95/basalt/pull/3936) and [issue 3935](https://github.com/jesdga95/basalt/issues/3935) concern concurrent Qwen4 reads with resident experts. [PR 4753](https://github.com/jesdga95/basalt/pull/4753) covers priority and cost-aware pacing for other paths. [Issue 4551](https://github.com/jesdga95/basalt/issues/4551) reports possible prefill and decode interference on different hardware. These informed the test design. No upstream patch was applied.

## Two experiments

1. [Rejected engine experiment](rejected/pace.patch). During active decode, extend the prompt-folding limit from 128 to 192 rows. The log records 30 extended folds of 131 rows. Of 128 measured requests, 26 edit outputs differed from the frozen IDs. The comparison stopped at the correctness gate before testing 512. The raw streams independently reproduce the failure with [rejection.py](rejection.py). The exact numerical cause remains unknown. Exclude this build from timing comparisons.
2. [Admission pacing](controlled.py). Keep the original engine and 3:1 priority queue. At each completion reserve the released slot for the next eligible request. Dispatch fresh prompts immediately. For a background refill with interactive output already streaming, track the oldest streaming interactive request and defer submission until it produces one or three more output groups, finishes, or the driver observes at least 75 ms of waiting. This budget is checked at protocol events and can overshoot. Held slots stay reserved, so later interactive submissions can pass them in other slots. The implementation releases at most one pending submission per event. The initial fill is unchanged. The zero-group control submits immediately. No preemption or changes to the actual prompt math.

Each fresh process runs two excluded warmups. The first runs immediate, one and three groups. The second reverses that order. All measured generations run on GPU. Use aggregate output tokens per second over summed queue drain times. Two orders are a screen for directional effects, with limited precision for small differences.

## Reading the report

Times are seconds except columns marked ms. First-token and completion p95 include waiting from scheduled arrival. Dispatch p95 measures dispatch to completion and excludes reservation delays. Interactive streaming measures first output to final completion. Gaps are host-observed intervals between consecutive token-bearing messages for an interactive request. One message may contain several speculative tokens. The longest-gap column takes the p95 over one maximum per request. Count gaps over 50 ms per 64 interactive requests. All percentiles are nearest rank. Background first token from reservation includes deliberate waiting.

Run `bash verify.sh` in this directory with the adjacent latency120 archive available. It verifies locked artifacts, replays raw messages, checks admission order and release evidence, confirms service restoration and regenerates timing tables. The queue scripts retain original paths on esnixi. The rejected build is archived solely to document the failure.
