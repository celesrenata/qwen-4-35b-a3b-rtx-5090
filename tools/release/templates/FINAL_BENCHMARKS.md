# Final benchmarks: `f8h-hc16x256k`

Release profile: engine `basalt-phx-fp8h` (SHA-256 `14b9ff52…159f32b`), R0M-KV pack, 16 slots × 262,144, ring 33, FP8 indexer, DFlash2 window 8. Benchmark date 2026-12-14. Method: `BENCHMARK_METHODOLOGY.md`. Data: `results/release/*.json`. GPU time for this release phase: see `results/release/gpu_ledger.json`.

## Native decode (speculation off)
{{table:native decode (spec off)}}

## Speculative decode
{{table:speculative decode (DFlash2, window 8)}}

At C1 the speculative per-session rate is 1.97× native (648.6 against 329.2 tok/s); at C16 the aggregate gain narrows to 1.23× (2,235.5 against 1,822.6 tok/s) because verification work grows with the batch. Acceptance is 72 to 73 % at every level.

## Prefill and warm prefix
{{table:prefill}}

Short and long decode after the prefill (engine rate for the 256 generated tokens): 1,067 tok/s after an 8K prompt, 1,055 after 32K, 1,025 after 64K, 1,014 after 100K, 963 after 128K and 882 after 250K (`results/release/prefill.json`).

A Nsight Systems trace of a cold 32K read on a fresh server shows 82 host-to-device copies and 549,266,496 bytes in total (60 of them in three sizes, 2.4, 4.7 and 7.1 MB, 20 each; the earlier F8-H analysis of the same read, 80 copies and 550 MB, classified none as expert-sized); earlier FP32 Profile H on the same read: 6,145 expert-sized copies, 10.9 GB.

## Fully occupied capacity
{{table:occupied capacity}}

Admission failures: none. Protective guard events (RAM, VRAM, pool wait): none. Source: job `20261214-031843-lv-rel_cap16`.

## Engineering productivity
{{table:engineering corpus}}

Exact successful task identities are in `results/release/engineering.json` (`validated_task_ids`), identical in both runs, and identical to F8-D's 148. Against the RC2 incumbent run 1 (147), the release profile gains `codeedit-32-014` and 12 tool-call tasks and loses `codeedit-128-004`, `needle-32-000` and 10 tool-call tasks (McNemar p = 1.0). Tool-call failures: 34 of 145 tasks are not validated (the incumbent's are 36). Request failures and timeouts: 0.

Completion tokens are 59,025 in both runs, 41,515 of them reasoning tokens (399 tokens per validated task); greedy decoding repeats exactly. Code edits validated: 29 / 30.

## Power and energy
{{table:power and energy}}

## Outgoing reference: `f8d-pf8192` (F8-D), reused with provenance

| Measurement | Value | Source |
|---|---|---|
| corpus, 6 workers | 148 / 185 in three runs, wall 326.1 / 327.2 / 330.6 s, median **1,628.4 validated tasks/GPU-h** | `docs/leviathan-ascendant/FP8_DEFAULT_QUALIFICATION.md` |
| speculative single stream / C6 | 705.1 tok/s / 1,305.3 tok/s (matched `cr14_stream` probe) | `results/foxfire/stream_F8D.json` |
| native single stream | 334.7 tok/s | `results/foxfire/stream_native_F8N.json` |
| prefill 32K | 37.7 to 38.1K tok/s | same |
| service state | engine `basalt-phx-fp8b` `db185cb2…`, 6 × 149,504, captured live before the switch | `results/release/local/f8d_outgoing_service.txt` |

The F8-D profile is faster on this prompt-heavy corpus (1,628 against 1,458 tasks/GPU-h, 0.90×); its 6 × 149,504 shape leaves 10.0 GiB of VRAM free after load, the release profile 3.6 GiB; the release profile trades that for 16 × 262,144 and, with 16 workers, recovers part of the difference (1,536).
