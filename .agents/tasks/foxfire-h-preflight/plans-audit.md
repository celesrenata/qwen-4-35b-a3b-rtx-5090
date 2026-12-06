# Campaign H plans audit against directive sections 3-7 (read-only, offline, 2026-12-06)

Scope: `results/wildfire/gridlock-h/frozen-plans.json` (8 plans), `cells.json`, the generators and CPU tools they name, and the G-01 evidence. No GPU, no engine, no host access, nothing restaged, no frozen file changed. `gen_gridlock_cells_h.py --check` returns 0 (cells.json equals its generator output).
The host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` is not readable from this machine. Its hash, the eight plan hashes and the stage-script hashes were already verified on esnixi in `staging-verification.md` (all MATCH); this audit did not re-verify them. Safe-stop, admission and the verifier-arming gate are taken from that file (37 + 23/0 tests, `check-armed` refuses an unarmed launch, rc 2); this audit read no code for them.
Legend: ENFORCED = a frozen plan assertion, gate or script produces and checks it. PARTIAL = data is collected but no gate or acceptance line decides it. GAP = not collected by any frozen cell.

## Per-plan result

| Plan | Directive item | Status | Evidence |
|---|---|---|---|
| H-01 | on/off controls: off, host-on, expert-on, same binary, flags, greedy tasks, fresh server per arm | ENFORCED | cells `h01-off/host/expert-mtp2-upgl`; off arm asserts no `BASALT_QWEN4_SCHED_*` set |
| H-01 | output equality | ENFORCED | `sched_events.py control`: `tokens_equal`; host arm also `proposal_content_equal`, `window_width_hist_equal`; expert arm token ids only |
| H-01 | overhead acceptance | ENFORCED (host arm) | `throughput_within_limit`, ratio on/off >= 0.97 on mean server decode tok/s. Expert arm is labelled perturbing and makes no throughput claim |
| H-01 | failure marks later instrumented throughput diagnostic-only | GAP | no code or plan field links the H-01 verdict to later plans. `control_verdict` only returns `pass`/`label`. The rule is a procedure (docs/FOXFIRE_SCHEDULER_INSTRUMENTATION.md: "a lower ratio ... the arm fails"). Mitigation by design: H-04/H-05 take throughput from the `off` arm, and the expert arm is never a throughput claim. H-08 is host arm only and has no off control at level 6, so it depends directly on the H-01 host verdict |
| H-01 | DFlash2 diagnostics do not change output | GAP | H-01 arms run MTP 2. `BASALT_QWEN4_DFLASH2_REASONS` is set on the host arm but a MTP drafter does not write it. H-02/H-03 always run with the reasons log, proposal log (and H-03 dump) on, with no off arm. The dump is documented as 0 device bytes (G02 VRAM doc), but no run compares it |
| H-01 | safe-stop / admission | ENFORCED (staging) | see `staging-verification.md`; H-01 is a normal plan under the same controller reserve (210 s) and admission check |
| H-02 | natural proposals, >= 3 windows, nonzero proposals, verifier consumption | ENFORCED | acceptance + `dflash2_repr_check.py serve-check`: `dflash2_windows >= 3` and `verified >= 3` (proposals non-empty, `target_rows` == T, `committed` == accepted+1); `corrupted` or non-dflash2 sources are not counted. Opportunity floor 24 draft calls, below it INCONCLUSIVE |
| H-02 | no prompt lookup, no forced proposals | ENFORCED | argv has `--suffix-draft 0` (cells.json), no `--spec-oracle`/`--spec-corrupt`/`--no-capture`/`--no-pool`; `preflight.py` rejects forced flags and `forced_proposals`. Nothing re-checks the draft log `from_lookup` column after the run (see gaps) |
| H-02 | reconcile accepted proposals vs target/delivered tokens vs EOS | GAP | no acceptance line, gate or script. `derive_done` skips server-format done lines ("nothing to reconcile"); `dflash2_repr_check` checks per-window consistency only. The data exists (proposals.jsonl per-window committed, report.json `completion_tokens`, `finish_reason`, draft log), so this is an offline step |
| H-03 | explicit `--expert-cache 10240`, `--max-context 4096` | ENFORCED | argv and assertion; no `--no-capture`/`--no-pool` |
| H-03 | residency proof | ENFORCED | gate `expert-residency-lines` (runtime_gates, prefix `h03-first-draft`): `expert cache 10240 slots`, `pre-filled 10240 of 10240`, `100% VRAM resident`, fill equals cache, no verifier-tier refusal. Absent log gives INCONCLUSIVE |
| H-03 | measured headroom | PARTIAL | the harness wraps cells and samples nvidia-smi (`*.gpu.jsonl`, 0.5 s), plan ceiling `gpu_mib_max` 31,744. No gate or tool turns that into measured free VRAM or compares it with the derived +8,632.5 MiB margin. `dflash2_vram_budget.py` has no measured-headroom input |
| H-03 | 411 MiB gap accounting | PARTIAL | the 411.2 MiB is an input-free "difference" row in docs/FOXFIRE_G02_VRAM_BUDGET.md ("no log line names these bytes"). H-03 would produce a new engine log and gpu.jsonl, but nothing in the plan or tools attributes or re-derives the bytes |
| H-03 | NumPy replay | ENFORCED | acceptance names `dflash2_oracle.py replay --dump <dump>/call-*`; `dflash2_zero_proposals.py decide` returns INCONCLUSIVE unless the replay is complete (and REPAIR if stages exceed tolerance); dump asserted to hold call-0..call-3 |
| H-04 | levels 1/2/4, s0, arms off/host/expert | ENFORCED | cells `h04-conc-s0-{off,host,expert}-upgl`, levels [1,2,4] x 3 repeats, `max_running` 6, overlap gate >= 0.80, every request `counts_valid` with its server done line |
| H-04 | scheduler iterations, active sequences, packed verification rows | ENFORCED | host arm categories `iter,rows,...` (`active_count`, `serviced`, `rows`, `packed_rows`, `target_calls`) |
| H-04 | expert union and overlap, tokens per expert, weight bytes read and reused | ENFORCED | expert arm: `unique_mean`, `overlap_mean`, `shared_mean`, `tokens_per_expert`, `weight_bytes_unique`, `weight_bytes_per_entry` (`sched_events.py experts`). Counters are exact, the arm is perturbing so its timing is not used |
| H-04 | CUDA graph capture/replay | ENFORCED (partly) | host arm `graph`, `graph_key`, `graph_mode` (capture/replay/eager) and `kpath` per capture. Instantiation time is not a field; `graph_capture` sync reason gives capture-time sync only |
| H-04 | integer-dot vs Tensor Core dispatch | PARTIAL | `kpath` (`device_planned_tail`, `dm_rows`, `zero_doorbell`) and the expert record `dm` give path ids, not kernel family. The family comes from engine-log `native_expert_layout`/`note_fallback` lines or kernel names. The conc cells set no isolated HOME and list no engine log in their evidence; the trace is graph-level (`--cuda-graph-trace=graph`), so kernel names inside graphs are not visible |
| H-04 | effective bandwidth, routed expert execution time | GAP at levels 1 and 4 and for MTP 2; PARTIAL at level 2 s0 | `expert_quantities` needs `--kernel-ns` from a trace. The only trace is `h04-lo-trace-s0-upgl` (level 2, s0, 20 s window at 80 s delay), graph-level, with scheduler events off. Graph-level tracing shows graph launches, not per-kernel expert time |
| H-04 | GDN mid-layer, attention prelude, output-head dispatch changes | GAP | only `kpath.layers_in_graph`/`head_screened`/`pdl` are recorded. The dispatch audit itself says kpath "does not name the mid chain" and needs a node-level trace; the plan has none (and the recipe labels node-level `diagnostic_only` in a separate pass) |
| H-04 | host sync overlapping GPU, sync extending the critical path | PARTIAL | host arm `sync` records (reason, site, ns) give host side. Overlap and critical path need the trace (`gridlock_critical_path.py`), available at level 2 s0 only, and without a scheduler event log to align iterations (busy-period split) |
| H-04 | what changes when a second sequence joins | PARTIAL | `path_by_rows` (path, packed rows, segments -> graph keys) from the host arm answers the dispatch/graph-key part at 1 -> 2 and 2 -> 4. Kernel-level change needs the trace gap above |
| H-04 | profiled vs unprofiled label | ENFORCED | pair `h04-lo-ctl-s0-upgl` / `h04-lo-trace-s0-upgl`, ratio >= 0.80 and clean shutdown, else `diagnostic_only` (`profiling_plan.py`) |
| H-05 | same measurements with MTP 2 | ENFORCED / same gaps as H-04 | three arms, levels 1/2/4; no trace cell at all, so bandwidth, expert time, overlap and critical path have no source for MTP 2 |
| H-06 | repaired done-line parser, corrected timing | ENFORCED | `--done-log` per cell, `parse_server_done_line` in `spec_counters.py`, assertion `done_matched` true for every request, rate from server `tg=... R t/s` (`decode_rate_source: server_done_lines`), `server-done-line` is a window-stopping gate (`STOP_WINDOW_GATES`) |
| H-06 | thinking vs visible tokens separate | PARTIAL | server `tg` (all generated incl. thinking) and client `completion_tokens` are recorded; client visible = content events - 1 (`request_metrics`, `gridlock_accounting.py` "visible", "inferred"). No acceptance line requires the split in the H-06/H-07 report, and `spec_bench_client` records no `reasoning_content` count |
| H-06 | no context-invariance claim across KV precision | ENFORCED by design, advisory in text | 8K MTP 2 is run at fp16 (control: recovered G s0 fp16) and nvfp4 (with s0 nvfp4); H-07 128K is nvfp4, so an nvfp4 8K vs 128K comparison exists. The "no invariance claim" wording is in `campaign_g_reprocess.INVARIANCE` and the results doc, not in a plan gate |
| H-07 | repaired parser, corrected timing, 128K peak | ENFORCED | same cell assertions as H-06; acceptance "128K peak recorded"; control = recovered G 128K s0 at the same nvfp4 KV |
| H-08 | level 6 s0 and MTP 2, host arm, overlap >= 0.80 | ENFORCED | cells `h08-conc6-{s0,mtp2}-host-upgl`, 3 repeats |
| H-08 | confirms six-session findings | PARTIAL | acceptance is prose ("confirms or contradicts the plateau seen at 4") with no numeric criterion, no off arm at level 6, and throughput depends on the H-01 host-arm verdict |
| All | safe-stop, admission, verifier arming | ENFORCED (verified at staging) | controller admits a plan only if its full budget fits before deadline - 210 s reserve; `ch-window.sh` refuses without an arm record; deadman and watcher unchanged. This audit did not re-run those tests |

## G-01 reconciliation (offline)

Evidence: `results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf/` (draft log, proposals.jsonl, outputs.json, report.json, server.stdout, engine.log), `g-01-loader-verification-v1/g01-bf16-updf-repr.stdout`, `executor-g-01-loader-verification-v1/plan.json`. The directory named in the request, `g01-bf16-updf-repr/`, does not exist; the serve-check output is `g-01-loader-verification-v1/g01-bf16-updf-repr.stdout`.

Run: engine UPDF (`1aa0d213`), pack R0D BF16, `--drafter dflash2 --dflash2-weights bf16 --spec 8`, one request (`co-fizz`, 84 prompt tokens), `finish_reason: stop`, 105 completion tokens. Server line: `tg=105 880.1t/s acc=93% dl=6.6 end=stop`.

Draft log, recomputed from the 17 `W <T> <accepted> <from_lookup> ...` lines:
- 17 windows; 15 with T > 1 (T=8 x 13, 6, 2); the other two are T=1 (the first window and the last).
- Offered = sum(T-1) = 97; accepted = 90 (92.78%, the server's `acc=93%`).
- `from_lookup` = 0 in all 17 windows.
- Committed = accepted + windows = 90 + 17 = 107.

Delivered tokens 105 (usage and server `tg`). Surplus 107 - 105 = 2 tokens, the amount the last window(s) committed past EOS (`finish_reason: stop`). Cross-check: `dl=6.6` equals 105 / 16 (windows after the first, which commits one token) = 6.56. The log does not say which window crossed EOS, so the 2 are not attributed to a window, and it cannot show whether the cut tokens were among the 90 accepted ones. Treat 90/97 as the engine's own count, not as tokens all delivered.

Natural or not:
- Drafter: dflash2, BF16 loaded and dispatched (`dflash2: weights requested=bf16 loaded=bf16`, `dispatch ... selector=bf16`); no `--spec-oracle`, `--spec-corrupt`, `--no-capture` or `--no-pool` in argv; the only proposal record has `source: dflash2`, `corrupted: false`.
- Prompt lookup: G-01 argv did NOT pass `--suffix-draft 0`, so lookup was allowed. The evidence it did not contribute is the `from_lookup` flag = 0 on every window. This supports "all 17 windows were drafter windows", not "lookup was disabled". H-02/H-03 do pass `--suffix-draft 0`.
- Verifier consumption: not evidenced for these windows. `proposals.jsonl` holds 1 record (window 0, empty proposals, T=1) because the pre-patch-0016 build wrote it only on the solo path. `serve-check` returned `verdict=mismatch gate=fail` ("only 1 natural dflash2 windows ... at least 3 required"). The 90/97 therefore rests on the engine's draft log and server line, not on the proposal log.

Result: the 90/97 are drafter-sourced (lookup flag 0 on all windows, no forced flags) and reconcile to 107 committed vs 105 delivered with a 2-token EOS surplus. It is a single 84-token prompt, 105 tokens, one coding task, one engine build, and G-01's own gate failed on proposal-log coverage. It is not a general throughput claim and must not be extrapolated. The 880 tok/s in that line is one short request including a cold first window.

## Gaps (none blocks launch; none changes a frozen plan hash unless the owner chooses to re-freeze)

1. H-01 verdict has no mechanical link to later plans. Needed: a post-window rule recorded in the results step that a failing H-01 host arm marks the host-arm throughput of H-04/H-05/H-08 diagnostic-only (H-08 depends on it most, no level-6 off arm).
2. DFlash2 diagnostics (reasons log, proposal log, dump) have no off/on control in H-01 or H-02/H-03. Their output effect is unmeasured; they must not be used for throughput.
3. H-02 has no tool or acceptance line reconciling accepted proposals, committed (accepted + windows), target rows, delivered tokens and EOS surplus. Do it offline with the G-01 method above; also check the draft log `from_lookup` column is 0.
4. H-03 measured headroom and the 411 MiB: raw data (gpu.jsonl, new engine log) will exist, but no gate or script computes measured free VRAM or re-derives the unattributed bytes. Do it offline; report the 8.6 GiB as derived unless measured.
5. H-04/H-05 trace coverage: one graph-level trace at level 2, s0 only, with scheduler events off. Effective bandwidth, routed expert time, host-sync overlap and critical path are unavailable at levels 1 and 4 and for MTP 2. These items will be reported unmeasured/INCONCLUSIVE there.
6. GDN mid-layer, attention prelude and output-head dispatch changes: no source beyond `kpath` fields; a node-level trace is not planned.
7. Integer-dot vs Tensor Core family: conc cells do not isolate HOME or list the engine log, so `native_expert_layout`/`note_fallback` lines are not in declared evidence; only path ids are. If the engine log is not retained from the default HOME location, family will rest on source analysis.
8. Thinking vs visible tokens in H-06/H-07: split is only inferable (tg vs content events); no required report field.
9. H-08 has no numeric acceptance criterion and no level-6 off control.
10. Cosmetic: `h01-*` cells' `controls.engine_identity` text says "UP 91d60ed1" although the engine is UPGL (inside the frozen plan hash; not a behavioural issue).
11. H-01 host ratio uses 4 single-run greedy tasks (one repeat), so a fail near 0.97 may be noise; no repeat is planned.

Recommendation: launch with the frozen plans unchanged. Gaps 1, 3 and 4 are post-window analysis rules; gaps 5 to 7 are measurement limits to state in the results. Closing 5 to 7 would need a re-freeze (new plan hashes, manifest and ledger identities), which is the owner's decision.
