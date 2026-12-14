# OPERATION PHOENIX: final report

Date 2026-12-13. Governing directive: PRESERVE THE MONSTER. Tranches: I (`FINAL_REPORT.md`), II (`TRANCHE2_REPORT.md`), III (this report, `TRANCHE3_DIRECTIVE.md`). Every earlier result and qualification verdict stands.

## Final configuration (unchanged)
- **Default: `crown-rc2-pf8192`**: rc2 engine `x0rs6pki…` (`54917840…`), R0M-KV (`713ac2fb…`), 149,504 x 6, NVFP4 KV, DFlash2, `--prefill 8192`, PROMPT_WHOLE. 147/185 validated in every matched run, 1,582.6 tasks/GPU-h, single stream 703.5 tok/s.
- **Profile H `crown-rc2-hc16x256k`: qualified and selectable, not default** (16 x 262,144 = 4,194,304 logical tokens, FP32 indexer, all 10,240 experts resident; 147 x 3; corpus productivity 0.834 x the default).
- OmniRoute advertises 148,992 tokens for `vllm/qwen4-35b-a3b` and `vllm/inkling-2-mini`, with 6 concurrent requests (validated in tranche II). Profile H is not advertised.
- Nothing was installed in tranche III. The production service is running the rc2 engine on R0M-KV.

## Tranche III results
| item | result |
|---|---|
| §1 NVFP4 attention (`631600e40`) | **Root cause found**, by capturing real decode inputs (including calls inside CUDA graphs) and comparing against an FP64 reference: q rounded to FP16 before K.q is the first and largest error. Probabilities rounded to FP16 before P.V are second. NVFP4 decode, accumulators, softmax, merge and the inverse rotation are exact or FP32. **Fixed** with q and P high/low FP16 splits: 7.7e-5 → 3.6e-7 relative error, FP32 level (scalar kernel: 2.0e-7). No measurable decode cost. `ATTENTION_PRECISION.md` |
| §2 PR #2606 | Applies cleanly, with the correction ported onto it. Its kernel speedup does not show end to end (single 734 vs 753, aggregate within spread), so it cannot pay for anything. Not taken further. |
| §2 PR #2605 | Reviewed, not run. It moves NVFP4 prompt attention to BF16 rows: about 1e-3 against FP64 in its own parity test, versus 2e-6 before. This goes against the precision goal, and its workspace saving comes from that same numerics change. |
| §3 Profile H loans | Allocation inventory built: 2.02 GiB of buffers at chunk 8192, of which 459 MiB is the expert ring (unused when nothing is lent). Loans **eliminated at chunk 4096**: own buffers, no expert-sized copies. But the free memory falls as sessions fill, so in the corpus every read still lent, and the 4096 chunk changes the prompt numerics (142 vs 147 validated). At 8192 the buffers need 1.66 GiB even with a minimal ring, against about 1.1 GiB available. **Stopped as falsified**: the loan cannot be removed without changing behaviour on this card. H unchanged. `CAPACITY_PROFILE.md` |
| §4 Upstream port | Not started. Entry rule (> 1.02 x, ≥ 146 validated in every run) is met by no candidate: U+W+a (scalar kernel) 1.011 x with 147; U+W+f (corrected tensor cores) 1.005 to 1.009 x with 145 (×2). |
| §5 | Closed experiments stay closed. QSA restoration artifacts are kept. |
| §6 Layer 5 | Real filesystem confinement added. Model commands run under bubblewrap with a read-only /nix/store, only the task directory writable, and no network, verified by probes. The harness runs as `nobody` from `/var/lib/l5eval`. `run.py` refuses the final split without verified confinement. 25 self-tests pass as `nobody` under bubblewrap. The final split stays frozen and unused, since no candidate reached final qualification. `LAYER5_SUITE.md` |
| §8 | No deletions; Windows VM untouched. Sanitized upstream report drafted, not published: `UPSTREAM_REPORT_631600e40.md`. |

## What PHOENIX established
- RC2 on R0M-KV stays the best default on this card. Every alternative tried either lost validated tasks or lost speed: K8V5, FP8 indexer, QSA Q8_0 restoration, upstream main with or without the attention fixes, and H's chunk and loan variants.
- The upstream accuracy loss is a precision defect in one kernel. Its fix is cheap and FP32-exact. Upstream has no other measured headroom over RC2 on this workload (1 % at best).
- At FP32-level accuracy, validated task sets still move by a few tasks between arithmetic orderings (147 vs 145, not significant). RC2's 147 reflects its exact bits. Future candidates should be judged with that floor in mind and not be tuned against it.
- Profile H's prompt cost comes from 16 resident sessions on a 32 GB card. Recovering it needs a prompt-path rewrite that splits the QSA half of each chunk into row blocks; this is exact in principle and was not attempted.

## GPU time
Tranche III used 0.93 GPU-h of the 5.5 authorized: attention captures 0.16, profile H 0.44, upstream candidates and screens 0.33. It stopped early on falsified hypotheses, as section 7 asks.

## Kept for future work (not installed)
| engine attr (branch `phoenix2`) | what |
|---|---|
| `basalt-phx-main-wf` | main + W + attention correction (`BASALT_PHX_ATTN_FIX=3`) |
| `basalt-phx-main-wdf` | the same plus the capture hook |
| `basalt-phx-main-wa` | main + W with the scalar kernel |
| `basalt-phx-main-wp`, `basalt-phx-main-wpf` | main + W + PR #2606, without and with the correction |
| `basalt-phx-hown` | rc2 + inventory log + own-buffer knobs, off by default |
| `basalt-phx-qsar` | rc2 + mixed QSA dense forms |

Tools are in `tools/phoenix/`: `attn_analyze.py`, `attn_summary.py`, `qsa_ab_client.py`, `import_engine.sh` and the gpuq job scripts.
