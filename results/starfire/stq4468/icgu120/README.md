# STARFIRE SM120 gate/up identity test

**Keep the shared kernel with 45% cumulative confidence.** Running unchanged gate/up code under a separate kernel identity reproduced the live down slowdown. Instruction reuse is a plausible contributor. This test does not distinguish instruction-cache misses from all other effects of executing code at a different address.

## Mixed coding with 16 clients

| Execution path | Output tokens/s | Fresh-code first token p95 | Fresh-code completion p95 |
|---|---:|---:|---:|
| Shared | 2744.5 | 1.528 s | 4.084 s |
| Clone | 2737.3 | 1.542 s | 4.112 s |

Both process orders favored sharing. The mean difference was 0.26%, based on two unprofiled runs per path. Each arm averaged 31,020 proposals, 5,055 rejections and 7,044 windows. The test uses repeated templates. The end-to-end effect is small and its magnitude remains uncertain.

## Live GPU traces

| Path | Gate/up µs | Down µs | SM MHz | Gap since previous use of down code, µs |
|---|---:|---:|---:|---:|
| A shared | 117.12 | 91.72 | 2735.2 | 6.61 |
| B shared with clone loaded | 117.11 | 91.72 | 2735.3 | 6.59 |
| C clone executed | 117.26 | 94.11 | 2737.1 | 319.79 |

Values average two process means, except gaps which average two process medians. Down duration increased 2.61% with the clone while gate/up stayed within 0.13%. Loading alone had negligible effect. All 1,408 requests from capture, timing and diagnostic queues matched the frozen tokens. No production changes.

## Fixed replay

On the 199-group plan, the down no-instruction stall fraction rose from 1.405% to 1.600%. On the 154-group plan it rose from 1.380% to 1.620%. Executed instruction counts matched exactly. The counter covers both instruction fetch scheduling and cache misses. Replaying the same plan repeatedly changed mean down duration by at most 0.17 µs across both plans with overlap on and off. The fixed workload does not reproduce the full timing penalty.

The next gate/up optimization worth testing is an N64 wide branch inside the shared kernel with a common code path for the rest of gate/up and down. That may retain the specialization gain without losing code reuse. Check register spills and down latency because recompiling the shared kernel can change both.

[Experiment design](METHOD.md) · [Byte identity](sections.txt) · [Live and replay traces](GPU.md) · [Unprofiled results](RESULTS.md) · [Dispatch code](isolated.cu) · [Restored service](after.json)
