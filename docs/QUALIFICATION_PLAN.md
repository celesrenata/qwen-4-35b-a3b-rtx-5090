# Qualification plan

Nothing here has been run on a GPU. Gates are ordered so that every CPU-only and non-disruptive gate runs before the first production-impacting action. Tags: **[V]** verified, **[C]** calculated, **[H]** hypothesis, **[U]** unknown.

## Baseline to beat (Inkling, December 1 production benchmark)

Source: `inkling-2-mini-rtx-5090/docs/handoff-2026-12-01-prod-bench.md` and `results/prod-bench-20261201/REPORT.md`. [V: read; not re-measured]

| Metric | Inkling value | Conditions and caveats |
|---|---:|---|
| Single-stream coding decode | 412 tok/s | `1000 / median TPOT`, 16 Ki context, drafting on. End to end 350 tok/s |
| Single-stream struct / prose / toolloop decode | 421 / 445 / 377 tok/s | same |
| Six-stream coding, aggregate | 629 tok/s | per stream 167. Struct 254, prose 556, toolloop 478 aggregate |
| Six-stream heterogeneous, aggregate | 494 tok/s | |
| Cold prefill, 39K prompt | 12,123 tok/s | load tool; 9.9K prompt 19.2K tok/s |
| Tool calls | 125/145 (86.2%) | qualification split, seed 2000, profile `full3` |
| Code editing | 29/30 | same |
| Needle, **combined** 32K + 128K | 25/30 | **32K 17/18 and 128K 8/12.** The 128K subset is 66.7%. Never quote 25/30 as a 128K result. The report notes an earlier 27/30 overall, one seed, inconclusive |
| Shared KV pool | 1,081,296 positions | sized from free VRAM at start; not a constant |
| Drafting (DSpark) | acceptance 0.60–0.77, committed 2.2–4.6 per window | Inkling-specific counters |

Caveats carried from the Inkling report: 3 to 4 turns per load cell, 4 or 18 samples per cell, so p95 is weak; no text-identity check; no concurrency above 6; nothing beyond 128K; one seed. The Qwen4 comparison inherits all of these unless the plan below changes them.

## Metric definitions (fixed before any run)

| Term | Definition |
|---|---|
| Raw decode tok/s | `1000 / median TPOT` in ms, counting **committed** tokens in the stream. Always stated with concurrency and context |
| End-to-end tok/s | completion tokens divided by request wall time including queue and prefill |
| Reasoning tokens | tokens inside the thinking span, parsed by the `qwen4` reasoning dialect. Reported separately |
| Visible completion tokens | tokens after the thinking span (including tool-call text) |
| Committed speculative tokens | tokens that survive verification, including the bonus token. Reported as tokens per verify step (accept length), not as an acceptance rate alone |
| Acceptance rate | drafted tokens accepted over drafted tokens offered. Inkling's DSpark offers blocks; Qwen4's MTP drafts a chain of `num_speculative_tokens`. The two rates are **not comparable**; compare committed tokens per step and end-to-end speed |
| Validated tasks per GPU-hour | tasks whose validator passes, over GPU wall-clock hours of the window including prefill, queueing and retries. Same validators, same task set, same wall-clock accounting for both models |

## Profiles

- **Deterministic (engine comparison).** T=0 (top_k=1), fixed seed, fixed `reasoning_effort`, fixed `max_tokens`, same prompts, same token budget. Used for Inkling-vs-Qwen4 **engine** comparisons and for every optimization A/B. Because the two models tokenize differently, compare **requests and wall time** or normalize per task, not per token count.
- **Recommended sampling (capability comparison).** Qwen4 thinking: T=1.0, top_p=0.95, top_k=20, min_p=0, presence_penalty=0. Non-thinking: T=0.7, top_p=0.8, top_k=20, presence_penalty=1.5 [V: model card]. Inkling at its own recommended sampling. Multiple seeds (at least three; one is not enough, per the Inkling report).
- Never compare a deterministic run on one model with a sampled run on the other.

## Harness corrections required before reuse [V from grep of `tools/`]

| Assumption in the Inkling harness | Qwen4 correction |
|---|---|
| `tokenizer` appears 733 times, `/tokenize` 46: token counts come from Inkling's tokenizer | Use Qwen4's (tiktoken-based, vocab 248,320; HF dir ships `tokenizer-compat/`). Count prompts with the model's own tokenizer, not a stand-in. Token budgets in prompts (16 Ki, 32K, 128K) must be re-derived |
| `262144` and `1048576` as limits | Qwen4 native context is 1,048,576; our per-sequence cap is 262,144 by design. Needle at 262K is a new cell |
| `reasoning_effort` 180×, `enable_thinking` 146×, `chat_template_kwargs` 46× | Qwen4 levels `xhigh | high | low | off` (default `high`, `none` in vLLM; the model card says `off`). `enable_thinking=False` equals `off`. `preserve_thinking` is on by default. Map explicitly per profile and log the value |
| `dspark`, `drafts_offered/accepted`, `accept_hist`, `draft_snapshot` | MTP counters from the Basalt engine for Qwen4; verify that the same log fields exist, otherwise parse a new log. The December 1 report notes `spec-yield.py` crashed on short `W` lines |
| Model alias `inkling-2-mini`, port 18081 | Alias `qwen4-35b-a3b`, port 18082 |
| Tool-call dialect | Qwen4 `qwen4` tool parser; the Basalt serve layer implements the chat dialect (PR #1242). Re-validate with the 145-case tool set against the reference (vLLM/SGLang parser) |
| EOS handling | Stop on both 248046 and 248044 [V: `generation_config.json`]; `config.json` lists only 248044 |

## Gates

Each gate lists what passes it and what a failure means. A gate is closed only with the evidence file path recorded in EXECUTION_LEDGER.md.

**Q0. CPU-only, now.** Pinned build inputs exist and hash-match; converter unit tests pass with PR #1257; the converter reads the RadixArk checkpoint, `--dry-run` or a full conversion produces a pack whose section table is recorded. *Fail:* the converter refuses an NVFP4 tensor name, or the PLE layer id; fix upstream or patch.

**Q1. Tokenizer and dialect parity (CPU).** For a corpus of at least 200 conversations (system, multi-turn, tool call, tool result, thinking on/off, each effort level, images absent), Basalt's rendered prompt token ids equal the reference `encoding_qwen4.py` + `tokenization_qwen4.py` ids exactly. Streaming parse of reasoning and tool calls equals the reference parser's output on recorded model outputs. *Fail:* any single id difference is a bug.

**Q2. Load, memory, PLE I/O (first GPU window).** Engine loads RadixArk text-only. Record: VRAM after weights, after graphs, after pool; planner (`basalt-plan`) prediction against measured; pool positions achieved; PLE `ram` versus `Direct` I/O (resident VRAM cost of mapping, per-token gather p50/p99, decode tok/s under each). Constraint: host RAM on `esnixi` has 44 GiB available while Inkling runs (125 GiB total) [M]; with Inkling stopped, more. *Pass:* a pool of at least 1,081,296 positions with six slots, or a documented smaller figure with its cause.

**Q3. KV representation fidelity.** Compare, on at least 20 long prompts (8K to 128K) plus the needle set: BF16 KV, Basalt INT8, Basalt NVFP4 (rotated), and (if built) the Inkling un-rotated NVFP4 writer, against the official reference with native NVFP4 KV. Metrics: logit KLD (mean, p99), top-1 agreement, needle accuracy. Read the vLLM/SGLang NVFP4 KV quantizer first to learn what the trained representation is (rotation, scale rounding, tensor scale). *Pass:* mean KLD no worse than 0.02 above the reference's own quantization noise, needle within 1 of BF16 per 12. Thresholds are proposals [H], to be set from the first data, then frozen.

**Q4. Kernel exactness.** Every replacement kernel is compared with the generic path on real activations captured from the model: bit-exact where the math allows, otherwise max abs error and KLD stated and bounded before the kernel is enabled.

**Q5. Quantization ablations.** `lm_head` FP8/NVFP4, dense MXFP8, embedding on host: top-1 agreement, KLD on 1M tokens of mixed text, then the task suites (Q9). One change at a time against the pinned baseline pack.

**Q6. MTP exactness.** At T=0, MTP-on output equals MTP-off output token for token over at least 100 prompts, including forced-rejection stress (draft wrong at every position, GDN and indexer state restored). *Fail:* any divergence is a state-restore bug.

**Q7. Concurrency.** Six slots: isolation (no cross-slot output change under load), batch invariance at T=0 (same request alone and in a batch gives the same text, or differences are explained by documented floating-point order), aggregate and per-stream throughput, pool exhaustion behavior, queue fairness.

**Q8. Checkpoints and prefix reuse.** Slot parking and recurrent-state restore give identical continuations versus a cold prefill, across GDN, QSA and PLE history.

**Q9. Task suites.** Same as Inkling's: tool call (145), code edit (30), needle at 32K and 128K (and 262K new), struct JSON, plus the agentic harness. Report each subset separately, with seeds. Qwen4 reasoning on: record reasoning tokens per task.

**Q10. Soak and recovery.** Six hours of mixed load with the rollback drills (kill the engine, fill the pool, exhaust host RAM, drop SSH) each ending with Inkling healthy.

**DA. Deployment authorization.** All gates closed, `docs/DEPLOYMENT_AND_ROLLBACK.md` drill record complete, and an explicit instruction from the owner. The agent never self-authorizes.

## What can run before any production-impacting step

Q0 and Q1 are CPU-only on `stabulous`. Q3's reference study (reading vLLM/SGLang source) is reading only. Pack conversion (Q0) is running on `stabulous` and does not touch `esnixi`.
