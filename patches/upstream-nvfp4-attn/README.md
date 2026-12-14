# NVFP4 verify attention: fp16 high/low pairs for q and p (standalone upstream patch, NOT published)
Against upstream main `7bef9ec3416f0efc8afefed55cce26d8d8ca0963` (2026-12-14); applies on `cd902c868` too.
- `0001-…-fp16-high-low-q-and-p.patch`: in `verify_attn<…, FP4>` only (the INT8 instantiation is unchanged): q is split into `hi = fp16(q)` and `lo = fp16(q - hi)` and K.q takes two MMAs into the same fp32 accumulators; the probabilities likewise (`pl = fp16(p - fp16(p))`, exchanged like `pb`, one more MMA per V fragment), so the numerator and the row sum `l` agree. 20 lines. No new flag.
- `0002-tests-…-at-fp32-level.patch`: `qsa_verify_attn_parity`'s tolerance against the FP32 kernel is 2e-3 for both pools; it passes the regression it should catch. NVFP4 now needs 2e-5.
## Evidence (esnixi, RTX 5090, `qsa_verify_attn_parity 50`, results in `results/foxfire/`)
| | NVFP4 rel error vs the FP32 kernel (8 window shapes) | tolerance 2e-5 |
|---|---|---|
| main (`0002` only) | 4.0e-4 to 6.1e-4 | FAIL on all 8 |
| main + `0001` + `0002` | 6.9e-7 to 8.7e-7 | OK on all 8 |
Rows stay bitwise across solo, segmented and one-row calls in both builds; INT8 is unchanged. Cold latency per window call, microseconds (8 shapes, base → patch): 14.3 → 16.1, 17.4 → 20.4, 18.4 → 20.5, 16.5 → 18.4, 26.7 → 30.8, 35.4 → 38.9, 33.9 → 36.4, 60.7 → 65.1 (+7 % to +17 % for the kernel call). End to end on one RTX 5090, a decode stream probe showed no difference above run-to-run spread (single 741 vs 737 to 753 tok/s; aggregate within 3 %).
FP64 comparison on captured real decode inputs (`tools/phoenix/attn_analyze.py`, 24 slots, 96 rows, q rounded to FP16 as the dominant term): relative L2 error vs float64, median: main 7.7e-5; patch 3.6e-7; the FP32 chunk kernel 2.0e-7.
## What this does and does not show
FP32-level numerical precision of the attention output (about 1.8x the scalar kernel's error against FP64), not bitwise FP32 equivalence: generated text still differs from the FP32 kernel's on some prompts. No behavioural improvement is proven: on a private 185-task corpus, main with this correction validated 145 tasks against 147 for the 0.7.2 engine and 147 for main with the scalar kernel (not significant, p = 0.75); the cost is two MMAs per fragment.
Publication is pending explicit owner authorization. The draft report is `docs/phoenix/UPSTREAM_REPORT_631600e40.md`.
