# STARFIRE · SM120 gate/up and decode stability

Keep [tile4Limit](../gather120/clean-port/tile4Limit.patch). The new scheduler reduced switches between partial-tile widths but did not improve measured prefill. No production change.

| Prefill cap | tile4Limit tok/s | Sorted partial tiles tok/s | Change |
|---:|---:|---:|---:|
| 8,192 | 29,562.3 | 29,540.0 | −0.075% |
| 33,536 | 30,537.4 | 30,511.8 | −0.084% |

One bounded job on esnixi, January 1, 2027 local time. The [timings](timing.txt) cover 66,617 tokens, with two process orders and six warm readings per build per cap. Small changes at this scale do not establish a regression. Both builds matched on the sampled tokens, top-64 scores and kernel checks. Three other variants stopped at disassembly. [Method and upstream review](METHOD.md).

## Where to spend the next GPU window

The previous profile puts gate/up around 446 ms of roughly 2,200 ms per prompt. Even a 10% gate/up reduction saves at most about 45 ms at fixed surrounding work. Another cutoff sweep has little room. A higher-risk experiment is to change the packed weight layout so a warp can consume two K steps in a vector load without adding a second resident copy. Measure load count, spills, conversion cost and memory admission before timing. Avoid lossy requantization without separate quality evidence.

For decode, the pinned draft cost estimator returned infinity after 10,215,198 alternating observations. [Upstream 5696](5696.patch) passed the original sequence for 12 million rounds, the upstream tests and two independent three-million-round mixed tests. [Test log](policy.log). This is a CPU stability result. No claim about higher decode tok/s follows from it.

For speculative verification, log eligible series lengths, accepted tokens per target call and target time on both repetitive code and conversational traffic. Separate single-slot from 16-slot service. Reuse the same input corpus across policies, but require a real matched decode run to claim throughput.
