# FL-01 results: FIRST LIGHT on esnixi (2026-12-04)

Qwen4-35B-A3B (R0-Basalt pack `6dd4272a...`) on the RTX 5090, engine `2a4a5a79...` (Basalt 0.6.2, CUDA 13.3), plan `f2e486d859bbdc79e122e2067ec234555c4db7071a1f2cbfafb6432c6ce0aa25`, run root `/var/lib/foxfire/runs/fl-01-r2`. The owner authorized it in conversation ("just do it"), and the agent recorded the authorization in the ledger under the owner's name, noting that it did so. Evidence: `results/firstlight/fl-01-r2/` (executor `result.json` SHA-256 `43ef6068...`, `decoded.json` `2cf9d34b...`, step stdout/stderr, GPU samples, outage records, window log).

## Attempts
| # | Plan | What happened | Outage | Authorization |
|---|---|---|---|---|
| 1 | `40a734fc` | the window tool's `compgen` is missing from nixpkgs' non-interactive bash, so no `FOXFIRE_*` variable reached the unit; the executor refused at freeze (`variable ... not set`) | 12 s, deadline MET | not consumed |
| 2 | `40a734fc` | `version` ok; `load` failed: `fl_step.py` could not open `fl-01/load.stdout`, a directory nothing created | 54 s, deadline MET | consumed (single use) |
| 3 | `f2e486d8` | completed: 4 of 4 steps exit 0 | 67 s, deadline MET | consumed |

Fixes between attempts: `${!FOXFIRE_@}` instead of `compgen` (new window store path `wgjhrs59...`, regression test with compgen disabled); the step output directory is created by `fl_step.py` and by the spec; an end-to-end stub-engine rehearsal of the real FL-01 spec (`tests/quantize/test_fl01_rehearsal.py`) that fails on the attempt-2 code. Every window restored production, verified GPU ownership and `/v1/models`, and wrote an outage record.

## Generation
Prompt: the authoritative encoder's 33 tokens, `<|im_start|>system\nReasoning effort is set to high.<|im_end|>\n<|im_start|>user\nIn one sentence, what is the capital of France?<|im_end|>\n<|im_start|>assistant\n<think>`.

| | |
|---|---|
| First generated token | `760` ("The"), the same in all three steps |
| Greedy run 1 | 55 tokens, ended by EOS `248046` (`<|im_end|>`) at position 54, 0 tokens after EOS |
| Greedy run 2 | **identical token ids** to run 1 (55 of 55) |
| Text | `The user asks a simple question: "In one sentence, what is the capital of France?" I should answer in one sentence.</think>The capital of France is Paris, a city along the Seine River that has served as the country's political and cultural center for centuries.<|im_end|>` |
| Stdout bytes | differ between runs only in the timing lines (as designed); the ids are compared |

## Timing (engine report; one sequence, 8,192 context, fp16 KV, MTP `--spec 2`)
| | load (1 token) | greedy 1 | greedy 2 |
|---|---:|---:|---:|
| step wall time | 17.8 s | 5.6 s | 5.5 s |
| prefill, 32 tokens | 11,780 ms (2.7 tok/s) | 529 ms (60.5 tok/s) | 537 ms (59.6 tok/s) |
| time to first token | 15.3 s | 3.0 s | 3.0 s |
| decode | 1 token, 23.5 ms | 55 tokens in 213 ms, **258 tok/s** | 55 in 219 ms, 251 tok/s |
| MTP | | 29 rounds of 4, 27 of 29 drafts accepted (0.931), **1.93 tokens per round**; accepted per round 0:4, 1:24, 3:1 | same |
| drafting | | 0.57 ms per round, drafter 279 MiB of VRAM | 0.58 ms |

The first step's 11.8 s prefill is first-use cost (lazy module loading, `CUDA_MODULE_LOADING=LAZY`, and graph capture), not throughput. A 32-token prompt measures latency, not prefill throughput; FL-02 to FL-04 use longer prompts.

**Load time.** The engine read the GPU share of the weights (18.82 GiB) in 1.9 s and built the pinned RAM complement (0.31 GiB) in 3 s. The pack was in the page cache, because staging and the plan freeze had just hashed it (58.8 GB read by the unit includes the freeze's hash). This is a **warm** load. A cold load was not measured; it needs targeted eviction of the pack's pages (for example `posix_fadvise(DONTNEED)` on the file), not a host-wide cache drop.

## Memory and residency
| | |
|---|---|
| GPU before | 1,023 MiB (Inkling stopped) |
| GPU peak (whole card, sampled every 0.5 s) | 21,566 / 21,690 / 21,700 MiB per step; the engine process 20,532 MiB |
| Routed experts | **16.9 GiB in VRAM, 100 %** (10,240 of 10,240 slots), 0 % peer, RAM 0 %, file 0 %; `R4 hit path ON`, `token graph hit path` (resident experts computed on the GPU, decided on the device) |
| Host-tier experts | 0.31 GiB page-locked complement used only to lend 188 slots to the prompt path; 0 experts swapped, 0 file reads during decode |
| Dense native projections | 250 matrices, 1,099 MiB |
| Hyper-connections | 8-bit copies only, 360 MiB VRAM (162 matrices plus the draft layer's; the BF16 copies are not loaded) |
| Token embedding | Q8_0, 515 MiB host-mapped, first 8,192 rows in VRAM (17 MiB) |
| PLE | table of 160,003,584 rows served from the mapped pack (file-backed host pages). The unit's cgroup peak was 2.5 GiB, so the PLE pages were not charged as anonymous memory. Its resident host footprint is the page cache, not measured separately |
| KV | main 254,044,416 B (242 MiB) for 8,192 positions; draft 17,837,472 B (17 MiB) |
| Verify buffers | 97.7 MiB, window up to 4 tokens, 100 % VRAM resident (zero-doorbell graph) |
| Engine reserve | 1,024 MiB requested; expert cache sized from 27.31 GiB free |

`actual_gpu_weight_residency`: the engine's placement line (experts 100 % VRAM) and the sampled process memory (20.5 GiB, which is experts 16.9 + dense 1.1 + hc8 0.35 + draft 0.27 + KV 0.26 + verify buffers and context) agree. A person signs this off; the validator leaves it unevaluable.

## Dispatch evidence (engine log; not a profiler)
`experts NVFP4/NVFP4, layers 0-39: decode grouped kernels, prefill MMQ, CPU tier dot`. **Prefill experts run on the MMQ path (int8 `IMMA`), not the native FP4 `OMMA` kernels.** Decode runs grouped kernels on resident experts. Hyper-connections use the staged read (cp.async), checked bit for bit against the plain read. Verification captures a 1-token window graph with 360 programmatic dependent launches. The device-planned MoE tail is off because every expert is resident. GDN and QSA patterns matched 0 lines: the engine names them differently, so this is absence of a log line, not of the component. A kernel list needs the profile window (`docs/WILDFIRE_CAMPAIGN.md`, Gate 0).

## Production
Inkling stopped and was restored three times, at 12, 54 and 67 s of outage. Each time it came back healthy with the same `ExecStart` identity (`9ba03949f33ee21d`), the only GPU process, and `/v1/models` answering. After the last window, a chat completion request was answered. The main PID is now 4129167 (started 07:36:29). The NixOS generation, Inkling's unit and files, OmniRoute and the driver are unchanged.
