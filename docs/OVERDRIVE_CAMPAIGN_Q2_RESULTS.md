# Campaign Q v2: results (windows `cq2-w1-r1`, `cq2-w2-r1`, 2026-12-05)
Raw evidence: `results/campaign-q2/raw/` (gitignored; SHA-256 manifests `results/campaign-q2/cq2-w1-r1.sha256`, `cq2-w2-r1.sha256`, both verified against the host: 140 and 108 files). Text evidence committed in `results/campaign-q2/cq2-w*-r1/`.

## 1. Windows and restoration
| | Window 1 | Window 2 |
|---|---|---|
| Plans | q-01-upstream-correctness-v2, q-02-dflash2-v2 | q-03-longctx-speculation-8k-v2, q-04-multisequence-state-cache-v2 |
| Status | both `evidence_complete` | both `evidence_complete` |
| Outage | **328 s**, deadline MET (2,372 s spare) | **301 s**, deadline MET (2,399 s spare) |
| Restoration (independent) | active, MainPID 484468 holds the lease, GPU query exit 0, chat `42` | active, MainPID 540931 holds the lease, GPU query exit 0, one process in `system.slice/inkling2-rtx.service`, `/v1/models` answers, chat `144` / `stop`, no experimental process, no armed window, `RmProfilingAdminOnly: 1` |

Authorizations (agent, on the owner's instruction) and consumptions, in `docs/QUANTIZATION_EXECUTION_LEDGER.md` (carried back, append-only check passed): q-01-v2 `01612172…` 17:00:35Z, q-02-v2 `6b3073f6…` 17:03:54Z, q-03-v2 `57f82652…` 17:07:22Z, q-04-v2 `6c0450e2…` 17:09:39Z. The v1 q-03/q-04 authorizations (`aa1a64b5`, `d70391e4`) remain unconsumed and bind no runnable plan.

## 2. Token-20 divergence: a three-way near-tie, not corruption
Teacher-forced scoring of the control engine's Campaign O output (`forced_ctrl_8K_c256_128`, 7,662-token 8K coding prompt plus 128 forced tokens; equal to `corr_ctrl_8K_c256`), top-256 logprobs per position, tools from PR 1292 (`agreement_parse.py`):

| Arm vs control A (teacher-forced, t=1) | max |ΔNLL| (position) | mean |ΔNLL| | p95 | Top-1 agreement | KL mean / max (nats) | Verdict (0.05 / 1.0) |
|---|---|---:|---:|---|---|---|
| UP | 0.414 (index 20) | 0.0306 | 0.180 | 126/128 (flips at 20, 68) | 4.5e-3 / 6.8e-2 | SUSPECT |
| UP, verify width 4 | identical to UP t=1 (bit for bit) | | | | | |
| UPDIAG fused-hc off | 0.317 (index 127) | 0.0305 | 0.164 | 126/128 (flips at 68, 83) | 4.3e-3 / 4.9e-2 | SUSPECT |
| UPDIAG mid-chain off | identical to UP (bit for bit) | | | | | |
| UPDIAG both off | identical to fused-hc off | | | | | |
| UP on the R0D pack (MTP / DFlash2 drafter, t=1 and t=8) | identical to UP | | | | | |

At generated index 20 the control's own distribution is a three-way near-tie: 3425 (−1.276), 1892 (−1.404), 369 (−1.491), spread 0.21 nats. Every run breaks it differently:

| Run | Token at index 20 |
|---|---|
| Control A, generate, `--spec 2` (Campaign O) | 369 |
| Control A, teacher-forced argmax | 3425 |
| UP, `--serve --spec 0` | 1892 |
| UP, teacher-forced argmax | 1892 |
| UP, generate `--spec 2` (Campaign O and Q, identical) | 3425 |

* The control engine disagrees with itself (its speculative output at 20, 67 and 68 is not its own teacher-forced argmax), so the divergence is not specific to the upstream engine.
* Within UP, speculation on versus off diverges at index 20 with the same weights: verify-window shape changes the arithmetic enough to break the tie differently. All UP speculative runs (MTP, DFlash2, R0 or R0D pack) produce the identical 256 tokens; the UPDIAG binary with the switch unset equals UP.
* The fused hyper-connection read contributes (turning it off moves UP's index-20 distribution towards the control's and removes that flip) but is not required for divergence (other flips remain). The mid-chain switch changes nothing in teacher-forced scoring: that path is not exercised by `--serve` scoring, so this cell does not test the decode-only `k_mid` kernel.
* Size: mean |ΔNLL| 0.03 nats, KL 4.5e-3, 126/128 top-1 agreement; above the tool's 0.05-nat noise line at the maximum, far below its 1.0-nat corruption line. Classified as **numerical near-tie sensitivity**; no state corruption observed. Task-level quality is still unmeasured.

## 3. Speculation, measured on the upstream engine (server mode, q-03, 8K)
Scenario `seq-short-then-long` (two short prompts and an 8K coding prompt, 256 max tokens, fresh server per arm, prompt lookup on); every arm's output equals the `--spec 0` reference (`status: pass`, 0 mismatches).

| Arm | Windows | Committed | Verify + draft ms | Committed tokens per GPU ms | vs spec 0 |
|---|---:|---:|---:|---:|---:|
| `--spec 0` | 913 | 913 | 3,046.9 | 0.300 | 1.00x |
| `--spec 2` | 369 | 914 | 1,674.7 | 0.546 | 1.82x |
| `--spec 4` | 299 | 916 | 1,632.9 | 0.561 | 1.87x |
| `--spec 8` | 283 | 925 | 1,576.4 | 0.587 | 1.96x |

Verify cost by width (median): 1: 3.10–3.18 ms; 2: 3.41–3.52; 3: 3.75–3.86; 4: 4.18–4.44; 5: 5.07–5.21; 6: 5.43–5.55; 8: 6.19 ms. MTP drafting: 0.54 ms per window at depth 2, 1.02–1.60 ms at depths 4 to 8.

Per request (server log): short prompts 300 t/s at spec 0 and 395–453 t/s with speculation; the 8K request 299 t/s at spec 0 and 703–864 t/s with speculation at 98–100% acceptance and 3.6–6.4 tokens per window. **The 8K request is copy-heavy** (its continuation is largely recoverable from the prompt), so those numbers are workload-specific and are not a general coding rate.

## 4. DFlash2 (q-02): no usable result yet
| Arm (generate, 8K coding, 256 tokens, R0D pack) | Rounds | Drafts accepted | Tokens per round | Decode tok/s | Card peak MiB |
|---|---:|---|---:|---:|---:|
| UP `--spec 2 --drafter mtp` (R0D) | 143 | 114/146 (0.781) | 1.80 | 376.8 | 21,708 |
| UP `--spec 2 --drafter mtp` (R0, control pack) | 143 | 114/146 | 1.80 | 375.8 | 21,708 |
| UP `--spec 8 --drafter dflash2` ("BF16" arm) | 231 | 25/1,440 (0.017) | 1.11 | 179.4 | 22,482 |
| UP `--spec 8 --drafter dflash2 --dflash2-weights nvfp4` | 231 | 25/1,440 (0.017) | 1.11 | 179.5 | 22,482 |

* **Both DFlash2 arms ran NVFP4 projections.** The arm without `--dflash2-weights` also logged `dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)` and produced identical counters, contradicting `docs/DFLASH2_INTEGRATION.md` ("default bf16"). There is no BF16 DFlash2 measurement.
* **DFlash2 acceptance is 1.7%**, so it halves decode against MTP on this prompt. That level points to an integration or pack problem (feature extraction, target-layer selection, normalization, the R0D drafter section, or the rounding), not a tuning question; it needs CPU-side investigation before further DFlash2 GPU time.
* Adding the DFlash2 section to the pack leaves the target untouched in practice: R0D with MTP equals R0 with MTP in output (256/256) and counters.
* Memory: the NVFP4 DFlash2 configuration peaks 774 MiB above MTP on the card.

## 5. Multi-sequence state and cache (q-04)
`six-sessions` and `ple-reused-slot` (PR 1349: a slot reused by a batched prefill after a solo decode) both **pass** against a fresh-server-per-request reference (text, completion count, finish reason; the server returns no token ids). Workload identity valid. Under six concurrent sessions the server ran almost entirely width-1 windows (185 of 190), so this cell checks isolation, not speculative throughput.

## 6. What this changes
1. Token-20 is closed as a correctness question at the numerical level; the next question is task-level quality, not a kernel bug hunt.
2. Speculation is worth 1.8–2.0x committed tokens per GPU ms in upstream server mode on this mixed workload; deeper MTP (4, 8) adds only 3–8% over depth 2. Width cost is shallow up to 4 (+37% over width 1) and doubles by 8.
3. DFlash2 is blocked on its 1.7% acceptance and the missing BF16 arm; fix the integration on the CPU side first.
4. A non-copy-heavy long-context speculation workload is still missing.

## Correction (FIREBREAK, from source; see docs/FIREBREAK_DFLASH2_RECOVERY.md)
Section 4 is superseded in two points. (1) The Campaign Q DFlash2 arms **never drafted with DFlash2**: `basalt generate`'s speculation loop is MTP-only and fills the block-drafter slots with token 0, so the 25 accepted proposals were prompt lookup's (0 of 1,386 non-lookup proposals accepted). The 1.7% is therefore not a DFlash2 acceptance rate, and no conclusion about the drafter, the pack or feature extraction follows from it. (2) The "BF16" arm ran NVFP4 because the engine default of `--dflash2-weights` is `nvfp4` (`options.hpp:87`, upstream `a904ebd2`), not `bf16` as docs/DFLASH2_INTEGRATION.md stated, and that cell passed no flag. The R0D drafter section is byte-equal to the pinned checkpoint (81/81 tensors).
