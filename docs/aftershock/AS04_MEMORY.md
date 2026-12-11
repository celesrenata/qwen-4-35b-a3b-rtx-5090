# AS-04: DFlash2 maximum-context memory (six 262,136-token sessions, all 10,240 experts resident)

Date: 2026-12-09. Engine base: as-hk (c072w + HAWKEYE FP8 indexer port + narrow native verifier). Configuration in every
capacity row: `--indexer-fp8`, `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1`, `BASALT_QWEN4_PROMPT_WHOLE=1`, six streaming sessions
of 250,136 prompt + 12,000 generated tokens (262,136), `--eos-ids 248319`, prefill chunk 16,384, `tools/ascend/capacity_exact.py`.
Raw numbers: `docs/aftershock/as04_baseline.json` (the AS-01 rerun) and `docs/aftershock/as04_results.json` (every AS-04 job).

## Answer

- **With the engine's default 700 MiB VRAM reserve, the deficit is not closed.** The four opt-in engine changes below free
  537 MiB at start (VRAM free with everything loaded: 9,463 MiB to 10,000 MiB, DFlash2 depth 8) and raise the fewest
  resident expert slots from 9,668 to 9,982 (depth 8) and to 10,007 (depth 4). The smallest measured shortfall at the default
  reserve is 258 slots, about 436 MiB, for depth 8, and 233 slots, about 393 MiB, for depth 4 (1.69 MiB a slot). The reason:
  while six slots decode, the elastic K/V keeps 812 MiB free (the 700 MiB reserve plus the pool's 112 MiB graph headroom,
  `serve/kv.cpp` `kv_fit_side`) and takes the expert cache's tail for the rest.
- **With `--vram-reserve-mib 128` (a flag, the engine's own floor `kVramFloorMib`), it is closed without any expert
  eviction.** Both depths: six exact sessions, six decoding at once, `min_expert_slots` 10,240, no pool waits
  (gpuq `20261209-203955-as04-cap4`, verdict pass). All nine attempts at 128 MiB in two jobs held 10,240 slots. At 256 MiB,
  depth 8 is 13 slots (about 22 MiB) short in its exact run; depth 4 held 10,240 in six attempts but none had six exact
  sessions.
- **The 3.02 GiB prompt-read region is not part of the deficit.** It is held only while a read runs. The expert slots are
  lost at two points where no read region or loan is held: when the sixth session's prompt K/V is mapped at its admission,
  and when the six sessions' K/V grows from 250,492 toward 262,144 cells during decode (proof in "Rejected" R1).
- Greedy output equivalence with c072w holds for every gate combination tested (15 of 15 response hashes, modes spec0,
  dflash8 and dflash4). The state probe's isolation, cancel and retrieval checks pass with the gates on; its reuse check
  fails identically with the gates off and on c072w (a pre-existing property, as01-state2).

## Measured deficit before any change

From `as01-cap2` (gpuq `20261209-174039-as01-cap2`, state unsuccessful: its spec0 verdict row had one session end on a stop
at 3,893 tokens), engine as-hk `/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2`, bin sha256
`3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702`:

| config | exact | at once | min_expert_slots | short (slots / MiB) | pool waits | peak MiB |
|---|---|---|---|---|---|---|
| spec0 | 5 of 6 (one stop at 3,893) | 6 | 10,240 | 0 | none | 31,084 |
| dflash8 | 6 of 6 | 6 | 9,668 | 572 / ~967 | none | 31,376 |
| dflash4 | 5 of 6 (one stop at 292) | 6 | 9,738 | 502 / ~848 | none | 31,376 |

The AS-04 engine with every gate off reproduces it: dflash8 9,668 with six exact sessions (`20261209-200837-as04-cap3`, row ctl).

## Allocation inventory

Sizes are from the engine's own log lines (the `basalt as04: mem ...` lines come from `BASALT_QWEN4_AS04_MEMLOG=1`, which
logs `cudaMemGetInfo` free bytes at marked points; the difference between two lines is what the code between them took).
Configuration: DFlash2 depth 8, six slots, gates off (as04-cap3 row ctl, engine 3; engine 1's ctl row logs the same
values). Source lines refer to `/tmp/wt-as04` branch `as04`.

| allocation | source | size here | allocated | freed | live at the same time as |
|---|---|---|---|---|---|
| expert cache | `load/cache_size.cpp`, `serve/kv.cpp:474` (tail lent to the K/V) | 10,240 slots, 16.88 GiB (1.69 MiB a slot) | start | never; its tail shrinks when the K/V grows past the free room | everything |
| int8 dense projections | `dense_i8` | 1,355 MiB | start | never | everything |
| six slot sessions | `load/sessions.cpp` | 0.37 GiB | start | never | everything |
| elastic K/V per session | `serve/kv.cpp` `kv_fit_side` | 4,096 cells at start; +1,518 MiB at 250,492 cells; +68 MiB more to 262,144 | admission and during decode | request end / parking | everything |
| block drafter load | `decode/dflash2.cpp` `load` | 684 MiB (mem 28,695.4 to 28,011.4) | start | never | everything |
| - of which weights on the device | pack section 524 MiB less the 242.5 MiB codebooks kept in pinned host memory | ~281 MiB | | | |
| - selector rows | 40,282 listed tokens x 256 x 2 tables x BF16 | ~39 MiB | | | |
| - lane 0 (window taps, drafts) | `dflash2.cpp` lane loop | 15.7 MiB (48 rows) | | | |
| - lane 1 (prompt-read taps and commit buffers) | `dflash2.cpp:421` ff. | 300.0 MiB: taps 80 (2,048 x 5 x 2,048 x FP32), packed rows 40 (BF16), context rows 16, K/V rows 4, window-gemm workspace 160 | start | never | only a prompt read uses it (C) |
| - session 0's rings | `rings_for` | 10.3 MiB | | | |
| rings of sessions 1-5 | `dflash2.cpp` `rings_for`, `serve/kv.cpp:707` | 10.3 MiB each | first admission of the slot | never | everything |
| verifier arena | `decode/verify/lifecycle.cpp:327`, log L446 | 294.0 MiB at 48 rows (240.8 at 36, 107.6 at spec0's 6) | start | never | everything; holds state across rounds |
| verifier init + drafter bind | mem 10,151.4 to 9,843.4 | 308 MiB incl. the arena | start | never | |
| slot init + solo window graphs | mem 9,843.4 to 9,775.4 | 68 MiB (16 solo window captures) | start | never | |
| batch window graphs at start | `serve/qfn_serve.cpp` `warm_batch_graphs`, budget `load/cache_size.cpp:188` | 244 MiB (48 row counts; 182 at 36; 26 at spec0) | start | `evict_batch_graph` on OOM only | everything |
| batch window graphs on first use | `decode/verify/batch_capture.cpp`, room from `graph_room` (`batch_execution.cpp:67`) | 4 to 8 MiB a count (12 counts, about 60 MiB, in a cap5 all-r128 run) | first window of that row count | as above | everything |
| prompt-read own region | `serve/qfn_read.cpp:402`, size `prefill/layout.cpp:551` | 3.30 GiB (16,385-token warm prompt), 1.92 GiB (8,449), 0.37 GiB (157), 3.02 GiB (15,872-token chunk) | `QfnRead::lend`, only if `own_buffers_fit(free, reserve + 1 GiB, need)` (`serve/loan_moves.cpp:75`) | `QfnRead::finish` (`qfn_read.cpp:647`) or `round_begin` (`serve/batch.cpp:27`) | a read only; windows are paused (R1) |
| prompt-read loan (alternative) | `qfn_read.cpp` lend loop | up to 2,004 cache slots (3.30 GiB) | when the region does not fit | refilled after the read | a read only |
| reserve + pool graph headroom kept free | `serve/kv.cpp:440`, `kGraphHeadroom` (`serve/qfn_runtime.hpp:31`) | 700 + 112 MiB | whole run | | |
| checkpoint pool | | 1,958 MiB page-locked host memory (not VRAM) | | | |

VRAM free with everything loaded: spec0 10,582 MiB (as01-cap2); dflash8 9,463 MiB. The DFlash2 premium of 1,119 MiB is
the drafter load (684), the wider verifier arena (+186) and the start's window graphs for 48 counts (+218), plus small items.

How the slots are lost: the cache is sized to all 10,240 slots at start ("expert cache auto ... -> 10240 slots"). The loss
happens at run time, in `kv_fit_side`, whenever a K/V grow would leave less than the 812 MiB kept free. First at the sixth
session's admission: its 250,492 prompt cells need 1,488 MiB with 1,761 MiB free ("slot 0 grows +1488 MiB past 949 MiB free
... taking the cache's tail", "the expert cache 10240 -> 9920 slots"). Then during decode, as the six sessions grow toward
262,144 cells ("9920 -> 9896", ... "-> 9668"). So a smaller fixed footprint helps only if it is free memory at those points.
The cache-size step itself is not the limit.

## Savings adopted, each with its lifetime proof

All are environment variables, off by default. One log line per active change at start.

| gate | saves (dflash8 unless noted) | measured |
|---|---|---|
| `BASALT_QWEN4_AS04_GRAPH_MIB=0` | 244 MiB of start-time batch graphs | free at load 9,463 to 9,775 before reads (engine 1); slots 9,725 to 9,886 (inexact runs) |
| `BASALT_QWEN4_AS04_LANE1_WS=1` | 157 MiB (lane 1 300.0 to 143.0 MiB) | free at load 9,618 vs 9,462 (cap5 lws) |
| `BASALT_QWEN4_AS04_LANE1_VMM=1` | 140 MiB outside prompt reads | free at load 9,603 vs 9,463 (cap6 vmm) |
| `BASALT_QWEN4_AS04_SPEC_ROWS=1` | dflash4 only: arena 294.0 to 240.8 MiB, start graphs 244 to 182 MiB | free at load 9,581 vs 9,462 (cap5 srow); dflash8 unchanged (48 rows either way) |
| all four | dflash8 537 MiB, dflash4 594 MiB | free at load 10,000 / 10,056 MiB |

**GRAPH_MIB=0 (start graph budget).** `warm_batch_graphs` captures every row count up to `window_graph_bytes`
(`qfn_serve.cpp:125` now compares against the gated budget). A graph's memory is its executable; no other allocation uses
it. A count not captured at start is captured by the existing first-use path (`capture_batch`, the same `record_window`
recording), after `graph_room` asks for room. So the change moves when a graph's memory is taken, not what runs.
Cost: one capture (milliseconds) the first time a row count runs, and a workload that uses all 48 counts ends with the same
244 MiB. In the capacity runs, 12 counts were captured on first use (about 60 MiB).

**LANE1_WS (lane 1's window-gemm workspace sized for the calls that reach the window gemm).** Lane 1 runs only
`commit(1, ...)` (`dflash2.cpp:763`; callers `serve/qfn_read.cpp:581` and the start's warm commit, `serve/qfn_solo.cpp:86`).
Its products are `fc` (Table::Fc, K = 10,240) and `kv_project` (Table::Split, K = 2,048). The pack stores every one of them as
Q8_0 (pack meta `dflash2.tensors`). `Dflash2Drafter::gemm` (`dflash2.cpp:676`) sends a Q8 call that `q8mma::takes` to q8_mma,
which reads no workspace. `takes(Fc, 10240, T)` is true for every T (K is a multiple of 1,024), and `takes(Split, 2048, T)` is
false only for 33 to 96 rows (`q8_mma.cu:621`). So the workspace has to hold the calls of at most 96 rows; the log reads
"lane 1's window-gemm workspace ... 3.0 MiB". The old size took the maximum over all three formats at 2,048 rows. The same
kernels run on the same data, so numerics are unchanged. A workspace too small for a call is refused loudly by the window gemm
(`window_gemm.cu:428`), not used silently.

**LANE1_VMM (lane 1 mapped only while a read runs).** Lane 1's taps, packed rows, context rows and K/V rows (140 MiB) sit in
one reserved virtual range (`core::vmm`). Memory is mapped at load (for the warm commit), unmapped after the warm commit
(`qfn_solo.cpp:90`), mapped at the start of `QfnRead::read` and unmapped when it returns (`qfn_read.cpp:596-607`). Users of
lane 1, from source: (1) the prompt path's tap writes (`prefill/layer.cpp:128` and `:231`) inside `Prefill::run`, whose serve
callers are `QfnRead::read_part` (`qfn_read.cpp:615`) and `read_split` (`serve/prompt_split.cpp:292`, `:342`), both called
from `QfnRead::read`; (2) `commit(1, ...)` from that read's `on_chunk`, and the warm commit. `commit(1, ...)` synchronizes
its own stream before it returns (`dflash2.cpp:841`); `lane1_unmap` calls `cudaDeviceSynchronize` before unmapping, as
`free_own` does for the read's region. The virtual address never changes, so the pointer the prompt path holds
(`serve/verify.cpp:185`) stays valid. If the map finds no memory, the read asks `graph_room` for it and logs
"as04: the block drafter's prompt lane took ..."; that line appeared in no run. Measured: at the sixth read's start there
was 672 MiB free (default reserve), so the map fits beside the read. Note: the map takes free memory without consulting the
reserve, so during a read the free memory can dip up to 140 MiB below it. Correctness evidence on the GPU: state probe
isolation (six prompts read beside decoding slots, each answer equal to its solo answer) passes with the gate on, and the
response hashes equal c072w.

**SPEC_ROWS (verifier rows = slots x window rows).** A slot's window holds at most S rows (`QfnSession::max_window`,
`serve/qfn_session.cpp:70`), where S is `o.spec` after `cli/options.cpp:162` (spec + 2 for prompt lookup, at most 8). A round
packs at most `batch_rows() = min(kVerifyMaxT, max_t)` rows. So with six slots, dflash4 (S = 6) needs 36 rows, not the 48 the
default sizes for. `verify_window_rows` (`kernels/verify_kernels.hpp:51`) is the single sizing function the cache budget,
the verifier and the drafter's lane 0 all read, so they stay consistent ("window up to 36 tokens, 240.8 MiB"). Outputs are
identical (hashes). The fixed requests' proposed-draft counts moved by up to 6 against a one-repeat noise of 3
(as04-eq4); accepted counts stayed within noise. So the draft schedule can differ slightly; AS-06 should measure throughput.

**Reserve (flag, not an engine change).** `--vram-reserve-mib 128` is the engine's documented floor for a driver that fails
allocations instead of paging (`program/serve/state.hpp:86`, `kVramFloorMib`). It gives the K/V 572 MiB more before the cache
is touched. In the nine 128 MiB attempts: no allocation error in the engine logs, peak 31,679 to 31,810 MiB. The deployed
c072w runs with 1,024 MiB.

## Rejected candidates

- **R1. Prompt-read region shared with verification scratch.** Rejected because it cannot help and the lifetimes are
  incompatible. (a) It does not help: the region is held only between `lend` and `finish`. The memlog lines show it returned
  ("a read ends ... 4,813 MiB free", then 7,883 MiB). Reads 4 to 6 did not even take one: "a read lends cache slots ...
  its buffers need 3.02 GiB, 1.72 GiB is free and 1.68 GiB of it stays free" (floor = 700 MiB reserve + 1 GiB
  `kOwnHeadroom`), and a lent read gives its slots back at `finish` (free before and after the fifth read: 1,761.4 MiB both).
  The expert slots are lost at the sixth admission and during decode, with no region or loan held. (b) The
  lifetimes are incompatible: with whole-prompt reads the windows are paused during a read (`lend` sets `beside_ = false`,
  `qfn_read.cpp:310`). But the verifier arena carries state across rounds (`commit_`, `hist_snap_`, `tail_snap_`, and lane 0's
  taps feed the next draft), so laying the read's buffers over it would destroy committed state.
- **R2. Fewer lane-1 tap rows (`TAPROWS`, engine 1).** The pack's `dflash2.window` is 2,048 = `kTapRows`. After a prompt the
  drafter's sliding window reads the last 2,048 positions, so fewer rows would drop K/V the drafter attends to and change
  drafts. The gate clamped to the window, so it was measured as a no-op (lane 1 stayed at 2,048 rows; dflash8 9,668 exact)
  and removed in engine 2.
- **R3. Narrower verifier for dflash8.** 48 rows = 6 slots x 8 rows, all needed.
- **R4. Lane-1 commits in row blocks (smaller packed/context rows).** q8_mma picks its tile configuration by token count
  (`q8_mma.cu` `split()`, `fc` dispatch), so row blocks would change per-row reduction order. Not needed once LANE1_VMM frees
  the whole lane outside reads.
- **R5. Lower pool graph headroom (112 MiB).** Kept: with start graphs deferred, it is the room first-use captures take.
- **R6. Expert eviction or a smaller expert cache.** Excluded by the task.
- **R7. Init buffers.** The drafter's load staging (`q8_tmp`) is already freed after load (`dflash2.cpp`). The 68 MiB between
  the verifier and the batch graphs (slot init, solo window graphs) was not broken down further. No other load-only device
  buffer was found in the paths read (drafter, verifier, prompt read, graphs). `load/sessions.cpp` and
  `load/token_path.cpp` were not audited line by line.

## Capacity after (engine 3, all four gates unless noted)

Engine 3: `/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2`, bin sha256
`102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb`. Only attempts with six exact sessions count for a verdict;
inexact attempts are listed because their slot counts are still measurements (lower pressure).

| job | row | config | exact | at once | min_expert_slots | pool waits | peak MiB |
|---|---|---|---|---|---|---|---|
| as04-cap3 `20261209-200837` | ctl (gates off) | dflash8 | 6/6 | 6 | 9,668 | none | 31,375 |
| as04-cap3 | vmm only | dflash8 | 4/6, 4/6 | 6 | 9,855, 9,794 | none | 31,497 |
| as04-cap3 | all, reserve 700 | dflash8 | 6/6 | 6 | **9,982** | none | 31,498 |
| as04-cap3 | all, reserve 700 | dflash4 | 6/6 (and 4/6 at 10,103) | 6 | **10,007** | none | 31,450 |
| as04-cap3 | all, reserve 256 | dflash8 | 6/6 | 6 | 10,227 | none | 31,811 |
| as04-cap3 | all, reserve 256 | dflash4 | 5/6, 5/6 | 6 | 10,240, 10,240 | none | 31,701 / 31,745 |
| as04-cap3 | all, reserve 128 | dflash8 | 3/6, 4/6 | 6, 5 | 10,240, 10,240 | none | 31,744 / 31,789 |
| as04-cap3 | all, reserve 128 | dflash4 | 5/6, 4/6 | 6 | 10,240, 10,240 | none | 31,705 / 31,679 |
| as04-cap4 `20261209-203955` | all, reserve 128 | dflash8 | 5/6, 5/6, **6/6** | 6 | 10,240 (all three) | none | 31,810 (exact run) |
| as04-cap4 | all, reserve 128 | dflash4 | 5/6, **6/6** | 6 | 10,240 (both) | none | 31,773 (exact run) |
| as04-cap4 | all, reserve 256 | dflash4 | 5/6, 4/6, 5/6, 3/6 | 6 | 10,240 (all four) | none | 31,639 to 31,709 |

Earlier engines (attribution, same configuration):

| job / engine | row | dflash8 | dflash4 |
|---|---|---|---|
| as04-cap `20261209-181817`, engine 1 | ctl | 9,725 (5/6) | 9,719 (5/6) |
| | TAPROWS=1088 | 9,668 (6/6) | 9,738 (5/6) |
| | GRAPH_MIB=0 | 9,886 (5/6) | 9,890 (5/6) |
| | both | 9,807 (6/6) | 9,903 (4/6) |
| as04-cap2 `20261209-191052`, engine 2 | ctl | 9,779 (3/6), 9,725 (5/6) | 9,749 (5/6), 9,762 (3/6) |
| | LANE1_WS | 9,839 (5/6), 9,862 (4/6) | |
| | SPEC_ROWS | | 9,737 (6/6) |
| | WS + SPEC_ROWS + GRAPH_MIB=0 | 9,979 (5/6), 9,899 (6/6) | 9,954 (5/6), 10,016 (4/6) |
| | same, reserve 256 | 10,219 (4/6), 10,149 (6/6) | 10,185 (6/6) |
| | same, reserve 128 | 10,225 (6/6) | 10,240 (5/6), 10,240 (6/6) |

Inexact runs end early on the chat template's stop text. The Python server stops on it even with `--eos-ids 248319`
(`serve/service.py` `stop_ids`), and `logit_bias` is refused beside other slots. So their slot counts can be higher than an
exact run's (less K/V). That is why the jobs repeat a config until one attempt is exact.

## Equivalence and state

| job | engine / gates | result |
|---|---|---|
| as04-eq `20261209-181817` | engine 1, TAPROWS + GRAPH_MIB=0, FP32 indexer | succeeded: spec0 and dflash8, 5 kinds each, response hashes equal c072w (10 of 10) |
| as04-eq2 `20261209-191052` | engine 2, WS + SPEC_ROWS + GRAPH_MIB=0 | unsuccessful: hashes equal c072w 15 of 15 (spec0, dflash8, dflash4); the job's extra check (identical "drafts accepted A of B" between gates off and on) failed, and that check turned out to sit below run-to-run noise (as04-eq4) |
| as04-eq3 `20261209-200837` | engine 3, all four gates | unsuccessful for the same draft-count check; hashes equal c072w 15 of 15 |
| as04-eq4 `20261209-200939` | engine 3, repeat of gates off | unsuccessful: noise floor from one repeat is accepted 3 / proposed 9 (dflash8) and 2 / 3 (dflash4). Gates moved dflash8 by 1 / 8 (within noise) and dflash4 by 2 / 6 (proposed count above noise; SPEC_ROWS is the dflash4-only change) |
| as04-state `20261209-181817` | engine 1 | unsuccessful: isolation, retrieval, cancel ok in gates-off, gates-on and gates-on FP8; reuse warm != cold in all three (also on c072w in as01-state2) |
| as04-state2 `20261209-191052` | engine 2, gates on (df8 FP32, df8 FP8, df4 FP8) vs gates off | succeeded: isolation, cancel, retrieval ok in all four runs; reuse result equal to gates off, cached tokens 14,796 to 14,797 |
| as04-state3 `20261209-200837` | engine 3, all four gates | succeeded: same checks, same result |

c072w control: `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, sha256
`9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5`.

## Engines and builds

| engine | Basalt commit (`/tmp/wt-as04`, branch as04) | patch dir commit (`.worktrees/as04`) | store path | bin sha256 | tests attr ctest |
|---|---|---|---|---|---|
| 1: TAPROWS, GRAPH_MIB, MEMLOG | 140fcdb4 | f7875ef | `/nix/store/50qhqz1zc56zm04l7mw50lmsi9qjsb8l-basalt-qwen4-as04-0.7.2` | `6b00b2a8b4581d3a20bc05c8080e78b03ff2dd065d4c741562a39ec57a479cf2` | built (`ckjq6nrp...-as04-tests`) |
| 2: + LANE1_WS, SPEC_ROWS, - TAPROWS | dfa5eb59 | d1cd3af | `/nix/store/gnhjx0z6wacn8sbiyfwyqf99qxhs5ga2-basalt-qwen4-as04-0.7.2` | `f316df29dc23d6f2fb03c92d8f32ad1e93113076daef9e79e5176ff7ef622aa1` | 132/132 passed incl. `as04_sizing_test` (`68799ra8...`) |
| 3: + LANE1_VMM | 8d9ebfb7 | 9523c47 | `/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2` | `102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb` | 132/132 passed incl. `as04_sizing_test` (`jdhfnp1w...`) |

Flake attributes: `basalt-as04`, `basalt-as04-tests` (`as04 = asHk ++ [ ./patches/overclock/as04 ]`). Built with
`tools/infra/sched.py build .worktrees/as04 basalt-as04 basalt-as04-tests`; engine 3 was rebuilt on gremlin-2/3 only
(`FOXFIRE_HOSTS`) because gremlin-4's gcroot manifest was at its 60 GB cap.

## Recommendation for AS-06

Adopt as arm E for six-session maximum-context DFlash2:
`BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_GRAPH_MIB=0`, plus
`BASALT_QWEN4_AS04_SPEC_ROWS=1` for depths below 8. Run them with `--indexer-fp8`, `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1` and
`--vram-reserve-mib 128`. That is the only measured configuration with all 10,240 experts resident for both depths. At the
default reserve, keep the gates: they recover 314 slots at depth 8 (9,668 to 9,982; depth 4 reached 10,007), but the
configuration still evicts experts.

What AS-06 should measure, because AS-04 did not:
- throughput with the gates (first-use graph captures, the per-read map/unmap and its device sync, SPEC_ROWS' draft counts
  at depth 4);
- the 128 MiB reserve under the real agent corpus (pictures, longer runs, many window row counts), since every 128 MiB run
  here was the synthetic counting prompt.

`BASALT_QWEN4_AS04_MEMLOG=1` is diagnostic only; leave it off. At the deployed 149,504-token context the deficit does not
arise, so the gates are optional there.

## Every gpuq job used

| job id | state (read) | what it gave |
|---|---|---|
| 20261209-174039-as01-cap2 | unsuccessful (its spec0 verdict row had a session stop early) | the baseline deficit (dflash8 9,668) |
| 20261209-181817-as04-cap | unsuccessful | engine 1 capacity rows |
| 20261209-181817-as04-eq | succeeded | engine 1 equivalence |
| 20261209-181817-as04-state | unsuccessful (reuse, as on c072w) | engine 1 state |
| 20261209-191052-as04-cap2 | unsuccessful | engine 2 capacity rows (harness defect: two configs shared one JSON; numbers from the job's stdout) |
| 20261209-191052-as04-eq2 | unsuccessful (draft-count check) | engine 2 equivalence, hashes 15/15 |
| 20261209-191052-as04-state2 | succeeded | engine 2 state |
| 20261209-200837-as04-cap3 | unsuccessful (default reserve does not reach 10,240) | engine 3 capacity rows |
| 20261209-200837-as04-eq3 | unsuccessful (draft-count check) | engine 3 equivalence, hashes 15/15 |
| 20261209-200837-as04-state3 | succeeded | engine 3 state |
| 20261209-200939-as04-eq4 | unsuccessful (dflash4 proposed count above one-repeat noise) | draft-count noise floor |
| 20261209-203955-as04-cap4 | succeeded | reserve 128: 10,240 exact for dflash8 and dflash4 |

Job scripts: `tools/aftershock/jobs/job_as04_{cap,cap2,cap3,cap4,eq,eq2,eq3,eq4,state,state2,state3}.sh` (each gated on its
engine's sha256; verdicts from the measured JSON fields). Outputs on esnixi under `/var/lib/foxfire/aftershock/`:
`cap4` to `cap7`, `eq4` to `eq7`, `state4` to `state6`.
