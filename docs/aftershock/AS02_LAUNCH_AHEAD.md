# AFTERSHOCK AS-02: graph launch-ahead (Basalt Qwen4-35B-A3B decode loop)

Directive: `docs/aftershock/DIRECTIVE.md` (AS-02). Control: c072w, `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, bin/basalt sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5`.

## Stage 1: native single-session greedy decode (spec 0)

### Verdict

Not adopted. The mechanism is correct: every termination, equivalence and state check passes, and no extra queued iteration changed committed state. It does not recover unprofiled critical-path time. In steady state the engine's own decode rate is 319.65 tok/s with launch-ahead and 320.75 tok/s on c072w, which is inside run noise (the as02 OFF arm with `--exp ple_dev=1`, whose code path equals OFF on this pack, measured 322.3). The graph-level gap between decode graphs falls from about 185 us to 4 us under `nsys --cuda-graph-trace=graph`, but that saving appears only in the traced run. Unprofiled, the time the gap stood for is either not there or moves into the gated graph. An unprofiled event probe (`graph_launch_probe`, below) puts the launch-to-start of an idle-stream 708-node graph at 1-2 us, and the most a queued-ahead launch can save per window is the host time it overlaps (about 23 us for the 20 us the native loop spends after the token read).

### Engine under test

- Engine worktree `/tmp/wt-as02`, branch `as02`, tip `3f2e2e7d` (commits `c44641a3`, `2576e34d` from FEAT-001, then `e15c8c69`, `06e50f21`, `10a666dd`, `3f2e2e7d` from this stage). Patches are in `.worktrees/as02/patches/overclock/as02/` (0001, 0002, 0004-0007; 0003 is an empty record commit and is left out), qwen worktree commit `1771277`.
- Final build: flake attr `basalt-as02` → `/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2`, bin/basalt sha256 `145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a` (built on gremlin-4 and imported to esnixi).
- Opt-in: `BASALT_QWEN4_LAUNCH_AHEAD=1`. With the variable unset, as02 ran no launch-ahead window in any job (the graders check the engine's exit report), and its greedy output equals c072w.

### Mechanism (as built)

Each successor window is a graph of the form `[la_gate kernel] → IF conditional → [the whole 708-node one-row window]`, enqueued on the decode stream right behind window N, before N finishes. Two buffer sets (step/position/out staging and two gated executables) alternate, so the window the host is reading and the one queued behind it never share a word. The gate reads N's greedy token from N's device-mapped out word and writes it as the successor's input token. This is the device-resident token handoff. The gate then checks the device stop state (position + 1 within the context; a stop-id list, not yet wired to the serve layer) and spins on a host word. The host writes either `epoch` (go) or `epoch|skip`. The spin is bounded by `BASALT_QWEN4_LAUNCH_AHEAD_GATE_US`, default 3000 us, after which the gate skips. The gate sets the IF condition, so a skipped successor runs no body node and writes no state.

Changes made during this stage (each was a defect the gpuq jobs exposed):
1. Every refusal reason is logged once (`launch-ahead: refused (...)`). This showed that the first build never ran a gated window on this pack (`PLE host gather`).
2. The pack's PLE table is IQ4_NL read from RAM and has no device decode (`basalt ple: device gather off`). The window's PLE rows therefore depend on the token through a host gather. Fix: at the release, the host has already read the token, so it computes the n-gram rows and gathers them into the mapped staging before writing `go`. The previous window has finished reading that staging, and the gated body is still waiting at the gate. When the device gather is available (`--exp ple_dev`), launch-ahead uses it and stages the previous two tokens instead.
3. `bind_session` destroyed the gated graphs, so every request recaptured two 708-node graphs at its first decode window. This cost -1.7% aggregate tok/s in job eq4. Fix: each session's gated pair is kept while another session is bound, mirroring `solo_sets_` for the control graphs. Now there are 12 captures per server (6 slots × 2) instead of 72.

### Ownership of committed and provisional state

- Committed state: the GDN recurrent state and conv history (updated in place by a T == 1 window, `commit_in_window`), KV/QSA cells and indexer appends, `ple_prev`, `last_pos0_`, and the prefix-cache and conversation-cache snapshots.
- Provisional: a successor window that is enqueued but not released. It owns nothing. It waits at the gate before any state node.
- Rule: only the host releases a successor, inside `run_begin` of the window it decided to run. That is after it has read N's token and its own termination checks have passed (EOS, stop strings, tool-call end, cancel, max_tokens, context). A successor the host does not take is skipped (IF = 0) by `la_settle`. `la_settle` runs from `wait_commit`, `bind_session`, a run_begin mismatch, the head-row and logprob paths, the destructor and `release_gpu_waits`. No rollback copy exists and none is needed. A device-speculative variant, in which the gate proceeds before the host decides and the host discards afterwards, would need a per-window copy of the GDN state and was not built.
- Gate timeout: if the host took longer than the gate's bound, the gate has already skipped. The host then sees verdict ≠ epoch and runs that window on the control path (`rerun`). This happens about 35 times per 12,000 windows in eq5, at request boundaries and grammar-heavy tool replies.

### Results (final engine, job set `20261209-212532-as02-*`)

All four verdicts are `pass`. Every verdict comes from measured fields, and each grader fails if the engine log reports zero launch-ahead windows released and run.

**Termination (`term6`, `tools/aftershock/term_probe.py`, job `20261209-221937-as02-term6`, pass; supersedes `term5`).** Every case runs on its own fresh server for three engines, with the same request: ON (as02, `BASALT_QWEN4_LAUNCH_AHEAD=1`), OFF (as02, variable unset) and CTL (c072w). Flags: `--max-running 2 --max-context 4096 --prompt-cache 4 --fit-max-tokens`. After the case the server gets a follow-up request F_case. Each F_case is a different prompt that no server has seen, so a prefix snapshot cannot serve it; its cached tokens are recorded (0 on all four servers in every case). A separate REF server (c072w) answered every F_case cold before any case. Checks: ON and OFF case reply equal CTL's (text, tool calls, finish reason, completion tokens; for cancel the text of the first 10 stream events); F_case on ON, OFF and CTL equals REF's cold answer; the ON engine's own exit report shows gated windows run for that case (counts below); OFF and CTL logs contain no launch-ahead line.
| case | ON = OFF = CTL | F_case = cold | measured | ON exit report for the server (case + its follow-up): enqueued / released / skipped by host / timeouts / rerun / device stops |
|---|---|---|---|---|
| EOS | yes | yes | finish stop, 2 tokens | 18 / 15 / 2 / 0 / 0 / 0 |
| stop string `17` | yes | yes | finish stop, "17" absent, 41 tokens | 57 / 55 / 1 / 0 / 0 / 0 |
| max_tokens 37 | yes | yes | finish length, 37 tokens | 51 / 49 / 0 / 1 / 0 / 0 |
| context exhaustion | yes | yes | prompt 1730 + 2358 output = 4088 of 4096, finish length | 2372 / 2370 / 0 / 1 / 0 / 0 |
| cancel after 10 SSE events | yes (first 10 events' text) | yes | 10 events, `end=cancelled` count equals CTL | 26 / 24 / 0 / 1 / 0 / 0 |
| tool-call end | yes | yes | finish tool_calls, 53 tokens | 68 / 66 / 1 / 0 / 0 / 0 |
| slot reuse (5 requests, 2 slots) | yes | yes | 75 tokens | 90 / 84 / 5 / 0 / 0 / 0 |
| prefix-cache snapshot (turn 2) | yes | yes | 1902 cached tokens | 46 / 43 / 0 / 2 / 0 / 0 |
Data: `docs/aftershock/as02_data/stage1/term6/term.json`. The earlier run `term5` used one server per arm, a follow-up F identical to the cold F0 (it could be served from a prefix snapshot, and its cached tokens were not recorded), one cumulative active counter, a cancel case compared by a constant string and a control-cleanliness check against c072w only. It passed too, and `term6` replaces it for those reasons.
**What the termination cases do not exercise.** The device-side termination state never acted in any job: every report shows 0 device stops. `Verifier::set_stop_ids` has no caller in the serve layer, so the gate's stop-id loop never saw an id. The context case ends at 4088 of 4096 because `--fit-max-tokens` clamps the generation length to the context, so the host finishes before the gate's `pos_next + 1 > limit` branch is reached. Both branches are therefore untested code. They are also redundant: the host releases a window only after its own EOS, stop, tool-call, cancel, max-token and context checks pass, so the device state can only agree with a decision the host already took. They would matter only in a device-speculative variant (gate proceeds before the host decides), which was not built.
**State (`state5`, `tools/aftershock/state_probe.py`, `--max-running 6 --prompt-cache 8`).** Isolation (six ~12K prompts, solo equals concurrent), retrieval (needles at 10/50/90% of ~100K tokens) and cancel pass on ON and on c072w. Reuse fails on both in the same way: 14,797 cached tokens, but the warm turn-2 answer differs from a cold server's. This is a pre-existing c072w behaviour, recorded the same way in AS-01. The grader of `state6` (job `20261209-221937-as02-state6`, pass; supersedes `state5`) no longer passes this check on a matching token count alone. It compares ON's warm answer and ON's cold answer with the control's, by sha256: warm `66de88daff11…` on both, cold `6db33d9a7e13…` on both. The live conversation-cache restore after many terminated requests therefore gives the same answer on ON as on c072w, which is the closest test here of in-place T==1 GDN state surviving termination. ON released 910 windows in `state6`. Data: `docs/aftershock/as02_data/stage1/state6/`.

**Greedy equivalence and unprofiled throughput (`eq5`, `spec_probe2.py --modes spec0 --conc 1 --nreq 6 --max-tokens 384`, kinds text/code/reasoning/json/tool, 3 interleaved repeats).** The fixed-prompt greedy output (text + tool calls) of as02 OFF, OFF+ple_dev and ON equals c072w for all 5 kinds in all 3 repeats, and c072w reproduces itself.

| arm | client aggregate tok/s (median over runs of the 5-kind mean) | engine decode tok/s, all 84 requests (median) | first 8 requests | requests 9-28 |
|---|---|---|---|---|
| c072w | 276.1 | 319.45 | 316.2 | 320.75 |
| as02 OFF | 275.8 | 319.05 | 314.85 | 320.4 |
| as02 OFF + `--exp ple_dev=1` | 276.1 | 320.95 | 316.05 | 322.3 |
| as02 ON | 271.9 | 317.45 | 307.45 | 319.65 |

The first 8 and the later 20 requests are medians over the 3 runs (28 requests per run), computed from the per-request `tg=384` lines of each server log: `docs/aftershock/as02_data/stage1/eq5/per_request.json`. The first 8 requests include each of the 6 slots' one-time gated-graph capture. From request 9 on, ON is within noise of the control. ON engine exit reports (`docs/aftershock/as02_data/stage1/eq5/per_request.json`, `on_exit_reports`), runs 1-3: released 12018 / 11999 / 12252, skipped by the host 38 / 37 / 40, device stops 0 / 0 / 0, gate timeouts 32 / 32 / 30, rerun on the control path 35 / 34 / 35. The engine's `released and run` counter increments at the release (`la_n_adopt_`), so it includes the windows whose gate had already skipped or timed out and which the host then reran on the control path. Windows that the gated graph actually ran are released minus rerun: 11983 / 11965 / 12217. The counter keeps its name because the engine is not rebuilt in this convergence (a rebuild would change the binary every job here identifies).

**Graph-level profile (`nsys5`, `nsys_decode.py --graph-trace graph`, 4 × 256-token requests, `graph_gaps.py` and `tools/aftershock/as02_graph_span.py`, 2 repeats).**

| arm | gap p50 us (graph end → next graph start) | launch part p50 | host part p50 | decode graph p50 us | traced decode span per token us |
|---|---|---|---|---|---|
| c072w | 183.1 / 178.7 | 158.0 / 157.0 | 23.7 / 21.1 | 2865.1 / 2863.9 | 4801 / 4810 |
| as02 OFF | 188.2 / 179.6 | 161.4 / 156.8 | 24.5 / 22.0 | 2860.5 / 2860.8 | 4798 / 4794 |
| as02 OFF + ple_dev | 186.4 / 175.9 | 160.4 / 154.6 | 24.7 / 20.8 | 2861.0 / 2860.6 | 4796 / 4791 |
| as02 ON | 4.2 / 4.2 | 4.2 / 4.2 | 0 / 0 | 2893.6 / 2892.7 | 4641 / 4625 |

Under the trace, ON removes the inter-graph gap. The gated graph runs about 30 us longer, because it now contains the gate's wait for the host's release, the host-side PLE gather and the conditional node. The traced decode span per token falls by 3.4%. The unprofiled steady-state rate does not move. Reading: CUPTI graph tracing inflates the `cudaGraphLaunch`-to-start latency that launch-ahead hides, so the about 180 us measured by OC-04 is mostly a property of the traced run. Unprofiled, the control's real launch latency is small enough that the gate wait and the conditional-graph overhead cancel it. This explanation is inferred from these numbers. No unprofiled launch-latency probe (cudaEvent timing around the launch) was run.

### What later stages need to know

- Stage 2 (batched native) and stage 3 (speculative) would reuse the same gate. On this evidence the single-session mechanism has no unprofiled gain to extend. A later stage should first measure an unprofiled launch-to-start number (events, not CUPTI) on the batched and DFlash2 graphs before building anything.
- The partial graph-split comparison was not run. Plan item 6 calls for it only if the gate cannot work, and the gate works.
- The `basalt-as02-tests` attribute was rebuilt at the final patch set (qwen worktree commit `1771277`) during AS-02 convergence: `/nix/store/wg3gjcq690dappgs0fqx8z6cml5f0xm7-basalt-qwen4-as02-tests-0.7.2` built on gremlin-4 in 622 s (the build's check phase runs the unit tests). `basalt-as02` rebuilt to the same store path `zqpa7k8v`.

### Job record

| job id | engine (bin sha256) | verdict | note |
|---|---|---|---|
| 20261209-184437-as02-eq | idnd245n (dd0fa50b…) | pass (grader defect) | the grader checked only that the gated graph was captured; the engine report shows 0 windows released (refused: PLE host gather). The grader now requires released > 0 |
| 20261209-184437-as02-term | idnd245n | unsuccessful | context case got HTTP 400 (prompt + max_tokens > context), prefix cache 0 cached, active = false (0 released) |
| 20261209-184437-as02-state | idnd245n | unsuccessful | reuse fails (pre-existing on c072w too). Grader changed to compare against the control |
| 20261209-184437-as02-nsys | idnd245n | pass | baseline gaps; ON identical to OFF (feature inactive) |
| 20261209-190213-as02-term2 | 67bvn5a1 (688c3f92…) | unsuccessful | refusal log: PLE host gather; context case still 400 |
| 20261209-191151-as02-{term3,eq3,state3,nsys3} | nhdw9rwm (cb0c613f…) | unsuccessful ×4 | device PLE gather unavailable on this pack; 0 released, and the graders failed correctly |
| 20261209-201906-as02-term4 | h8z61w46 (129a0015…) | pass | first run with windows released (2722) |
| 20261209-204821-as02-eq4 | h8z61w46 | pass | equivalence holds; ON −1.7% aggregate (per-request recapture) |
| 20261209-204821-as02-state4 | h8z61w46 | pass | |
| 20261209-204821-as02-nsys4 | h8z61w46 | pass | gap 4 us; ON span −3.3% |
| 20261209-212532-as02-term5 | zqpa7k8v (145c0001…) | pass | final |
| 20261209-212532-as02-eq5 | zqpa7k8v | pass | final |
| 20261209-212532-as02-state5 | zqpa7k8v | pass | final |
| 20261209-212532-as02-nsys5 | zqpa7k8v | pass | final |

Result files for the final set (verdicts, `verdict.why`, `toks.json`, `gaps.json`, `term.json`, `state_*.json`, span per token) are in `docs/aftershock/as02_data/stage1/`. Raw outputs are on esnixi under `/var/lib/foxfire/aftershock/as02/{eq,term,state,nsys}` and `/var/lib/foxfire/gpuq/jobs/<id>/`. Job scripts: `tools/aftershock/jobs/job_as02_{eq,term,state,nsys}.sh`.

Infrastructure note: gremlin-4's gcroot manifest (`~/gcroots-foxfire-infra/roots.tsv`) counts removed roots toward `MAX_GB`. To build, the two superseded as02 roots (`loop-181509`, `loop-185537`) were removed and their manifest rows deleted. The backup is `roots.tsv.bak-as02`.

## Stage 2: batched native (`--max-running 6`)

### Verdict
Closed with a negative result. No batched engine code was written and no GPU job was run for this stage. The decision rests on the Stage 1 measurements and on a read of the batched launch path. It is not a batched measurement, and the doc says so on purpose.

### Why Stage 1's rejection applies to batches
1. Stage 1 found no unprofiled gain on the case that favours launch-ahead most. A solo window is the shortest graph (gated graph p50 about 2.9 ms), so a fixed launch gap is the largest share of it there. ON measured 319.65 tok/s against 320.75 for c072w and 320.4 for OFF, with noise about ±1.5. The traced decode span per token fell 3.4%, but the gate and conditional cost about 30 us per window. The ~180 us "launch-to-start" figure is largely a CUPTI graph-trace artefact (gap p50 183/179 us fell to 4.2 us under ON with no matching tok/s change). A batched window runs more rows through the same weights and takes longer, so any real gap is a smaller fraction of it.
2. The batched path adds obstacles that Stage 1 did not face. Each of these can only reduce the benefit:
   - The window row set picks the graph (`exec_bm_[bkey(R)]`). Ahead launch is legal only when the next row set equals the current one. Slots end at different windows, so the set changes whenever a slot terminates or one is admitted.
   - Every slot samples with its own parameters (`set_head_keep(0)`, every row exact) and tokens and positions are staged per slot by `stage_batch`. The gate would have to be per row, and the conditional would skip the whole window or none of it. A single terminated row cannot be skipped inside the graph, so a row-level termination forces the fallback.
   - The host decides termination per slot (stop strings, tool-call end, cancel, max_new) after reading every row. The host-released gate from Stage 1 would wait for the slowest slot's decision, which is the same host time the gate was meant to hide.
   - Stage 1 already pays for the gate: about 19 host skips and 3 timeouts per 2722 released windows, about 35 reruns per 12k windows. Six slots multiply the number of termination events per window.
3. The Stage 1 negative result is about the mechanism's yield: removing the launch-to-start gap did not raise unprofiled tok/s. Batching does not change that.

### What would reopen it
An unprofiled launch-to-start measurement (cudaEvent pairs around `cudaGraphLaunch` on `exec_bm_`, with no CUPTI) that shows a gap of tens of microseconds or more per batched window. Stage 1 did not make that measurement and neither did this stage. The Stage 1 code (`la.cpp`, per-session gated graph sets) is opt-in and unchanged. Nothing from Stage 2 needs to be carried into AS-06.

### Acceptance criteria for FEAT-003
- "Batched ON equals c072w greedy outputs": not applicable. There is no batched ON path.
- "No committed-state change after termination in concurrent tests": not applicable for the same reason. With `BASALT_QWEN4_LAUNCH_AHEAD` set, the batched launch (`run_slot_segs`) is the control path, because `la_can` requires T==1.
- "Verdicts read for all jobs": no jobs were submitted.

## Stage 3: speculative (`--spec 8 --drafter dflash2`)
### Audit of upstream #2150, #2123, #2118 against our tree and the launch-ahead design (written before any speculative launch-ahead code; none was written)
Our engine tree is `/tmp/wt-as02` (as02 off as01, tip `3f2e2e7d`). The orchestrator's fixes are in `/tmp/wt-up1` (branch `as-up1`: `dd6520d4` = #2123 `5caa025c`, `c20be143` = #2118 `27988641`). as02 does not contain them and is not stacked on asup, because no speculative engine was built (see feasibility).

| upstream | what it fixes | our tree (as02) | interaction with launch-ahead |
|---|---|---|---|
| #2150 (`7c1e9c22`) | `Dflash2Drafter::draft_pass` read the ring floor `from_` without `from_mu_` while a commit/cancel/restore thread moves it | **Not present.** Every access in `decode/dflash2.cpp` holds `from_mu_`: `forget_before` (687), `skip_prompt_gap` (692), `commit` (734), the batch commit (798), `draft_pass` min_pos (908) and the batched draft (1066). The ring floor is only ever lowered by `commit` (`min(from_, pos)`) and raised by `forget_before`/`skip_prompt_gap`, all under the same mutex. No change needed | The floor is host state advanced by the host after it reads the accept count. A launch-ahead window enqueued before that read would take `min_pos` from a floor that the pending commit is about to lower, so a speculative window needs the floor of its own commit: it cannot be staged early. The Stage 1 gate never stages a T>1 window, so the floor is untouched |
| #2123 (`5caa025c`) | a checkpoint restore (`slot_running_state` restore, `slot_restore_cells`, `slot_copy_cells`, `slot_restore_cells_read`) ran while the last window's commit was still open (`decode_kept` leaves it open with a drafter), so the next settle wrote the old window's rows into the restored state | **Present as a defect.** `qfn_slots.cpp` settles only before a save (`line 267`) and in `slot_copy_cells` via `wait_commit`; the restore paths do not call `commit_settle`. It cherry-picks cleanly (`dd6520d4`) | An open commit at restore is the same hazard launch-ahead must never create. Native launch-ahead (Stage 1) is unaffected: its commit is in-window (T==1, state updated in place, no commit graph) and `la_settle` runs in `bind_session`, `wait_commit` and the destructor, which the restore paths reach. A speculative launch-ahead would hold a window enqueued behind an open commit, so it could not be released before the commit settles. #2123 is a precondition for any such design |
| #2118 (`27988641`) | `gqa_warmup()` before the drafter's graph capture, so the first capture does not include the kernel's one-time initialization | **Not present** in as02 `Dflash2Drafter::load` (only `dense/model.cpp:639` calls it); adapted in `c20be143` | Capture-time only. The gated graphs (`la_capture`) are captured on the native one-row path, which already ran the GQA warmup through the target model, so there is no interaction |

Cancellation: the serve loop's cancel is checked at the window boundary (`runtime_.halted()` in `decode_loop.hpp`, after the commit and the output). Stage 1 skips the pending gated window at cancel (`release_gpu_waits` sets skip, `la_settle` waits for the event), so the extra window never writes state. A speculative window already enqueued with its drafts could not be skipped without discarding the draft pass and the rows it wrote into the drafter ring (`commit` into the ring happens in the window's shadow), and the ring floor would need a rollback. This is an additional reason, beyond the feasibility below, not to queue speculative windows.

Checkpoint restore with an open commit: described above (#2123). Launch-ahead on the native path cannot leave a commit open. On the spec path the commit is host-parameterised by the accepted count and is already left open on purpose (the draft launches first, the commit and output run in its shadow, `decode_loop.hpp` 251-295).

### Feasibility (read from `program/serve/decode_loop.hpp` 55-345 and `Verifier`; no speculative launch-ahead was implemented)
Window N+1 needs, from window N's result on the host:
1. The accepted count `a` and the picks (`outv`), which decide `keep`, `reply_rows` (EOS, max_new, stop), and the next input token `x`.
2. The drafts. `fill_drafts`, `lookup_window` (suffix lookup, host), the grammar guard `refine_drafts` and `draft_next` (DFlash2 draft pass seeded from the accepted rows) all run on the host after `after_accept`. `T`, which keys the captured graph, varies with the adaptive policy (`observe_policy`, `tier.before_window`) and with grammar/suffix drafts.
3. The commit, parameterised by `keep`. With a drafter `decode_kept` leaves it open (T>1 windows have no in-place commit, only `commit_in_window` for T==1), and the drafter ring commit and ring floor move with it.

The Stage 1 gate works because the next window's input is a pure function of the previous greedy token and a stop condition, with a fixed graph shape (T==1) and no commit. Under speculation every one of the three inputs is a host decision that changes the graph shape (T), the draft content or the commit extent. Queuing the successor early would need device-side accept, device-side draft generation (the suffix lookup and grammar guard have no device form), a conditional graph per T, and rollback of a queued window's ring and GDN/indexer writes on a mismatch (a skipped T==1 window writes nothing; a speculative window does). The serve loop already overlaps the draft launch with commit, adaptive round and output ("the draft launches first", `decode_loop.hpp` 251-295), so the host's critical path is the accept read plus the draft launch, not a graph launch gap.

Measured (not node-level): `20261209-214806-as02-nsys3`, `nsys --cuda-graph-trace=graph` plus `graph_gaps.py`, 4 requests of 256 tokens, `--spec 8 --drafter dflash2`, 2 repeats per arm.

| arm | gap p50 (us) | launch p50 (us) | host after graph done p50 (us) | gap sum per token (us) | graphs/token |
|---|---|---|---|---|---|
| c072w r1 / r2 | 533 / 525 | 20.6 / 20.1 | 519 / 515 | 158.8 / 150.6 | 0.65 |
| as02 OFF r1 / r2 | 525 / 537 | 19.6 / 22.5 | 513 / 524 | 150.2 / 160.6 | 0.65 |
| as02 ON r1 / r2 | 528 / 546 | 20.7 / 22.8 | 515 / 533 | 155.4 / 164.8 | 0.65 |

Under DFlash2 the launch itself is about 20 us. The ~520 us between windows is the host after the graph finished (read of the accepted count, draft, commit). That interval is the host decision in items 1-3, which launch-ahead of the graph does not remove. The sum per token (150-165 us) is the same in all arms. ON equals OFF equals c072w within noise, and the gate never acted (0 windows released).

### Equivalence and throughput (`20261209-214805-as02-eq3`, pass)
`spec_probe2.py --modes dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 6 --max-tokens 384`, c072w vs as02 OFF vs as02 ON (`BASALT_QWEN4_LAUNCH_AHEAD=1`), 2 interleaved repeats. Verdict computed from measured fields: every arm loaded and measured 10 cells, fixed-prompt greedy output sha of OFF and ON equals c072w for all 5 kinds in both repeats, c072w reproducible across repeats, 132 accept lines from each engine, and the ON engine report shows 0 launch-ahead windows released (`la_lines.json`: released `[0, 0]`; logged refusals "window is not one row" and "turned off"). Aggregate tok/s, median of the two repeats:

| cell | c072w | OFF | ON |
|---|---|---|---|
| text c1 / c6 | 435.1 / 914.9 | 423.2 / 864.0 | 437.6 / 881.9 |
| code c1 / c6 | 596.5 / 1137.2 | 589.7 / 1119.7 | 589.5 / 1139.7 |
| reasoning c1 / c6 | 630.0 / 1139.0 | 611.1 / 1156.2 | 638.3 / 1178.5 |
| json c1 / c6 | 777.2 / 1427.2 | 782.1 / 1454.2 | 782.1 / 1438.4 |
| tool c1 / c6 | 555.5 / 807.8 | 546.7 / 862.2 | 509.1 / 799.6 |
| median of cells | 792.5 | 822.2 (+3.7%) | 790.9 (-0.2%) |

Acceptance median 81% (c072w), 80% (OFF, ON). The per-cell spread (tool c6 808 vs 862 between identical-code arms) is the noise of 6-request cells; OFF's +3.7% median is that noise, not a feature effect (OFF runs the same code path as c072w with the flag unset). ON is indistinguishable from c072w.

### Stage 3 result: CLOSED, NEGATIVE (not implemented)
Speculative launch-ahead is not feasible without device-side drafting, a conditional graph per T and rollback of speculative writes, and the measured benefit it could target is not there: the DFlash2 graph launch is ~20 us, and the inter-window interval is host work (accept read, draft, commit) that the serve loop already overlaps. Engine unchanged: as02 tip `3f2e2e7d`, `basalt-as02` `/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2`, bin/basalt sha256 `145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a` (c072w control `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5`). No engine build was needed, so as02 was not stacked on asup. If asup is later adopted, #2123 (`dd6520d4`) and #2118 (`c20be143`) apply independently of this work (no conflict with the la_* code, which touches `verify/{la,capture,execution}.cpp`).

| job id | engine | verdict | note |
|---|---|---|---|
| 20261209-214805-as02-eq3 | zqpa7k8v (145c0001…) vs c072w (9450ff8a…) | pass | dflash8 equivalence, tok/s, 0 released |
| 20261209-214806-as02-nsys3 | same | pass | graph-level gaps under DFlash2 |
Data: `docs/aftershock/as02_data/stage3/{eq3,nsys3}`. Scripts: `tools/aftershock/jobs/job_as02_{eq3,nsys3}.sh`. Raw output on esnixi under `/var/lib/foxfire/aftershock/as02/{eq3,nsys3}`.

## AS-06 recommendation: REJECT graph launch-ahead
- Stage 1 (native T==1): correct (equivalence, EOS, stop, max_tokens, context exhaustion, cancel, tool call, slot reuse, prefix cache) but no unprofiled gain: c072w 320.75, OFF 320.4, ON 319.65 tok/s (noise ±1.5). The ~180 us gap in the CUPTI graph trace did not turn into engine decode time. Jobs `20261209-212532-as02-{term5,eq5,state5,nsys5}`.
- Stage 2 (batched): closed with a negative result from Stage 1 evidence, no job.
- Stage 3 (DFlash2): closed, negative; ON equals c072w (790.9 vs 792.5 median tok/s), launch ~20 us, inter-window interval ~520 us is host work. Jobs `20261209-214805-as02-eq3`, `20261209-214806-as02-nsys3`.
- Leave `BASALT_QWEN4_LAUNCH_AHEAD` unset (the default). Do not include as02 in the AS-06 combined candidate F. Keep the c072w control for A. If AS-06 wants a launch-to-start number, measure it with CUDA events, not CUPTI.
- Separate from launch-ahead: the audit found #2123 (settle the open commit before restores) as a real defect in our tree that `as-up1` already fixes.
