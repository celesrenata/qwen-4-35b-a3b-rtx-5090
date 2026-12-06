# FOXFIRE scheduler instrumentation (directive section 4)

Engine patches 0015 (scheduler events), 0016 (DFlash 2 reasons, batch-round proposal log), 0017 (expert counters) and 0018 (dump status), applied as `patches/basalt/series.upstream-gridlock` on the upstream pin bd262913 after the UPDF series. Engine key `UPGL`, flake output `basalt-upstream-gridlock` (identities in `results/wildfire/gridlock/engine-upgl-identity.json`). Nothing here has run on a GPU.

The scheduler iteration is no longer inferred from GPU busy periods: the engine writes it. `tools/wildfire/sched_events.py` reads the log and turns it into the event log `gridlock_trace.py --events` takes.

## What is recorded

`BASALT_QWEN4_SCHED_EVENTS=<file>` names the JSONL output; `BASALT_QWEN4_SCHED_CATEGORIES=<comma list>` selects independent categories. Either unset, or the list empty: nothing is opened, every hook is one load and a branch, and the engine behaves as UPDF.

| Category | Fields (per target invocation, one record each) | Directive item |
|---|---|---|
| `iter` | `iter` (scheduler round id), `window` (index in the round), `path` (`solo`/`batch`), `t_ns`, `t_end_ns` (CLOCK_MONOTONIC, Nsight's clock), `active` (ready slot ids), `active_count` | scheduler iteration ID, active sequence count |
| `rows` | `scheduled` (the plan's slots), `serviced` (the window's slots), `rows` (`{"slot": verify rows}`), `packed_rows`, `target_calls` | scheduled sequence IDs, actual sequence count serviced, verification rows per sequence, total packed rows, target invocation count |
| `graph` | `graph` (bool), `graph_key`, `graph_mode` (`replay`/`capture`/`eager`) | CUDA graph identity and replay status |
| `state` | `state_snapshot`, `state_commit`, `state_restore` | state snapshot and commit operations |
| `prefill` | `prefill_tokens` (prompt tokens read since the previous record) | prefill work |
| `sync` | `sync`: `[{"reason","site","ns"}]`, with `"pre":true` for a sync made between windows | synchronisation reason |
| `kpath` | separate `{"ev":"kpath"}` record once per graph capture: `path`, `graph_key`, `rows`, `zero_doorbell`, `device_planned_tail`, `dm_rows`, `pdl`, `layers_in_graph`, `head_screened`, `graph_mib` | kernel path eligibility |
| `expert` | separate `{"ev":"expert"}` record per window (patch 0017, **perturbing**), fields in `docs/FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md` section 3 | expert routing metadata |

A record of a category that is not selected carries none of its fields (`sched_events.check` fails a log that does). The file starts with `{"ev":"begin","mask":...}` and ends with `{"ev":"end","dropped":N,...}`.

`active` is the ready set when the round starts, `scheduled` what the round's plan kept (`src/program/serve/batch_round.cpp:819` to `:835` can serve one of several ready slots), `serviced` what a window actually carried. One round can run several windows (`window` 0, 1, ...): `sched_events.iterations` folds them.

## How it stays cheap

* Host side only. No hook calls CUDA, creates an event, adds a stream node or a kernel. Graph contents with categories `iter,rows,graph,state,prefill,sync,kpath` are the UPDF graphs. (Category `expert` is the exception: see below.)
* A record is built on the stack, copied into a preallocated lock-free ring (16,384 records of 3,432 bytes = 53.6 MiB of host memory, allocated only when a category is on; no allocation and no mutex on the hot path: `include/basalt/models/qwen4exp/decode/sched_events.hpp`, patch 0015) and a background thread formats and writes it every 5 ms. A full ring drops the record and counts it (`dropped` in the closing record; the analysis refuses a log with drops).
* No per-token write and no `fflush` on the decode thread. The writer thread flushes once per drain.
* The sync records time the call on the host clock (`ns`); they do not add a synchronisation. `BASALT_SCHED_SYNC` wraps an existing call: when the category is off it is one branch.
* Prefill adds one atomic add per prompt chunk (`src/program/serve/session_engine.cpp`, chunk site), attributed to the next window.
* Lost on `kill -9`: up to one ring (16,384 records) and 5 ms of unwritten output. A clean stop (the controller's SIGTERM, then exit) drains and writes the `end` record; a log without it is reported by `check` and not used for quantities.

The expert counters are different: they add one counting kernel per MoE layer into every captured window graph (40 more nodes) and read the counters back after the window's existing synchronisation with one extra copy and a stream sync. That changes graph contents and timing, so category `expert` is its own control arm, labelled perturbing, compared on token ids only and never used for a throughput claim.

## Control protocol (prepared, not run)

All arms use the UPGL binary, so the off control is the strictest possible one: the same binary with the variables unset.

| Arm | Variables | Compared with off on |
|---|---|---|
| `off` | none | reference (also compared with UPDF: non-counter cubins byte-identical, `engine-upgl-identity.json`) |
| `host-on` | events file + `iter,rows,graph,state,prefill,sync,kpath` + `BASALT_QWEN4_DFLASH2_REASONS` | token ids, proposal-log content, window-width histogram, decode tok/s |
| `expert-on` | events file + `expert` | token ids only; its tok/s is reported and claims nothing |

Same seed, greedy decoding (temperature 0), the same prompts, the same flags, one fresh server per arm. `tools/wildfire/sched_events.py control --off DIR --on DIR [--perturbing]` decides:

* `tokens_equal`: `outputs.json` equal (every request, every token id).
* `proposal_content_equal`: the proposal logs' `(session, pos, T, source, proposals, target_rows, accepted, committed)` tuples equal; the per-process `window` counter is ignored.
* `window_width_hist_equal`: the draft log's width histogram equal.
* `throughput_within_limit`: on / off aggregate server decode tok/s at least 0.97 for a host-side arm (the limit is written here before any run; a lower ratio means instrumentation changed execution and the arm fails).

"Not materially changed" is therefore a mechanical verdict, not a judgement. The comparison runs in plan H-01.

## Synchronisation sites and their correctness role

Every host synchronisation in `src/models/qwen4exp/decode/verify` (the decode path), with the reason the events tag it with. Lines are the pin's. None is recommended for removal: a sync's duration is not avoidable overhead until its role and its critical-path cost are both established (stage B decomposes the cost with interval intersections; this table supplies the role).

| Site | Reason tag | Correctness role | In our all-resident run |
|---|---|---|---|
| `batch_execution.cpp:239` | `window_result` | the host needs the window's sampled rows (`h_out_`) to decide how many drafts were accepted, which tokens to emit, and what the next window feeds; also checks `window_intact` and the plan error word. A real data dependency: the next window's tokens are unknown until it returns | yes, once per window |
| `execution.cpp:397` | `window_result` | the same, for the solo window | yes, once per window of a lone session |
| `batch_execution.cpp:189` loop (`while (*seq < want)`), `execution.cpp:239` (`run_serve`) | `doorbell` | the host serves each layer's ring (CPU expert pool, peer card) while the graph waits on a flag | no: the all-resident graph rings no layer (`ar_on()`); the tag records nothing (`steps == 0`) |
| `batch_execution.cpp:296` | `state_commit` | `commit_slots_end`: the commit graph must have advanced every segment's GDN state and caches before the next window reads them (state dependency between consecutive windows) | yes; with batch speculation it is called from the next window's `commit_settle`, so the wait lands inside the next window |
| `commit.cpp:185`, `:211`, `:215`, `:228`, `:256`, `:262` | `state_commit` | the solo commit's waits: the commit stream before reuse of `h_commit_`, the peer card's share, `wait_commit` before anything reads the committed state | `:211` only when commit is not asynchronous; `:256` at `wait_commit` |
| `batch_execution.cpp:321` | `accept_readback` | row sampling for non-greedy slots: the sampler kernels' picks are read on the host | only for sampled (temperature > 0) requests |
| `execution.cpp:442` | `accept_readback` | the same for the solo window's head sampling | only for sampled requests |
| `sampling.cpp:136`, `:161`, `:168` | `accept_readback` | grammar redraw, logprobs and logit copies for the host | only with grammar, logprobs or logits requests |
| `capture.cpp:78` | `graph_capture` | the upload of a newly captured solo graph must finish before its first replay | first window of each T only |
| `batch_capture.cpp:23`, `:72`, `:158` | `graph_capture` | device-wide sync for the memory accounting before a capture, the upload, and the eviction of another row count's graph | first window of each new R, and evictions |
| `pipeline.cpp:69` | `state_commit` | restore of a pipelined pair's state after a rejected optimistic commit | only with a pipelined layer split |
| `expert_execution.cpp:87`, `:95`, `head_split.cpp:88`, `:118`, `:163`, `:164`, `:170`, `gdn_split.cpp:364`, `:370`, `:376` | not tagged (peer-card and layer-split paths) | peer-card hand-offs and teardown | not present on one card |
| prefill chunk synchronisations (`src/models/qwen4exp/prefill`) | `prefill_barrier` is reserved in the enum but **not tagged**: prefill work is recorded by `prefill_tokens` only | the prompt path owns the card | prompt reads |

The tagged sites are the ones on the decode path of a one-card, all-resident run, which is the configuration under test. A sync outside every window (between windows) is recorded with `"pre": true` and attributed to the next window.

## Native counters that answer a trace question

Stage B's profiling method prefers a lightweight native counter wherever it answers the same question as an Nsight trace.

| Trace question | Event field that answers it | Needs the trace still for |
|---|---|---|
| How many sequences did each iteration service? | `serviced`, `rows`, `scheduled`, `active_count` | nothing |
| How many target invocations per iteration? | `target_calls`, `windows` per `iter` | nothing |
| Is the window one packed invocation for all sequences? | one record with several `serviced` ids vs several records with one each | nothing |
| Was the CUDA graph used? Which graph? Capture or replay? | `graph`, `graph_key`, `graph_mode` | the graph's node contents |
| Which sync, why, and how long was the host in it? | `sync[].reason`, `site`, `ns` | overlap with GPU execution (interval intersection) |
| Was a prefill chunk inside the iteration? | `prefill_tokens` | the prefill kernels' time |
| Were state commits and snapshots issued, how many? | `state_*` | the commit kernels' time |
| Which kernel path was captured? | `kpath` | kernel names and geometry |
| Expert union, occupancy, overlap | `expert` records | expert kernel time and bandwidth |
| GPU idle gaps, kernel overlap, true critical path | none | the trace |

## Files

`include/basalt/models/qwen4exp/decode/sched_events.hpp` (patch 0015), hook sites in `src/program/serve/batch_round.cpp` (round begin/end, scheduled set), `src/models/qwen4exp/serve/batch.cpp` and `qfn_solo.cpp` (the window scopes), `src/models/qwen4exp/decode/verify/*.cpp` (graph, sync, state, kpath), `session_engine.cpp` (prefill). Engine tests: `tests/models/qwen4exp/sched_events_test.cpp` (format golden, ring wrap, category masks, the off state), registered under the `cpu` label. Python: `tools/wildfire/sched_events.py`, `tests/wildfire/test_sched_events.py`.
