# Verification experiment on esnixi

## What changed

All trials used the same [tile4Limit](../long-prefill/gather120/clean-port/tile4Limit.patch) build and STQ 4.000 bpw pack with DFlash 2. Basalt's pinned Qwen4 option handling adds up to two lookup rows and caps the standard eight-row case at eight. With suffix lookup set to 3, the CLI settings 8, 10 and 14 therefore produced maximum widths 8, 12 and 16. The startup INFO line and actual W records verify both the capacity and use. These are limits for target verification, not wider neural draft blocks.

[PR 5881](https://github.com/jesdga95/basalt/pull/5881) describes wider single-slot series graphs. Six files failed the clean apply check against the pinned port, so the experiment used the existing lookup path. It does not measure the PR. [Issue 2343](https://github.com/jesdga95/basalt/issues/2343) highlights prefix-cache sensitivity at high concurrency on other hardware. Prompt caching was disabled for both arms. [Issue 4204](https://github.com/jesdga95/basalt/issues/4204) describes graph-key slowdowns on Windows. No Windows result is inferred here.

## Measurement

The queue isolated the RTX 5090 at 575 W. Greedy, seed 4468, 4,096 context, 2,048 prefill cap, 10,240 expert slots, no expert spill, NVFP4 KV. Basalt's native GEN used a one-slot engine. BGEN ran batches of four and sixteen on a 16-slot engine. Each batch submitted requests together and waited for every completion. The engine logged every window. No HTTP or network latency is included.

[Fixtures](fixtures.py) use the pack's tokenizer and non-thinking template. The copy task asks for two renamed copies of a 32-field Python dataclass. The general tasks ask for an interval merger, LRU cache, CSV parser or worker pool, with tests. Identifier changes give sixteen variants per task family. Within each process, the single-client tests cycle through all four languages, four-client tests use two groups and sixteen-client tests repeat the same group. Output is capped at 256 tokens. Exact token replay checks consistency, not task completion, correctness of generated code or long-context quality.

The [pilot](PILOT.md) had one process per setting and did not warm up both tasks. It is excluded from the [comparison](RESULTS.md). The follow-up ran each width twice in mirrored process order. Each process warmed both families separately at each concurrency. The timed sets reverse task order on alternating trials. All rates pool output tokens over batch wall time from submission through final completion. Process rates show the two observations separately. TTFT is the median time to first token across requests. Solo decode uses the engine's decode duration only. Small differences between two processes can reflect noise.

[Window replay](WINDOWS.md) groups logs by admission markers and counts only timed requests for the 16-row setting. The first row is the previous token. Rows 9–12 correspond to proposals 8–11 and rows 13–16 to proposals 12–15. W records report accepted prefixes before output truncation, whereas completion summaries can exclude trailing tokens. Rows are correlated and the observed fractions do not predict unseen draft positions.

Run `bash verify.sh` in this directory for offline validation. The job scripts record the original GPU queue layout and depend on external engine binaries, private model packs and server configuration. The archive contains no model weights.
