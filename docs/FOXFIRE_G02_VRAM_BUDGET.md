# FOXFIRE G-02 explicit VRAM budget (directive section 8)

The engine refused G-02 with `verify: needs the profile-filled VRAM expert tier (the model file's profile and --expert-cache); with --expert-cache auto, no VRAM was left for it`. Tool: `tools/wildfire/dflash2_vram_budget.py` (test: `tests/wildfire/test_dflash2_vram_budget.py`, the G-02 and G-01 engine logs as fixtures). Evidence classes: `log` (an engine line), `source` (pin bd262913), `derived` (arithmetic), `difference` (the gap between two log lines, not attributed). No GPU ran for this document.

## Why `--expert-cache auto` "fails": it does not fail on VRAM

1. The G-02 engine log shows the sizing succeeded: `expert cache auto: 26.46 GiB free, 1024 MiB reserved (+0 MiB for the draft head, +158 MiB for what loads after) -> 10240 slots`, then `expert cache 10240 slots, 16.88 GiB of VRAM`, `pre-filled 10240 of 10240 slots from the profile`, and only then the error.
2. Replaying the engine's formula (`src/models/qwen4exp/load/cache_size.cpp`: slots = (free - reserve) / slot bytes, capped at the profile) with the logged inputs returns 10,240 (`auto_replay_matches_log`). Uncapped it would allow more than the whole profile: there was room.
3. The failing test is not a byte count. `src/models/qwen4exp/decode/verify/lifecycle.cpp:143` fails when `hits.d_res == nullptr || hits.cache_base == nullptr || hits.blob <= 0`: the verifier's device residency table is null.
4. That table is filled only when graphs are captured with the CPU pool on: `src/models/qwen4exp/load/token_path.cpp:235` (`graph_hits = hit_fn != nullptr && !profile.empty() && !o.no_pool`) and `token_path.cpp:236` (`if (graph_hits && !o.no_capture)`), and `token_path.cpp:129` forces `--no-pool` with `--no-capture`. G-02 ran `--no-capture --no-pool` (its banner says so), so the table was null whatever `--expert-cache` said.
5. The error message blames VRAM (`lifecycle.cpp:143` text); it is wrong about the cause here. The working run G-01 had the same sizing (26.46 GiB free, 10,240 slots) with capture and the pool on and reported `9483 MiB of VRAM free with everything loaded`.

**H2 is confirmed from source:** the diagnostic flags remove the verifier's expert tier. Raising the cache or cutting the reserve would not have helped, and neither is done.

## Budget of the corrected first-draft cell

The corrected cell drops `--no-capture` and `--no-pool` (the dump needs neither: patch 0018, `docs/FOXFIRE_DFLASH2_ZERO_PROPOSAL_INVESTIGATION.md`), keeps `--drafter dflash2 --dflash2-weights bf16`, the profile, and `--vram-reserve` at its default (never lowered). Table (MiB; `dflash2_vram_budget.py budget ... --markdown`):

| item | MiB | evidence | note |
|---|---:|---|---|
| free VRAM after weights and the slot sessions | 28,897.3 | log | 28.22 GiB, `slots: ... GiB free` |
| hyper-connection 8-bit copies | -347.0 | log | `hc8: ... 347 MiB of VRAM` |
| BF16 drafter: weights | -753.7 | log + derived | `device_weight_bytes` 790,757,456 |
| BF16 drafter: ring set (1 session) | -10.3 | derived | `dflash2_capacity.ring_bytes` |
| BF16 drafter: two tap/commit lanes | -280.0 | derived | `plan_bytes` counts one lane's taps; `load()` allocates two full lanes |
| not attributed (head screen copy, logits, workspace, context growth) | -411.2 | difference | 28.22 - 26.46 GiB less the three lines above; no log line names these bytes |
| **free VRAM when the expert cache is sized** | **27,095.0** | log | 26.46 GiB |
| required verification expert tier (10,240 profile slots) | -17,280.6 | log | 16.88 GiB; `lifecycle.cpp:143` requires it |
| safety reserve (`--vram-reserve`, not lowered) | -1,024.0 | log | |
| what loads after the cache (verify windows, graphs, lazy kernels) | -158.0 | log | the draft-head term is +0 for DFlash 2 |
| **margin after the cache and the reserve** | **+8,632.5** | derived | positive: the whole profile fits with the reserve intact |

* Target weights (18.9 GiB on cuda0 per the banner, 347 MiB hc8 copies, 1.07 GiB native projections) are inside the 28.22 GiB figure: the budget starts from what the engine reports free after them, not from a total it would have to guess.
* Diagnostic-mode allocations: **0 device bytes.** The dump copies to host vectors and `.npy` files; the host side holds at most (2048 + 64) rows x 5 taps x 2048 x 4 B = 86.5 MB.
* Context allocations: KV is 0.06 GiB per slot at 8192 tokens (log line `1 slots: 0.06 GiB of KV cache and state per slot (8192 tokens)`); the engine backs 4,096 cells regardless. The smallest context valid for feature extraction: `max(4096, ceil((prompt + max_new + block 8 + margin 64) / 2048) * 2048)`: the drafter's sliding window is 2048 and its block 8, and the tap rows it needs are positions of the same sequence, so they fit whenever the sequence does. For the natural workload (prompts under 1,000 tokens, `max_new` 512) that is **4,096**. G-01 ran 8,192 and was valid; the saving of the smaller context is at most 0.06 GiB against a margin of 8.4 GiB, so the choice moves nothing in the budget and 8,192 is an acceptable fallback if 4,096 is refused at start.
* Runtime workspace and graphs: the working run's own measurement, after everything loaded: 27,095 - 17,281 - 9,483 = **331.5 MiB** loaded after the cache (verify buffers 114.4 MiB, the 1- to 8-token window graphs, lazy kernels, the prompt path's 188 borrowed slots). It sits inside the +158 MiB the sizing holds back plus the margin.
* Safety reserve: 1,024 MiB, as in the engine's default. After everything loaded the working run had 9,483 MiB free: 8,459 MiB above the reserve.

### Explicit slot count

`--expert-cache 10240` (the profile's full size, equal to what `auto` resolved to, so the budget is explicit rather than inferred). The rule the tool applies: the profile's slot count when the margin after cache and reserve is positive, otherwise the largest profile prefix that leaves the reserve, never a lower reserve. With a negative margin it returns no count (`test_no_blind_increase_when_the_margin_is_negative`).

## Residency verification

The corrected cell's evidence must contain the engine lines `expert cache N slots`, `pre-filled N of N slots from the profile` and `100% VRAM resident` (or `experts live in VRAM ... (100%)`), with the fill equal to the cache and no `needs the profile-filled VRAM expert tier` line: `runtime_gates.gate_expert_residency_lines`, applied to cells whose id starts with `h03-first-draft` (`RESIDENCY_LINES_CELL_PREFIXES`). On G-01's log it passes; on G-02's it fails (the engine stopped before it printed the residency summary and printed the refusal instead).

## The no-capture / no-pool relationship

Kept, as a validated constraint rather than an assumption: the engine itself refuses `--no-capture` without `--no-pool` (`token_path.cpp:129`; the uncaptured token path has no CPU expert pool hook), `runtime_gates.check_diagnostic_flags` rejects that pair at freeze time, and it rejects either flag together with a drafter, because the verifier cannot run without the tier. A GPU-only-floor cell (`--no-capture --no-pool`, no drafter) stays legal.
