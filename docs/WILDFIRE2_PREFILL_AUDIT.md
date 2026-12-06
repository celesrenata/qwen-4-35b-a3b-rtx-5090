# WILDFIRE II section 7: prefill audit and candidate plan (Plan E)
CPU only; no GPU, no engine run, no new build. Sources are read from this repository (`docs/`, `tools/wildfire/`, `patches/basalt/`, `results/`). Evidence classes are kept apart: **measured** (an earlier GPU window), **source-derived**, **inferred** (stated as such).

## 1. Why Campaign H prefills at 3,400 to 3,800 tok/s
**Cause (measured by earlier campaigns, confirmed in the H cell definitions): every Campaign H server ran `--prefill 256`, and the native FP4 prompt-expert path needs a chunk of at least 1,024 tokens. Every prefill chunk in H ran integer-Tensor-Core MMQ.**

| Fact | Evidence | Class |
|---|---|---|
| H-06 (8K) and H-07 (128K) servers are launched with `--prefill 256`; so are H-04/H-05/H-08 (`gen_gridlock_cells_h.py`, `gen_server_cells.py:50`, `gen_campaign_f.py:569`; the approved manifest hash is in `docs/CAMPAIGN_H_RESULTS.md`) | `h06_cells()`/`h07_cells()` rebuilt offline: `h06-8k-*` and `h07-128k-mtp2-nvfp4-upgl` all carry `--prefill 256` | source-derived (the H raw server logs are not in the repository, so the engine's own `prompt chunk` line is not re-read) |
| Native FP4 is selected by one predicate, `fp4_l = ... && T >= FP4_MIN_TOKENS` with `FP4_MIN_TOKENS = 1024` (`prefill/experts.hpp:100-101`, `prefill/layout.hpp:62`), `T` = tokens in the chunk | `docs/TENSORFIRE_DISPATCH_REPORT.md` (source reading of Basalt 53aa09a6); Campaign R measured it: the c1024 trace runs `basalt::prefill::fp4::gemm_kernel` (16,424 launches, 407 ms), the c256 trace runs `mul_mat_q<ggml_type 40>` | source-derived + measured (Campaign R engine, CUDA 13.3) |
| A prompt of 7,667 tokens at chunk 256 is 29 full chunks of 256 and a final chunk of 243; the 128K prompt (130,535) is 509 full chunks and a final one of 231. No chunk reaches 1,024. Eligibility: **none of the chunks is eligible** | arithmetic | derived |
| The measured c256 rates of Campaign R are 3,071 (8K), 3,419 (16K), 3,636 (32K) tok/s, 3,854 tok/s at 32K without ~0.5 s first-use. H reports 3.5k (8K), 3.7k (32K, F-05b), 3.4k (128K). Same chunk, same rate: no sign of a regression | `docs/COMBUSTION_CAMPAIGN_R_RESULTS.md` section 4; `docs/CAMPAIGN_H_RESULTS.md` | measured |
| The engine default without `--prefill` is `auto` up to 65,536, which would already take FP4 for any prompt over 1,024 tokens | `docs/TENSORFIRE_DISPATCH_REPORT.md` point 4 (`cli/options.cpp:38-42`) | source-derived |
| Decode dispatch of H is not affected: decode and MTP windows never consult `fp4_l` | same report, predicate chain | source-derived |

Chunk 256 was chosen in FIRST LIGHT to keep per-expert row counts under 8 for the rarer experts in decode-oriented work, and it was copied into every later server cell. It is a launch-flag inheritance, not an engine limit.

### Not established
- That H's engine logged `prompt chunk` 256 (raw logs absent). The cell definitions and the matching rate are the evidence.
- Native FP4 dispatch was never traced in a Campaign H cell (graph-level traces only, `docs/CAMPAIGN_H_RESULTS.md` section 5.6). Plan E stage E-C traces it.

## 2. UPGL against COMBUSTION (R) and OVERDRIVE (O/Q)
| Question | COMBUSTION R (control engine `fz9bdvys`, CUDA 13.3) | OVERDRIVE O/Q (UP 91d60ed1 and UP135 e631ccfc) | UPGL 19c488ac (Campaign H) |
|---|---|---|---|
| Source | Basalt 53aa09a6 line | upstream bd262913 + `series.upstream` (patch 0004) | UP + `series.upstream-gridlock`: 0004, 0012 to 0018 only (spectre counters, DFlash2 log and dump, scheduler events, routing counters). **No patch touches `prefill/`**; 0003 (opt-in threshold), 0005, 0007, 0008 are not in the series |
| Native FP4 predicate | `T >= 1024`, FP4 grouped from 1024, fused flat from 6,144 with a streaming source | unchanged source (PR 1227 sizes the MMQ fallback scratch for `FP4_MIN_TOKENS - 1` rows, so the constant exists in upstream) | same source line as UP, by construction; not read from a UPGL build here |
| Chunk used | 256 (control), 512, 1024, 2048, 4096, 8192 | 256 and 4096 (O-01, O-08) | **256 only** |
| 32K prefill | 3,636 tok/s at c256; 9,782 (c1024), 10,304 (c2048), 13,187 (c4096), 14,434 (c8192, fused flat) | c4096: UP 2,449 ms (13,171 tok/s), UP135 2,209 ms (14,598 tok/s), identical ids | 3.7k (F-05b, c256) |
| Cost side | lent expert cache 0.31 GiB (c256) to 2.12 GiB (c8192), card peak within 0.7 %; output ids identical at 32K, **different at 8K and 16K from token 4 to 20** | held-out 8K prompts differ from token 5 to 8 at c1024 and c4096; **task quality never measured**; concurrent decode latency never measured | none measured |
| Open at the end of OVERDRIVE | quality check, concurrency check | "c4096 is not promoted", pending task-quality evidence | the same two gaps |

Conclusion: nothing was lost between COMBUSTION/OVERDRIVE and UPGL. The native path was never enabled in the serving configuration used since. The two open items that blocked promotion (task quality and interference under concurrent decode) are what Plan E measures.

## 3. Candidates (Plan E, `results/wildfire/wildfire2/plan-e-cells.json`)
Generator `tools/wildfire/gen_wildfire2_e.py`, selector `tools/wildfire/prefill_select.py`, tests `tests/wildfire/test_wildfire2_prefill.py`. Each candidate changes one thing against a matched control.

| Candidate | Changes | Holds constant | Engine |
|---|---|---|---|
| E1 | `--prefill` 1024, 2048, 4096, 8192 | engine, pack R0, nvfp4 KV, `--spec 0`, `--max-running 1`, prompts, residency profile; control is chunk 256 | UPGL (existing), instrumentation unset |
| E2 | toolchain only: UP (CUDA 13.3) against UP135 (CUDA 13.5), ABBA, at the one chunk E1 selects (4096 or 8192 cells exist, the other is skipped) | chunk, source, series, flags | UP 91d60ed1, UP135 e631ccfc (existing builds, reused) |
| (none) | kernels | | no kernel change is planned |

**New engine build: not required.** If a later candidate needs one (for example UPGL + patch 0003 to move the threshold below 1,024, which would change dispatch eligibility and so is a separate candidate), it is a new engine identity, compile-only on gremlin-1, reported on its own, and never combined with a chunk or toolchain change.

Stages (stage budgets from the plan generator, each at or below the 7,200 s cap): E-A 32K (10 bench, vram and summary cells, 5 task-quality, 5 interference), E-B 128K (optional, ascending chunks), E-C (5 nsys node traces at 16K, 20 token-agreement cells at 32K and 128K), E-S selector, E2 (optional). Estimates and budgets are printed by `python tools/wildfire/gen_wildfire2_e.py`; the total exceeds the earlier 3,000 s planning figure because the 128K prefills at 3.4k tok/s take 38 s each and the nsys traces are three-fold slower.

| Measure | Cell | Source of the figure |
|---|---|---|
| Prefill tok/s, TTFT | `wf2e-{32k,128k}-c*-upgl` (3 distinct prompts each) | server done line (`throughput_accounting.account_bench_request`) |
| Native FP4 dispatch | `wf2e-nsys-16k-c*-upgl` | `prefill::fp4::gemm_kernel` against `mul_mat_q` in the nsys node trace; expected MMQ-only at 256 |
| Scratch allocation, peak VRAM | `*-vram` cells | executor GPU sampler, `vram_measure.py`; reserve of 1,024 MiB asserted |
| Expert displacement, restoration | bench cells | engine log `prompt path borrows N cache slots (G GiB)`, refill time, decode tok/s of the continuation equal to c256 within 3 % |
| Decode interference | `wf2e-lat-c*-upgl` | two concurrent decodes during two 32K prefills, inter-token gap P50/P95/P99. **No 128K interference cell**: `task_eval` has no 128K task |
| Token agreement | `wf2e-tok-*` | diagnostic only (ids change with the chunk at 8K and 16K in R and O) |
| Task quality | `wf2e-q-c*-upgl` | `task_eval` pass rate per kind against the c256 control |

### Memory
128K runs at nvfp4 KV, `--max-context 131072` (H-07 minimum free VRAM 9,828 MiB at c256). The chunk workspace is lent from the expert cache and displaced experts are refilled by DMA (Campaign R: 0.31 GiB at c256, 2.12 GiB at c8192, card peak within 0.7 %), so growth of the card peak is not expected at 128K either, but that is an extrapolation from 32K. All five chunks are scheduled in ascending order; a cell that fails allocation or breaches the reserve drops the larger chunks (dropped, not shrunk).

### Selection rule (stated before any measurement)
`prefill_select.py`: the smallest chunk within 10 % of the best eligible TTFT that cuts median TTFT by at least 25 % against c256 in **every** context, with at least 1,024 MiB free, no task kind below the c256 control, and P99 inter-token gap at most 2.0 times the control's. An unmeasured gate never passes. Token agreement is reported, not gated. These thresholds are plan choices, not fitted values.

### What to expect (inference from R and O, not a result)
At 32K c4096 or c8192 the engine prefill falls from about 8.9 s to 2.2 to 2.4 s, and a 128K prefill from about 38 s toward 9 to 11 s if the rate holds at length (R measured 8K to 32K only). Prediction only; the plan exists to measure it, and the interference cost is the unknown that could change the choice.

## 4. Verified
`bash tools/wildfire/run_checks.sh` result is in the commit message. New tests: 13 (plan E and selector), 13 (policy simulator).
