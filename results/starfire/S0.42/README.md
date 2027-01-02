# S0.42 paired decode · 2026-12-29

Retain production PHX FP8H. S0.41 did not qualify. Queue 20261229-171202-sf42-paired ran 17:12:11–17:17:31 Pacific. The original wrapper and engine argument hashes matched on recovery. The production front streamed OK and terminated normally. Zero current-boot Xids after restoration. Across 290 samples, temperature peaked at 81.79 °C and free memory bottomed at 2520 MiB.

A1 CLOCK, B1 reuse, B2 reuse, A2 CLOCK. Identical launch arguments apart from binary. Each process used 12 slots, 40960 resident cells, prefill chunk 4096, NVFP4 and all 10240 experts. Two 1K warmup waves per concurrency excluded. All 176 sequences including warmups matched saved CLOCK IDs. Each arm measured 68 sequences across two prompt mixes per cell per process, 12648 timed tokens. Pooled rates divide total post-admission tokens by summed decode time. Wall includes prefill and excludes loading. See paired.csv for all eight cells and both pair deltas.

Pooled +0.274% decode with opposing +0.783% and −0.241% pairs. Wall time +0.035%. Solo 256K improved +1.752% decode but wall rose 0.141%. 64K × 4 improved +1.112% with wall down 0.621%. Solo 16K lost 1.649% with both pairs negative. The two paired runs do not establish a general win. No production 16-slot qualification or 128K × 4 lockup reproduction attempted.
