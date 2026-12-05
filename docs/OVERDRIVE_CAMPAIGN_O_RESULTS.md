# OVERDRIVE Campaign O: results (window `co-w1-r1`, 2026-12-04)
One window on esnixi (RTX 5090, driver 620.85.02), seven frozen plans, controller `d37f3add` (unchanged from Campaign R), window unit run as root with the approved secret-masking drop-in `b09c5dd9`. Raw evidence: `results/overdrive/raw/co-w1-r1/` (507 MB, gitignored; SHA-256 of all 254 files in `results/overdrive/co-w1-r1.sha256`, the 250 run files verified against the host). Parsed tables: `results/overdrive/co-w1-r1-steps.json`, `results/overdrive/nsys/*.json`. Committed text evidence: `results/overdrive/co-w1-r1/` (no HOME caches, no `.sqlite`, `.nsys-rep` or `.ncu-rep`).

## 1. Window, restoration, privilege boundary
| Item | Value |
|---|---|
| T0 / deadline | 18:17:58 / 19:02:58 PST (2,700 s) |
| Production stop | 3 s |
| Controller | 18:18:01 to 18:30:36; 5 plans `evidence_complete`, 2 `failed` (non-fatal), nothing deferred, no fatal end |
| Outage | **764 s**, `deadline: MET (production healthy 1936s before the deadline)`, result `verified` |
| Window-script verification | healthy, ExecStart identity `d1d79869788401f4`, 1 GPU process in `inkling2-rtx`, `/v1/models` answers |
| Independent verification | service active, MainPID 2318374 holds `/run/arcane-gpu/5090.lock`; `nvidia-smi --query-compute-apps` exit 0, one process (2318785, `basalt-inkling2-ratfire-pool-0.5.7`, cgroup `system.slice/inkling2-rtx.service`); `/v1/models` lists `inkling-2-mini`; chat "What is 7*6?" answered `42`, `finish_reason: stop`; no experimental process left; no armed window |
| Running unit (checked during the window) | `User=root`, `DropInPaths=/run/systemd/system/foxfire-fl.service.d/50-foxfire-no-secrets.conf`, `TemporaryFileSystem=/run/secrets:ro /run/secrets.d:ro /etc/ssh:ro /var/lib/inkling2-rtx:ro /var/lib/vllm:ro`, `BindReadOnlyPaths=/dev/null:/etc/shadow /dev/null:/etc/gshadow`, `ProtectSystem=strict`, `ProtectHome=yes`, `NoNewPrivileges=yes`, `ReadWritePaths=` run root, ledger, `/run/arcane-gpu` |
| After restoration | `50-foxfire-no-secrets.conf` removed (the empty directory kept), `systemctl daemon-reload`, `DropInPaths=` empty; `RmProfilingAdminOnly: 1` and `perf_event_paranoid 2` unchanged; no modprobe profiling override |

Authorizations (recorded by the agent on the owner's explicit instruction) and their single-use consumptions, in `docs/QUANTIZATION_EXECUTION_LEDGER.md` (host ledger carried back; it extends the committed one byte for byte, 137,223 to 255,692 bytes):

| Plan | Status | Duration s | Authorization | Consumed (UTC) |
|---|---|---:|---|---|
| o-01-cuda133-vs-135-abba | evidence_complete | 101.3 | `2d4e42740417498cb5477c77429366ff` | 02:18:30 |
| o-02-spectre-controls | evidence_complete | 76.1 | `5b134bb4e00345f5bb8e6638cf6a6b7d` | 02:20:12 |
| o-03-ncu-hc8 | failed (probe step killed at its 80 s limit) | 110.5 | `57351f08d359441782790eb7f0e3a359` | 02:21:29 |
| o-04-ncu-decode-kernels | failed (step killed at its 170 s limit) | 201.1 | `8a9f87994e1b4c94aa2a1a486a9fa44b` | 02:23:21 |
| o-05-kv-alloc-and-dispatch | evidence_complete | 96.3 | `f1feea6d6a3e4349bcf935f3fe20f307` | 02:26:44 |
| o-07-candidate-smoke | evidence_complete | 98.3 | `54527265feeb4e65b0f8112b4a597483` | 02:28:21 |
| o-08-prefill-qualification | evidence_complete | 68.1 | `50daa43b77ea422ab42bbd8a1beb3d6f` | 02:29:57 |

## 2. CUDA 13.3 (A, `2a4a5a79`) versus CUDA 13.5 (B, `86a4db34`), ABBA
Identical flags per pair: 8K coding, `--kv fp16 --spec 2 --prefill 256`, 128 new tokens; 32K coding, `--prefill 4096`, 64 new tokens; greedy. Order A1, B1, B2, A2. Clocks from the 0.5 s samples while the GPU was busy (utilization 50% or more).

| Step | Prefill ms (engine) | Prefill tok/s | Decode tok/s | Rounds / accepted | SM MHz (busy mean) | Mem MHz | Max temp °C | Card peak MiB |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| dec8K_A1 | 13,302 (first step of the window, cold) | 576 | 269.2 | 67 / 61 | 2,829 | 13,801 | 45.0 | 21,702 |
| dec8K_B1 | 2,279 | 3,362 | 272.1 | 67 / 61 | 2,868 | 13,801 | 46.4 | 21,690 |
| dec8K_B2 | 2,260 | 3,390 | 275.9 | 67 / 61 | 2,872 | 13,801 | 47.3 | 21,686 |
| dec8K_A2 | 2,488 | 3,080 | 277.6 | 67 / 61 | 2,829 | 13,801 | 48.7 | 21,702 |
| pf32K_A1 | 2,857 | 11,286 | 236.3 | 35 / 30 | 2,842 | 13,801 | 52.5 | 22,120 |
| pf32K_B1 | 2,213 | 14,571 | 234.7 | 35 / 30 | 2,871 | 13,801 | 53.6 | 22,120 |
| pf32K_B2 | 2,209 | 14,598 | 233.9 | 35 / 30 | 2,820 | 13,801 | 54.4 | 22,120 |
| pf32K_A2 | 2,449 | 13,171 | 235.6 | 35 / 30 | 2,835 | 13,801 | 54.8 | 22,248 |

* **Output:** greedy token IDs are identical across all four arms of each workload (8K 128 tokens, 32K 64 tokens), and A1 = A2, B1 = B2.
* **Prefill: 13.5 is faster.** 8K c256: B 2,260 to 2,279 ms against A2 2,488 ms (8.4 to 9.2% less time). 32K c4096: B 2,209 to 2,213 ms against A2 2,449 ms (9.6 to 9.8%) and A1 2,857 ms. B1 and B2 agree within 1%.
* **Decode: no toolchain difference within the run-to-run spread.** 8K: A2 277.6, B 272.1 / 275.9 (A1 269.2 is the cold first step). 32K: A 236.3 / 235.6, B 234.7 / 233.9 (B 0.7% lower). The Nsight Systems pair (`o-05`, 8K, 64 tokens) agrees: median round 6,306 µs (A) and 6,272 µs (B), the same 48,531 kernels of the same families; routed-expert kernels are 6.5% slower on B (39.3 vs 36.9 ms cumulative) and hyper-connections 1.5% faster.
* **Drift:** A1 to A2 at 32K is 2,857 to 2,449 ms (14%), B1 to B2 0.2%. Clocks (2,842 vs 2,835 MHz), memory clock and temperature (52.5 vs 54.8 °C) do not explain it, and B1 ran between them at 2,213 ms, so it is not a monotonic warm-up of the card; it is an A-side first-run effect at c4096 that this ABBA cannot attribute. The 13.5 prefill advantage holds against A2 alone.
* **Clocks are not the cause:** B's SM clock is within 1.5% of A's in every pair, nothing throttled (max 54.8 °C), and power differences follow the work done.
* **Conclusion:** CUDA 13.5 qualifies as faster for prefill (about 9%) with identical outputs on these two workloads and no measurable decode change. CUDA 13.3 stays the reference; 13.5 is a candidate for prefill-heavy use, pending the quality and concurrency checks no plan here ran.

## 3. Speculation controls (o-02)
### Server mode, 33-token prompt, 54 generated tokens per request, greedy (`R temp=0` in the draft log), two requests per arm
| Arm | Windows | Committed tokens | Verify ms per window (median) | Draft ms per window (median) | Committed tokens per GPU ms | Server tok/s |
|---|---:|---:|---|---|---:|---:|
| `--spec 0` | 110 | 110 | 4.396 (width 1) | 0.004 | **0.221** | 222.9 / 222.6 |
| `--spec 2` (MTP + lookup) | 58 | 112 | width 1: 4.434 (n=3); width 2: 5.203 (n=51); width 4: 6.530 (n=4) | 0.56 to 0.58 | **0.325** | 320.3 / 325.3 |

Speculation is worth **+47% committed tokens per GPU millisecond** on this workload. Latency against width, measured: width 1 4.40 ms, width 2 5.20 ms (+18%) for 1.86 committed tokens, width 4 6.53 ms (+48%) for 3.50 committed tokens (the four width-4 windows were lookup proposals). "GPU ms" here is the draft log's verify plus draft time per window; the server's own overheads are outside it.

> **Correction, 2026-12-04 (OVERDRIVE phase 2 FEAT-002).** The server-mode rows above are the `tools/firstlight/serve_probe_v2.py` workload: prompt `greedy_short` from `results/firstlight/prompts.json`, 33 prompt tokens, `--max-tokens 64`, 54 tokens generated, `end=stop`, so most windows are width 2 and the 8K context, 256-token and long-decode behaviour is not represented. The +47% committed tokens per GPU millisecond holds for that workload only; it is not a statement about 8K coding with 256 new tokens, which is what the O-02 request text (line 28 of `docs/WILDFIRE_OVERDRIVE_CAMPAIGN_O_REQUEST.md`) described. The generate-mode table below is the 8K/256 workload (and shows prompt lookup lowering committed tokens per ms there). The original text is kept unchanged. Evidence class: engine-log claim (draft log) plus measured throughput for the 33-token workload.

### Generate mode, 8K coding, 256 tokens, prompt lookup on versus off
| Arm | Rounds | Window max | Drafts accepted | Committed per round | ms per round | Committed tokens per ms | Decode tok/s |
|---|---:|---:|---|---:|---:|---:|---:|
| default (MTP + lookup, `--suffix-draft 3`) | 140 | 4 | 117 / 148 | 1.84 | 6.43 | 0.2857 | 284.56 |
| lookup off | 144 | 2 | 113 / 134 | 1.78 | 6.10 | 0.2926 | 291.47 |

Committed tokens = rounds + accepted (257 for 256 delivered, the last window truncated by `--max-new`). Both arms produce the identical 256 tokens. On this coding prompt **prompt lookup widens the window more than it adds yield**: 3% more tokens per round for 5% more time per round, a net 2.4% loss. Generate and server differ in more than speculation (prompt length, request path, timing boundaries), so the server pair is the speculation measurement and the generate pair isolates lookup only.

EOS: both server requests ended `end=stop` (54 tokens). No EOS-under-speculation edge cases were constructed; that test remains CPU-side work.

## 4. Hyper-connections (o-03, o-05, o-07)
**Nsight Compute did not produce the planned measurements.** Running as root, `ncu` connected and profiled one launch, so the permission path works without any global change. But the instrumented engine could not finish its run inside the step limits: `ncu_probe` was killed at 80 s after one `hc8_norm_kernel` profile, and `ncu_decode` at 170 s with no kernel profiled. Missing samples are not zero cost; they are simply missing. The one profiled launch:

| Kernel | Grid × block | Registers | Shared memory | Duration under ncu | Occupancy limiters |
|---|---|---:|---|---:|---|
| `hc8_norm_kernel` | 4 × 256 (on 170 SMs; 0.00 waves) | 26 (32 allocated) | 1.15 KB per block | 5.82 µs | warps 6, registers 8, shared 14 blocks per SM |

So `hc8_norm` uses 4 of 170 SMs: launch geometry, not bandwidth, bounds it. From the Nsight Systems traces, `hc8_down` launches 130 blocks and `hc8_up` 256 blocks per read; their bandwidth, stall and occupancy metrics remain unmeasured.

**Upstream fused read, measured (o-07, Nsight Systems, 8K decode, engine UP `91d60ed1`):**
| Per representative verify window | Control A (`o-05`) | Upstream UP (`o-07`) |
|---|---:|---:|
| Kernels | 1,316 | 893 |
| Hyper-connection kernels | 243 (`hc8_down` 81 / 851 µs, `hc8_up` 81 / 632 µs, `hc8_norm` 81 / 181 µs) | 81 `hc_fused_kernel<2,false>` |
| Hyper-connection cumulative time | 1,664 µs | 994 µs (**1.67x faster**) |
| GDN mid-layer | `dense_tc_tile`, `gdn_ab_multi`, `gdn_step_norm_multi`, `native_mmvq_multi` and others | 30 `mkmid_a3b::k_mid<2,14,14,14>` (783 µs) |
| Cumulative kernel time | 5,929 µs | 4,992 µs |
| Verify span | 5,181 µs | 3,773 µs (-27%) |
| Round period, median | 6,306 µs | 4,556 µs (-28%) |
| GPU idle between rounds, median | 480 µs | 27 µs |
| Verify graph launch latency, median | 428 µs | 14 µs |

Unprofiled, same window, same flags (8K coding, c256, 128 tokens): control 279.2 tok/s (458.5 ms, 67 rounds), upstream **364.0 tok/s** (351.6 ms, 70 rounds): **+30%**, 0.367 against 0.281 committed tokens per ms, 5.02 against 6.84 ms per round (both include start-up rounds). Dispatch of the fused 2048-wide read is confirmed by kernel name in the trace. **Correctness is not established:** the upstream engine's greedy output diverges from the control at token 20 of 128, and its acceptance on this prompt is 0.766 against 0.871. Its own correctness gate items (D1 to D7) and task-level quality were not run.

## 5. GHOSTWIRE (o-07, candidate GW `717facad`)
| | Control (Campaign R trace, 16K c1024) | GHOSTWIRE (this window, 16K c1024) |
|---|---:|---:|
| Device-to-host copies | 640 copies, 4,936.9 MiB | **none** |
| Prefill window (profiled) | 1,983.0 ms | 1,940.9 ms |
| GPU busy / idle | 1,360.2 / 622.8 ms | 1,267.0 / 673.9 ms |
| Host blocking (`cudaStreamSynchronize`) | 769 ms, 688 calls | 734 ms, 688 calls |
| Expert streaming | 4,662 copies, 7,964 MiB | identical |

Same-window unprofiled pair (8K coding, c1024, 32 tokens): control 1,197.3 ms prefill and 3,667 ms TTFT; GHOSTWIRE 1,170.8 ms and 3,650 ms (**-2.2% prefill**). Greedy output identical (32 of 32). The trace pair is across windows, so its 2.1% is indicative only. The copy was on a side stream, which is why removing 4.8 GiB saves only about 2%. This covers the all-experts-in-VRAM configuration only; mixed GPU/CPU residency (where the copy is needed) is untested and must be before GHOSTWIRE is promoted.

## 6. NVFP4 KV allocation (o-05, o-08, with Campaign R)
| Context | NVFP4 main | NVFP4 draft | FP16 main | FP16 draft |
|---:|---:|---:|---:|---:|
| 8,192 | 133,458,944 | 5,778,912 | 254,044,416 | 17,837,472 |
| 16,384 (R) | 193,342,464 | 11,554,272 | 434,514,176 | 35,671,456 |
| 32,768 | 313,109,504 | 23,104,992 | 795,453,696 | 71,339,424 |
| 65,536 | 552,643,584 | 46,206,432 | | |

* Every point fits a straight line to the byte, so these are exact, not estimated:
  * NVFP4 main = 73,575,424 B fixed + 7,310 B per position
  * NVFP4 draft = 3,552 B + 705 B per position
  * FP16 main = 73,574,656 B + 22,030 B per position
  * FP16 draft = 3,488 B + 2,177 B per position
* NVFP4 main plus draft = 8,015 B per position, 33.1% of FP16's 24,207 B. The fixed main parts differ by 768 B between the formats.
* **Indexer storage** is still not reported separately; whether the `kv cuda0` figure contains the indexer keys is unmeasured. No FP8-indexer saving is assumed here.
* Whole-card peaks (0.5 s samples, 725-token prompt) at 8K / 32K / 64K NVFP4: 21,451 / 21,603 / 21,853 MiB, a slope of about 7,350 B per position against 8,015 from the allocation lines; FP16 32K is 662 MiB above NVFP4 32K against 506 MiB predicted. The sampling is too coarse for these short runs to resolve the 156 MiB difference.
* **Single-sequence capacity:** with Campaign R's 10,046 MiB free at zero context (fp16 whole-card fit, 1,024 MiB reserve kept), NVFP4 main plus draft gives about **1,314,000 positions**: above the 1,081,296 minimum and the 1,310,720 preferred targets, below the 1,572,864 stretch. Unmeasured: per-sequence recurrent and MTP state in serve mode (the server reports `kv 4.1/19.2GiB elastic slots=64` at 8K context), page metadata, indexer storage, and workspace at concurrent decode.

## 7. Prefill qualification subset (o-08)
| Prompt (held out) | Chunk | Prefill ms | tok/s | TTFT ms | Decode tok/s (32) | Output vs c256 |
|---|---:|---:|---:|---:|---:|---|
| reasoning 8K (7,643) | 256 | 2,354 | 3,246 | 4,891 | 207.3 | reference |
| reasoning 8K | 1024 | 1,169 | 6,537 | 3,628 | 214.6 | differs from token 8 |
| reasoning 8K | 4096 | 941 | 8,118 | 3,559 | 230.6 | differs from token 7 |
| tool call 8K (7,644) | 256 | 2,322 | 3,292 | 4,728 | 214.9 | reference |
| tool call 8K | 4096 | 974 | 7,849 | 3,603 | 203.3 | differs from token 5 |

Larger chunks change greedy output early on both held-out prompts. Whether that changes task results (tool-call validity, reasoning correctness) was not measured; c4096 is not promoted.

## 8. Measured optimization ranking
1. **Upstream assimilation engine:** +30% decode (279 to 364 tok/s, 8K), from the fused hyper-connection read (1.67x on that operation), the fused GDN mid-layer and the near-elimination of round-boundary idle (480 to 27 µs). Blocked on correctness: output diverges at token 20; the correctness gate and task-quality checks must pass first.
2. **Speculation itself:** +47% committed tokens per GPU ms over `--spec 0` (server).
3. **CUDA 13.5 for prefill:** about 9% faster prefill, identical outputs, no decode change.
4. **Prefill chunk size** (Campaign R: up to 4x), pending task-quality evidence because outputs change from token 5 to 8 on held-out prompts.
5. **Prompt lookup policy:** off was 2.4% faster on coding; workload-dependent, needs the per-workload matrix.
6. **GHOSTWIRE:** 4.8 GiB less traffic, about 2% prefill; correct only for all-resident experts so far.
7. **hc8 kernel tuning on the control:** `hc8_norm` uses 4 of 170 SMs; superseded in practice by upstream's fused read where that engine is adopted.

Initial decode target (Inkling parity, about 412 tok/s): the upstream engine reaches 364 tok/s at 8K in generate mode, 88% of it, before any correctness qualification. Stretch (600+) is not approached.

## 9. What did not work and what follows
* **Nsight Compute plans need a new design and identity:** the step limits were sized from a guess (3 s + 20 s per launch) and the instrumented engine never reached the target launches. Options are larger limits with `--launch-skip` set past the warm-up, `--graph-profiling graph`, or profiling a short replay outside graphs. A new plan identity and authorization are required.
* Not run in this window and still open: upstream correctness gate cells, mixed-residency GHOSTWIRE tests, EOS under speculation, speculation depths beyond 2, DFlash2, the end-to-end FP4 expert benchmark, concurrency and P95/P99 latency, the `auto` chunk cell, 64K coding prefill.
