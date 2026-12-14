# CROWN FEAT-002 Tier 0 and dry run (esnixi, 2026-12-11)

Engine `basalt-crown-acc`: `/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2`, `bin/basalt` sha256 `b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1`
(arm F + lv01 + lv05up + `patches/crown/acc/0001`; Basalt commit 36b9b9fa4, flake commit a17d227 on branch crown-acc). Every job checks `bin/basalt` and the pack
against these hashes before it runs. All jobs are `basalt-bench --quality` smoke slices (21 conversations, 13,288 assistant rows, `--kv nvfp4 --spec 0 --max-context 5120`).

## Packs (never modified; sha256 files beside them)
| pack | sha256 | how |
|---|---|---|
| `crown-acc/R0-rebuild.basalt` | `ae9c41c0ca2becabfde8797cb202429f3671720eac575ed89f0b5c9a29cd48f9` | `convert.py --checkpoint R0-HF --no-vision --workers 20` (R0-HF = `RadixArk/Qwen4-35B-A3B-NVFP4@7d83fac3`, 11 shards, every sha256 equal to the Hugging Face LFS oid, at `/var/lib/foxfire/crown/src/R0-HF`). Sections `dense`, `dense.index`, `experts`, `experts.layout`, `gguf`, `mtp/*`, `hc8` are byte-identical to R0-Basalt (`6dd4272a`, `qwen4-radixark-nvfp4-text.basalt`); the tokenizer files and `meta` differ (newer converter). |
| `crown-acc/R0-restore-smoke.basalt` | `9e14132bbb1f28c92b976629e487a4ed94c6b1fb1dce58b37773b428f14a38f8` | `--splice R0-rebuild --restore tools/crown/specs/restore_t0_smoke.json`: GDN layers 0-9 and `ffn_down_shexp` layers 0-9 rounded again Q6_K -> Q8_0 from R0-HF's BF16 (34 tensors; every other tensor's bytes unchanged, every other section equal); the HC matrices were checked equal to R0-HF's BF16 (196 tensors recorded in `meta.restored`) |

## gpuq jobs (state and verdict read from `/var/lib/foxfire/gpuq/jobs/ID/{state,verdict}`)
| job id | what | state | verdict |
|---|---|---|---|
| 20261211-043940-crown-acc-t0-j1 | crown-acc, default flags, kaushik R0M-KV pack | succeeded | pass |
| 20261211-045148-crown-acc-t0-r0-default | R0-rebuild, default (HC8) | succeeded | pass |
| 20261211-045148-crown-acc-t0-restore-default | R0-restore-smoke, default (HC8) | succeeded | pass |
| 20261211-045148-crown-acc-t0-r0-hc-bf16 | R0-rebuild, `--exp hc_bf16=1` | unsuccessful | fail (grader defect, below) |
| 20261211-045148-crown-acc-t0-restore-hc-bf16 | R0-restore-smoke, `--exp hc_bf16=1` | unsuccessful | fail (same defect) |
| 20261211-045603-crown-acc-t0b-r0-hc-bf16 | rerun, corrected grader | succeeded | pass |
| 20261211-045603-crown-acc-t0b-restore-hc-bf16 | rerun, corrected grader | succeeded | pass |

The two failures came from the generator's `forbid_log` pattern "hyper-connection read runs as staged". That engine line is a start-up self-check of the fused kernel and is printed
with `hc_bf16=1` too, so it says nothing about the path in use. The engine's own evidence that the gate engaged is `mid_chain: device not covered ... the unfused kernels run`
(`hc_fused_supported()` is false) together with the absence of `basalt hc8: N hyper-connection matrices held only as 8-bit copies`. `tools/crown/specs/tier0_acc_j2.json` now
expects the first and forbids the second.

## Results (smoke slice, `tier1_report.py --smoke --baseline r0-default`, 2000 bootstrap resamples)
| candidate | KLD | dKLD vs r0-default [95% CI] | top-1 % | decode tok/s (median of the engine's per-request lines) |
|---|---:|---|---:|---:|
| r0-default (HC8) | 0.066839 ± 0.013144 | | 94.0698 | 286.7 |
| r0-hc-bf16 | 0.065735 ± 0.013092 | -0.001104 [-0.004553, +0.002045] | 93.9419 | 206.2 |
| restore-default (GDN and shared-expert down, layers 0-9, Q8_0) | 0.066391 ± 0.012986 | -0.000448 [-0.003182, +0.002258] | 94.2580 | 278.8 |
| restore-hc-bf16 | 0.064131 ± 0.012129 | -0.002708 [-0.006911, +0.000340] | 94.1827 | 206.4 |

All logits are finite. The 21-conversation slice cannot separate these candidates (every interval contains 0); Tier 1 uses more conversations. The BF16 HC path decodes about 28 %
slower than the HC8 fused read (206 against 287 tok/s median).

Regression check: job 20261211-043940 (crown-acc, default flags, kaushik pack) against the historical c072w run of the same pack on the same 21 conversations
(`/var/lib/foxfire/aftershock/qref/cw-fp32`, gpuq 20261209-215125-qref): paired KLD, top-1 and dNLL differences exactly 0, rows identical.

## Report dry run (baseline reproduction)
`tier1_report.py` on the qref baseline (410 conversations, 201,448 rows): KLD 0.084618 ± 0.004238 and top-1 92.9828 ± 0.2745, against the engine's own 0.084618 ± 0.004313 and 92.9828
(the standard error differs only through the bootstrap's random generator). The smoke slice of the same rows: 21 conversations, KLD 0.066285 ± 0.013236. The qref hk-fp8 run against
cw-fp32 gives paired differences of 0 (the byte-identical row files NUMERICAL_REFERENCE.md reports). A tampered rows file fails the cross-check; a job whose verdict is not `pass` is excluded.
