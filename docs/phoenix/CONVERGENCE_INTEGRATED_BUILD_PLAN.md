# FOXFIRE CONVERGENCE: integrated candidate build plan (directive section 6)
**Plan only. Nothing is built or authorized.** The build starts after the GPU windows of `CONVERGENCE_EXECUTION_REQUEST.md` have produced their measurements; a feature that fails its own measurement stays out.

## Toolchain
CUDA 13.5, `120-real`, through the `mkCandidate` of `flake.nix` (decision: `docs/phoenix/CUDA135_COMPARISON.md`). No 13.3 twin. Build on the Gremlins (gremlin-1 is the fast builder; gremlin-2 and gremlin-3 run about 8 times slower under their k3s load, measured during this preparation), `jobs = fastJobs` (null), shared nix cache, GC root under `/home/celes/gcroots-convergence2/` (then a new `gcroots-<candidate>/`), closure manifest and `nix-store --export` of the engine path for the esnixi import, exactly as the HAWKEYE2 record did. Compile-only: `ctest -L cpu` of the engine plus the existing pdl_order audit in the cpu-tests derivation, once; no comprehensive CPU cycle is repeated for the compiler change.

## One series, in this order (FP32 is the fallback; FP8 is not assumed)
Base `series.up07-r0d` (U7: 0004, 0020 to 0023), then
1. `0031` BATCH-A (PR #1554 rotated 4-bit K/V batch windows);
2. `0051` the #1798 repair (`--mtp-window N`);
3. **only if W5's retrieval cells show FP8 matching FP32 at 64K to 256K and #1739 is un-held:** `0040` and `0041` HAWKEYE2 (`--indexer-fp8`). Without them the candidate is the FP32-indexer candidate and the six-agent capacity is the FP32 one (HAWKEYE's deficit estimate, which assumed FP8, is then not a plan input).
With FP8 the order must be `0040`, `0041`, `0031`, `0051`: `0040` does not apply after `0031` (one of eight hunks fails in `qsa_dec_fused_body.inc`), while `0031` and `0051` apply cleanly after `0040` and `0041`. This was checked with `patch` on the a8c99e07 tree (`0040` on BATCH-A: rc 1; `0031` then `0051` on HAWKEYE2: rc 0). Neither combination is compiled yet: the first build step is `nix build` of the chosen series with `mkCandidate` and its cpu-tests, and a compile failure is reported, not worked around by dropping a feature silently.
Considered, not in the series: `0052` to `0055` (BK/BF batch-check test engines: test builds, kept only if W3 shows the settle fix matters on our path, in which case `0055` becomes a candidate patch because it is three lines in the prompt-read path), `0030` (PR #1445, competing batching), `0008` (expert harness: a test program).
DFlash2 PRs, inspected only (SHAs and applicability in `CONVERGENCE_PREP_FINDINGS.md` section 7): #1843 (`2312327a`) and #1844 (`88d29215`) apply on a8c99e07; #1850 (`1ec35ea0`) and #1842 (`da6fa32d`) conflict and need a newer base. They are relevant only to a DFlash2 (R0D) integrated variant, which is a separate decision after W1's MTP result, and they are not combined or built here. A later comparison pack, `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` (experts byte-identical to R0 by header digest), is the R0-MODERN candidate and is also outside this candidate.

## Feature toggles (what isolates a regression)
| Feature | Toggle at run time | Off state |
|---|---|---|
| FP8 indexer (conditional, see above) | `--indexer-fp8` | omitted: FP32 indexer (the default and the fallback) |
| Bounded MTP cache | `--mtp-window N` | `0`: unbounded drafter. Default is 32768, which with `0051` bounds the drafter above 32,832 cells; the integrated build's serve unit sets the value explicitly |
| BATCH-A NVFP4 batching | `--max-running` and `--kv` | `--max-running 1`, or a KV format other than NVFP4 (the engine's own batch-capability rule); no separate switch exists in `0031` |
| MTP1207 | the pack | `FOXFIRE_PACK` = R0, `FOXFIRE_PACK_MTP1207` = candidate pack (a pack change, not engine code) |
| Native FP4 prefill | `--prefill N` | `256` selects MMQ-only; chunk 8192 is the qualified-or-not large chunk |
A matrix is not built: the arms are the integrated engine with each toggle off in turn (four arms) plus the all-on arm, against U7 and the arm measured best in its own window.

## Order of the integrated GPU work (separate request after this one)
1. Smoke: load, one request, `--spec 0` and `--spec 2`, all toggles on, allocation line recorded (the 128K allocation the CUDA comparison could not measure).
2. Numerics: forced-stream scores at chunk 8192 and 256, width 1 and 3, against U7; text identity of the 16K 6-session cell against BATCH-A's.
3. Capacity: six occupied sessions at the largest context the window-4 measurement predicts, free VRAM and expert residency preserved.
4. Toggle-off arms only for a number that disagrees with its independent measurement.
No promotion, no Inkling replacement before a representative coding-agent evaluation (owner directive section 7).
