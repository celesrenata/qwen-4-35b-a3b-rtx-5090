# OC-00: Basalt 0.7.2 acquisition, patch audit and first comparison (in progress)

## Identities
| item | value |
|---|---|
| tag | `v0.7.2` (annotated tag object `a8e988c6af9fda55c7523121939009d3ec6c7980`), release published 2026-12-09T03:27:06Z |
| release commit | `c696074aa19b348df8efcdf2ce5da31f3a61293e`, narHash `sha256-XL+FJri0ESYZNHGE+plkNxU4AdAB1q+jVQsAbRKDewY=` |
| INTEGRATED base | `a8c99e072946458da9744423202cb2d3795cefa9` (an ancestor of v0.7.2; 454 commits between them) |
| PR #2050 (gdn_fold) head | `8375f9794db0a4ed12de799dce0843483444adcd` (31 own commits over main `14e0a6c2`, which is 83 commits past v0.7.2) |
| PR #2098 (fold for DFlash2) head | `c1caa2a669aad5f660157e7d2b9067e1713fdb8a` (own commit `c1caa2a6`, cherry-picks cleanly onto #2050; base main `391c7acf`) |
| PR #2035 (wide GDN reductions) | `8ecf8a88d47f618d8cfcbb8fb79eba779e18deee` (one commit over main `3d7df725`) |
| PR #2022 / #2037 (batched MTP, threshold) | `5aaa6bf21aa90212bf44e9896f02735c4b41a677` / `4134dc72be7daaece78a8fe86c483031640ec919` |
| PR #1700 (DMTP), #1721, #1723 (HC FP8) | merged; merge commits `12932954`, `e33b9c73`, `e55557b8` are all ancestors of v0.7.2 |
| upstream readiness | `e4c59959` "serve: --health-loading 503" (on main after 0.7.2), cherry-picked cleanly onto 0.7.2 |
Every candidate builds from `ocSrc rev narHash` (flake `.worktrees/overclock`, branch `overclock`), CUDA 13.5 via `mkCandidate` (`120-real`).

## Patch audit: series.integrated against 0.7.2
Method: the 13 patches applied in order to a8c99e07 (all apply there, as in the INTEGRATED build), committed, then each commit cherry-picked onto v0.7.2; the feature's presence in 0.7.2 checked by source search and the 0.7.0 to 0.7.2 changelogs.
| patch | what | on 0.7.2 | classification |
|---|---|---|---|
| 0004 spectre counters | report line | applies clean | diagnostics only; not carried (not needed for serving) |
| 0020 dflash2 loaded representation | report/diag | conflicts (CMakeLists, dflash2.cpp, qfn_run.cpp) | diagnostics; superseded in part by 0.7.2's own drafter lines; not carried |
| 0021 proposal log, 0022 scheduler events, 0023 expert routing counters | FOXFIRE instrumentation | conflict (session_engine, execution.cpp, batch_execution.cpp, lifecycle.cpp) | still FOXFIRE-only, not needed for serving or the measurements here; not carried (re-port only if those logs are needed) |
| 0040 to 0044 HAWKEYE (`--indexer-fp8`, QSA watch, FP8 budget multiplier, default 1) | opt-in FP8 indexer | conflict (layer.cpp/hpp, prefill/qsa.cpp, lifecycle.cpp) | still FOXFIRE-only (absent upstream). The deployed default is the FP32 indexer, which is upstream's only path, so it is not needed for the primary configuration; needs adaptation only for the FP8-indexer arm of OC-06 |
| 0031 BATCH-A (#1554 rotated 4-bit K/V batch windows) | batch windows with NVFP4 K/V | does not apply (qsa_dec_attn.hpp, qsa_seg.hpp) | **incorporated upstream**: 0.7.2 changelog "Resident NVFP4 K/V takes batch windows (poakes28)"; `batch_sessions.cpp` accepts resident NVFP4 |
| 0051 bounded MTP (`--mtp-window` ring without residency, #1798) | | applies clean | **still required**: 0.7.2 `kv_plan` still returns early unless `--kv-resident` |
| 0064 PHOTON v3 (NVFP4 prompt attention on the v3 warp kernel) | | does not apply (qsa_prompt_attn.hpp) | **incorporated upstream**: commits `c75c73c0` "NVFP4 prompt attention runs on the v3 warp kernel" and `66386471` (rotation and gate in its epilogue) |
| F6 KV writer (0010, used by Inkling's pack, not by INTEGRATED) | | not in series.integrated | not applicable to the Qwen4 deployment (R0M-KV runs the native NVFP4 writer in every ASCEND arm) |
| readiness | | `e4c59959` cherry-pick | **incorporated upstream** (on main): `--health-loading 503`; replaces our `/ready` patch |
| recurrent state / GDN | | | upstream 0.7.2 has "a batch window of more than 8 rows uses the fused GDN recurrence"; #2050/#2098 fold the commit (below) |
C072 (`basalt-oc-c072`) = 0.7.2 + `e4c59959` + 0051. C072d adds one local line (`dmtp.cpp` `draft_models` accepts the model name `qwen4-35b-a3b-nvfp4` that our RadixArk-derived packs carry; without it `--drafter dmtp` refuses the pack).

## Corpus result so far (ASCEND-01 harness unchanged, R0M-KV, NVFP4 K/V, FP32 indexer, 6 workers, one run each unless noted)
| arm | validated | tasks / GPU-h | wall s | decode tok/s | TTFT p50 / p95 s |
|---|---|---|---|---|---|
| A. INTEGRATED native (repeat of the ASCEND arm) | 147 | 1,363 | | 186 | |
| A. INTEGRATED DFlash2 d8 (repeat; ASCEND 1,481 / 1,484 / 1,478) | 147 | **1,491** | | 203 | 1.1 / 5.3 |
| B. upstream 0.7.2 native | 144 | 1,191 | | 165 | |
| B. upstream 0.7.2 DFlash2 d8 | 144 | 1,333 | | 233 | |
| C. 0.7.2 + readiness + bounded MTP, DFlash2 d8 | 144 | 1,285 | 403 | 243 | 3.1 / 57.7 |
| C with `--prefill 16384` | 145 | 1,307 | | 249 | |
| C with `--prefill auto` | 144 | 1,334 | | 233 | |
| main@14e0a6c2 (control for the fold), DFlash2 d8 | 144 | 1,298 | | 244 | |
Reading: 0.7.2 decodes 15 to 20 percent faster (233 to 249 against 203 tok/s decode-active) but loses on the corpus, which is prefill-bound: median TTFT of a 128K prompt rises from 4.1 to 39.5 s and of a 32K prompt from 1.1 to 2.6 s, because 0.7.2 reads a prompt beside running slots in 8,192-row chunks with windows in between (`8cb30752`, `QfnSession::prefill_window_rows`), where INTEGRATED read it in one part. Validated count also moves (147 to 144: 11 tasks differ in each direction, a different numeric path, not an error). The `BASALT_QWEN4_PROMPT_WHOLE` switch (C072w) restores one-part reads for the test.
