# STARFIRE S0.25 | 2026-12-28 Pacific

One offline campaign on esnixi. Neither experimental path was deployed.

## Live cancellation

All three starts used 10240 expert slots, 16 × 262144, spec 8 and NVFP4. First-pass results changed with the tail checkpoint. On this deliberately hard subset of 64, the stock control passed 18 first tries and 46 after retries. With identical deadlines, tail 846 passed 10 then 50, gaining 11 and losing 7 final answers versus stock. Total measured request time fell from 282.08 to 219.78 s. Treat the net improvement as exploratory. Selection used the earlier candidate's triggers and the sample cannot estimate fleet accuracy.

| Paired deadline | Passed | Retries | Cancelled | Retry seconds incl. drain | Correct per hour |
|---|---:|---:|---:|---:|---:|
| 3 s | 50/64 | 52 | 7 | 59.37 | 824.5 |
| 5 s | 51/64 | 52 | 4 | 69.87 | 805.8 |

Both arms reused 99.72% of retry prompt tokens, including cancelled requests. The extra two seconds allowed three more retries to finish and rescued one more case. Prefer three seconds for further throughput tests. The candidate exceeded its wall deadline by up to 36 ms including drain, rounded up. All 23 client timeouts across control and candidates were confirmed cancelled by the server. Check the full held-out workload before changing the default.

## DSpine2 b8

A standalone BF16 drafter and an instrumented Basalt eight-row verifier ran concurrently on the same card. At startup after graph capture 4713 MiB remained free with one 4096-token slot. An isolated graph replay averaged 2.33 ms over 200 iterations. There is no end-to-end speed measurement for this prototype.

An initial short-input run stopped at the first prompt using the short-read path. Both stock and instrumented tests then used --short-read 0, forcing normal prefill. Four rounds on each of 28 prompts gave 112 windows covering all rejection positions and full acceptance. The first 16 pattern-heavy inputs kept 393/448 proposals. Twelve varied inputs kept 118/336. Across both, the driver emitted 623 tokens including corrections and bonuses. All 112 graph predictions equalled eager predictions and all 112 emitted blocks matched independent stock greedy runs restarted from the identical prefix.

Only 20/28 emitted sequences matched uninterrupted stock generation throughout. Every divergence began after the first window. Even stock greedy at those rebuilt prefixes agreed with the prototype. Next implement persistent device-side state and commit only the accepted prefix, then repeat the uninterrupted check before any performance comparison. The single-slot prototype does not establish production capacity or latency.

## Restoration

The transient test services had already been collected when cleanup requested a stop. The window exited successfully. The original engine was started with an ephemeral expert count override. No override remained after startup. PID 2973840, original tail -1, arena 2444 MiB, all 10240 experts, 16 × 262144, spec 8, NVFP4 KV. Front end loaded and replied OK. No new Xid or mapping errors. The next normal restart uses automatic expert sizing.

See NOTES.md for reproduction and limitations, scores.txt and audit.txt for live policy results, and validation.txt for verifier checks.
