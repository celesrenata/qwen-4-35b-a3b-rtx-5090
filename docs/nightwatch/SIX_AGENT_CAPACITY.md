> **Correction (ASCEND-06, 2026-12-09):** the probes below show that six sessions of about 261K tokens each *complete* with all experts resident. They do not show that six run at the same time: at 262,136 tokens per session the engine runs five and queues the sixth (`KV pool: a request ... waits for slot 0`), and finished conversations are parked in RAM. See `docs/ascend/ASCEND06_EXACT_OCCUPANCY.md`.

# Six-agent context capacity, measured (expert residency unchanged)
GPU queue jobs `20261209-034538-capacity` and `20261209-041802-capacity2`, raw `results/nightwatch/capacity/`. INTEGRATED engine (bin sha256 `430c8624…df9c`), R0M-KV pack, `--kv nvfp4`, `--max-running 6 --max-context 262144`, prefill chunk 16,384, `--expert-profile` as always; native only (`--spec 0`) and MTP (`--spec 4 --drafter mtp`), each with the FP32 indexer (default) and with `--indexer-fp8` (opt-in). Expert residency was not changed.

## Result: six concurrent sessions of 261,000 tokens fit in every configuration, with all 10,240 experts resident
Each step sends six simultaneous, distinct prompts (so six full-length KV caches coexist), generates 200 tokens each, and requires six HTTP successes. Prompt tokens per session are the server's own `usage` (the first run's size estimate of 27 tokens a line was wrong for this text, 22 is right, so its "250,000" step was really 204,600; the second run is calibrated).
| config | largest step passed (prompt tokens per session, six sessions) | time to finish the step | expert slots (min over the run) | card peak (994 MiB of other use at baseline) | free VRAM after load |
|---|---|---|---|---|---|
| native, FP32 indexer | 261,141 | 55.0 s | 10,240 | 31,253 MiB | 10,151 MiB |
| native, FP8 indexer | 261,144 | 53.9 s | 10,240 | 30,223 MiB | 10,157 MiB |
| MTP spec 4, FP32 indexer | 261,142 | 62.1 s | 10,240 | 31,357 MiB | 9,813 MiB |
| MTP spec 4, FP8 indexer | 261,143 | 59.4 s | 10,240 | 30,739 MiB | 9,817 MiB |
| DFlash 2 depth 4, FP32 indexer (job `…045206-capacity3-dflash2`) | 261,142 | 56.5 s | 10,240 | 31,000 MiB | 8,976 MiB |
| DFlash 2 depth 4, FP8 indexer | 261,141 | 54.5 s | 10,240 | 31,410 MiB | 8,982 MiB |
Every lower step (32K, 64K, 128K, 196K, about 205K) also passed in every configuration, and no run logged an `expert cache 10240 -> N slots` transition: the elastic KV never took a slot from the expert cache. The engine's own line agrees: `elastic KV: about 1572864 cells fit in the 6 sessions (1572864 at full context) before the expert cache reaches the 354 slots a prompt chunk needs` (1,572,864 = 6 x 262,144), in all four configurations.

## What this settles and what it does not
- The claim that six 256K sessions need an expert-residency or KV-size change (mastermind brief section 4, item 6) is not supported for this engine, pack and flags (NVFP4 KV, 262,144 context): six full-length sessions complete with no displacement. The decision "do not change expert residency" stands for the right reason: nothing has to change.
- FP8 indexer: it lowers the card's peak by about 1.0 GiB natively and 0.6 GiB with MTP (30,223 against 31,253 and 30,739 against 31,357 MiB). Capacity is not limited by it at six sessions, so FP32 stays the default; FP8 only matters if more than six such sessions, or a larger context, are wanted. MTP costs about 0.6 GiB of card peak and 340 MiB of free VRAM after load against native; DFlash 2 costs 1.2 GiB of free VRAM after load (8,976 against 10,151 MiB) and its card peaks (31,000 and 31,410 MiB) show no FP8 saving, so run-to-run variation of the elastic pool, a few hundred MiB, is larger than the FP8 effect for that drafter.
- Headroom is the narrow part: the native FP32 peak, 31,253 MiB of 32,607, leaves about 1.3 GiB, including the 994 MiB that the desktop and other processes already hold.
- Not measured: decode throughput and latency while six 260K sessions are all active (the step ends after 200 tokens each; the prefill took 54 to 62 s for the 1.57 million tokens), sessions that stay resident while idle between turns, prompt-cache and checkpoint growth over a long run, and anything above 262,144. The step shows capacity, not sustained service quality.
