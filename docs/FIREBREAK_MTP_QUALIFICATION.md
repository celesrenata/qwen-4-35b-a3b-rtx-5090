# FIREBREAK Workstream 2: MTP production-candidate qualification, HAWKEYE, Four Over Six

Answers items 6, 7 and 8 of the FIREBREAK required return (directive sections 3 to 6) and the Workstream 2 part of item 9. CPU only: no GPU was used, no engine was started, nothing
was promoted. This workstream does not depend on the DFlash2 recovery (Workstream 1): every cell below uses the upstream MTP engine UP, and UPDIAG for the `k_mid` pair.

**The MTP candidate is not promoted by anything here. Promotion into production needs explicit owner approval**, which has not been requested and is not implied by any number in this
document or in the gates it prepares.

Evidence classes used, and kept apart: **source-derived** eligibility, **compiled** availability, **engine-log claim**, **runtime dispatch**, **measured** correctness and **qualified**
performance. Every statement below names its class. All qualification numbers are still to be measured; the only measured numbers cited are Campaign Q v2's
(`docs/OVERDRIVE_CAMPAIGN_Q2_RESULTS.md`).

## 1. What is established and what is not (Campaign Q v2, measured)

| item | value | note |
|---|---|---|
| MTP reference, 8K coding prompt, generate | 376.8 tok/s (R0D pack), 375.8 (R0) | acceptance 114/146 (0.781), 1.80 tokens per round |
| 8K server request with prompt lookup | 703 to 864 tok/s, 98 to 100 % acceptance | **copy-heavy**: its continuation is recoverable from the prompt. A retrieval and copy number, not a general coding rate |
| committed tokens per GPU ms, mixed copy-heavy workload | spec 0: 0.300; depth 2: 0.546; depth 4: 0.561; depth 8: 0.587 | 1.82x, 1.87x, 1.96x; the depth 4 and 8 gain over depth 2 is 3 to 8 % |
| verify cost by width | 1: 3.1 ms; 4: 4.2 to 4.4; 8: 6.19 | shallow to width 4, doubling by 8 |
| six-session and reused-slot (PR 1349) isolation | pass | 185 of 190 windows were width 1: **isolation, not concurrent speculative throughput** |
| token-20 divergence | three-way near tie, no corruption | not a reason to reopen kernel optimization |

Open (directive section 3, kept as limited items): within-engine speculation-on versus speculation-off token differences; maximum teacher-forced |dNLL| above the 0.05-nat noise line;
the decode-only fused GDN mid-layer `mkmid_a3b::k_mid` was not exercised by the teacher-forced ablation. Task-level quality is unmeasured. A non-copy-heavy long-context speculation
workload did not exist before this workstream.

## 2. Held-out workloads (deliverable a; item 6)

`tools/wildfire/gen_spec_workloads.py` writes `results/wildfire/firebreak/workloads/` (index `workloads.json`, one `<class>-<context>-<k>.json` per item, `.ids` for contexts up to 32K).
Same encoder path as `prepare_prompts_v2.py` (the checkpoint's `encoding_qwen4.py` plus the pack tokenizer). The prompts are held out from `prompts_v2`: a different vocabulary, system
prompts and block templates, seeds in the namespace `firebreak-heldout-v1`; `tests/wildfire/test_spec_workloads.py` asserts that no prompt-ids hash and no 16-token run (outside the chat
template's own framing) is shared with `results/wildfire/prompts_v2.json` and `results/wildfire/ids/`.

Each item carries its **actual** prompt token count (within 3 % of `context - 512`, asserted), `max_new`, the recipe that rebuilds its messages (`gen_spec_workloads.messages_for`, with a
SHA-256 so a changed generator is detected), a deterministic reference completion, and a **pre-run recoverability** score: the fraction of the reference completion's tokens that sit
inside a 4-gram (and an 8-gram) that also occurs in the prompt ids. A 4-gram counts only when it holds a token with a letter: digits are single tokens, and a 4-gram of digits and spaces
occurs by chance in a long prompt, which read as copying and grew with the context (found while building the reasoning class). The 8-gram needs no such filter.
The pre-run score is an estimate from a reference text. The real completions are measured the same way by `spec_report.py` after a run, and a novel-class request that measures
at 0.5 or more is moved to the copy-like table (section 3).

Classification gates asserted by test: novel classes at most 0.30 (4-gram), `repo_copy` at least 0.80. `repo_copy` is the only copy-heavy class.

<!-- BEGIN GENERATED: workload-table -->
| class | group | context | requests | prompt tokens | max new | reference tokens | pre-run recoverability (4-gram) | 8-gram | scheduled |
|---|---|---|---|---|---|---|---|---|---|
| novel_code | novel | 8K | 2 | 7668 to 7680 | 512 | 356 to 447 | 0.14 to 0.21 | 0.03 to 0.08 | yes |
| novel_code | novel | 32K | 1 | 32233 | 512 | 447 | 0.22 | 0.08 | yes |
| novel_code | novel | 128K | 1 | 130559 | 512 | 447 | 0.22 | 0.08 | yes |
| novel_code | novel | 256K | 1 | 261612 | 512 | 447 | 0.22 | 0.08 | no (generated only) |
| multi_file_edit | novel | 8K | 2 | 7667 to 7675 | 384 | 353 to 356 | 0.25 to 0.26 | 0.08 | yes |
| multi_file_edit | novel | 32K | 1 | 32244 | 384 | 353 | 0.25 | 0.08 | yes |
| multi_file_edit | novel | 128K | 1 | 130540 | 384 | 353 | 0.25 | 0.08 | yes |
| debugging | novel | 8K | 2 | 7661 to 7680 | 384 | 139 to 219 | 0.06 to 0.09 | 0.06 to 0.08 | yes |
| debugging | novel | 32K | 1 | 32238 | 384 | 219 | 0.09 | 0.08 | yes |
| debugging | novel | 128K | 1 | 130528 | 384 | 219 | 0.09 | 0.08 | yes |
| tool_selection | novel | 8K | 2 | 7668 to 7678 | 128 | 50 to 69 | 0.10 to 0.14 | 0.00 | yes |
| tool_selection | novel | 32K | 1 | 32254 | 128 | 50 | 0.10 | 0.00 | yes |
| tool_selection | novel | 128K | 1 | 130560 | 128 | 50 | 0.10 | 0.00 | yes |
| structured_json | novel | 8K | 2 | 7673 to 7680 | 512 | 399 to 409 | 0.02 | 0.00 | yes |
| structured_json | novel | 32K | 1 | 32241 | 512 | 451 | 0.02 | 0.00 | yes |
| structured_json | novel | 128K | 1 | 130543 | 512 | 475 | 0.02 | 0.00 | yes |
| reasoning | novel | 8K | 2 | 7667 to 7679 | 384 | 362 to 367 | 0.04 | 0.00 | yes |
| reasoning | novel | 32K | 1 | 32245 | 384 | 368 | 0.04 | 0.00 | yes |
| reasoning | novel | 128K | 1 | 130552 | 384 | 368 | 0.04 | 0.00 | yes |
| repo_copy | copy-heavy | 8K | 2 | 7667 | 512 | 400 to 415 | 0.96 to 0.97 | 0.99 | yes |
| repo_copy | copy-heavy | 32K | 1 | 32246 | 512 | 413 | 0.96 | 0.99 | yes |
| repo_copy | copy-heavy | 128K | 1 | 130535 | 512 | 430 | 0.95 | 0.99 | yes |
| repo_copy | copy-heavy | 256K | 1 | 261632 | 512 | 422 | 0.95 | 0.99 | no (generated only) |
<!-- END GENERATED: workload-table -->

Notes. 256K is generated for `novel_code` and `repo_copy` and **not scheduled**: `baseline_harness.precheck` refuses a context that was not demonstrated at a smaller one, and the 128K
cell (F-05c) supplies the calibration peak (`tools/quantize/kv_alloc.py` says 256K fits). Ids files are committed up to 32K; the 128K and 256K prompts are rebuilt from the recipe and
checked against the recorded hashes (total size of the directory: 1.5 MB). The reference completions are authored text, not model output; they define the classes before any run.
The multi-file edit class asks for new functions across three files (not a rename), and tells the model not to write type hints: a rename edit copies most of its output from the prompt
(a first version measured 0.70), and the class gate is about what a request asks for, so the request was made a genuine addition rather than the reference being edited to pass.

### Comparison arms and reporting

Arms (the `--arm` names of `spec_bench_client.py` and `spec_report.py`): `s0` (no speculation: `--serve --spec 0`; generate mode refuses `--spec < 2`), `mtp2`, `mtp4`, `mtp8`,
`mtp2-nolookup` and `mtp8-nolookup` (prompt lookup disabled with `--suffix-draft 0`; the others have it on), and `dflash2-*` arms **only after correctness recovery** (Workstream 1; none is
defined here). Server concurrency is `--max-running`, never `--batch`. Every engine command passes `tools/wildfire/cli_conformance.py` (asserted in `tests/wildfire/test_f_cells.py`).

`spec_bench_client.py` records per request the server's `usage` prompt and completion tokens (a request without usage is `counts_valid: false`, never estimated), TTFT, decode tok/s from
the first to the last content event, finish reason, the completion text, and the matched `DONE` line (engine decode ms, drafts offered and accepted, windows).
`spec_report.py` reports per request first, then:

* **general coding score** = for each arm, the mean over the novel classes of each class's median decode tok/s. A class counts once however many requests it has, and a median ignores
  one extreme request. Copy-heavy requests never enter it. `tests/wildfire/test_spec_report.py` shows that a request made ten times faster leaves the score unchanged.
* the copy-heavy and copy-like requests in a **separate table**, with their own median and ratio to `s0`;
* invalid requests (no usage, an error, a prompt-token count more than 3 % from the workload's) listed and excluded from every aggregate;
* a per-class depth table in `depth_policy.json`: the arm with the highest median among arms that completed every request of the class, and the margin over the runner-up. It is
  advisory; nothing applies it, which is the **workload-dependent speculation depth** item: a depth policy is a measurement result that the owner adopts or not.

## 3. Sustained six-agent continuous batching (deliverable b)

The Q v2 six-session run proved isolation (185 of 190 windows at width 1). `tools/wildfire/agent_load.py` is the performance workload: six agent threads, each looping over its own seeded
request sequence (70 % the graded `task_eval.py` tasks at 8K context, 30 % the two `novel_code-8K` workloads; seeded think time 0.2 to 1.0 s), against a server started with
`--max-running 6`, for 30 s warmup, 240 s measured, 30 s drain, streaming. Requests overlap for the whole window. It reports per-agent tok/s, aggregate tok/s, the Jain fairness index of the
per-agent rates (1.0 equal, 1/6 when one agent takes everything), TTFT P50/P95/P99, request latency P95/P99, inter-token gap P95/P99, **validated tasks per GPU-hour** (tasks passing the
`task_eval` checkers, over the harness wall time including warmup and drain, so it is conservative), and the fraction of verify windows wider than 1 from `--draft-log`. A speculative arm
below 25 % wide windows is marked `not_speculative_concurrency`: it measured batching, not concurrent speculation. Tokens of a request are attributed to the measured window by the share
of its content events inside it. Tested on canned records and a chat stub (`tests/wildfire/test_agent_load.py`, `chat_stub.py`); never run against an engine.

## 4. Task-quality subset (deliverable c)

`results/wildfire/firebreak/f07-task-subset.json`: every graded task of `task_eval.py` (14: 3 structured, 3 tool_call, 4 coding, 4 retrieval). **The plan called for 24 tasks
(6 of each kind); only 14 exist**, and the plan said to assert that the ids exist, so the subset is all of them and the shortfall is recorded in the file. It is a small sample: a pass-rate
difference of one task is not a finding, one run per arm does not estimate run-to-run variation, and a larger set needs new graded tasks, which this workstream did not add.
Arms (gate F-07b): `s0` and `mtp2` with fp16 KV, and `mtp2` with `--kv nvfp4`, so native NVFP4 KV has its own task-quality check. Token identity between arms is diagnostic only.

## 5. MTP qualification progress (item 7)

| item | prepared | evidence class today | what remains (gate) |
|---|---|---|---|
| task quality | 14-task subset, three arms; `task_eval.py run` through a child server | none measured; checkers are tested on canned outputs | F-07b |
| six-agent sustained throughput | `agent_load.py` and cells for `s0`, `mtp2`, `mtp4` | none; the Q v2 isolation pass is a different property | F-06 |
| non-copy-heavy speculation | seven classes at 8K, 32K, 128K, arms above, `spec_report.py` | none measured; the 703 to 864 tok/s number stays classed as copy-heavy | F-05a, F-05b, F-05c |
| native NVFP4 KV | `--kv nvfp4` in F-05c (128K) and F-06, and the F-07b task arm; allocation formulas read and checked (`docs/HAWKEYE_ALLOCATION.md`, `tools/wildfire/alloc_breakdown.py`) | allocation: source-derived, byte counts measured in Campaign O; quality and speed: none | F-05c, F-06, F-07b; `q-06` (component report) stays a Campaign Q reserve plan |
| Four Over Six integration | independent K-only, V-only and combined writers exist (patch 0010, section 7); byte-layout tests added | source-derived plus CPU-compiled header test; no GPU result | `q-07` stays the reserve plan; no new F6 plan in Campaign F (F-01..F-07 exclude it) |
| upstream CUDA 13.5 comparison | engine UP135 compiled and staged by earlier work | compiled; no run | `q-05` (decode 8K and prefill 32K, A/B/B/A) stays a Campaign Q reserve plan |
| adaptive prefill chunk selection | `--prefill auto` and `auto:N` exist in the engine's flag grammar (`cli_conformance.py`); `q-05b` has the quality, latency and allocation cells | none measured | `q-05b` stays a reserve plan; not folded into F because the chunk size changes prefill numerics and needs its own quality verdict |
| workload-dependent speculation depth | `depth_policy.json` from F-05 | none | owner decision after F-05 |
| `k_mid` decode-path comparison | section 6 | source-derived eligibility only | F-07a |

None of the "remaining" gates has been authorized or run. Reserve plans are in `docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md`.

## 6. Decode-path comparison for `mkmid_a3b::k_mid` and the limited verification items (deliverable e)

**Source-derived eligibility.** `decode/verify/record_layer.cpp:165` sets `mid_ok` when `dec_hc`, `read_q8`, not `prof_on_`, not `batch_rec_`, no GDN split, `n <= mid_max_t_`
(n = 1 for a logits-only window), `dec_gdnf_mode() != 0`, `dense_tc_mask() & 4`, native weights of supported types, and `mid_chain_supported(ma)` (for `n_embd == 2048`,
`mid_chain_supported_a3b`). `--diag-logits` makes the generate adapter run one-row, no-drafting windows (`adapter.cpp:73,140-187,253-350`), so the width-1 decode kernel is the one that
runs, **if** the runtime conditions listed above hold. `docs/NCU_REDESIGN.md` records that `k_mid` is a graph-capture path (the eager path never launches it), so whether the logits-only
generate path reaches it is a runtime fact. Source reading cannot settle it, and the kernel is documented as bitwise equal to what it replaces, so equal logits with the path on and off
would prove nothing by themselves.

**Prepared comparison (F-07a).** UPDIAG (patch 0011, `BASALT_QWEN4_DIAG_DISABLE=mid`, otherwise dispatches as UP; compiled, never run) in generate mode with `--diag-logits`, once with the
switch unset and once with `mid`, both under nsys on the `novel_code-8K-0` prompt, 64 tokens. `tools/wildfire/logits_compare.py compare` reads the two float32 files row by row up to the first
row whose chosen token differs and reports, per row, the NLL of the common token, |dNLL|, KL(A||B) over the vocabulary, max |d logit| and top-1 agreement, with a verdict from the existing lines
(below 0.05 nats noise, below 1.0 suspect, otherwise corruption); at a divergence it reports both top-2 margins and whether it is a near tie. `logits_compare.py dispatch` counts launches of
`mkmid_a3b::k_mid` in each nsys export: the verdict is valid only when the "on" run shows launches and the "off" run shows none. If the logits-only mode does not reach `k_mid`, the cell
declares its replacement: a `--spec 2` free-running pair compared on committed ids. This asks for task-level correctness and target-distribution fidelity, not bitwise equality across valid
floating-point implementations, and does not reopen kernel optimization.

**Teacher-forced speculation fidelity (F-07a).** UP verify windows 1, 4 and 8 on `novel_code-8K-0` with its forced reference completion (`novel_code-8K-0.forced.ids`: the prompt ids plus
128 reference tokens; the text is authored, not the model's own output), through `serve_stdin.py` (`--require-done`, `--require-file`), compared with
`agreement_parse.forced_score_compare` against the same engine's window-1 rows. This re-measures the Q v2 maximum |dNLL| above the noise line on non-copy text.

## 7. Four Over Six readiness (deliverable g; item 8)

Patch 0010 (`patches/basalt/0010-qwen4exp-four-over-six-kv-writer.patch`, flake output `basalt-upstream-f6`, engine UPF6) already provides the independent writers: `BASALT_QWEN4_KV_F6` =
`off`, `k`, `v` or `kv`, unset dispatching as UP. The existing tests covered the mask semantics and dequantized values. Added (`tests/quantize/test_f6_contract.py`), at the level of the
**stored bytes**: the K-only variant leaves the V bytes equal to `off`, the V-only variant leaves the K bytes equal to `off`, `kv` equals the union of the two, each selected side does
change (so a no-op variant cannot pass), the packed layout is identical in all four modes (144 bytes per head vector: 128 code bytes then 16 E4M3 scale bytes; no NaN scale encodings), the
writers differ only in the scale choice (decoded values stay on the E2M1 x E4M3 grid, so the reader is unchanged), and the patch touches only KV writer files, **no target-weight code**.
Evidence class: source-derived reference and CPU test. No new F6 GPU plan is added to Campaign F; `q-07-four-over-six-numerical-v2` stays the reserve plan.

## 8. HAWKEYE (deliverable f; item 8)

`docs/HAWKEYE_INDEXER_INVENTORY.md` and `results/wildfire/firebreak/hawkeye-inventory.json`: every writer, reader, snapshot, restoration path, serialization layout, allocation and test
site of the indexer key cache in both source trees, from `tools/wildfire/hawkeye_inventory.py`, with a checklist of the places a storage-format change must touch and the list of what a
main-writer-only change would leave incompatible (scoring kernels, the pair snapshot and state copy, the conversation snapshot image, the store's blob kind 4 and file format, the spare-row
rebuild on restore, sizing and the allocation model, tests). **No storage-format change was made.**

## 9. Gate cells (F-05, F-06, F-07)

`tools/wildfire/gen_f_cells.py` writes `results/wildfire/firebreak/f-cells.json` (26 cells in the `o2_cells.py` schema, validated; 9 plans each within the 2,430 s window admission once split by
arm group). F-01..F-04 (DFlash2 diagnosis) are defined by the Campaign F generation step, which also assigns windows and freezes identities. Each gate is a separate identity; none is
authorized here. `tests/wildfire/test_f_cells.py` checks, among others, that no cell uses UPDF or a DFlash2 flag, that every engine command passes the CLI conformance gate, that `--spec 0`
cells carry no drafter, that concurrency is `--max-running`, that copy-heavy and novel classes are aggregated separately, and that `tools/wildfire/campaign.py`,
`tools/deploy/qwen4-campaign.sh` and `tools/deploy/qwen4-window.sh` are unchanged since commit 25d361b.

## 10. New engine binary: none

This workstream adds no flake output, no patch and no binary, so there is no new store path, SHA-256, SASS evidence or NAR verification to record, and the existing drvPaths are untouched.
Everything runs on engines already identified in `results/wildfire/overdrive2/identities.json` (UP, UPDIAG). gremlin-1 was not used; nothing was run on any GPU.

## 11. Limits

* No measurement: the workloads, tools and cells are tested on stubs and canned data. Engine behavior is described only from sources and Campaign Q v2.
* Reference completions and their recoverability are estimates; the report measures the real ones.
* The prefill (1000 tok/s) and decode (50 tok/s) rates in the cell time model are the plan's assumptions, not measurements; est_s is half of worst_s.
* The pack tokenizer and the checkpoint encoder define the context labels; the server's own chat template may count differently, which is why every request's actual `usage.prompt_tokens` is recorded and a gap above 3 % invalidates the request.
* The 14-task quality subset is small (section 4).
* The inventory is by symbol; a path that reached the buffers by raw offset without a listed name would be missed (section 6 of the inventory).
