# FOXFIRE TENSORFIRE: expert routing and batching source audit (directive section 6)

Read-only source audit of the MoE path in `work/upstream/basalt` at bd262913 (the upstream pin), plus the measurement design. Citations are `path:line` in that tree and are checked by `tests/wildfire/test_foxfire_audit_docs.py`.
Nothing here ran on a GPU, and **no replacement kernel is built or proposed**: the directive says not to build one until measurements establish the bottleneck, and nothing measured yet does.

## 1. Which MoE implementation runs in our configuration

The pin has two expert paths.

| Path | Code | Runs when |
|---|---|---|
| Device-planned MoE tail ("dm", `dec_moe`): route kernel, device-side plan, per-tier groups, ring for the CPU pool and a peer card, staged copies of missed experts | `src/models/qwen4exp/kernels/dec_moe_host.cuh:8` (`dec_moe_route`), `:54` (`dec_moe_glue`), `:402` (`dec_moe_vram`); plan struct `include/basalt/models/qwen4exp/kernels/dec_moe.hpp:38` (`DmPlan`, `kDmCap` 128 entries at `:26`) | some experts are outside VRAM. `dm_init` refuses it when every expert is resident: `src/models/qwen4exp/decode/verify/expert_resources.cpp:75` |
| Zero-doorbell grouped path: the router writes the resident plan, the grouped native kernels read it | `src/models/qwen4exp/decode/verify/record_layer.cpp:303` (`route_planned`), `src/models/qwen4exp/decode/verify/record_moe.cpp:141` to `:144` (`ar_on()` branch), `native_expert_grouped` at `src/kernels/cuda/iq_kernels.cu:3799` | every expert of the stage is in VRAM (`src/models/qwen4exp/decode/verify/lifecycle.cpp:373` to `:383`) |

Our full-profile configuration is the second one. The working run's engine log says `the device-planned MoE tail is off: every expert is resident` and `100% VRAM resident: zero-doorbell graph`. So the device-planned implementation the directive names exists in the pin and is compiled in, but it does not execute here; its 128-entry cap (`kDmCap`), its 12-row (`kVerifyDmMaxT`, `include/basalt/models/qwen4exp/kernels/verify_kernels.hpp:33`) and 16-row (`kVerifyDmMaxRows`, `:36`) limits are not the boundary that matters for a fully resident run. The router plan has its own bound: `n * K <= kRoutePlanMax` = 1024 entries (`include/basalt/models/qwen4exp/kernels/native_router.hpp:35`, `record_layer.cpp:303`), so up to 64 packed rows (`kVerifyMaxT`, `verify_kernels.hpp:24`) times K fit.

## 2. What the grouped path does with 1, 2, 4 and 6 sessions' rows

* The window's R rows route in two launches (a multi-row router GEMV that reads the router weight once, and the top-K with the plan): `record_layer.cpp:303` to `:319`.
* The plan groups entries by expert. `native_expert_grouped(L, ptr, start, counts, dst, tok, cap, cap, ...)` is called with `cap_groups = cap_entries = R * K` (`record_moe.cpp:49` to `:55`), and launches gate/up and down grids with `grid.y = cap_groups` (`iq_kernels.cu:3709`, `:3711`, `:3782`, `:3783`): one block row per possible group; rows beyond the real group count read `n_groups` and idle.
* Gate/up for NVFP4 at n_embd 2048 is `native_gu_multi_kernel<40, false, 128>` (`iq_kernels.cu:3239`); down at n_ff 512 is `native_down_sub8_kernel<40, false, 32>` (`iq_kernels.cu:3292`). Both are integer-dot (dp4a) kernels, not block-scaled Tensor Core kernels: the Tensor Core NVFP4 grouped kernels are gated by `n_embd == 2304 && n_ff == 1152` (`iq_kernels.cu:3727`, `:3784`) and the int8-MMA gate/up is compiled out (`constexpr int g_gu_mma = 0`, `iq_kernels.cu:3111`).
* "Multi" kernels decode each weight row once and apply it to every entry of the group (`include/basalt/kernels/iq_kernels.hpp:136`). So there is no separate "small-M GEMV" and "large-M GEMM" implementation for this shape: one kernel family serves every row count, and an expert chosen by one row behaves as a GEMV (one entry per group) while an expert chosen by several rows reads its weights once for all of them.
* The 1 to 2 session boundary changes nothing in this path (same kernels, the cap and `grid.y` scale with R). What it changes is the data: how many distinct experts the R x K entries name, which determines how much weight traffic is shared. That is exactly what patch 0017 measures.
* Native FP4 versus fallback: the layer's format decides (`native_expert_layout(f.gu_type, f.d_type, ...)`, `record_moe.cpp:52`; `expert_layout().native` at `record_layer.cpp:440`). `note_fallback(...)` calls record when a layer drops to a fallback (`record_layer.cpp:260`, `record_moe.cpp:79`, `record_gdn.cpp:101`); the engine prints them. For this pack the engine log line `experts NVFP4/NVFP4, layers 0-39: decode device-planned tail + grouped kernels` says every layer is native NVFP4.

### Expert residency versus expert-weight reuse

| | Residency | Reuse |
|---|---|---|
| Question | is the expert's weight in VRAM at all | is one read of that weight applied to more than one routed entry |
| Established by | engine lines `expert cache N slots`, `pre-filled N of N slots from the profile`, `100% VRAM resident` (`tools/wildfire/dflash2_vram_budget.py residency`, `runtime_gates.gate_expert_residency_lines`) | patch 0017: per window `unique_per_layer` against `entries`, `tokens_per_expert`, `shared_mean` |
| What it does not tell | whether each window reads each expert once or repeatedly | whether the experts sit in VRAM |
| Both true, no gain | an expert chosen by one row is resident and read once for one entry: the weight traffic per entry equals the weight bytes, same as a per-row GEMV | |

A fully resident run therefore has residency 100% by construction. Whether more sessions raise the weight traffic efficiency is a reuse question and is not answered by the residency lines.

## 3. Measurement table: every directive quantity

`counters` = patch 0017 `expert` record fields (category `expert`, perturbing: one counting kernel per MoE layer, 40 more graph nodes). `derive` = computed offline. Tool: `tools/wildfire/sched_events.py experts`.

| Directive quantity | Source | Field or derivation |
|---|---|---|
| Selected experts per sequence | counters | `seg_selected_mean[i]`: mean over layers of the distinct experts selected by segment (sequence) i; the per-row bitmask is the input (`include/basalt/models/qwen4exp/kernels/expert_stats.hpp`, `summarize_experts`) |
| Unique experts across the batch | counters | `unique_per_layer[l]`, `unique_total`, `unique_mean` |
| Expert overlap between sequences | counters | `overlap_mean` (mean pairwise intersection over the smaller set), `shared_mean` (experts selected by two or more sequences, mean over layers); null with one sequence |
| Tokens routed per expert | counters | `tokens_per_expert` histogram `[1, 2, 3-4, 5-8, 9+]` entries per (layer, expert) and `tokens_per_expert_max` |
| Routing occupancy distribution | counters | `occupancy_mean` = routed entries per unique expert; the histogram above is the distribution |
| Padding and unused computation | counters + source | `pad_entries` = `cap` (128) minus entries when the device-planned tail runs, else null. In the grouped path padding is the launch's idle block rows: `grid.y = R * K` against `unique` real groups, so unused block rows per launch = `R * K - unique_per_layer[l]` (derive) |
| Expert-weight bytes read | derive from counters | `weight_bytes_unique` = sum over layers of unique experts x `blob` (an upper bound: `blob` is the largest expert blob, `hits.blob`), which is what a grouped kernel reads |
| Repeated expert-weight reads | derive from counters | `weight_bytes_per_entry` (every entry reads its expert, the per-row bound) minus `weight_bytes_unique` = `repeat_bytes_avoided`. Whether the kernel actually avoids them is the "multi" kernels' contract (`iq_kernels.hpp:136`), checked by comparing measured expert-kernel bytes (ncu, not part of this stage) with `weight_bytes_unique` |
| Effective memory bandwidth | derive | `weight_bytes_unique` per window / the expert kernels' union time per window from the Nsight trace (`sched_events.py experts --kernel-ns`). The counters give bytes, never time |
| Native FP4 versus fallback dispatch | source + log | per layer: `native_expert_layout` result and `note_fallback` lines in the engine log; path id in the `kpath` record (`device_planned_tail`, `zero_doorbell`) |
| Time in expert computation and routing | trace | kernel families from `nsight/report.py family` (`route*` = routing, `native_gu*`/`native_down*` = experts); the scheduler event's `t_ns`..`t_end_ns` gives the window interval to intersect with |
| Small-M GEMV versus GEMM mixture | source | none exists for this shape (section 2): one multi-entry kernel family; the observable is `tokens_per_expert` (entries per group) |

## 4. Does multi-sequence execution lose an efficient small-M kernel?

Source answer: no kernel is lost, because no separate small-M kernel exists for NVFP4 at 2048 x 512; the same `native_gu_multi_kernel<40, false, 128>` and `native_down_sub8_kernel<40, false, 32>` run at every R. What can differ is the work per launch: grid.y grows with R * K, and the share of idle block rows grows when entries rarely coincide. `source-derived`.

What the source does not settle: whether those kernels are bandwidth-efficient at 1 row (K groups, each a GEMV over 512 x 2048 NVFP4 weights), and whether two sessions' 2K groups spread over the SMs the same way. Both are `needs graph-node trace` plus patch 0017's counters, and kernel-level bandwidth needs a profiler run that is outside this stage.

## 5. Sync sites that gate expert work

Listed with every other synchronisation in `docs/FOXFIRE_SCHEDULER_INSTRUMENTATION.md`. Experts have none of their own in the all-resident path: the plan is written on the device (`native_router_plan`) and read by the grouped kernels in the same graph, so no host doorbell is involved (`record_moe.cpp:141`). The doorbell syncs (`layer_rings`) exist only with experts outside VRAM.

## 6. What this audit does not claim

* No claim about bandwidth, overlap or reuse values: none was measured. They are produced by the H-01 and concurrency plans.
* No claim that expert execution is or is not the bottleneck. The directive asks for it as a primary diagnostic; this stage supplies the counters and the table, not a conclusion.
* No replacement kernel, no tuning of `kStreamWide`, `kNvMaxGroups`, `GU_ROWS` or the grid strides.
