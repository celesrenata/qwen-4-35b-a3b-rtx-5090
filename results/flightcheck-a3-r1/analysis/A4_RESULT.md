# A3 configuration isolation and fresh NVFP4/16K reproduction

Source: `results/flightcheck-a3-r1/raw/` (manifest `MANIFEST.sha256` verified 0 failures before and after). All figures were produced by `tools/wildfire/*` on the Mac; raw evidence untouched. Failed verdicts below are kept as recorded.

**Verdict:** `nvfp4_kv_at_this_geometry` (configuration dependency at this geometry, not a finding that NVFP4 numerics are defective; B2 trace justified, `authorized: false`, owner decision).

| cell | KV | ctx | R21 | reading | tok/s l1 | tok/s l2 | KV pool GiB |
|---|---|---|---|---|---|---|---|
| wf2a-g-up-nvfp48k-l1_2 | nvfp4 | 8192 | 0.2583 | collapses | 310.8 | 80.3 | 0.4 |
| wf2a-g-up-fp1616k-l1_2 | fp16 | 16384 | 1.546 | scales | 297.6 | 460.1 | 0.5 |
| wf2a-g-up-nvfp416k-l1_2 | nvfp4 | 16384 | 0.263 | collapses | 312.4 | 82.2 | 0.4 |

Fresh NVFP4/16K: R21 0.263 against Campaign G 0.26, reproduced: True. Replay of `a3_geometry.py` equals the host geometry.json: True. KV pool allocation differs between NVFP4 (0.4 GiB) and FP16 (0.5 GiB) cells and is a confound the evidence does not separate from KV precision.

Outages and restorations of all windows:

| window | verdict | checks | outage s (record) | outage s (epochs) | ceiling s | controller status |
|---|---|---|---|---|---|---|
| a3 | VERIFIED | 13/13 | 217 | 221 | 1200 | evidence_complete |
| c | VERIFIED | 13/13 | 114 | 118 | 1400 | evidence_complete |
| ea | VERIFIED | 13/13 | 353 | 354 | 5100 | evidence_complete |
| b1 | VERIFIED | 13/13 | 271 | 275 | 3900 | failed |
