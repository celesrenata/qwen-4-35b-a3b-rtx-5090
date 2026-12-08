# AFTERBURNER: R0-MODERN pack (2026-12-08)

## Decision
BUILD_MODERN_PACK was yes (attribution.md). Per the parent's instruction (reuse before building) no converter was run. The community pack was used as the R0-MODERN candidate and evaluated.

## Pack identity (R0M-KV)
- File `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`, 34,384,262,390 B, SHA-256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c`, HF `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` @ `3d7ac37200e3fd38219cca163f1fd4c3261b807d`.
- Routed experts, `experts.layout` and `mtp/experts` section hashes are byte-identical to R0 (6dd4272a...), recomputed from bytes in packs.md. Its meta records the converter recipe (`--ple-q iq4_nl`, `--dense-i8 only --splice`, `--head-i8 --hc-fp8 --drafter --splice`, `--one-copy --splice`), the same RadixArk source shard fingerprints as R0, and "codes and scales unchanged".
- Non-expert sections differ from R0: dense_i8 (270 tensors, int8 + fp32 row scale), head_i8, hc_fp8 (replaces hc8), IQ4_NL PLE (R0: Q8_0), updated tokenizer, MTP with draft_vocab, dflash2, vision mmproj.
- R0 (6dd4272a...) and R0D (7782d445...) were only read.
- No new pack was built. Per-representation variants (dense_i8 only, +hc_fp8, ...) were not built: the candidate passed fidelity and speed, and attribution of speed was already done in attribution.md (dense_i8 about 85% of the gap).

## Fidelity vs R0 (FOXFIRE engine `...up07-r0d-cuda135-0.7.0`, INT8 KV, same token ids to every pack)
Teacher-forced: 6 streams x 2,046 scored positions = 12,276 (3 prose from repo docs, 3 Python from repo tools). KLD is computed on the top-256 logprobs both runs report, renormalised on the shared set (mean covered mass is about 0.98).

| Candidate vs R0 | mean NLL R0 -> cand | dNLL | KLD (top-256) | top-1 disagree | max abs dNLL | greedy gens identical (14) |
|---|---|---|---|---|---|---|
| R0 again (determinism) | 1.6701 -> 1.6701 | 0 | 0 | 0% | 0 | 14/14 |
| **R0M-KV** | 1.6701 -> 1.6729 | +0.0028 | 0.0315 | 8.0% | 3.37 | 11/14 |
| Upstream official U (GPTQ experts, not RadixArk; context only) | 1.6701 -> 1.6745 | +0.0044 | 0.0504 | 9.6% | 6.79 | 7/14 |

Per stream KLD for R0M-KV: prose 0.044 / 0.043 / 0.034, code 0.024 / 0.017 / 0.027.

Task checks (greedy, thinking off, Qwen4 encoder prompts):
| Check | R0 | R0M-KV | U |
|---|---|---|---|
| Retrieval, 3 passkeys at 8K and 16K tokens | 6/6 | 6/6 | 6/6 |
| Tool calls (6 prompts, 3 tools, name and argument present) | 6/6 | 6/6 | 5/6 |
| Coding (6 functions, executed against asserts) | 6/6 | 6/6 | 6/6 |

Reading: R0 is deterministic run to run, so the differences are real. R0M-KV moves mean NLL by +0.0028 nats (0.17%) and picks a different top-1 token at 8% of positions, mostly near ties. A max single-position dNLL of 3.37 occurs, so a tail of positions shifts a lot. The sample is small (6 streams, 6+6+2 task prompts), and the 11/14 generation match means outputs do differ on longer greedy runs. The result does not show degradation on the task checks. This is an aggregate over dense_i8, head_i8, hc_fp8, PLE and tokenizer changes. It is not attributed per representation.

TENSORFIRE harness: not used. It attributes activation vs arithmetic error in the routed-expert (FP4 MMQ) path. R0M-KV's experts are byte-identical to R0, so there is no expert-side representation change to attribute. The remaining error sources (dense_i8 weights, hc_fp8, IQ4_NL PLE) were not separated; doing so needs variants built with the converter.

## Prefill, matched settings
RTX 5090 at 400 W (original 575 W), `basalt-bench --seed 1 -r 2 -p 16384,32768,65536`, `--max-context 262144 --max-running 1 --ple-io ram --expert-profile qwen4exp-40x256 --prefill 16384`, 1 session, all experts resident (free VRAM at engine start 9.3 to 10.2 GiB), reused_tokens 0 in every row. Numbers are engine tok/s; cold is repetition 1, warm is repetition 2. Matched upstream reference = Upstream engine 0.6.2 + upstream official pack (config D), same window.

INT8 KV:
| Config | 16K cold | 16K warm | 32K cold | 32K warm | 64K cold | 64K warm |
|---|---|---|---|---|---|---|
| D Upstream + U (reference) | 32,069 | 30,598 | 29,779 | 29,806 | 28,839 | 28,776 |
| F Upstream + R0M-KV | 31,946 | 30,375 | 29,620 | 29,594 | 28,751 | 28,640 |
| **E FOXFIRE + R0M-KV** | 32,131 | 30,486 | 29,647 | 29,700 | 28,789 | 28,751 |
| A FOXFIRE + R0 | 20,019 | 19,323 | 19,262 | 19,195 | 18,941 | 18,872 |

**E as % of D: 100.2 / 99.6 (16K cold/warm), 99.6 / 99.6 (32K), 99.8 / 99.9 (64K).** A as % of D at 32K warm: 64.4%. Against the published 31,173 (32K) and 32,715 (16K) at 400 W: E reaches 95.3% and 98.2% (cold 16K). Wall tok/s (end-to-end) is 0.5 to 1% lower for all rows, see `bench/*/bench.json`.

NVFP4 KV (same window): D 32K warm 20,945, E 32K warm 20,971 (100.1% of D at NVFP4; the same fixed attention cost applies to both). E NVFP4 is 70.6% of E INT8 at 32K, the remaining target for the concurrent-agent objective (`prompt_attn_kernel<5>`, per attribution.md).

Milestone 3 (>= 90% of matched upstream prefill, with acceptable fidelity on these checks): met on INT8 KV at 16K, 32K and 64K. Not met with NVFP4 KV relative to upstream INT8 (about 70%).

## Not done / caveats
- No variants were built, so per-representation contributions to KLD are unmeasured. The prior speed attribution stands.
- The fidelity sample is small and uses repo text, not the recovered corpus or the BREAKOUT/Stage 1 cells (those need their own frozen harness).
- Prefill numbers use bench synthetic prompts at matched settings, as in session 1 and 2, not the concurrent-agent workload.
- Draft/MTP, vision and dflash2 sections of R0M-KV were not exercised (spec-decode ran with the engine's MTP default in eval generation).

## Window and safety record
- Window 1 03:00:49 to 03:05:03 (fidelity first attempt, which only scored one stream because the score file was truncated by my unlink; discarded; the benchmark rows are from this window). Window 2 03:16:14 to 03:19:55 (all fidelity data). Gap 11 min, each under 5 min.
- /run/qwen4-window held only an empty `lock`; no experimental process on the GPU besides Inkling.
- Deadman: transient timers `ab3-deadman` (48 min) and `ab3-deadman2` (40 min) running `restore.sh` (restores power limit, `reset-failed`, then start); both stopped after the restore. Power limit 575 W -> 400 W -> 575 W (verified). Inkling restored each time: `systemctl reset-failed inkling2-rtx` then active, NRestarts 0, `/v1/models` on 127.0.0.1:18081 lists `inkling-2-mini`, same engine store paths (`xh8ln1xd...` serve, `fpz3hc9z...` ratfire-pool). The unit's ExecStart identity hash `d1d79869788401f4` still cannot be reproduced (its derivation is not recorded), so identity is checked by paths and arguments. No persistent NixOS or driver changes. Free VRAM >= 9 GiB at every engine start.

## Evidence
`results/afterburner/modern-pack/`: `bench/*/bench.json`, `eval/compare_R0_vs_*.json`, `eval/results_*.json`, `eval/prompts.json`, `scripts/`, `eval/timeline.log`, `trace-manifest.sha256.txt` (SHA-256 of the session 2 Nsight traces and the S3 score TSVs; raw files stay on esnixi in `/var/lib/foxfire/afterburner-s2` and `afterburner-s3`). Working copies on esnixi: `/var/lib/foxfire/afterburner-s3/`.
