# FIREBREAK Campaign F: results (windows 1, 3, 4, 5, 6, 7; 2026-12-05)
Authorized by the owner: windows 1, 3, 4, 5, 6, 7 (window 2, F-03/F-04, held). Note: the frozen manifest places F-07a in window 5 with F-05c and F-07b alone in window 7; every plan was individually named in the authorization, so the frozen windows were run as staged. Raw evidence `results/campaign-f/raw/` (gitignored; 221 files in `results/campaign-f/campaign-f.sha256`; each window's run files verified against the host, engine logs copied separately from the run HOME). Full SHA-256 of both packs, all four engines, the manifest, both stage scripts and every plan hash were checked against the staged request before the first window.

## 1. Windows, authorizations, restoration
| Window | Plans | Status | Outage | Authorization (consumed UTC) |
|---|---|---|---:|---|
| 1 | F-01, F-02 | both **failed** (harness defects, section 2) | 151 s | `7965827e` 20:27:41, `31d3b834` 20:29:01 |
| 3 | F-05a | **failed** (one item over context, section 3) | 78 s | `fa416ee6` 20:43:04 |
| 4 | F-05b | evidence_complete | 274 s | `c470844f` 20:51:01 |
| 5 | F-05c, F-07a | F-05c **failed** (one item over context), F-07a evidence_complete | 268 s | `0580cef7` 21:11:55, `a1a4db84` 21:14:08 |
| 6 | F-06 | evidence_complete | 884 s | `bab7148c` 21:27:49 |
| 7 | F-07b | evidence_complete | 118 s | `a684d018` 21:45:07 |

Every outage met its 2,700 s deadline. After every window, independently: `inkling2-rtx` active, the window's restore logged ExecStart identity `d1d79869788401f4`, the main PID holds `/run/arcane-gpu/5090.lock`, `nvidia-smi --query-compute-apps` exit 0 with one process in `system.slice/inkling2-rtx.service`, `/v1/models` lists `inkling-2-mini`, a chat completion answered `121`, no experimental process, no armed window. (Window 1's automated check ran early by mistake, before launch; it was repeated by hand after the window: MainPID 1934238, all checks passed. The helper was then fixed to wait for `LAUNCHED`.) No F-03/F-04 authorization was recorded.

## 2. DFlash2 (window 1): verdict **INCONCLUSIVE**, with two harness repairs required
**Established from the engine log** (`home/.cache/basalt/*/engine.log`, the serve-mode engine's log):
- F-01 BF16 arm: `dflash2: weights requested=bf16 loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=790326352 device_weight_bytes=790757456`, then `dflash2: dispatch big=bf16 small=bf16 selector=bf16` (patch 0012 logs the dispatch line at the first draft call). So server mode loaded the BF16 drafter and executed it. The request completed (`co-fizz` passed 3/3, 105 tokens).
- **Repair 1 (harness):** `dflash2_repr_check.py` searched `server.stderr` (empty) and `server.stdout`; the engine writes these lines only to the engine log, so the check reported `mismatch` and failed the plan after its first arm. F-01's NVFP4 arm and the UP/UPDF equality pair never ran.
- **Repair 2 (plan):** F-02's first dump cell passed `--no-capture` without `--no-pool`; the engine refuses (`--no-capture runs session_token, which has NO CPU expert pool hook ... Pass --no-pool as well`), the server returned 503, and no taps, stage tensors or proposals were written. This is a runtime rule the CLI conformance gate cannot see.

Not established: real auxiliary features, target-layer capture, feature ordering/normalization/position alignment, proposals reaching the verifier, source separation and counter reconciliation. No offline numerical comparison exists, so no earliest mismatch can be reported. **Window 2 stays held**; a corrected window 1 (new plan identities: repr check reading the engine log; `--no-capture --no-pool`; same gates otherwise) is the next request.

## 3. MTP speculation on novel coding workloads (UP engine, server mode)
Per-request server rates (`[server] sN done ... tg=N R t/s`); the client's own `decode_tok_s` is not used: it measures between streamed events that arrive in bursts (192 events for 384 tokens) and reads about 2x high.

| Context | Arm | Novel classes (tokens, aggregate tok/s) | Copy-heavy `repo_copy` | Median TTFT |
|---|---|---|---|---:|
| 8K (7,661-7,668 prompt) | spec 0 | 1,747 tok @ 293.2 | 441 tok @ 298.5 | 2.1 s |
| 32K (32,233-32,254) | spec 0 | 2,268 tok @ 292.0 | 512 tok @ 296.0 | 8.6 s |
| 32K | MTP depth 2 | 2,268 tok @ **456.5** (1.56x) | 512 tok @ 674.0 | 8.7 s |
| 32K | MTP depth 8 | 2,268 tok @ 450.3 (1.54x) | 512 tok @ **810.2** | 8.6 s |
| 128K (130,528-130,535) | spec 0 | 384 tok @ 290.1 | 512 tok @ 296.0 | 49.3 s |

32K per request (tok/s, acceptance, tokens per window), depth 2 / depth 8: debugging 441 (84%, 2.1) / 451 (76%, 2.6); multi-file edit 420 / 434; novel code 423 / 416; reasoning 501 / 514; structured JSON 526 (95%, 2.5) / 468; tool selection 392 / 397; repo copy 674 (98%, 3.6) / 810 (94%, 6.0). Draft log: depth 2 averages 2.31 committed tokens per window at 4.76 ms (verify + draft); depth 8 averages 2.88 at 5.85 ms. Width costs (median verify): 1: 3.25-3.30 ms, 2: 3.67-3.80, 3: 4.06, 4: 4.45-4.62, 8: 6.22 ms.

* **Best measured setting:** novel coding at 32K, MTP depth 2 (depth 8 is 1.4% slower overall: deeper windows cost more than they add except on copy-heavy text). Copy-heavy retrieval: depth 8 (+20% over depth 2).
* Decode without speculation is flat from 8K to 128K (290-298 tok/s); 128K prefill at chunk 256 runs at about 2,600-3,700 tok/s (TTFT 39-58 s).
* **Not measured:** MTP at 8K and 128K. F-05a and F-05c failed on their first (spec 0) step because one item each exceeded the context: `structured_json-8K-0` (7,673 + 512 > 8,192 - 8) and `novel_code-128K-0` (130,559 + 512 > 131,072 - 8). The server reserves 8 tokens (`CTX_SLACK`); the workload generator did not. The executor stops a plan at its first failed command, so the MTP arms never ran.

## 4. Six-agent sustained load (F-06, 16K context, 6 slots, 240 s measured)
| Arm | Aggregate tok/s | Per-agent tok/s | Jain | TTFT p50 / p95 / p99 | Request latency p50 / p95 / p99 | Windows wider than 1 | Validated tasks per GPU-hour |
|---|---:|---|---:|---|---|---:|---:|
| spec 0 | 65.4 | 10.4-11.2 | 0.9993 | 10.7 / 26.3 / 27.8 s | 22.4 / 47.1 / 50.1 s | n/a | 478 (38/38) |
| MTP 2 | 110.1 | 17.7-18.8 | 0.9995 | 5.8 / 18.8 / 20.9 s | 11.3 / 30.9 / 34.0 s | 92.1% | 816 (63/63) |
| MTP 4 | 114.1 | 18.6-19.7 | 0.9997 | 6.0 / 18.9 / 23.3 s | 9.6 / 30.5 / 33.8 s | 92.0% | 879 (67/67) |

* Speculation stays wide under concurrency (92% of windows wider than 1), fairness is near perfect, every graded task passed, and the server reported no isolation or cache error.
* **Aggregate throughput collapses under concurrency**: 65-114 tok/s for six agents, against 290-457 tok/s for one stream. Inter-token time is 72 ms at p50 with speculation off. The load is prompt-heavy (about 10 fresh prompt tokens per generated token; 30% of requests carry ~7,600-token prompts), but that alone does not explain a 72 ms step; the cause is not visible in the logs and needs a trace. This is the main MTP production blocker. (Inkling's recorded six-stream figure is 629 aggregate tok/s, on a different workload.)
* Card peak 22,466 MiB; experts fully resident (10,240 slots throughout).

## 5. Decode-path fidelity (F-07a) and task quality (F-07b)
* `k_mid` decode path, exercised for the first time: with the mid chain on, 1,140 `mkmid_a3b::k_mid` launches; off, none. Greedy output identical (64 tokens, same hash); decode 264.1 vs 248.3 tok/s under nsys (on is 6% faster).
* Teacher-forced scoring at verify widths 1, 4, 8 on UP: bit-identical (max |ΔNLL| 0).
* 14 graded tasks, three arms (spec 0; MTP 2; MTP 2 with native NVFP4 KV): **12/14 passed in every arm**, identical outcomes per task. Coding 4/4 (co-fizz 3/3, co-merge 4/4, co-roman 5/5, co-wordfreq 3/3), structured 3/3, tool call 3/3, retrieval 8K 2/2. The two failures, `rt-32k-d25` and `rt-32k-d75`, never reached the model: their prompts are 64,781 and 64,815 tokens (labelled 32K), over the 40,960 context, and the server returned 400. Harness defect; attribution to the model, KV precision or speculation: none observed.

## 6. Memory and context
Card peaks: 32K MTP 22,578 MiB, 128K spec 0 22,200 MiB, six agents at 16K 22,466 MiB, task quality 22,094 MiB; experts fully resident in every run. Nothing here changes the HAWKEYE model (NVFP4 main 73,575,424 B + 7,310 B/position; draft 3,552 + 705 B/position) or the 1.31M single-sequence estimate; no new allocation point was measured.

## 7. Remaining production blockers (MTP candidate)
1. Six-agent aggregate throughput (65-114 tok/s); needs a trace of the concurrent decode step.
2. MTP at 8K and 128K not yet measured (workload items over context by 1 and 7 tokens).
3. Retrieval beyond 8K not yet tested (task prompts mislabelled, 2x too long).
4. Task-quality sample is 14 tasks (12 runnable), not production parity.
5. DFlash2: verdict inconclusive; corrected window 1 needed before window 2.

## Correction (2026-12-06): throughput accounting (WILDFIRE II, append-only)
The text above is unchanged. Source: `results/campaign-f/analysis/correction-1/`.
- F-06 sustained windows (240 s measure) are close to canonical: 65.4 (original) against 68.2 tok/s with speculation off, 110.1 against 107.5 (MTP2), 114.1 against 112.0 (MTP4). The 2x defect appears in short saturation windows and in client-side single-request rates, not in long sustained windows.
- Single-session cells recover server committed-token rates from `bench.server.stdout` (the parser defect left the cells' own done gate unmatched): 8K off 293.4, 32K off 293.3, 32K MTP2 441.1, 32K MTP8 451.2, 128K off 293.05 tok/s (medians). The client `decode_tok_s` of the same requests is 1.99 to 2.04 times higher.
- F-05b's 441.1 tok/s MTP2 reference used in Campaign H 5.10 is the server rate and is unaffected.
