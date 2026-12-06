# Campaign H (ch-w1-r1): trace and concurrency analysis

Offline, CPU only, on the pulled evidence (`raw/`, 589 files, hashes verified). Raw sqlite files were never opened in place: the repo's parallel analyzer (`gridlock_trace.py`, `gridlock_critical_path.py`, 16 workers) made index copies under `/tmp/gridlock-index`. The SHA-256 of both raw sqlite files is unchanged after analysis. Tables are in `tables/`, produced by `analyze_traces.py` (this directory).

## 0. Read this first: what the evidence can and cannot support

1. **Only one trace cell per arm exists, at concurrency 1.** `h04-trace-s0-l1` and `h05-trace-mtp2-l1` are the only profiled cells. The concurrency 2 and 4 trace cells, the node-level (kernel enumeration) cells, the L2/L4 unprofiled controls and the label steps never ran, because H-04 and H-05 stopped at the first failed command. The 1-to-2 session GPU timeline, which the re-freeze prioritized, was not captured.
2. **Both trace cells failed (rc 1).** nsys was started with `--delay=32 --duration=10`. Requests 1 to 9 (s0) and 1 to 10 (mtp2) completed. The next request got `ConnectionResetError` at client t = 42.8 s (s0) and 41.7 s (mtp2), and the remaining two requests got `ConnectionRefused`. I infer that nsys ended the profiled server at the end of its 10 s window (32 + 10 = 42 s). That is an inference from timing. `server.stdout` shows `[server] stopped`.
3. **The repo's mechanical label for those two trace cells is `quantitative`/`qualified`** (clean shutdown, profiled/unprofiled rate ratio 0.969 for s0 and 0.957 for mtp2, both at or above 0.80). I override it to **`diagnostic_only`**: the cell failed, three requests errored, the plan aborted, and the ratio compares whole-run rates of 9 or 10 completed bursts. Both labels are in `labels-recomputed.json` (`gate_label` and `label`). No trace-derived number below is a qualified performance result.
4. **The traces have no kernel-level data.** They were taken with `--cuda-graph-trace=graph`. Each trace holds 6 kernel rows (two `region_copy_kernel` instantiations, the per-request checkpoint copy) and about 2,800 graph launches. The repo analyzers read the kernel table only. Their output is empty or "unknown" for these inputs (GPU busy 1 ms, target path unknown) and must not be read as a finding (`trace-json/*`). I computed the GPU timeline from the `CUPTI_ACTIVITY_KIND_GRAPH_TRACE`, `RUNTIME` and `SYNCHRONIZATION` tables instead. Clock alignment: trace ns = event `t_ns` minus `TARGET_INFO_SESSION_START_TIME.systemClockNs`. It is validated by the count of scheduler iterations inside the trace window (1,383 for s0, 936 for mtp2), which equals the count of launches of the main per-iteration graph.
5. **The `aggregate_tok_s_in_saturation_window` figure from `agent_load.py` reads about 2x high** (the tool documents that client event spacing reads about 2x high). For example, level 1 shows 605 tok/s against a server rate of 297 tok/s. I use it only as a ratio between levels and give an independent check from scheduler events (section 2).

## 1. Per-plan execution and evidence status

Source: `campaign-result.json`, the executor `result.json` files and per-cell logs. Plan durations total 1,065 s, against the 11,200 s ceiling. Plans did not retry or continue past their first failed command (as authorized: no retries needing more windows).

| Plan | Controller status | Duration s | What ran | What did not run / what is wrong | Evidence status for trace questions |
|---|---|---:|---|---|---|
| H-01 instrumentation | evidence_complete | 78.4 | off, host-events, expert-counter arms (MTP2), verdict | none | Verdict: host arm passes all checks (tokens equal, proposals equal, window widths equal, 465.275 vs 465.475 decode tok/s, ratio 1.0004). Expert arm passes (ratio 0.9728, perturbing, token ids only). `instrumented_throughput_qualified = true`. Only the MTP2 arm was checked; the s0 arm of H-04/H-08 inherits the verdict without its own control. |
| H-02 natural DFlash2 | **failed** (rc 1) | 85.6 | generation, provenance, repr check | `reconcile` check failed: committed 1076 − delivered 1082 = −6, outside the allowed 0..28 | Not a trace plan. Acceptance 849/940 (0.903), 227 windows. The reconciliation arithmetic is unresolved. |
| H-03 first draft + VRAM | evidence_complete | 80.5 | capture, provenance, repr (pass), VRAM check (pass) | none | Not a trace plan. VRAM: baseline 991 MiB, peak used 22,779 MiB of 32,607, minimum free 9,828 MiB, steady free 9,872 MiB. |
| H-04 s0 concurrency | **failed** (rc 1) | 227.9 | conc expert, conc host, conc off (L1,2,4), ctl L1, trace L1 | trace L1 rc 1 (section 0). **Not run:** node L1, ctl+trace+node L2, ctl+trace L4, labels | Throughput at L1/2/4: yes. Expert statistics: yes. GPU trace: L1 only, diagnostic_only. |
| H-05 MTP2 concurrency | **failed** (rc 1) | 221.8 | same five cells | trace L1 rc 1. **Not run:** node L1, ctl+trace+node L2, ctl+trace+node L4, labels | Same as H-04. At L4 the host and expert cells have decode overlap below 0.80 (0.69 and 0.36). |
| H-06 8K | evidence_complete | 124.3 | fp16 MTP2, nvfp4 s0, nvfp4 MTP2 | none | Out of scope for this document. |
| H-07 128K | evidence_complete | 158.6 | nvfp4 MTP2 | none | Out of scope for this document. |
| H-08 six sessions | evidence_complete | 88.1 | s0 host L6, MTP2 host L6, compare | compare is `inconclusive` for both arms by construction: its reference cells (ctl L2/L4) do not exist | L6 throughput: 3 bursts per arm, 2 with overlap at or above 0.80. |

## 2. Concurrency throughput at 1, 2, 4 and 6 sessions

Table: `tables/throughput_by_level.csv`. Values are medians over bursts of the saturation-window aggregate (512 tokens per session, one prompt per session index). Labels: `off` = no instrumentation (qualified by rule); `host` = scheduler events on (qualified by rule, because H-01 passed); `expert` and `trace` = diagnostic_only.

Primary series (the uninstrumented `off` cells at L1, L2 and L4, 2 repeats, 2 bursts each with overlap at or above 0.86; L6 from the H-08 host-event cell, 3 bursts, 2 with overlap at or above 0.80, minimum overlap 0.78):

| Sessions | s0 aggregate | vs L1 | MTP2 aggregate | vs L1 | MTP2 / s0 | s0 per-request tok/s (server p50) | MTP2 per-request tok/s (server p50) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 605 | 1.00 | 746 | 1.00 | 1.23 | 297 | 378 |
| 2 | 980 | 1.62 | 1,012 | 1.36 | 1.03 | 302 | 387 |
| 4 | 1,483 | 2.45 | 1,625 | 2.18 | 1.10 | 262 | 314 |
| 6 | 1,901 | 3.14 | 1,890 | 2.54 | 0.99 | 122 | 137 |

Notes and uncertainty:

- Absolute values are the biased window aggregate (section 0, item 5). Ratios are the usable part. Independent check from scheduler events for s0 (serviced sessions per iteration divided by median iteration time, ignoring the gaps between iterations): 313, 501, 741 and 906 tok/s at 1, 2, 4 and 6 sessions. That gives 1.60x, 2.37x and 2.90x against the window ratios of 1.62x, 2.45x and 3.14x. The two methods agree at L2 and L4 and differ by 8% at L6. I did not derive the same check for MTP2, because the events do not record tokens kept per iteration.
- The L6 cell is a host-event cell compared against `off` cells at L1 to L4. That mixes instrumentation arms. H-01 bounds the host-event effect at about 0% only for MTP2 at L1.
- Counts are small: one burst per level in the host and expert cells, two in the `off` cells. The per-request p50 at L2 for s0 is 302 (off), 256 (host) and 249 (expert), so the spread between cells is larger than any L1-to-L2 per-request effect. I do not claim per-session retention at L2 from this.
- MTP2 is ahead of s0 by 23% at L1 and by 3% to 10% at L2 and L4. At L6 the two are equal within noise. This is a diagnostic reading; the sign agrees across `off`, host and expert cells at L1 and L2 only.
- **Post-hoc H-08 comparison** (`h08_posthoc_comparison.json`; the frozen criterion could not be evaluated). Using the `off` cells as the reference with the frozen thresholds: s0 gives R = agg(6)/agg(4) = 1.28 (at or above 1.25, "six sessions still scale", `plateau_contradicted_scaling`); MTP2 gives R = 1.17 (inconclusive; also agg(4)/agg(2) = 1.61, so there was no plateau at 4 to confirm). Using the host cells as the reference, both arms are `inconclusive` (one burst per level; MTP2 L4 has none with overlap at or above 0.80). Label: diagnostic_only. Reading: there is no evidence of a throughput plateau at 4 sessions in this data. Confidence: medium for s0, low for MTP2.
- Packing: at 2 or more active sessions the scheduler used one target invocation per iteration for all sessions (`target_calls_mean` 1.0; batch path in 97.6% to 99.3% of iterations at 2, 4 and 6 sessions). This is packed verification, not serialized per-session passes. Confidence: high (event log, hundreds to thousands of iterations per level). Packed rows per iteration: s0 1.0, 1.95, 3.53, 4.76 at 1, 2, 4, 6 sessions; MTP2 2.32, 3.46, 3.72 (L4 shows a low-overlap burst) and 4.77.
- Iteration cost, s0 (median, host cells): 3.19, 3.89, 4.77 and 5.25 ms at 1, 2, 4 and 6 sessions. The marginal cost per additional packed row is about 0.74 ms (L1 to L2), 0.55 ms (L2 to L4) and 0.40 ms (L4 to L6), on top of a fixed cost of about 2.5 ms. The fixed per-iteration cost is why aggregate throughput scales sub-linearly but keeps scaling. MTP2: 3.63, 4.42, 4.74, 5.26 ms.
- The first iteration at 2 sessions captures a batch graph (`graph_mode` "capture": 4 to 6 times per cell), costing at most a few ms (`scheduler_sync_sites.csv`), small against bursts of about 1.9 s.

## 3. Expert union, occupancy, overlap and weight reuse

Source: expert-counter arms (perturbing; token ids and counters only, never throughput), `tables/expert_stats_by_geometry.csv`. Weight geometry: 40 layers, top-8 of 256 experts, 1.77 MB per expert blob, all 10,240 expert slots resident in VRAM. "Reuse fraction" is bytes avoided by repeated experts divided by the bytes that would be read with no sharing. Means over iterations (n shown). The counters exist only for s0 at 1, 2, 4 sessions and MTP2 at 1, 2, 4 sessions; none for 6 sessions.

| Case | n iterations | Entries per layer | Union per layer | Union / entries | Occupancy (tokens per used expert) | Reuse fraction | Unique weight bytes per iteration | Per row |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| s0, 1 session (1 row) | 1,006 | 8 | 8.0 | 1.00 | 1.00 | 0 | 0.566 GB | 0.566 GB |
| s0, 2 sessions | 598 | 16 | 14.17 | 0.886 | 1.13 | 0.114 | 1.003 GB | 0.501 GB |
| s0, 4 sessions | 426 | 32 | 23.12 | 0.723 | 1.40 | 0.277 | 1.637 GB | 0.409 GB |
| MTP2, 1 session, 2 rows (within-session) | 337 solo + 78 batch | 16 | 12.30 | 0.769 | 1.31 | 0.231 | 0.870 GB | 0.435 GB |
| MTP2, 1 session, 4 rows | 48 + 58 | 32 | 19.5 | 0.61 | 1.65 | 0.35 | 1.4 GB | 0.35 GB |
| MTP2, 2 sessions, 4 rows | 155 | 32 | 21.48 | 0.671 | 1.50 | 0.329 | 1.52 GB | 0.380 GB |
| MTP2, 4 sessions, 6 rows | 240 | 48 | 29.19 | 0.608 | 1.65 | 0.392 | 2.07 GB | 0.344 GB |

(MTP2 rows beyond these are in the CSV; the `overlap_mean` and `shared_mean` columns are the repo's cross-session counters, blank for single-sequence geometries.)

Findings:

- **Cross-session expert overlap is low.** Two independent s0 sessions share a mean 1.83 of 8 experts per layer (overlap fraction 0.229); four sessions use 72% of the entries as distinct experts. Reuse saves 11% of expert-weight bytes at 2 sessions and 28% at 4. Total union per layer stays at or below 12% of the 256 experts (MTP2 at 4 sessions, 6 rows: 29.2 of 256 = 11.4%).
- **Rows within one session overlap more than rows across sessions.** At 2 packed rows, one MTP2 session reuses 23% of bytes; two s0 sessions reuse 11%. This is consistent with verify rows of the same prompt routing similarly. Confidence: medium (different workloads in the two cells; large n for both).
- **Estimated memory traffic is a fraction of nominal bandwidth.** Unique expert bytes per iteration over median iteration time gives 0.566 GB / 3.2 ms = 177 GB/s at 1 session, 1.003 GB / 3.9 ms = 258 GB/s at 2, 1.637 GB / 4.8 ms = 343 GB/s at 4. That is about 10% to 19% of a nominal 1.79 TB/s RTX 5090 peak (spec figure, not measured here). The head, attention, KV and activation traffic are not included. Reading: expert-weight streaming is unlikely to be the bound at these geometries, so byte savings from more reuse would not translate one-for-one into time. Confidence: low to medium; no kernel timing exists to confirm.
- **Device-planned MoE under full residency is not exercised.** The engine log states `the device-planned MoE tail is off: every expert is resident`, and every `kpath` event and expert event has `device_planned_tail=false`, `dm_rows=0`, `dm=false`. The "token graph hit path" (`10240 resident experts, decided on the device`) is what ran. Whether the device-planned tail would help at full residency cannot be answered here. Confidence in the observation: high.

## 4. Integer-dot versus Tensor Core dispatch

**No dispatch evidence exists in this campaign's traces.** The kernel tables contain only the checkpoint `region_copy_kernel`. The scheduler `kpath` events carry no kernel-family field. The engine log says `experts NVFP4/NVFP4 ... decode device-planned tail + grouped kernels, prefill MMQ, CPU tier dot`. That identifies the prefill path as MMQ (an integer-MMA family) and says nothing about which instruction class the decode grouped kernels use. The node-level cells that would have enumerated kernels (`h04-node-*`, `h05-node-*`) did not run. The question stays open. It can be answered offline only by classifying the compiled binary's SASS (planned for a later step), without timing evidence. Confidence that the evidence is absent: high.

## 5. CUDA graph capture and replay

Sources: scheduler `iter` and `kpath` events (all cells), engine log, nsys runtime and graph tables (`tables/nsys_graph_launches.csv`, `trace_summary.json`).

- **Replay dominates.** `graph_mode = replay` in 99.4% to 100% of iterations in every host-event cell (s0 conc 2,031 replay / 4 capture; MTP2 conc 1,328 / 6; H-08 s0 2,835 / 5; H-08 MTP2 2,152 / 6; all 100% for the L1 control and trace cells). No iteration ran without a graph (`graph = true`). No events were dropped (`dropped = 0` in all end records).
- **Capture happens at warm-up and on first use.** The engine log shows the 1-to-6-token solo windows captured twice before the first request (229 programmatic dependent launches for 1 to 4 tokens, 290 for 5 and 6 tokens; 100% VRAM resident, zero-doorbell graph) and batch windows captured on first use (`captured the batch window for N rows`). The `kpath` events list solo graphs for 1 to 6 rows and batch graphs for 1 to 6 rows (`graph_key` = rows x 2^32).
- **Capture recurs once per request in the L1 traces, at low cost.** Inside the 8.0 to 8.8 s trace windows there are 21 `cudaStreamBeginCapture` calls, in three groups of 7 at about 1.2, 5.0 and 8.8 s (s0), i.e. one group per request cycle, each next to the per-request checkpoint copy. Also 6 instantiations, 21 `cudaGraphExecUpdate`, 18 uploads. All capture, instantiate, update, destroy and upload API time is 27.6 ms (s0) and 26.3 ms (MTP2), 0.31% to 0.33% of the trace. `cudaGraphLaunch` calls take 288 ms (3.3%) and 235 ms (2.9%) of the trace.
- **Replay shape, s0 L1 trace.** 2,766 launches = 1,383 iterations x 2 graphs: a main graph of mean 3.29 ms (p5 3.15, p95 3.69) and a small graph of mean 68 us. **MTP2 L1 trace:** main graphs of 3.60 ms (765 launches), 3.32 ms (132), 4.29 ms (36) and 3.99 ms (3), a 0.54 ms graph (759 plus 132 plus 24 launches under three graph ids) and a 0.42 ms graph (936 launches, one per iteration). Graph ids are per session and I give no role to the small graphs beyond their durations.
- Per-request checkpoint copy (`region_copy_kernel`, 2 per request): about 66 MB host-to-device and 66 MB device-to-host per request (198.5 MB each over the 3 requests in the s0 window), plus two copy kernels of 0.15 to 0.21 ms.
- The repo analyzer's `graph_capture_overhead: not_supported (0.0)` is an artifact of reading the kernel table (section 0, item 4). The 0.3% above is the nsys-based figure.

## 6. Host synchronization overlap versus critical-path extension

Evidence label: **diagnostic_only** (concurrency 1 only; failed trace cells; graph-level granularity; 8.0 to 8.8 s windows). Table: `tables/nsys_critical_path_graph_granularity.csv`, `tables/nsys_sync_calls.csv`, `tables/scheduler_sync_sites.csv`.

Method: intervals, never sums. G = union of graph execution intervals. S = union of host `cudaStreamSynchronize`, `cudaEventSynchronize` and `cudaDeviceSynchronize` spans. Both are restricted to serving spans (runs of scheduler iterations less than 2 ms apart; 8 spans for s0, 7 for MTP2).

| Quantity | s0 L1 | MTP2 L1 |
|---|---:|---:|
| Serving span | 4,674 ms | 3,939 ms |
| GPU busy (graph intervals) | 97.97% | 97.83% |
| Host sync union | 4,306 ms (92.1%) | 3,180 ms (80.7%) |
| Part of sync overlapping GPU execution | 99.76% | 99.77% |
| Sync with no GPU work running (exposed) | 10.4 ms (0.22%) | 7.4 ms (0.19%) |
| GPU idle | 95 ms (2.0%) | 86 ms (2.2%) |
| GPU idle before a launch call that began after the GPU went idle | 89 ms (1.9%) | 157 ms (4.0%) |
| Critical-path extension, upper bound (exposed sync idle + late-launch idle) | 93.7 ms (2.0%) | 156.5 ms (4.0%) |
| Critical-path extension, lower bound (late-launch idle not inside a sync) | 83.3 ms (1.8%) | 149.2 ms (3.8%) |

- The host spends 81% to 92% of the serving span inside `cudaStreamSynchronize`, but 99.8% of that time the GPU is executing a graph. It is waiting for GPU work, not delaying it. In the scheduler events the single dominant site is `window_result` (`execution.cpp:run_serve:window_end`, `batch_execution.cpp:run_slot_segs:window_end`), 93% to 98% of each iteration's wall time at 1 session and 95% to 98% on the batch path at 2, 4 and 6 sessions. Waiting for GPU execution must not be counted as avoidable overhead.
- What can actually lengthen the critical path is GPU idle caused by the host: at most 2% (s0) and 4% (MTP2) of the serving span at 1 session, and the upper and lower bounds nearly coincide. The MTP2 figure is higher; the trace cannot say whether the extra gap is drafting/verification hand-off, because the draft log has no timestamps.
- Commit and capture syncs are small: `state_commit` waits of about 0.23 to 0.25 ms occur in about 1% of solo iterations; on the batch path the commit wait is about 0.04 to 0.09 ms every iteration (0.7% to 1.8% of iteration time).
- **Not observed:** host synchronization at 2, 4 and 6 sessions. The scheduler events give sync time (95% to 98% of iteration wall) but there is no GPU timeline above 1 session, so the overlap versus extension split is unknown there. The engine log reports `between windows` gaps of 0.10 to 0.35 ms at 2 to 3 sessions (and 1.82 ms in one early 4-session burst), against windows of 3.8 to 4.9 ms. That is host-side indicative evidence only.
- A sync is never recommended for removal on this evidence (verdict `no_removal_recommended`, as the repo defines it): the correctness role of each site and the causal cost require an on/off control, which does not exist.

## 7. GDN, attention and output-head dispatch differences

- **Not separable at kernel level.** With graph-level traces only, the GDN mid-layer, attention prelude and output-head dispatches cannot be timed or told apart. The planned node-level cells did not run. I make no per-component timing claim.
- **GDN state handling (events, all cells):** `state_snapshot` and `state_restore` are 0 in every iteration of every cell, and `state_commit` is 1 per iteration (count about equal to iterations, for example 950 iterations and 953 commits). MTP2 rejected drafts never produced a restore event. Commit waits are in section 6. The only state-sized copies in the traces are the per-request checkpoint copies (section 5); I did not establish that these are the GDN recurrent state. The repo's `gdn_state_copies` candidate (device-to-device copy share, 0.0) is therefore `not_supported` at 1 session, but it is a kernel-table figure and I treat it as weak.
- **Attention / graph-structure differences visible in `kpath` events:** graphs for 1 to 4 rows have 229 programmatic dependent launches and 5 to 6 rows have 290, in both arms (61 more at 5 or 6 rows). Solo and batch graphs both report 40 layers in the graph, zero-doorbell, PDL on. This is the only structural dispatch difference recorded by row count. Its time cost is unmeasured.
- **Output head:** `head_screened = false` in every captured graph of every cell, so the head-screening path never ran. The engine log reports a native Q8_0 head of 540,344,320 bytes, about the same size as the 0.566 GB of expert weights read per one-row iteration. That is an estimate of bytes held, not a measured dispatch or traffic figure.
- **Path difference with session count:** 1 session runs the solo path (`path=solo`, 0% to 29% batch iterations at active=1, the rest a tail of the previous burst); 2 or more sessions run the batch path (97.6% to 99.3%). The 1-to-2 transition therefore changes graph family as well as row count. The cost of that change is not separable from row count here, because there is no L2 trace.

## 8. Remaining evidence limitations (carry forward)

1. No GPU trace at 2, 4 or 6 sessions, and no node-level kernel enumeration. This leaves unanswered: the 1-to-2 GPU timeline, kernel families (integer-dot vs Tensor Core), and GDN, attention and head dispatch.
2. Both trace cells are diagnostic_only and failed on profiler-induced server termination. The `--duration` option should be set to outlast the load, or the load shortened to fit the window. This is a plan fix, not an analysis issue, and was not changed (no preparation cycle was requested).
3. H-04/H-05 sample sizes are one or two bursts per level outside the L1 controls, and the MTP2 L4 host and expert bursts have overlap below 0.80.
4. The H-01 host-event qualification covers MTP2 only.
5. The frozen H-08 comparison is `inconclusive` by construction. The post-hoc comparison is diagnostic_only.
6. The `aggregate_tok_s_in_saturation_window` metric is biased high about 2x in absolute terms; use ratios.

## 9. Files

- `analyze_traces.py`: the analysis script (rerun with `python3 analyze_traces.py`; needs `/tmp/gridlock-index` from the parallel analyzer run).
- `tables/*.csv`: throughput, expert statistics, scheduler by active sessions, sync sites, `kpath` events, graph launches, critical-path decomposition, sync calls.
- `trace_summary.json`, `labels-recomputed.json`, `h08_posthoc_comparison.json`.
- `trace-json/*`: output of the repo's parallel analyzers (kernel-table based; empty for these traces, kept for completeness).
