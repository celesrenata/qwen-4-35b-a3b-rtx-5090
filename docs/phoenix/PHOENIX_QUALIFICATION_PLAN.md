# PHOENIX FEAT-003: staged qualification plan for later authorised GPU windows

**Status: a plan only. Nothing in it has been run. No GPU window is authorised, no authorization record exists, and this workflow ran no engine binary.** Each stage below needs its own owner authorization, a frozen plan hash and a free GPU (see section 8). Candidate names (U7, U7-135, G1 to G4, D2, CH, PK0, PK1) are those of `CANDIDATE_DEPENDENCY_GRAPH.md`.

Tags: **[V]** verified in a cited file; **[M]** a prior measurement of ours, with its source document, not reproduced here; **[C]** calculated; **[H]** hypothesis; **[U]** unknown.

Baseline engine under test: `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9`, with `patches/basalt/series.up07-r0d`. Build outputs (FEAT-001): `basalt-up07-r0d` `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` (`bin/basalt` SHA-256 `286945e044724e9868a537b9a112d70055af922d057ca54212086d36ce799236`) and `basalt-up07-r0d-cuda135` `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0` (SHA-256 `845175a0dc4127565301f1865fac479dd0a4c9f099f33738ef7e3b7a851b392b`).

## 1. Prior measurements used as reference points

These are numbers from earlier campaigns on the control (pin `53aa09a6` or the 0.6.2-era UP engine). They are reference points for comparison, not expectations for any candidate, and none was measured by PHOENIX. All are server per-request or accounted rates; the same documents show that client-side rates were 1.9 to 2.1 times higher because of a numerator defect (`CAMPAIGN_H_RESULTS.md`), so a comparison must use `tools/wildfire/throughput_accounting.py` basis `server_decode_interval`.

| reference | value | what it is | source |
|---|---:|---|---|
| native single-agent decode | 312.7 tok/s | 8K, NVFP4 KV, speculation off, median of 7 requests (H-06) | [M] `docs/CAMPAIGN_H_RESULTS.md` (row 8K non-speculative nvfp4), `WILDFIRE2_CAMPAIGN_H_PRESERVED_FINDINGS.md` |
| MTP2 single-agent decode | 474.7 tok/s | MTP2, same campaign | [M] `docs/CAMPAIGN_H_RESULTS.md` line 164 |
| MTP2 at 128K | 427.0 tok/s | same campaign | [M] same |
| DFlash2 BF16 diagnostic range | 677 to 863.5 tok/s | diagnostic observations; 863.5 appears in `WILDFIRE2_RESULTS.md` | [M] `docs/WILDFIRE2_RESULTS.md` |
| DFlash2 natural acceptance | about 89 to 90% (89.3% appears in `CAMPAIGN_H_RESULTS.md`, `WILDFIRE2_PROPOSAL_ACCOUNTING.md`) | corrected natural gate set; acceptance fractions are not comparable across the 0.7.0 draft-keep rule change | [M] those documents; rule change in `DFLASH2_UPSTREAM_ANALYSIS.md` |
| four-session FP16 aggregate | 685 tok/s (685.3) | 8K, fp16 KV, speculation off, 1 / 2 / 4 sessions: 302.2 / 461.2 / 685.3 | [M] `docs/CAMPAIGN_H_RESULTS.md` line 162, `WILDFIRE2_REPRO_MATRIX.md` |
| GRIDLOCK collapse | about 312 to 81 tok/s | `--kv nvfp4 --max-context 16384`, concurrent sessions, plateau 80 to 82 at levels 2 to 6 | [M] `docs/GRIDLOCK_TIMING_AUDIT.md`, `GRIDLOCK_SOURCE_ANALYSIS.md` |
| FP16 8K two-session scaling | 296 to 462 tok/s | engine, flags and campaign not in `gridlock-cells.json` | [M, provenance U] mission text; `GRIDLOCK_SOURCE_ANALYSIS.md` section 4 |
| historical optimized prefill | 14,598 tok/s | UP135 (CUDA 13.5), `--prefill 4096`, `--kv fp16`, 32K | [M] `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md`, `WILDFIRE2_PREFILL_AUDIT.md` |
| conservative prefill | 3,400 to 3,800 tok/s | `--prefill 256`, NVFP4 KV, no native FP4 experts (chunk below 1,024) | [M] same; `PREFILL_ARCHITECTURE_COMPARISON.md` section 1 |
| NVFP4 allocation slope | 8,015 B per position incl. MTP; pool about 1.314 million positions | main 7,310 + draft 705 B per position; 10,046 MiB free | [M] `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md`; recomputed in `CONTEXT_MEMORY_MODEL.md` |

The 14,598 and 3,400 to 3,800 figures describe different experiments (KV format, chunk, native FP4) and must not be compared with each other [V, `PREFILL_ARCHITECTURE_COMPARISON.md` section 1].

## 2. Global rules for every window

1. **One change per cell against a matched control.** A cell changes the engine, the toolchain, the KV format, the context, the chunk or the pack, never two (the `WILDFIRE2_PREFILL_AUDIT.md` rule; the confounds are listed in `CANDIDATE_DEPENDENCY_GRAPH.md` section 3).
2. **Identical harness and prompts.** Prompts, ids, seeds, `--greedy` where a gate says so, and the frozen environment of `tools/firstlight/fl_step.py` steps. Prompt ids come from `results/firstlight/ids/` and `results/wildfire/firebreak/workloads/`; none of them may be regenerated between arms.
3. **Accounting.** Every tok/s figure is produced by `tools/wildfire/throughput_accounting.py` (`cell` command on the request log plus the server stdout), reporting its basis (`server_decode_interval` preferred), cohorts (warmup, measured, drain) and the saturation window. Never divide by a constant, never use the client's `decode_tok_s`. `sched_rate` from the patch 0022 events is the independent server-side rate. `tools/wildfire/gridlock_accounting.py` is used for GRIDLOCK levels.
4. **Memory evidence in every cell.** Each cell records `cudaMemGetInfo` or `nvidia-smi` card use before load, after load and at the end, and the engine's own allocation lines, so `CONTEXT_MEMORY_MODEL.md` items 1 to 6 are settled by the first windows.
5. **Order: control before candidate in the same hold (ABBA where an arm is cheap).** The CTRL engine (pin `53aa09a6`) runs the same cell so the comparison is not against numbers from other days.
6. **Report what was run.** A failed or stopped cell is recorded with its stop reason, not repeated until it passes.
7. **No cell is a performance claim until its gate passes**; throughput is never a pass criterion for a correctness gate.

## 3. Stage 0: CPU-only preparation (no window)

| gate | work | pass |
|---|---|---|
| S0-1 | add the `requested=stored` rule to `tools/wildfire/dflash2_repr_check.py` for patch 0020 (open from FEAT-001) | R0D's loaded-representation check passes on a U7 log fixture. **Done (FEAT-002):** `tests/wildfire/test_dflash2_repr_stored.py`, `docs/phoenix/IGNITION_DFLASH2_GATE.md`; the fixture is the patch's golden text [H until the first window]. |
| S0-2 | add a `-cpu-tests` flake output for the 13.5 build, run `ctest -L cpu` and the `pdl_order` audit on it | 117 of 117 plus the PDL audit, as for `basalt-up07-r0d-cpu-tests` |
| S0-3 | build PR candidates compile-only (G1, G2, G3) as new flake outputs; `nix eval` of the six existing drvPaths unchanged | exit 0, store paths and SHA-256 recorded; cpu-tests pass |
| S0-4 | freeze one plan per window with `executor.freeze` and hash it; draft the host authorization request | plan hashes recorded; no authorization implied |
| S0-5 | re-fetch upstream (`git fetch` into `work/upstream/basalt`, `gh api` for #1493, #1624, #1638, #1448, and the three PR heads) | any new head, a new regression on `main`, or a fix lands before the window: choose the fixed commit again by the rule of `UPSTREAM_CORRECTNESS_AUDIT.md`. **State at the end of FEAT-003 (fetched 2026-12-06 after 22:30Z):** `origin/main` is `c12e85b59740e08b3ef54173d49669e72ff1420a`, 15 commits past the baseline, including `7f065b40` (a 0.7.1 changelog; no `v0.7.1` tag exists, the only 0.7 tag is `v0.7.0`). `git diff a8c99e07 c12e85b5` touches nothing under `src/models/qwen4exp`, `include/basalt/models/qwen4exp` or `src/kernels` except one CPU file (`src/kernels/cpu/iq_avx2_rows.inc`); it does touch serve slot-restore and cancelled-slot reuse (`960fd62c`, `c1509cb3`, `9ce39b07`, `57fe74ee`: `src/program/serve/request_restore.cpp`, `prompt_parts.hpp`, `serve/engine/process.py`), converter files and `CMakeLists.txt`. `series.up07-r0d` (0004, 0020 to 0023) applies in order onto `c12e85b5` (checked with `git apply` in a throwaway worktree, removed afterwards; not built). Issues #1493, #1624, #1638, #1448 are still open and #1540 closed; #1494, #1445, #1554 are open, unmerged, heads unchanged. The baseline stays `a8c99e07`; whether to move to `c12e85b5` for the slot-restore fixes is a decision for the coordinator before a window, since it needs a rebuild |
| S0-5a | drift result at 2026-12-07: head `f60662b9`, baseline kept, `v0.7.1` the first alternative, `f60662b9` needs an hc-read numerical comparison first | `UPSTREAM_CORRECTNESS_AUDIT.md` section 9 | record the head again at the window; any change under `src/models/qwen4exp` or a new correctness fix restarts the choice |
| S0-6 | token identity of the serving renderer: the baseline's Qwen4 prompt rendering (segment-by-segment tokenization, `73a2bde7`, `617815d5`) against the checkpoint's `encoding_qwen4.py` and `tokenization_qwen4.py` ids on at least 200 conversations (`docs/QUALIFICATION_PLAN.md` gate Q1), so patch 0002 can be dropped. Also settle that R0 has no `chat_template.jinja` section (FEAT-001 open risk) | every id equal, or 0002 is kept as a patch. **Text-path part CLOSED on CPU (443 of 443 identical on R0 and R0D, `results/phoenix/s0-6/`, `LOCAL_PATCH_COMPATIBILITY.md` section 7); re-run `tools/phoenix/qwen4_token_identity.py` only if the baseline moves.** The `chat_template.jinja` question is closed (the dialect ignores it). Still for the stage-1 server start: one real `/v1/chat/completions` request, whose logged prompt token count must equal the adapter's [U] |
| S0-7 | decide the stop rules of section 7 for the specific authorised window | written into the frozen plan |

## 4. Stage 1: numerical gates against the existing reference data (first window, U7 only)
**IGNITION update.** The executable form of this stage is `IGNITION_STAGE1_PLAN.md` (generated by `tools/phoenix/gen_stage1_plan.py`, plan hash in that file). It adds gates beyond the table below: slot reuse and sequence isolation, prefix-cache restoration, trailing-instruction and end-of-prompt tool-definition retrieval, multi-pass reasoning, GDN state across chunk sizes, the #1540 scratch-overlap ladder at 8K, 16K, 32K and 64K (128K and 256K only after all shorter cells pass), coding-agent task cells (the RATFIRE/FOXFIRE corpus is not present locally, so that cell is blocked) and memory observations. Performance smoke cells follow the numerical cells and are labelled smoke.

Aim: show that the 0.7.0 engine on R0 and R0D reproduces our qualified numerics before any speed question is asked. All prior R0 qualification predates `8d0062af`, so none of it describes the 0.7.0 prefill path [V, FEAT-001].

| gate | cell | pass | on failure |
|---|---|---|---|
| S1-1 load | start U7 on R0 with the FL-01 flags (`--spec 2 --prefill 256 --greedy --kv fp16 --max-new 64`), and on R0D with `--drafter dflash2`; read the engine's loaded-representation line | loads without conversion; section hashes match the headers recorded in `LOCAL_PATCH_COMPATIBILITY.md` | stop; report the loader error |
| S1-2 token identity | greedy ids of U7 against the stored CTRL ids on `results/firstlight/ids/` prompts (`greedy_short`, `multi_turn`, `tool_call`, `json_structured`, ramps 1024 to 8192) | equal ids, or the first divergent position explained and within the F6-style tolerance (`docs/F6_NUMERICAL_CHARACTERIZATION.md`); near-ties are reported with logit margins, not hidden | stop all later stages until classified |
| S1-3 prefill path | the `97c10413` / `8d0062af` interaction: a prompt longer than one chunk, run at chunk 256, 1,024 and 16,384, same ids | ids equal across chunks (chunk boundaries, hyper-connection scratch layout) | stop; this is the correctness risk that selected the baseline |
| S1-4 logit comparison | `tools/wildfire/logits_compare.py` on fixed prompts, U7 against CTRL | agreement within the bound recorded before the run | stop |
| S1-5 MTP exactness | MTP-on against MTP-off at T=0 over at least 100 prompts, including `--spec-corrupt 3` (`docs/QUALIFICATION_PLAN.md` Q6) | token-for-token equal | stop; a state-restore bug |
| S1-6 CUDA 13.5 toolchain | U7-135 against U7 on the S1-2 prompts, ABBA | identical ids on both arms; throughput reported, not gated | do not adopt 13.5 |
| S1-7 memory | `cudaMemGetInfo` after load for U7 at fp16 and NVFP4 KV, at two context lengths | measured free VRAM, slope and fixed part replace the [E] rows of `CONTEXT_MEMORY_MODEL.md` | record; update the model |

## 5. Stage 2: single-agent performance against the references

Run only after stage 1 passes. U7 against CTRL, same flags, one factor per cell.

| cell | change | measured | compared with |
|---|---|---|---|
| S2-1 native decode | none (engine only), 8K, NVFP4 KV, `--spec 0` | decode tok/s, basis `server_decode_interval`, median of at least 7 requests | 312.7 [M] and the CTRL arm |
| S2-2 MTP2 | `--spec 2` | decode tok/s, acceptance, tokens per window | 474.7 [M] and the CTRL arm |
| S2-3 MTP2 at 128K | context | decode tok/s | 427.0 [M] and the CTRL arm |
| S2-4 prefill, chunk | `--prefill 256` against default (16,384 with all experts resident), fp16 KV, 32K | prefill tok/s | 14,598 and 3,400 to 3,800 [M] with the experiment boundary printed next to each |
| S2-5 prefill, KV | NVFP4 against fp16 at the same chunk | prefill tok/s | `PREFILL_ARCHITECTURE_COMPARISON.md` H-B |
| S2-6 DFlash2 | `--drafter dflash2` on R0D, BF16 as stored | tok/s, committed tokens per window, `acc=`, `dl=` | 677 to 863.5 and 89 to 90% [M]; acceptance is not comparable across the rule change, so report tokens per window beside it |
| S2-7 tool call and retrieval | `tools/wildfire/task_eval.py`: tool call, code edit, struct JSON, needle at 32K and 128K (`docs/QUALIFICATION_PLAN.md` Q9) | pass counts per subset, seeds | CTRL arm |

## 6. Stage 3: GRIDLOCK matrix

Aim: separate KV representation from configured context from their interaction (`GRIDLOCK_SOURCE_ANALYSIS.md` H1 to H5). The question is open; the plan does not assume an answer.

Matrix, each cell at 2, 4 and 6 sessions (concurrency via `--max-running`), the same prompt set and the same `throughput_accounting.py` basis:

| axis | values |
|---|---|
| KV | fp16, nvfp4 (int8 as an admitted-format control) |
| `--max-context` | 8,192, 16,384, 32,768, 65,536 |
| engine | U7 first; then G1, G2, G3 one at a time (not stacked) |
| speculation | `--spec 0` and MTP2 (the collapse exists without speculation: `gl-a-s0-up` [V]) |

Order of cells:
1. U7 at {fp16, int8, nvfp4} x {8K, 16K} x {2 sessions}, speculation off: the pair that differs in exactly one factor (KV at fixed context, context at fixed KV). This answers whether the collapse follows the KV format, the context, or both.
2. If NVFP4 still shows the collapse: record the engine's `turns` fact, `slot N's solo windows` warnings, expert-cache shrink lines and the patch 0022 scheduler events, to separate H1 from H2 and H3.
3. G3, then G1, then G2 at the cells where U7 collapses, plus a control cell where it does not (int8 or fp16), so an admission change that harms a working configuration shows up.
4. 4 and 6 sessions and the larger contexts only for configurations that passed the 2-session cell.

Memory feasibility from `CONTEXT_MEMORY_MODEL.md` [C, E]: six sessions of 16K to 64K need 98,304 to 393,216 positions, within the pool for NVFP4 (2.9 GiB at 8,004 B per position for the largest); fp16 at 6 x 64K needs 393,216 x 24,207 B = 8.87 GiB of the 9.81 GiB (10,046 MiB) free before per-session state, so it is marginal and a planner refusal there is informative. Report the planner's slot count if it is below six.

## 7. Stage 4: large pools and six agents at 256K

The memory model says six full 256K contexts of NVFP4 KV with the persistent MTP drafter do not fit on this card: required 12,801.7 MiB against 10,046 MiB free (2,755.7 MiB short, 2.3 to 2.8 GiB across the two methods) [C, E; `CONTEXT_MEMORY_MODEL.md` section 5]. The cells therefore ask what does fit and how the engine refuses:

| cell | question | model's expectation [C] |
|---|---|---|
| S4-1 | measured NVFP4 slope at two positions of one session | 8,004 B per position (page tables removed) against 8,015 [M] |
| S4-2 | 6 x 192K (1,179,648 positions) | within the 1,211,854 to 1,316,091 positions the model gives; expected to fit |
| S4-3 | 6 x 256K (1,572,864 positions) | does not fit; record the engine's refusal or the slot count it chooses; no cell may be forced past a planner refusal |
| S4-4 | DFlash2 in place of MTP at S4-2 | saves about 240.9 MiB at demand 1,572,864 (`dflash2_capacity.py` constants) |
| S4-5 | retrieval at 128K and 256K (needle) on whatever fits | pass counts, per `docs/QUALIFICATION_PLAN.md` Q9 |
| S4-6 | the granule and RoPE open items of `CONTEXT_MEMORY_MODEL.md` section 7 | settled by S4-1 and the alloc breakdown (`tools/wildfire/alloc_breakdown.py`) |

Byte-level levers (an FP8 pooled indexer, a ring drafter) are engine changes outside PHOENIX's current candidates and are not tested here.

## 8. Stop rules, authorization, rollback

**Authorization.** A window needs: a frozen plan hash, an owner-signed scoped authorization keyed by that hash, no running FLIGHTCHECK experiment on the host (PHOENIX does not touch FLIGHTCHECK files, plans or authorization records), and the host free of other GPU users. None exists.

**Stop rules (any one ends the cell and, where stated, the stage):**
1. Any identity or exactness gate fails: stop the stage; do not run performance cells.
2. The engine does not start, aborts, reports a `cudaError`, an Xid, a `cudaErrorIllegalAddress` or a wait-abort record: stop the window; the abort record's reason and ring fields are kept.
3. GPU memory used before load exceeds the guard of `qwen4-window` (1,500 MiB) or the free VRAM at load is below the planned figure by more than 1 GiB: stop; do not shrink the context to make a cell fit.
4. A cell exceeds its `RuntimeMaxSec` or its step timeout.
5. A concurrent cell's aggregate falls below a single stream's rate by the factor recorded in the plan (the GRIDLOCK collapse is a result, not a reason to stop, but the cell ends at its step timeout and is not retried).
6. The window's wall clock reaches its authorized length.
7. Any observation that a prior stage's identity assumption no longer holds.
No retry loops: one attempt per cell; the failure is the result.

**Rollback.** All windows use the host-side guarantees of `docs/DEPLOYMENT_AND_ROLLBACK.md`: `qwen4-window preflight`, `open` (deadman timer armed before production is stopped), the `qwen4-rtx-exp` unit with `RuntimeMaxSec`, the `ExecStopPost` restore hook, `close`, and `restore-prod`. The experiment uses port 18082 and never edits the production unit or the routing layer. The rollback matrix of that document applies unchanged: failure to load restores production at `open` (exit 3); a crash restores via `ExecStopPost`; a lost operator session restores via the deadman; a failed production restart is manual (`journalctl -u inkling2-rtx`, generation 484, `nixos-rebuild switch --rollback`). Drills with the experiment replaced by `sleep` come before the first real window [V, that document's step 4]; their status in this workflow is not run.

**Pack rollback.** R0 and R0D are never modified; PK1 would be a new file. The engine candidate is a separate store path; rolling back means pointing `FOXFIRE_ENGINE_BIN` at the CTRL binary.

## 9. What a pass means

Stage 1 passing means the 0.7.0 engine can replace the control for correctness work on R0/R0D. It says nothing about speed. Stage 2 and 3 results are claims only with their basis, cohort and control arm printed. No document in PHOENIX claims performance, and this plan creates none.

Sibling documents: `CANDIDATE_DEPENDENCY_GRAPH.md`, `CONTEXT_MEMORY_MODEL.md`, `CUDA135_SM120_AUDIT.md`, `GRIDLOCK_SOURCE_ANALYSIS.md`, `PREFILL_ARCHITECTURE_COMPARISON.md`, `DFLASH2_UPSTREAM_ANALYSIS.md`, `PHOENIX_EXECUTIVE_SUMMARY.md`, `../DEPLOYMENT_AND_ROLLBACK.md`, `../QUALIFICATION_PLAN.md`.
## Test evidence: the pytest failures of the FEAT runs (closed)
Tags as in the other documents. Evidence: `results/phoenix/pytest-data.txt`. In the worktree without the gitignored data, `pytest` gives 37 failed, 1632 passed, 55 skipped and 3 collection errors [V]. The same 37 + 3 ids fail on clean HEAD `484c1a0` without data (subset run of the 13 files), and `tests/`, `tools/` and `pytest.ini` are byte-identical between the branch and `484c1a0` before this closure, so the branch causes none of them [V]. With the data read through temporary symlinks to the main checkout (`recon/raw`, `results/*/raw`, `work`, `third_party`), the same suite gives **1782 passed, 3 skipped, 0 failed** [V]. The missing data, by group: `recon/raw` (checkpoint index and config, `hdr_radix.json`, quantizer sources), the raw run directories of campaigns G, H and WILDFIRE II under `results/`, `work/models/radixark-nvfp4` and `work/packs/*.basalt` (tokenizer and encoder inputs for the spec workloads and campaign preflights), and `third_party/basalt/tools`. The FEAT wording "pytest passes" should read: "pytest passes with the gitignored data present; 37 tests and 3 modules need it". A run in the shared main checkout showed one failure (`test_campaign_f`, passes alone and in the full run with data), probably a port clash with other agents' concurrent pytest runs [H].

