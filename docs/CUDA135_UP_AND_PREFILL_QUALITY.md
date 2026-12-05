# CUDA 13.5 upstream build, device-planned MoE and prefill qualification cells (OVERDRIVE phase 2 FEAT-005)
Nothing here ran on a GPU. Evidence classes are kept apart: **source-derived** (read from upstream bd262913), **compiled** (built and inspected on gremlin-1, a compile host only), nothing measured.

## UP135 build (compiled)
Flake output `basalt-upstream-cuda135` = the `engineUpstream` source and `series.upstream` with `cudaPackages_13_5` (one `mk` parameterization, no second branch). Built from commit 2354863 on gremlin-1.
| | UP (CUDA 13.3) | UP135 (CUDA 13.5) |
|---|---|---|
| store path | `/nix/store/3wvf43i6...-basalt-qwen4-upstream-assimilation-0.6.2` | `/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2` |
| `bin/basalt` SHA-256 | `91d60ed1...` | `e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79` |
| NAR hash | `sha256-aJsZN/M0Q9M348UwSak7XED2d3dyguRshkl/C2x69VM=` | `sha256-i2xJVU/M46YueVLiu7A69ViwGzYTTf7WRY/Y5NZOqvM=` |
Both binaries carry 104 cubins (100 `sm_120`, 4 `sm_120a`) and 100 PTX files (`sm_120`): sm_120 SASS is present in both; no sm_89 code. UP135 is not yet in esnixi's store (owner constraint: copy and NAR-verify before a frozen plan references it).

## Static comparison (`results/wildfire/overdrive2/up-cuda135-static.json`, tools/wildfire/sass_compare.py)
3978 functions in UP, 3980 in UP135, 3978 matched, none missing, 2 added (`cub` `DeviceRadixSortInitKernel`). Instructions 8,868,656 to 8,808,096, code 141.9 MB to 140.9 MB, LDL 23,631 to 21,256, OMMA 576 unchanged (10 native E2M1 functions both). 53 functions gain a new spill or stack (mostly `mul_mat_q`). Spotlight: `dm_vram_tma_kernel` registers 92 to 123 (+41), `dm_gu_kernel` +31 (255 cap), `hc_fused_kernel` +20, `dm_peer_kernel` unchanged at 64. A static comparison cannot rank 13.5; the ABBA cells do.

## PR 1293 / 1284 (source-derived, in the pin)
Both are ancestors of bd262913 (FEAT-001), so no candidate series was built. One card, 512-wide experts, top-8: `dm_init` allows `min(16, 128/8) = 16` rows (peers keep 12). The tail is off when every expert is resident, with no host residency table, with a window above the cap, or for an unsupported format, and there is no switch to turn it off at the same placement. The compiled kernels the path launches (`dm_route_kernel`, `dm_combine4_kernel`, `dm_vram_kernel`, `dm_vram_tma_kernel`, `dm_gu_kernel`) exist in both binaries. Dispatch proof cells: `dplan-nsys-mixed-up` (not-all-resident, `--expert-cache 4096`), round latency `dplan-round-mixed-up`, reference `dplan-round-resident-up` (not like-for-like); the 9 to 16 row windows are `verify-rows-gt8-mixed` in server-cells.json. A like-for-like tail-off arm needs a patch (0013) that was not written: no evidence yet that the tail is worth isolating.

## PR 1227 (source-derived, in the pin)
Platform independent: the `one_card_chunks` head/tail fix and the MMQ fallback scratch sized for `FP4_MIN_TOKENS - 1` rows (about 410 MiB claimed). Windows-motivated: the `cudaStreamQuery` flushes in `run.hpp` and `stream.cpp` and the progress beat. All are active in UP; no patch. The `pq-alloc-*` cells measure the workspace per chunk.

## Cells
`cuda135-cells.json` (15): ABBA `c135-dec8K-*` and `c135-pf32K-*`, nsys pairs, dplan cells. `prefill-quality-cells.json` (25): `pq-q-*` task quality, `pq-lat-*` concurrent decode P50/P95/P99, `pq-alloc-*` workspace, `pq-tok-*` token identity (diagnostic only). The auto chunk is derived at run time (`prompt chunk auto: N tokens`), not a constant. Task checks: `tools/wildfire/task_eval.py` (structured, tool call, coding in a sandboxed subprocess, retrieval), CPU-tested with canned outputs. Generator: `tools/wildfire/gen_cuda135_cells.py`.
