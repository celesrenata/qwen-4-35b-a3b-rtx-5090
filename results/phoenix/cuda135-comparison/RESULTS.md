# FOXFIRE CUDA 13.3 vs 13.5 matched comparison (window foxfire-cuda135-w1-v1, esnixi, 2026-12-07 PST)

All numbers are DIAGNOSTIC. Engines: U7 (CUDA 13.3, `bin/basalt` 8ca94396...1297, unchanged) and C5 (CUDA 13.5, `efc2e9a2...ccd0`, same drv inputs). Pack R0. ABBA order (13.3, 13.5, 13.5, 13.3). Driver 620.85.02, unchanged.

## Window
- Plan sha256 (host-frozen) `d3a7c061bdd46b079548510575ed103a6964668d11337a43768be544ef5d9083`, host manifest `f8f7bb01...5666`, tree archive `3d5d86ce...6d30` (commit 1ea8e06), double freeze byte-identical.
- Authorization `eaf0148e45e642cf8ddecc7e79a5e0ca` (host ledger, 05:18:12Z, cites `directive.md` sha256 `29127671...b8ba`), consumed 05:19:13Z.
- Cap 2,900 s (admission 2,577 s + reserve 210 s, from the certified `cap_for`). Actual: plan 326 s, armed to restored 330 s (21:18:41 to 21:24:16 PST). Inkling stopped 21:18:41, restored and **VERIFIED** (13/13 checks pass, `host/cx-w-verdict-w1.json`).
- Plan status `failed`: **gate-E was killed by its frozen 10 s timeout** (rc -9) while parsing the nsys sqlite traces, the same defect as BREAKOUT W1 gate-B. The controller then stopped, so **layer D (CX-MEM-33/35), gate-D, CX-compare and gate-final did not run**. All 17 executed experiment cells exited 0.
- gate-E and CX-compare were re-run offline (CPU only, scratch copy `/tmp/cx-offline` on esnixi, the same validator in the frozen tree, about 16 s): `offline/`. The run root itself is unchanged.

## Pass rule lines (offline CX-compare, `offline/CX-compare/compare.json`)
| Line | 13.3 | 13.5 | Ratio | Result |
|---|---:|---:|---:|---|
| Greedy ids (decode, MTP, 32K prefill; 4 runs each side) | 1 distinct | 1 distinct | identical | pass |
| Teacher-forced w1 / w3, 64 positions | | | max dNLL 0.0, bitwise identical, 0 flips; 13.3 repeat bitwise identical | pass |
| Native decode tok/s (median of 4) | 316.07 | 315.21 | 0.997 | pass |
| MTP decode tok/s (median of 4) | 407.98 | 407.36 | 0.998 | pass |
| 32K prefill tok/s, chunk 8192 (median of 4) | 13,251 | 14,642 | **1.105** | pass |
| PDL families (gr_down_staged + hc_fused) in decode trace, ms | 74.71 | 76.78 | 1.028 | pass (<= 1.05) |
| Memory | | | | not_evaluated (CX-MEM did not run) |

Chunk 8192 was chosen by CX-chunk from BREAKOUT's BO-PF-32K and BO-PF-rep results. Every large chunk differs in ids from BREAKOUT's chunk-256 control (the known S1-09 drift), so the fastest chunk was taken and that fact is recorded.

## Memory (from the cells that ran, not from CX-MEM)
- Allocation reports byte-identical at 8,192 cells (main KV 133,393,408 B, draft 5,770,720 B) and 32,768 cells (312,798,208 B, 23,072,224 B). Weights total 21,130,665,472 B, expert cache 10,240 slots (16.88 GiB) in both builds.
- Peak used VRAM, max over cells: 22,377 MiB (13.3), 22,365 MiB (13.5). Minimum free: 10,230 MiB (13.3), 10,242 MiB (13.5).
- 128K allocation and per-position slope fits were not measured (CX-MEM missing).

## Targeted kernel timing (nsys, node level, same launch counts in both builds)
Decode trace (8K, MTP, 128 tokens), busy union 1,023.9 ms (13.3) vs 987.4 ms (13.5):
| Family | Launches | Mean us 13.3 / 13.5 | Ratio |
|---|---:|---|---:|
| hc_fused | 5,427 | 13.72 / 14.11 | 1.028 |
| gr_down_staged | 16 | 14.72 / 14.52 | 0.986 |
| q80p_rows | 133 | 173.5 / 178.9 | 1.031 |
| mul_mat_q | 2,258 | 17.50 / 17.41 | 0.995 |
| prefill::fp4 | 19,870 | 10.37 / 10.37 | 1.000 |

32K prefill trace (chunk 8192), busy union 2,069.1 ms vs 1,914.4 ms (0.925): prefill::fp4 1,280 launches, 127.9 / 129.9 us (1.015); hc_fused 0.991; mul_mat_q 0.990. Kernel inventory identical (95,612 and 16,775 launches; nothing only in one build). The prefill gain therefore sits outside the named families; it was not attributed further.

- PDL: both builds capture 337 programmatic dependent launches in each verify window. The lost gr_down_staged prefetch is not measurable (0.986, 16 launches). hc_fused, which gained pre-wait loads statically, is 2.8 % slower per launch.
- Registers / spills: q80p_rows (registers 87 -> 172 statically) runs on R0 decode and is 3.1 % slower; native_down_sub8, native_down_multi, dm_gu, dm_glue_gu and dm_peer do not launch in these R0 traces, so their register and spill changes have no measured effect here.
- Atomic scope (CAS .SYS -> .GPU in dm_peer and kv_stream resolve): dm_peer does not launch on this configuration; no timing difference was observable.

## Files
- `run/`: the full run root `/var/lib/foxfire/runs/cuda135-w1-r1` without `trace.nsys-rep`/`trace.sqlite`, `home/`, `tmp/` (trace hashes in `host/traces-and-ledger.txt`; traces stay on esnixi).
- `offline/`: offline gate-E verdicts, breakdowns and CX-compare.
- `host/`: verifier verdict, arm/auth/launch logs, host-frozen manifest, campaign env, stage scripts, freeze logs, SHA256SUMS.
