# STARFIRE adaptive verification on tile4Limit

**Keep the 8-row control for mixed concurrent batches.** The [opt-in patch](../../../../patches/starfire/adaptive-verification/0001-greedy-lookup-8-16.patch) starts each request at eight rows. High acceptance unlocks 16 for the next lookup. Weaker acceptance immediately restores eight. Neural drafting stays at eight rows.

| Clients | 8 rows | 16 rows | Adaptive | Change from 8 |
|---:|---:|---:|---:|---:|
| 1 | 863.6 | 924.5 | 925.7 | +7.19% |
| 4 | 1321.6 | 1284.0 | 1285.9 | −2.71% |
| 16 | 2377.4 | 2338.1 | 2339.3 | −1.60% |

[Measured output tokens per second](RESULTS.md) include prompt time through the last completion. Solo weights the three task types equally. Concurrent batches contain half fresh code and a quarter each edits and repetition. The solo gain came mainly from repetition (+25.81%). Adaptive stayed within 0.16% of fixed 16 overall at each client count. Two process runs per arm give little evidence of an advantage over fixed 16.

The [lookup-only prototype](LOOKUP.md) never widened at 16 clients. Allowing a perfect neural block to qualify fixed that. [Replay](RESULTS-WINDOWS.md) shows all 32 edit requests at 16 clients widened and returned to eight. Fresh code accepted zero of 96 additional proposals. [Median slot time](COMPLETION.md) for repetition fell from 824.5 to 601.6 ms while fresh code took 1453.7 ms versus 1439.6 ms and finished last in every adaptive batch. A useful next test is continuous arrivals with immediate refill of freed slots. These synchronized batches cannot show whether earlier completions improve sustained throughput.

The revised experiment measured 552 completions of 256 tokens each with exact output agreement. This checks token parity only. The engine used 4,096 context and greedy decoding. [Method and upstream review](METHOD.md) cover the excluded pilot, offline screening, logging and reproduction with [verify.sh](verify.sh). [FOXFIRE](after.json) returned to its original engine, arguments and 262,144 context with two successful live chat checks.
