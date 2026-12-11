# Operation LEVIATHAN: consolidated report (LV-00 to LV-06; LV-07 integration not started)

Status 2026-12-11 morning. Target: Basalt (C++/CUDA engine, 0.7.2-derived "FOXFIRE") serving Qwen4-35B-A3B (NVFP4 pack "R0M-KV",
INT8 dense/head, FP8 HC, IQ4_NL PLE) on one RTX 5090 (SM120a, 170 SMs, 32 GiB, PCIe Gen4 x16 measured 28.3 GB/s H2D) in host esnixi
(Ryzen 9 3900X, 128 GiB DDR4, ~32 GB/s STREAM triad). All GPU work ran through the gpuq queue; every engine is identified by Nix store
path and bin/basalt sha256; verdicts quoted here are the jobs' own measured verdicts. Production is unchanged: `c072w-d8`.

Directive: `docs/leviathan/DIRECTIVE.md`. Per-item reports in `docs/leviathan/`: `LV00_UPSTREAM.md`, `LV01_BASIN.md`,
`LV02_SPECULATIVE_THROUGHPUT.md` (+ `LV02A_AUDIT.md`, `LV02C_RESULTS.md`, `LV02C_KERNEL_SOURCES.md`), `LV03_DRAFTERS.md`,
`LV04_CAKE_PLE.md`, `LV05_QUALITY.md`. Predecessor: `docs/aftershock/AFTERSHOCK_REPORT.md`.

## 1. Summary

| item | outcome | status |
|---|---|---|
| Baseline (from AFTERSHOCK AS-06) | arm F = HAWKEYE port + narrow verifier switch + AS-04 memory switches + AS-03 PAD+HALF + upstream #2123; corpus-equal to c072w within −0.5%, all experts resident at 6x262K only with FP8 + 128 MiB reserve | base of every LEVIATHAN engine |
| LV-00 upstream | main `a27dfa97` = one docs commit past AFTERSHOCK; acquired #2148, #2149 (serve layer); #2156, #2101, #2090, #2155 not applicable / deferred | done |
| **LV-01 BASIN tiered KV** | **working**: exact NVFP4 K/V in pinned host RAM, GPU hot set, device-side miss resolution; byte-identical to resident; 36x256K native, 28x256K DFlash2, 20x512K and 12x1M both modes with all 10,240 experts; resident bypass when everything fits | built, validated, merged; opt-in |
| LV-02 speculative throughput | scheduler already optimal, adaptive depth no gain, specialized expert kernels slower | closed negative |
| LV-03 new drafters | dymoo DFlash2 has no weights; DFly2 incompatible; drafter training not justified now | closed negative |
| LV-04 CAKE / PLE | CAKE does not implement our numerical contract and is slower; async PLE prefetch within noise on DFlash2 | closed negative |
| LV-05 quality | FP8 indexer regression root-caused (E4M3 key rounding at the selection cutoff); new long-context test separates FP32/FP8 (p=0.0015, reasoning arm); #2155 not reproduced | done |
| LV-06 telemetry | 39 live requests: max prompt 12K, one active session; no demand signal for tiering, >6 agents or adaptive depth | done (low-confidence sample) |
| LV-07 integration and promotion | not started | next |

Headline: BASIN is the one LEVIATHAN change that moves a stated objective. It exceeds the six-session limit by 4.7x (28x256K DFlash2) and
runs exact full-history million-token contexts (12 sessions) with every target expert resident. Its cost is 6–16% of decode against a
resident run where resident still fits (now avoided by the bypass), and +45% aggregate throughput where resident no longer fits.
No change was found that raises throughput within the resident envelope.

## 2. Engines

| name | content | store path | bin sha256 |
|---|---|---|---|
| c072w (production) | AFTERSHOCK control | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2` | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` |
| arm F (baseline) | as-hk + as04 + as03e + #2123 | `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2` | `dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619` |
| **lv01 (BASIN, final)** | arm F + `patches/overclock/lv01` 0001–0011 | `/nix/store/37q8khjvip8ymjchipi1383qprwgcq7s-basalt-qwen4-lv01-0.7.2` | `5d92c69f4a1c4a8ef289122171319204405e9e6de2cd49f21e87eada6c2a3a60` |
| lv02 | arm F + `patches/overclock/lv02` 0001–0011 (opt-in stats, adaptive depth, kernel bench) | `/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2` | `7f9e617fe298bebc2074845c61af9ea955c26479161c21b1c67d10f7854d382c` |
| lv03 | arm F + PLE overlap probes (`patches/leviathan/lv03`) | `/nix/store/i3pb1ixza0rvc5c2ladsvkhlcf96wpyw-basalt-qwen4-lv03-0.7.2` | `88070ba94715e37cd336733af68cbf94bc01fb3f5860b7b3813667c77537a14e` |
| lv05-up | arm F + #2148 + #2149 (`patches/overclock/lv05up`) | `/nix/store/76wwzp89gfjx9j5gdyqwdsh2qnmv33rs-basalt-qwen4-lv05-up-0.7.2` | `0130c123b5270ef3aa5855a628ac54dc71974045339c193f2dda94115b5b17fb` |

All flake attributes live in the `overclock` branch of the repo worktree `.worktrees/overclock` (head `85a3170a`), and every attribute
above evaluates to the store path shown. Basalt branches in `/Users/celes/work/basalt-up`: `lv01-basin`, `lv02`, `lv03`, `lv05`. Nothing
was pushed to GitHub.

## 3. LV-00: upstream acquisition

Reference points: upstream main `a27dfa97279c9cb8d8d2764560dab1d1c5eff40a`; AFTERSHOCK point `41f19c6da35f9d8924dd6d23d66bae3ecf86bbe0`
(1 commit apart, docs only); v0.7.2 `c696074aa19b348df8efcdf2ce5da31f3a61293e`. No source change for qwen4exp, DFlash2, QSA, NVFP4, GDN or
memory allocation since AFTERSHOCK; every AFTERSHOCK-resolved PR head (#1739, #2118, #2150, #2123, #2138, #2141) is unchanged.

| item | head | verdict |
|---|---|---|
| #2149 cut-off tool call marked incomplete | `3d66c42b023c7a1a4cc41fc8274e4f1ca34545ab` | acquired (serve layer) |
| #2148 Responses `allowed_tools` | `2e5e25bbc398b0496d3f0e45322cf5c4ff2646e4` | acquired (serve layer) |
| #2156 final-layer drafter tap | `0b11e0c6a4fa3d201a13e86618caebf234b9f47c` | not applicable: its defects need split stages or dense_i8 without FP8 HC; neither occurs here |
| #2090 conversation-cache total cap | `dd21e338cbb20f867befd2170efc98cdc78f15b9` | deferred (does not apply cleanly; no throughput or numeric effect) |
| #2101 batch slot draft K/V into the MTP store | issue | not applicable (MTP-only; we run DFlash2) |
| #2155 sampled batch corruption | issue | no upstream fix; not reproduced here (§7) |

lv05-up: greedy hashes equal arm F 10/10 (`20261210-013851-lv00eq`, pass); ctest 132/132. Limits: only the named PRs were diffed;
other PRs #2090–#2162 were enumerated by head SHA, and forks were scanned by title and push time, not diffed.

## 4. LV-01 BASIN: full-history tiered sparse KV

### Design as built
- Opt-in: `--kv nvfp4 --kv-resident N` (N hot cells per QSA layer per slot, minimum 20,480). Without it the engine is arm F.
- **Host tier:** exact NVFP4 K/V codes and scales of every cell of every session, in pinned, device-mapped host memory per QSA layer
  per state (576 B per cell per layer; 4-cell pages = one indexer block). The host copy is the complete logical history; nothing is
  discarded and sparse selection semantics are unchanged.
- **GPU:** all 10,240 target experts, the full-history sparse indexer (FP32 or FP8, independently configurable; it grows with context,
  so GPU memory is not O(1)), GDN recurrent state, N hot cells per layer and a page table.
- **Miss path, all inside the CUDA graph, no CPU synchronization:** after the indexer's top-k, a device-side resolve stamps hits, claims
  each miss once, picks CLOCK victims that never include a block another row of the same call uses, and a zero-copy gather kernel copies
  missed blocks from mapped host memory. One resolve covers all rows of a verification window (the speculative row union). Existing
  sparse-attention kernels read through the page table (physical-row indirection).
- **Mapped gather kept; no DMA mode** (`20261210-111927-lv01-pcie-miss`, pass): for scattered 2.3 KB blocks the zero-copy gather beat
  staged DMA.
- **Ordering:** appends write the host copy always and the VRAM slot only when resident; rejected draft rows leave host cells past the
  committed length that no reader names; `kv_stream_reset` clears the map on a new sequence or restore. Pinned memory is freed only after
  a device synchronization.
- **Safety (review fix):** a hot pool too small for the widest window is refused at start, with the minimum N in the message (e.g.
  `--spec 16` at 20,480 cells: "raise --kv-resident to at least 32896 cells"); a run-time overflow fails the window instead of returning
  output; overflow is always reported.
- **Fully resident bypass:** with `--kv-resident` given, if every session's whole context fits beside all experts the engine re-executes
  itself on the resident path. After loading, it re-checks with its own figures, holding back the largest prompt-read buffer (patch
  0011), and goes back to the tier ("bypass undone") if full occupancy would cost expert slots. `BASALT_QWEN4_BASIN_FORCE_TIER=1` keeps
  the tier on. There is no live mid-request migration between modes.

### Correctness (LV-01C), final engine family, all succeeded/pass
`kv_stream_parity`: bitwise for NVFP4 single, segment and 8-row-union forms (union up to 693 blocks, no needed block evicted,
overflow 0). Serve tests byte-equal to the resident path and to arm F. Case suite in both native and DFlash2 (`20261211-030008-lv01-c-dflash`,
`-c-native`, 15 cases each): resident vs host-backed identity, forced rejection, partial acceptance, snapshot save/restore, prefix reuse,
cancellation, slot reuse, context exhaustion, concurrent distinct requests, eviction under pressure, host allocation failure
(`BASALT_QWEN4_BASIN_FAIL_HOSTALLOC`: clean refusal), stale entries and ownership changes, `c14_stale_tail` (shorter request after a longer
one in the same slot) and `c15_auto_bypass`. No cache aliasing across requests was observed.

### Capacity (LV-01D): every session to full context, all decoding at once, 10,240 experts resident, no pool waits
Aggregate decode tok/s while all sessions decode, 20,480 hot cells for many-session runs; host column = pinned host K/V.

| config | native tok/s (hit %) | DFlash2 d8 tok/s (hit %) | host K/V GiB | resident |
|---|---|---|---:|---|
| 1x512K | 273 (99.7) | 688 (82.2) | 2.8 | fits |
| 1x1M | 238 (99.8) | 548 (80.0) | 5.6 | fits |
| 8x256K | 969 (79.4) | 1,463 (77.3) | 11.3 | experts drop to 7,637 |
| 16x256K | 1,342 (79.3) | 1,746 (77.2) | 22.5 | — |
| 24x256K | 1,466 (79.3) | 1,871 (77.3) | 33.8 | — |
| 28x256K | — | **1,889** (77.3) | 39.4 | — |
| 36x256K | **1,699** (79.4) | refused by accounting | 50.6 | — |
| 20x512K | 1,043 (74.0) | 1,314 (70.9) | 56.3 | — |
| 12x1M | 664 (72.0) | 875 (69.9) | 67.5 | — |

32x256K DFlash2 stopped at the boot gate (9,729 expert slots); 48x256K was refused by the pre-flight accounting. Host RAM was never the
limit: 12x1M pinned 67.5 GiB and left 29.6 GiB available. Peak VRAM 25.5–31.8 GiB. PCIe rx 1.3–5.0 GB/s native, 2.1–8.4 GB/s DFlash2.
Best resident DFlash2 with all experts is 4x256K at 1,300 tok/s; the tier reaches 1,889 at 28x256K (+45%).

### Transfer cost against a resident run of the same configuration
| config | resident tok/s | tiered tok/s | change | hit |
|---|---:|---:|---:|---:|
| DFlash2 1x512K, 40,960 hot | 752.6 | 673.1 | −10.6% | 82% |
| DFlash2 1x1M, 40,960 hot | 614.2 | 576.8 | −6.1% | — |
| DFlash2 2x512K, 40,960 hot | 796.1 | 722.3 | −9.3% | 82% |
| native 4x256K, 20,480 hot | 702.5 | 634.8 | −9.6% | 79% |
| DFlash2 4x256K, 20,480 hot | 1,300.3 | 1,097.3 | −15.6% | 77% |

The cost follows the miss rate and is above AFTERSHOCK's 3–6% estimate. Hot-size sweep: at 4x256K, 81,920 cells gives 1,252 tok/s
(+15% over 20,480, 3.7% below resident); at 1x512K decode is flat at ~690 tok/s from 61,440 to 122,880. Recommended: 81,920 hot cells
up to ~8 sessions, 20,480 for many-session configurations (81,920 x 28 slots would take 12.3 GiB). Same-configuration runs spread
about 13%. The resident bypass removes the cost where everything fits: bypassed starts run within 0.8% of resident (4x256K native
698.4 vs 702.5, DFlash2 1,289.8 vs 1,300.3; 1x512K 746.5 vs 752.6). A bypassed start takes 18–22 s to become ready, against 11.6–12.1 s.

### Defect found and fixed at closeout
At 6x256K native the bypass check passed (1,572,864 cells fit in 10.18 GiB) but experts fell to 9,181 under load: the check ran after
the warm-up reads had freed their own buffers, and a 3.02–3.30 GiB prompt read beside five decoding sessions takes that room again at
the sixth admission. Patch 0011 holds back the largest read buffer seen. Rerun `20261211-034651-lv01d-b04-p11b`: "1162752 of 1572864
cells fit … undoing the bypass", ran tiered, all exact, 10,240 experts, pass; b01, b03 and b05 reruns also pass.

### Known limits
- Host K/V is allocated per slot at full `--max-context` (pinned at start); with varying real contexts, pinned RAM is set by slots x the
  largest allowed context. The elastic VRAM arena does not cover the host copy; on-demand host backing is not built.
- No resident baseline exists above the resident ceiling, so the tier's cost at 8–12M tokens cannot be isolated.
- Every capacity run used equal contexts; mixed-length connections in one server are untested.
- The pre-flight VRAM model under-predicts DFlash2 at 32 sessions.
- Untested levers: draft depth under the tier (DFlash2 windows miss 560–640 blocks a round against ~107 native), next-window prefetch.
- `LV01_BASIN.md` contains two sections labelled "owner decision / owner direction 2026-12-11" (mode selection via a Nix wrapper; a
  production target of tiered, 8–12M tokens). They were written by the implementing agent; the orchestrator has not confirmed them with
  the owner.

## 5. LV-02 speculative verification and expert reuse: closed negative

Instrumented real DFlash2 windows on the 185-task corpus and a probe (`20261210-124010-lv02a2-profile`; counting kernel validated by
`lv02_stats_parity`, 1,000 windows, 0 mismatches). At concurrency 6: unique experts per layer 85.9, 2.45 rows per expert (3.52 on the
probe), ~302 MB of expert weights per committed token; experts with 9+ rows are about 2% per layer.
- **A, scheduler audit:** verification already groups rows by expert: 0 group splits, 0 padded rows; the measured union is 0.50–0.65 of
  the upper bound. No duplicate routing stage was added.
- **B, adaptive depth** (`BASALT_QWEN4_LV02_ADAPT=1`): greedy hashes equal the control at concurrency 1/2/4/6; corpus pairs, completed
  requests per GPU-hour, control 1,969 / 1,916 / 1,963 vs adaptive 1,961 / 1,959 / 1,960 (`20261210-124010-lv02i2-corpus`, pass). This is a
  wall-time completion rate, not the graded validated-task metric. Within noise; fixed depth 8 stays.
- **C, specialized expert kernels:** the deployed expert path is the tile kernels (`moe::gate_up_tile/down_tile`), already at 73–90% of
  the memory floor at 6+ rows. W4A16 (f16) and native FP4 MMA candidates were 16–53% slower weighted over the real window mix, and the
  two-term FP4 error was ~40x the tiles' (`20261210-094311-lv02c5-bench`, pass). Rejected.

## 6. LV-03 drafters and LV-04 CAKE / PLE: closed negative

- **dymoo DFlash2** (rev `efcd0b7c`): README only, no weights ("in training").
- **dymoo DFly2** (rev `1d94790e`): incompatible with our DFlash2 loader (taps QSA K/V, not hidden states; no fc/conv/selector tensors;
  block 6) and would collide with BASIN's KV storage. Files stored with hashes at `/var/lib/foxfire/packs-candidates/lv03-dymoo-drafters/`.
- **Training a drafter** from local hidden states: estimate says not justified now (see `LV03_DRAFTERS.md`).
- **CAKE** (FlashInfer v0.7.7 `7ac8e6a8`): an SM120 NVFP4 GQA decode kernel runs at 16q/2kv/256 with ≤7.4e-4 error against the dequantized
  cache, but it does not implement our contract (our Hadamard-rotated pools need un-rotation before the gate; BF16 vs FP32 queries) and
  costs ~370 µs per token across the 10 QSA layers against our 304 µs (`20261210-045205-lv04-cake2`, pass). Inputs were synthetic at the
  real geometry; that gap does not affect the verdict.
- **PLE lookup overlap:** host gathers start 6–43 µs after launch; the host gather costs ~1% native c1, and the bound for DFlash2 is ~2.3%
  (4.2% under STREAM load); `--ple-io ram` measured +1.0–1.2% at c1 and nothing at c6. Async prefetch was not built: the DFlash2 gain
  would be within noise (`20261210-014906-lv04-ple`, pass).

## 7. LV-05 numerical quality and serving correctness

- **FP8 indexer root cause:** unscaled E4M3 rounding of the pooled indexer keys changes block scores (median 4–9%) and swaps 17–24% of
  selected blocks at the cutoff. A rounding-only engine (FP32 storage holding E4M3-rounded values) reproduces FP8 outputs on 18/18 tasks
  and its score arrays are bit-equal to FP8 in 10,920/10,920 layer-rows. Pooled layout, score accumulation, snapshot/lifecycle and the
  prompt path are excluded.
- **Corpus:** 147 vs 145 is a net of 10 lost / 8 gained (p=0.81), noise-level.
- **New long-context test (ctxprobe):** with reasoning, FP32 708/720 vs FP8 693/720 (McNemar p=0.0015); without reasoning 851/1050 both.
  Per-context p-values are uncorrected. FP8 stays out of production defaults; the original selection budget stays.
- **#2155:** not reproduced on arm F: 1,152 sampled batched requests, 0 corruption. Not re-run on lv05-up.
- **Tool calls:** #2148/#2149 acquired; the front's request tool-permission enforcement (`deploy/foxfire/compat_proxy.py`) is unchanged
  and its tests pass 8/8.
- Gate v1 and v2 remain FAIL. 4-bit indexer quantization was not reopened.

## 8. LV-06 telemetry (metadata only)
39 finished requests and 46 chat POSTs, a development-period sample: prompt p50 3.5K / max 12.2K tokens; output p50 147 / max 5.4K;
prefix reuse 0.02%; every request ran with one active session; TTFT p50 0.2 s; decode p50 548 tok/s; DFlash2 acceptance 66.8% (2.67
committed tokens per window). No demand signal in this traffic for tiering, more than six agents, context-aware scheduling, adaptive
depth or per-request native execution. Metadata cannot be replayed or graded. A scoped local capture (concurrency at start, tool calls
per request, salted prefix-length buckets; no content) is proposed, not built.

## 9. Recommendation for LV-07 and open decisions

- Baseline for integration: arm F. Candidate set: lv01 (BASIN, opt-in) + lv05up (serve fixes). Nothing from LV-02/03/04 integrates.
- Promotion needs: the 185-task corpus (continuity; BASIN off or bypassed should equal arm F) plus a separate long-context/concurrency stress
  workload for BASIN, measuring the full LV-07 list (tasks per GPU-hour, TTFT, fairness, occupancy, residency, device/host memory, PCIe,
  hit/miss, BF16-reference fidelity).
- Production remains `c072w-d8`; a resident profile is always kept.
- Open owner decisions: whether BASIN's tiered mode should become a deployment profile (and with which hot size and session count);
  whether the agent-written "production target" in `LV01_BASIN.md` reflects the owner's intent; whether to build on-demand host backing
  (needed for many connections with varying contexts without pinning slots x max context); whether to push any patch to GitHub (none has
  been pushed).
