# GHOSTWIRE: the device-to-host activation copies of prefill (OVERDRIVE FEAT-003)

Evidence classes: **trace** (Campaign R Nsight Systems, c256 and c1024 prefill of 15,798 tokens), **source** (control `53aa09a6`), **compiled** (candidate builds), **not measured** (avoidable wall time, candidate behaviour at runtime, c4096 and c8192 copies).

## 1. What the trace shows

`python3 tools/wildfire/ghostwire_d2h.py <sqlite> --chunk <c>` (CPU only, one sqlite file):

| trace | D2H copies | D2H bytes | pinned-destination copies of T x 2048 x 4 B | share of D2H bytes | streams |
|---|---|---|---|---|---|
| `nsys_prefill_16K_c1024` | 981 | 5,190,726,800 (4.834 GiB) | 640: 600 x 8,388,608 B (T = 1024), 40 x 3,588,096 B (T = 438) | 99.73% | 26 (the 640), 27 and 7 (341 small pageable copies) |
| `nsys_prefill_16K_c256` | 2,821 | 5,190,726,800 (4.834 GiB) | 2,480: 2,440 x 2,097,152 B (T = 256), 40 x 1,490,944 B (T = 182) | 99.73% | 26 (the 2,480), 27 and 7 |

The two traces move the **same total** (4.834 GiB, the 4.82 GiB of the directive) at different copy counts: the amount is set by the prompt, not the chunk size. 15,798 tokens x 40 layers x 8,192 B = 5.18 GB = 4.83 GiB, so the copy is **one full-width fp32 row per token per layer** (2,048 x 4 B = 8,192 B), every layer, every token. Chunks: c1024 has 15 full + 1 tail chunk of 438 (16 x 40 = 640 copies); c256 has 61 full + 1 tail of 182 (62 x 40 = 2,480).

Host pattern of every one of these copies (API correlation ids, same host thread): `cudaEventRecord > cudaStreamWaitEvent > cudaMemcpyAsync* > cudaEventRecord > cudaStreamSynchronize`, memory kinds device -> pinned. The `cudaStreamSynchronize` that follows is the routing read of the same layer on the compute stream, not a wait for the copy (the copy is on stream 26 and its completion is recorded as an event, `cpu_ev_x`). Host time in those synchronizations: 0.76 s (c1024), 0.34 s (c256) of summed call duration; this is call duration of the routing wait, not time attributable to the copy.

## 2. Root cause (source, `third_party/basalt/src/models/qwen4exp/prefill`)

| item | answer | line |
|---|---|---|
| issuing call | `cudaMemcpyAsync(m.cpu_x, m.mixed, T*N*4, DeviceToHost, m.cpu_s)` after `cudaEventRecord(cpu_ev_in, m.cs)` + `cudaStreamWaitEvent(cpu_s, cpu_ev_in)`, then `cudaEventRecord(cpu_ev_x, cpu_s)` | `cpu_experts.cpp:49-52` |
| source GPU buffer | `m.mixed`: the layer's hidden-state rows that feed the router and the experts (the router projection reads `mixed_bf`, its bf16 form, in `routing.cpp`), T x N fp32, N = 2048 | `cpu_experts.cpp:51` |
| destination | `m.cpu_x`, page-locked (`cudaHostAlloc`), grown to T x N floats | `cpu_experts.cpp:26-35` |
| stream and sync | `m.cpu_s` (non-blocking), ordered after the compute stream by an event; completion event `cpu_ev_x` | `cpu_experts.cpp:36-52` |
| caller | `Group::group()`, **before** the routing result is read and before `cpu_select()` decides anything | `routing.cpp:63` |
| gate | `cpu_maybe = cpu_pool_ != nullptr && !stream_all && m.src != nullptr && lay.native && next_ == nullptr && stage_lb_ == 0` | `experts.hpp:213` |
| CPU consumer | `cpu_start()`: a worker thread does `cudaEventSynchronize(cpu_ev_x)`, then quantizes `cpu_x` rows of the tokens the CPU experts read and runs `run_split_multi_native`. It runs only when `rows_cpu > 0` | `cpu_experts.cpp:90-146` |
| subsystem | the **CPU share of prompt experts** (routed experts computed on host threads during streamed prefill). Not routing, not hyper-connections, not expert streaming itself (that is DMA host -> device), not the KV |  |

Why the data leaves the GPU: if a CPU expert will compute some rows, its input activations must be on the host. `cpu_select()` picks those experts only after the routing is known, but the download is issued before the routing is known so that it overlaps the routing readback. The download is therefore speculative: it is paid every layer whether or not any expert is chosen for the CPU.

Why it is never consumed in Campaign R (source plus log): `cpu_select()` accepts only experts outside the VRAM cache, with few rows, whose blob is host-pinned or has no file extent (`cpu_experts.cpp:59-72`). The R0 pack serves experts from files by DMA, so no candidate qualifies, `n_cpu` stays 0, `rows_cpu` stays 0, `cpu_start()` skips the thread. Every Campaign R prefill log reports `on the CPU 0 (share 0.00)` (c1024: "experts streamed 9174 (9174 by DMA, host 14.6 ms) ... on the CPU 0"; c4096 and c8192 the same), so the 4.83 GiB were copied and thrown away. The pool is set because `--no-pool` is not passed and `--prefill-cpu-share` defaults to 0.6 (`load/prefill.cpp:73`, `options.hpp:96`).

Mathematical purpose: none for the result. The consumer computes expert products for rows routed to CPU experts; with zero such rows, no downstream value depends on `cpu_x`.

**Predictions to check, not facts**: (a) chunks of 6,144 or more tokens take `stream_all` (`kStreamAllMinDefault = 6144`, `prefill.hpp:91`), so `cpu_maybe` is false and c8192 should show **zero** such copies. The Campaign R c8192 run was not traced under nsys, so this is untested. (b) c4096 and c2048 (below the threshold) should show the same 4.83 GiB. (c) Avoidable wall time is unknown: the copy is on a side stream and the 129 ms elapsed sum at c1024 is not exclusive time; it may be near zero if the copy hides behind routing. It must be measured as prefill wall time with and without the candidate.

## 3. Candidates (independently selectable)

**A. Patch 0005** (`patches/basalt/0005-qwen4exp-ghostwire-skip-unused-cpu-download.patch`, series `patches/basalt/series.ghostwire` = 0001 + 0005 on the control, flake output `basalt-ghostwire-candidate`): `cpu_download()` is called after `cpu_select()` and only when `n_cpu > 0`; `walk()` records `cpu_gev[0]` only when `n_cpu > 0` because the events are now created by `cpu_download()` on first use. It changes source, not behaviour of the numeric path: with `n_cpu == 0` nothing reads `cpu_x`. When CPU experts are used, the same data is copied from the same buffer on the same stream; the copy now starts after the host routing sync instead of during it, so a configuration that does use the CPU share starts the copy later (a cost to measure there; it does not apply to the R0 configuration). No flag, no env.

**B. Flag-only `--no-pool`** on the control binary, read from `load/token_path.cpp:48,95,110,129`: it also removes the decode-side R4 hit path (`o.expert_cache > 0 && !o.no_pool` allocates the hit scratch; `hit_fn` is null with no pool; `graph_hits` is off) and `--no-capture`, `--dump-routing` change meaning. It is a different decode graph, so it is **not** a clean ghostwire candidate for a combined prefill and decode run. Usable only as a prefill-only isolation cell (generate with a tiny `--max-new`) to see the pure-GPU prefill; the server path has the same switch (`serve/prompt.cpp:46`, `serve/qfn_read.cpp:311`). Not built, nothing to build: it is a command-line difference.

## 4. Verification

- `git apply --check` of 0001 then 0005 on a `git archive` extract of the pin `53aa09a6`: exit 0 for both; `git apply --check -R` of 0005: exit 0.
- Build on gremlin-1 (`nix build .#basalt-ghostwire-candidate`): see the FEAT-003 findings for the store path and `bin/basalt` SHA-256. Built only, never executed here.
- `tests/wildfire/test_ghostwire_d2h.py`: synthetic sqlite with the pattern above; histogram, geometry, API pattern and host-sync pairing.
- Campaign O smoke cell (not run): candidate vs control on the same prompt at c1024 under nsys: expected D2H copies 0 (from 640) and bytes ~0; token equality of output; prefill wall time delta is the quantity of interest.
