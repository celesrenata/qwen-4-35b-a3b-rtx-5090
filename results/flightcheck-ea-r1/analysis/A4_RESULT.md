# Complete 32K prefill chunk comparison

Source: `results/flightcheck-ea-r1/raw/` (manifest `MANIFEST.sha256` verified 0 failures before and after). All figures were produced by `tools/wildfire/*` on the Mac; raw evidence untouched. Failed verdicts below are kept as recorded.

| chunk | TTFT s | vs c256 | prefill tok/s | min free MiB | peak used MiB | quality_ok | P99 |
|---|---|---|---|---|---|---|---|
| 256 | 9.3 | 0.0% | 3466.0 | 11092.0 | 21515.0 | True | unmeasured |
| 1024 | 3.4 | 63.4% | 9373.0 | 11078.0 | 21529.0 | True | unmeasured |
| 2048 | 3.3 | 64.5% | 9864.0 | 11120.0 | 21487.0 | True | unmeasured |
| 4096 | 2.6 | 72.0% | 12631.0 | 11120.0 | 21487.0 | True | unmeasured |
| 8192 | 2.4 | 74.2% | 13555.0 | 11118.0 | 21489.0 | True | unmeasured |

Selection with the frozen plan's arguments: `none` (rc 5; gates unmeasured). With gate values completed from the cells: `selected` chunk 4096 at 32K only. Defect: every 32K retrieval prompt of the q and lat cells was rejected with HTTP 400 (prompt about 64.8k tokens against a 40,960 context), so there is no 32K retrieval grade and no P99 gap.
