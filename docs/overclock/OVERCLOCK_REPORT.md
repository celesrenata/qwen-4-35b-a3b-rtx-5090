# Operation OVERCLOCK — consolidated results (2026-12-09)

Self-contained report for a reader without session context. All numbers are measured on the GPU unless marked "estimate" or "not built".

## 1. Context

- **System:** homelab, one RTX 5090 (32 GiB, SM120a) on host `esnixi` (192.168.133.3, NixOS). Engine: Basalt (jesdga95/basalt), model Qwen4-35B-A3B. CUDA 13.5, `120-real` builds.
- **Canonical pack:** R0M-KV, `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`. NVFP4 routed experts, INT8 dense/head copies (`dense_i8`, `head_i8`), FP8 hyper-connections (`hc_fp8`), IQ4_NL PLE. The immutable reference packs were not modified.
- **Previous baseline (ASCEND-01):** engine "INTEGRATED" (Basalt `a8c99e07` + 13 FOXFIRE patches). R0M-KV with DFlash2 depth 8 scored **1,481 validated tasks per GPU-hour** (3 runs: 1,481 / 1,484 / 1,478). Native R0M-KV scored 1,364.
- **Quality status:** gate v1 and v2 remain **FAIL**. Nothing here is a fidelity qualification.
- **Primary metric:** validated tasks per GPU-hour on the FOXFIRE coding-agent corpus. 185 cases: 145 tool-call, 10 needle, 30 code-edit; 151 at 32K and 34 at 128K prompts. Six concurrent closed-loop workers. A task validates only if every item scores 1.0. Throughput comes from the server's own `done` lines.
- **Harness flags (identical in every corpus arm):** `--max-context 149504 --max-running 6 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024`, FP32 indexer (default). DFlash2 arms add `--spec 8 --drafter dflash2`; native arms use `--spec 0`. All 10,240 target experts were resident in every corpus arm.
- **Run discipline:** every GPU job ran through the `gpuq` queue (FIFO, exclusive GPU lock) and refused to start if the engine binary's sha256 differed from the expected value.

## 2. Upstream identities (OC-00)

| item | identity |
|---|---|
| v0.7.2 release commit | `c696074aa19b348df8efcdf2ce5da31f3a61293e` (tag object `a8e988c6…`), narHash `sha256-XL+FJri0ESYZNHGE+plkNxU4AdAB1q+jVQsAbRKDewY=` |
| INTEGRATED base | `a8c99e07…`, an ancestor of 0.7.2 (454 commits behind it) |
| PR #2050 gdn_fold | head `8375f9794db0a4ed12de799dce0843483444adcd`: 31 own commits on main `14e0a6c2` (83 commits past 0.7.2) |
| PR #2098 fold for DFlash2 | head `c1caa2a669aad5f660157e7d2b9067e1713fdb8a`: 1 own commit, cherry-picks cleanly onto #2050 |
| PR #2035 wide GDN reductions | `8ecf8a88d47f618d8cfcbb8fb79eba779e18deee` |
| PR #2022 batched MTP / #2037 thresholds | `5aaa6bf21aa90212bf44e9896f02735c4b41a677` / `4134dc72be7daaece78a8fe86c483031640ec919` |
| PRs #1700 (DMTP), #1721, #1723 (HC FP8) | merged; all included in 0.7.2 |
| upstream readiness | `e4c59959` (`--health-loading 503`), on main after 0.7.2; cherry-picked cleanly |

### Patch audit: INTEGRATED series against 0.7.2

| patch | status on 0.7.2 |
|---|---|
| 0031 BATCH-A (NVFP4 K/V batch windows, #1554) | **incorporated upstream** ("Resident NVFP4 K/V takes batch windows") |
| 0064 PHOTON v3 (NVFP4 prompt attention) | **incorporated upstream** (commits `c75c73c0`, `66386471`) |
| 0051 bounded MTP ring (`--mtp-window`, #1798) | **still required**; applies cleanly |
| 0040–0044 HAWKEYE (`--indexer-fp8`, FP8 budget multiplier) | **conflicts** (layer.cpp/hpp, prefill/qsa.cpp, lifecycle.cpp). Not carried; the FP32 default doesn't need it. Needed only for the FP8-indexer path (section 6) |
| 0004, 0020–0023 FOXFIRE instrumentation | 0004 applies; the others conflict. Not carried (not needed for serving) |
| readiness | taken from upstream `e4c59959`, replacing our own `/ready` patch |
| F6 KV writer | not part of the Qwen4 series (Inkling only); not applicable |

### Local changes on 0.7.2 (all env-switchable; default off unless noted)

- **c072:** 0.7.2 + `e4c59959` + 0051.
- **c072d:** DMTP `draft_models` accepts the model name `qwen4-35b-a3b-nvfp4`, which our RadixArk-derived packs carry. Always on.
- **c072w:** `BASALT_QWEN4_PROMPT_WHOLE=1` makes `prefill_window_rows()` return 0. A prompt is then read in one part beside decoding slots, as in INTEGRATED/0.7.0.
- **hcq8:** `BASALT_HC_UP_Q8=1|0` — producer-side q8_1 in the FP8 HC stream route (section 4). **Default on** when present; in OC-05 it was set explicitly per arm.
- **nwr:** `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1` — a speculation-off verifier is sized for one row per slot (section 6).

## 3. Corpus results (validated tasks per GPU-hour)

Each row is its own run; nothing is summed.

| arm | runs | validated | tasks/GPU-h | decode tok/s | TTFT p50/p95 s | generated tokens |
|---|---|---|---|---|---|---|
| INTEGRATED native | 1 | 147 | 1,363 | 186 | 1.1 / 5.1 | 71,896 |
| INTEGRATED DFlash2 d8 | 3 | 147 | 1,491 / 1,493 / 1,473 | 203 | 1.1 / 5.2 | 71,896 |
| 0.7.2 unmodified native | 1 | 144 | 1,191 | 165 | 2.7 / 45.2 | 69,442 |
| 0.7.2 unmodified DFlash2 d8 | 1 | 144 | 1,333 | 233 | 2.9 / 60.3 | 67,624 |
| c072 DFlash2 d8 | 1 | 144 | 1,285 | 243 | 3.1 / 57.7 | 79,959 |
| c072 `--prefill 16384` / `--prefill auto` | 1 / 1 | 145 / 144 | 1,307 / 1,334 | 249 / 233 | ~3 / ~55–60 | |
| main@14e0a6c2 DFlash2 d8 | 1 | 144 | 1,298 | 244 | 2.7 / 57.0 | 79,095 |
| **c072w DFlash2 d8 (deployed)** | **3** | **147** | **1,563 / 1,569 / 1,567** | 213 | 1.1 / 5.6 | 71,896 |
| c072w native | 1 | 147 | 1,426 | 195 | 1.1 / 4.7 | 71,896 |
| c072w, hcq8 off: DFlash2 / native | 1 / 1 | 147 | 1,563 / 1,435 | 213 / 196 | | 71,896 |
| c072w + hcq8 on: DFlash2 / native | 1 / 1 | 147 | 1,560 / 1,425 | 213 / 194 | | 71,896 |
| fold tree (#2050+#2098+0051+c072d+hcq8+whole), fold off, hcq8 off | 1 | 147 | 1,566 | 214 | | 71,896 |
| fold tree, `--exp gdn_fold=1` | 1 | 147 | 1,564 | 213 | | 71,896 |
| fold tree, fold on + hcq8 on | 1 | 147 | 1,563 | 213 | | 71,896 |
| c072w native + narrow native verifier | 1 | 147 | 1,425 | 194 | | 71,896 |

### Conclusions

1. **The deployed configuration is +4.8% to +5.3% over INTEGRATED**, with non-overlapping ranges (1,563–1,569 vs 1,473–1,493). It validates the same 147 task ids and produces the same 71,896 greedy tokens as INTEGRATED.
2. **0.7.2 decodes faster but loses on the corpus.** Its decode rate is 15–20% higher and its prefill is faster too:
   - single request: 37.4K vs 35.3K tok/s;
   - six concurrent 32K prompts: 37.3K vs 35.5K tok/s aggregate.

   The corpus loss comes from upstream commit `8cb30752`, which reads a prompt beside running slots in 8,192-row chunks. The 128K-prompt TTFT median goes from 4.1 s to 39.5 s. These chunked reads also change the generated tokens (67K–80K tokens, 144–145 validated): a numerical behaviour change, not an error.
3. **hcq8 and the GDN fold are neutral on the corpus**, alone and together (within 0.2%).

## 4. Kernel investigations

### Re-profile on 0.7.2

Native decode, 1 session, Nsight Systems node trace, microseconds per token.

| | INTEGRATED | 0.7.2 | main@14e0a6c2 |
|---|---|---|---|
| GPU busy / span | 2,980 / 3,229 | 2,979 / 3,215 | 2,959 / 3,196 |
| GDN exclusive / fair share | 633 / 756 | 643 / 762 | 636 / 755 |
| HC exclusive / fair share | 321 / 648 | 322 / 645 | 318 / 638 |
| activation quantize fair share (kernel sum) | 201 (459) | 194 (443) | 189 (434) |
| INT8 head (exclusive) | 324 | 322 | 324 |

The HC changes in 0.7.2 (#1721/#1723) do not change native decode: every component is within 3% of INTEGRATED.

### OC-02 GDN (negative)

- **The kernel:** `mkmid_a3b::k_mid` is a persistent kernel covering the whole middle of a GDN layer: 170 CTAs × 512 threads, 128 registers, one CTA per SM, 30 calls per token. It contains:
  - the qkv and z projections (INT8);
  - the alpha/beta gates;
  - the causal conv with SiLU and the q/k L2 norms;
  - the FP32 delta-rule recurrence (S=128, 16 key heads / 32 value heads), via TMA;
  - the gated norm and the output projection;
  - L2 prefetch of the next layer's weights.
- **Bandwidth:** each call reads about 33.6 MB of INT8 weights plus 2 MiB of FP32 state, in 30.1 µs. That is about 1.18 TB/s, roughly 66% of peak. The kernel is memory-bound; the only measured room is bandwidth efficiency (estimate: up to about 200 µs per token).
- **llama.cpp #33868** (conv-state + SiLU fusion, norm/gate prologue fusion) is already fully covered by this kernel.
- **SGLang #52095** (register-resident CuTe recurrence, BF16 state pools) targets the recurrence. The recurrence is a small part of this kernel's bytes, and the BF16 state is excluded by the FP32-state rule.
- **Launch-geometry variants** (`MID_TUNED 1`, `MID_SPLIT -2`, `MID_SPLIT -3`): none is faster end to end (within 1%). T1 and S3 change output bits. Closed.
- **Fold #2050+#2098** (speculative rounds only; a native server refuses it):
  - shadow check: `48270 window comparisons, 0 words differ; 27 boundary comparisons, 0 words differ`;
  - planted faults 1, 3, 4, 5 were caught under DFlash2 and MTP; fault 2 (settle) was caught under DFlash2 but never exercised under MTP;
  - greedy text is identical to spec 0 on 5 workloads;
  - persistent VRAM: 34.1 MiB at 6 slots (190.8 MiB in check mode);
  - probe: about +1% median with DFlash2 and 3–31% slower with MTP; corpus: no gain.
- **#2035:** built, not measured. It only affects windows wider than 8 rows, and the claimed gain (4.3% of a 16-row kernel) is below the corpus noise.
- **What remains:** a rewrite of the projection phase of the persistent kernel for bandwidth efficiency. This is a multi-day task and was not started.

### OC-03 activation quantization (negative)

- **Chain:** the FP8 HC stream route (1–2 tokens) is `combine_stream_down` → `grouped_up_kernel` → a separate `native_quantize_q8_1` launch for the consumer. That is 81 launches per token.
- **Candidate:** the up kernel writes the q8_1 blocks itself. The last CTA completing each 32-value block quantizes it, using the same arithmetic as `q8_1_store_fm`.

| | separate quantize | producer-side |
|---|---|---|
| greedy outputs | | bit-identical |
| quantize launches per token | 81 | 40 |
| kernel time per token | 5,945 µs | 5,715 µs |
| GPU busy per token | 2,936 µs | 2,983 µs |

- **Why it lost:** the separate kernel had overlapped with the next kernel's early-started CTAs (PDL). The ASCEND "+187 µs" was a fair-share figure, not critical path. Corpus effect −0.2%; closed.

### OC-04 GPU idle (diagnosed, fix not built)

- **The earlier figure was distorted.** The node-level trace (236–249 µs idle per token) inflates graph-launch cost.
- **Measured with a graph-level trace** (`--cuda-graph-trace=graph`, 768 tokens):
  - idle between consecutive decode graphs: median 173 µs (INTEGRATED) and 183 µs (0.7.2), mean 201 / 217 µs;
  - of that, `cudaGraphLaunch` call → graph start on the GPU: **178 / 187 µs**;
  - graph end → host's next launch: 23 / 29 µs (stream sync about 3 µs, event record 2.4, query 1.3);
  - the decode graph has 708 kernel nodes per token, and every decode kernel is captured.
- **Fix design (not built):** launch the next token's graph before the current one completes, with the sampled token handed over on the device. On request end, discard the extra step and keep it out of the conversation cache and checkpoints.
  - Estimated gain: about 6% of a native token, i.e. roughly 335–340 tok/s instead of about 320.
  - A cheaper partial version: split the graph in two and launch the second half immediately, hiding about half of the launch latency.

## 5. Drafters

### DMTP (OC-08): not promoted

- **Checkpoint:** `Piggy12/Qwen4-35B-A3B-dmtp`, revision `dfa64aaed366e4e7082ab7959e0b1bd47c29d3fe`, Apache-2.0, BF16, 359M parameters, `model.safetensors` sha256 `63b3df91…4c6a`.
- **Attachment:** upstream `convert.py --dmtp` into a reflink copy of R0M-KV-MTP1207 (`packs-candidates/r0mkv-mtp1207-dmtp/…`, sha256 `994943c2…49c3`). The undo record is kept and every target tensor is preserved.
- **Probe:** 4K unique prompts, 256 new tokens, aggregate committed tok/s. Greedy text equals native in every mode.

| workload, 1 / 6 sessions | native | DFlash2 d8 | DMTP d8 NVFP4 | DMTP d8 BF16 |
|---|---|---|---|---|
| text | 262 / 614 | 370 / 742 | 338 / 539 | 330 / 546 |
| code | 264 / 625 | 509 / 902 | 439 / 682 | 435 / 685 |
| reasoning | 263 / 624 | 535 / 907 | 476 / 712 | 487 / 700 |
| JSON | 265 / 669 | 662 / 1,116 | 579 / 901 | 574 / 888 |
| tool calls | 257 / 622 | 548 / 897 | 572 / 944 | 549 / 820 |

- **Acceptance:** DMTP 77%, 4.8–4.9 committed tokens per window; DFlash2 80%, 4.6.
- **VRAM free after load:** 7.0–7.2 GiB with DMTP vs 9.3 GiB with DFlash2.
- **Verdict:** batched execution works, but DMTP is 11–27% slower than DFlash2 except on tool calls (level).

### Batched MTP (OC-09): no material change

#2022 and #2037 were compared against main@14e0a6c2 on the MTP1207 pack. Greedy text was identical. Changes were within ±5%, except #2037 on tool calls at 4 sessions (+13%). MTP stays below DFlash2 on text and code, so it was not reopened.

## 6. Capacity (OC-06)

- **Test:** six streaming sessions of 250,136 prompt + 12,000 generated tokens = 262,136, the maximum the engine accepts (262,144 is refused; 8 cells are reserved). Overlap was asserted from the stream timings, not just completion.
- **Expert slots:** 10,240 means every expert is resident.

| engine / indexer / mode | sessions at once | waits | fewest expert slots |
|---|---|---|---|
| INTEGRATED FP32 native | 5 | 1 | 10,240 |
| **INTEGRATED FP8 native** | **6** | 0 | **10,240** |
| INTEGRATED FP8 DFlash2 d4 | 5 | 1 | 10,240 |
| 0.7.2 FP32 native | 6 | 0 | 9,438 (evicts experts) |
| 0.7.2 FP32 native + narrow verifier | 6 | 0 | 9,708 |
| 0.7.2 FP32 DFlash2 d8 | 6 | 0 | 8,812 |

- **0.7.2's elastic K/V evicts experts to fit the sixth session.** INTEGRATED queues the sixth session instead.
- **The native verifier is oversized.** At 6 slots it is sized for 48 rows (a full speculative window) even with `--spec 0`. Narrowing it frees 430 MiB: buffers go from 294 to 108 MiB and start-time window graphs from 242 to 26 MiB. Corpus impact: none.
- **Deficit for six fully-resident 262K sessions** (slot ≈ 1.77 MB):
  - 0.7.2 native: 0.94 GiB with the narrow verifier, 1.42 GiB without;
  - 0.7.2 DFlash2: 2.5 GiB.
- **Not tested:** whether the temporary prompt-read buffers (3.02 GiB lent from the expert cache) can overlap the verifier's scratch.
- **Path forward:** port HAWKEYE (FP8 indexer) to 0.7.2.
- **Deployed context:** 149,504 per request. The engine reports a K/V ceiling of 897,024 cells (6 × 149,504), and all experts are resident. Six simultaneous full 149,504-token sessions were not tested separately.

## 7. Secondary objectives

| target | measured |
|---|---|
| native decode ≥400 tok/s | about 320 tok/s, single session, on 0.7.2 — **not met** |
| useful speculative ≥1,000 tok/s | about 1,100 on JSON at 6 sessions; 750–930 on text, code and tools — **mostly not met** |
| six-agent aggregate ≥2,000 tok/s | about 900–1,120 — **not met** |
| server prefill ≥30,000 tok/s | 33.8K median on the corpus; 37K single request — **met** |
| six simultaneous max-context sessions | only INTEGRATED + FP8 indexer + native with all experts resident (section 6) |

## 8. Deployment (OC-01)

- **Engine:** c072w at `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, bin sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5`.
- **Flags:** the ASCEND-01 arm flags plus `--spec 8 --drafter dflash2 --health-loading 503`, with `BASALT_QWEN4_PROMPT_WHOLE=1`. Served on loopback 18083.
- **Front proxy:** `deploy/foxfire/compat_proxy.py` on 127.0.0.1:18081, the port OmniRoute's socat tunnel already forwards. OmniRoute reaches it as `http://192.168.133.3:18081/v1`. The front:
  - reports readiness from the model state (503 until loaded);
  - serves the alias `inkling-2-mini` (the existing combos use `vllm/inkling-2-mini`); responses carry the true id `qwen4-35b-a3b`;
  - enforces per-request `foxfire_permissions` (`{"mode":"ask_only"}` or `{"allow_tools":[...]}`) before the engine sees the request; withheld tools cannot be called under the grammar;
  - writes metadata-only telemetry.
- **Tool execution:** the engine executes no tools. `tools/ascend/tool_guard.py` is the execution-boundary guard for clients that do.
- **Runtime units** (in `/run/systemd/system`; after a reboot, rerun `/var/lib/foxfire/deploy/install.sh`):
  - `foxfire-qwen4` — the engine, configured by `/var/lib/foxfire/primary.env`;
  - `foxfire-front` — the proxy;
  - `foxfire-telemetry` — the telemetry collector;
  - `foxfire-primary-watch` — starts the engine once the GPU queue has been empty for 120 s, unless Inkling is running.
- **GPU queue interaction:** gpuq jobs stop the engine (`env_nw01.sh` and the runner).
- **Inkling** (`inkling2-rtx`) is untouched and is an alternative engine, not a restoration target.
- **Rollback:** `cp /var/lib/foxfire/primary.env.integrated /var/lib/foxfire/primary.env && systemctl restart foxfire-qwen4`.
- **Verification:**
  - the smoke test on the live units passes 8/8: readiness, models with alias, legacy-id chat with usage, SSE streaming with a final usage chunk, tool calls, context limit (400), cancellation (`end=cancelled`, next request served in 0.05 s), and ask-only permissions;
  - the live engine log shows `pre-filled 10240 of 10240 slots` and 9,454 MiB VRAM free;
  - a chat through `192.168.133.3:18081` answered correctly.
- **Open gap:** a permanent NixOS module for these units does not exist yet.

## 9. Telemetry (OC-07)

Collection is running, but there is no meaningful real traffic yet. The decision on request-level native overrides or adaptive speculation is deferred until there is.

- `/var/lib/foxfire/telemetry/requests.jsonl`, from the engine's `done` lines: prompt and output tokens, cached (prefix-reused) tokens, prefill rate, TTFT, decode rate, acceptance, tokens per window, end reason (including error and cancelled), active sessions, and a shape-only class.
- `/var/lib/foxfire/telemetry/http.jsonl`, from the front: path, status, stream flag, requested model, tool count, max_tokens, byte counts, TTFB, duration, and outcome (ok / client_cancel / upstream_error / timeout).
- No prompt or response text, hashes of text, or client identity is stored.
- Summary command: `python3 /var/lib/foxfire/deploy/telemetry.py summary /var/lib/foxfire/telemetry/requests.jsonl` (using the serve Python env).

## 10. Corrections to earlier (ASCEND) claims

- **ASCEND-02 idle:** the 249 µs idle per token came from a node-level trace. The real gap is about 200 µs at the graph boundary, nearly all of it graph-launch latency. The "+187 µs activation quantize" was a fair-share figure, not critical path.
- **ASCEND-03:** its 5% idle bound came from a node trace of a DFlash2 window.
- **NW-05:** six 261K sessions *complete*, but on INTEGRATED with the FP32 indexer only five run at once.

## 11. Open decisions and next steps

1. **Port HAWKEYE (FP8 indexer) to 0.7.2.** This is the only measured route to six fully-resident max-context sessions on the deployed engine.
2. **Build graph launch-ahead (OC-04).** It is the largest native-decode lever found (about 6%), but it touches the decode loop and end-of-request state.
3. **Rewrite the GDN mid-kernel projection phase for bandwidth.** Up to about 200 µs per token (estimate), multi-day work.
4. **Make the deployment permanent:** a NixOS module for the units.
5. **Revisit overrides after real traffic.** Once telemetry has data, re-evaluate request-level native overrides and adaptive speculation (ASCEND-04 selector prototype: `tools/ascend/spec_select.py`).

## 12. Where things are

- **Mac repo:** `/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090`.
  - Branch `main`: docs in `docs/overclock/` (this file, STATUS.md, OC00, OC02_OC03_OC04, OC05, OC06), results in `results/overclock/`, tools in `tools/overclock/`, deployment in `deploy/foxfire/`, tests in `tests/overclock/`.
  - Branch `overclock` (worktree `.worktrees/overclock`): engine patches in `patches/overclock/{c072,c072d,c072w,hcq8,nwr,stack,foldx,gdn-*}` and flake attributes `basalt-oc-*`.
  - Raw corpus passes: `.agents/tasks/overclock/raw/` (git-ignored).
- **esnixi:**
  - engines are in the Nix store, rooted under `/var/lib/foxfire/gcroots/`;
  - run outputs are in `/var/lib/foxfire/overclock/` and `/var/lib/foxfire/ascend/overclock-nsys/`;
  - DMTP inputs are in `/var/lib/foxfire/dmtp/`.
- All work is committed locally; nothing was pushed.
