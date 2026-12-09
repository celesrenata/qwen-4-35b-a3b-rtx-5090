# PI-I8HEAD: the exact single-copy draft-row path (basalt 338025d), and what #1961 asked for
Status: CPU study. Nothing run on a GPU, no engine source changed. Tags as in the other NIGHTWATCH documents.

## Where things stand [V]
- `338025d` ("the MTP draft head scores its draft vocabulary straight from the int8 head rows", 2026-12-05) is an ancestor of our integrated base `a8c99e07`. It adds a row map (`Segment::row_ids`) to the few-token int8 product and `w8a8_head_rows`: output row r reads weight row `ids[r]` and its scale, in place, so an int8 head drafts over the pack's draft vocabulary and the conversation's context rows with no second copy of the rows. The arithmetic is the full head's: exact int32 `dp4a` dot, then `i8_value(s, a_scale, w_scale[wrow])`. So the integrated engine already has the exact single-copy path.
- #1961 (our candidate PI-I8HEAD, `n0i5fsh6…`, patch `0073…pr1961-736b1f97`) adds a 2-bit copy of the tier-0 rows (about 25 MiB), screens with it and rescores the rows within a window of 8 of the copy's best exactly. The maintainer has declined that duplicate representation and asked for a faster exact INT8 draft-row scoring based on `338025d`. The reviewer's open points on #1961 (thread, 2026-12-08 21:23 UTC) were all evidentiary: no GPU parity at the real 248,320-row geometry in CI, an ABBA taken before the merge head, and a default-on numerics change (argmax differs in about 1 of 400 random trials at window 8; sampled replay differs 106 of 108) with a degenerate-input worst case of 303 us against 107 us.
- Decision here: keep the PI-I8HEAD candidate and its PI2 arms as a comparison, do not prioritize promoting it, and put the engineering effort on the exact path.

## What the exact path costs, from source and arithmetic [C unless noted]
- Head width 2,048; `head_i8` is 248,320 rows (509,552,640 B in the pack, as recorded). The draft vocabulary file holds 106,056 ids. Scoring all of them reads 106,056 x 2,048 B = 217 MB per draft step, plus the row-id list and the per-row scales. At the RTX 5090's 1.79 TB/s that is 121 us if every byte comes from DRAM.
- The upstream warm-head figure used in our audit (`foxfire-postint/audit-and-plan.md`: 82.4 us exact against 39.8 us screened) is below that floor, so either the scored row count is smaller than 106,056 (tier 0 plus context rows only) or part of the rows is served from L2 (96 MB) in that microbenchmark [U which]. A real draft chain runs the MTP layer between head calls (its Q2_0 experts alone are 226 MB), which would push the head's rows out of L2. If so the cold cost is higher than 82 us and the screen's saving in a real chain is larger than the audit's 42 us per step; if the row count is small, it is not. This needs one number, not a new campaign: the exact `gemv_kernel` duration inside a real draft chain, from the Nsight Systems trace that NW-03 already takes (kernel `gemv_kernel<T>` with a row map, DRAM bytes if the trace carries them).
- The kernel (`src/prefill/i8_gemm.cu`, `gemv_kernel<T>`): one warp per weight row, each lane reads a 16-byte slice per iteration (`K / 512` = 4 iterations at K = 2,048), `__dp4a` against T activation columns, shuffle reduction, the lanes below T store one float each. Observations from reading it, none measured:
  1. Loop trip count 4 with a runtime `K`: no unroll, so each lane has one weight load in flight at a time unless the compiler hoists; memory-level parallelism rests on occupancy.
  2. Every iteration also loads T activation slices (`a + t*K + off`) through `__ldg` for every row, 1 + T loads per iteration. With T up to 8 that is more load instructions than weight bytes need.
  3. The row id and scale are read through `__ldg` per row (a dependent gather before the first weight load).
  4. The epilogue stores each logit with stride `ld` and the mask and top-probability passes run afterwards on `head_logits_`.

## Exact-by-construction candidates [H until measured]
Each keeps the int32 accumulation (order-independent) and the epilogue arithmetic, so the output is bit-identical to today's by construction; the proof obligation is the existing parity pattern (`w8a8_head_rows` against the full head's rows, at the real geometry), run on a GPU once.
| Candidate | Change | Expected effect | Risk |
|---|---|---|---|
| E1 | compile-time K = 2048, unroll the four weight loads, issue before use; `ld.global.nc.L1::no_allocate` / L2 evict-first for the weight stream | more bytes in flight per warp; only helps if the kernel is below its DRAM ceiling | none numerical |
| E2 | stage the activation columns once per CTA (T x 2,048 B = up to 16 KiB) in shared memory or registers, rows stream only weights | removes T of the 1 + T loads per iteration; helps at T 4 to 8 | shared memory per CTA, occupancy |
| E3 | two rows per warp, or 32-byte lane slices | more independent loads | register pressure |
| E4 | fuse mask and top-probability into the scoring epilogue (a per-CTA partial argmax and (max, sum) pair, as #1961's final kernel does for its listed rows), dropping the logit round trip and two launches | saves the 106,056 x T float write and re-read and launch gaps, not DRAM weight bytes | more code in a graph-captured path; deterministic tie-break must equal the current one |
| E5 | persist the head rows' hottest share in L2 across a draft chain (access-policy window) | only if the cold cost is far above warm (see above) | steals L2 from the verify path; must be measured on the whole request |
Ceiling: none of E1 to E4 can go below the DRAM floor (about 121 us cold at 106,056 rows). They can only close the gap between today's time and that floor. If the measured kernel already runs near the floor, the exact path has nothing left and the screen's remaining value is the 2-bit copy's smaller byte count, which the maintainer has declined to carry.

## Bound on the full-request gain
The audit's bound is draft steps per window x saving per step / (window + gap). Whole-request, with the stated assumptions (window time at depth 4 about 4.5 ms, at depth 8 about 6 ms, not measured):
| saving per draft step | depth 4 (3 steps) | depth 8 (7 steps) |
|---|---|---|
| 20 us | 1.3 percent | 2.3 percent |
| 40 us | 2.7 percent | 4.7 percent |
| 80 us | 5.3 percent | 9.3 percent |
Adoption rule from the post-integration plan stands: the full-request gain must exceed the noise band at n = 1 and 6, acceptance must not fall (an exact path cannot change acceptance, unlike the screen), and nothing is claimed until a matched measurement.

## What goes into the existing post-integration work
1. PI2 as written (INTEGRATED MTP, PI-I8HEAD screen on, same binary `--exp mtp_i8screen=0`, screen on) stays. The off arm of PI-I8HEAD is exactly `338025d`'s exact path inside the #1961 binary, so PI2 already measures the screen against the exact path in one binary.
2. The NW-03 Nsight Systems trace of the MTP loop (one trace, depths 2 and 4) is read for `gemv_kernel` durations in the draft chain, DRAM throughput if available, and the gaps around the head: that answers "warm or cold" and "how far from the byte floor". No extra session.
3. If that shows the head kernel more than about 25 percent above its floor, E1 and E2 are implemented as one patch over `series.integrated` (new PI candidate, never combined with PI-I8HEAD), tested bit-identical at 248,320 x 2,048 on the GPU parity harness, then an ABBA full-request arm. If not, the item closes with the measured floor distance.
