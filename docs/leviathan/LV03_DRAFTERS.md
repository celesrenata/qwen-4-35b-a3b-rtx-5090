# LV-03: new speculative drafters

Status: identity, compatibility verdict and training estimate done (CPU and API work). No GPU job was run for LV-03, because no checkpoint is loadable (see verdict). Date of resolution: 2026-12-10.

## Identity and compatibility

Resolved with `tools/leviathan/lv03_resolve.py` (output `docs/leviathan/lv03_identity.json`). Downloaded files and their SHA-256 are in `lv03_identity.json` and in `SHA256SUMS` next to the copies.

| Repo | Full revision | License | Last modified | Weights |
|---|---|---|---|---|
| `dymoo/Qwen4-35B-A3B-DFlash2` | `efcd0b7cc252aabdff05ec6b24e0f6063ad0cd24` | apache-2.0 | 2026-12-05T20:01Z | **none** (files: `.gitattributes`, `LICENSE`, `README.md`) |
| `dymoo/Qwen4-35B-A3B-DFly2` | `1d94790e0329c70d95d4a75a367f4b1cc097f6f3` | apache-2.0 | 2026-12-05T18:10Z | `model.safetensors` BF16 (sha256 `9212efc0ff9146a3c1f9e3afad45d31fcc048c14983ca367b68f7b670fde9470`), BF16 and Q8_0 GGUF |
| RadixArk `Qwen4-35B-A3B-Dflash2` (in our pack) | `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` | n/a | n/a | 81 tensors, 395,158,784 params (docs/DFLASH2_INTEGRATION.md) |

Collection `dymoo/qwen4-35b-a3b-open-speculative-and-quantization-suite` (lastUpdated 2026-12-05T10:46Z) has six members: DFly2, DFlash2, Sensitivity, GGUF, Pi-Hermes-Concise-LoRA, ROCmFPx. Only DFly2 is a drafter with weights. The others are quantizations, sensitivity data and a LoRA (member list and file names in `lv03_identity.json`, `other_members`).

DFlash2 README (rev above): "In Training", "Proof Gate checkpoint ETA ~6-8 hours" as of 2026-12-05. On 2026-12-10 the repo still has no weight files. Objective per README: on-policy block-diffusion drafting, mix 75% thinking / 25% non-thinking, milestones 35M (proof gate), 100M, 250M, 500-800M tokens. DFly2 objective (eval_report.json): checkpoint_step 550, 9,011,200 tokens trained; greedy verification against live target logits on gfx1151 hardware with a Q4_K_M GGUF target.

### Field-by-field table

Sources: DFly2 `config.json` (sha256 `a65cd129...94b2e6`) and its safetensors header; dymoo DFlash2 README (planned values only); our drafter from `docs/DFLASH2_INTEGRATION.md` and `tools/convert/dflash2_attach.py` (Basalt lv03 worktree, HEAD `fe4286db`, `dflash2_record` lines ~120-165 and `wanted()` lines 57-68).

| Field | Our RadixArk DFlash2 | dymoo DFlash2 (planned, no weights) | dymoo DFly2 (weights exist) |
|---|---|---|---|
| Config class check | `architectures == ["DFlash2DraftModel"]` required (attach.py) | `DFlash2DraftModel` | `Qwen4DFly2DraftModel`, `model_type dfly2`: **rejected by attach.py** |
| Hidden-state tap | target layers 19,23,27,31,35 via `dflash_config.target_layer_ids` | 1,10,19,28,38 | none: reads target post-RoPE QSA K/V (`kv_sharing_mode direct_post_rope_qsa_kv`, layers 15,23,31,39) |
| `fc.weight` | [2048, 10240] | 5 taps -> [2048, 10240] | absent (has `mtp_fusion.eh_proj.weight`) |
| Layers / hidden / inter | 5 / 2048 / 6144 | 5 / 2048 / 6144 | 4 / 2048 / 6144 |
| Heads / KV heads / head_dim | per config (16/4/128 per README) | 16 / 4 / 128 | 16 / 2 / 256 |
| Partial rotary | none stated in attach.py | n/a | 0.25 |
| Sliding window | 2048 ring (`window`) | 2048 | none (attends target KV) |
| Conv | 2-tap grouped, required (`conv_kernel_size == 2`) | conv_kernel 2, group 16 | none (no `attention_conv`/`mlp_conv` tensors) |
| Candidate selector | rank 256, top_k 16, codebooks (`candidate_selector.*`) | rank 256, top_k 32 | none; has `hidden_correction.*` (top-k 128) and attentive correction |
| Causal draft attention | `is_causal` false | not stated | `causal_draft_attn: false` |
| Block size | 8 (depth 8) | 8 (k_max 7) | 6 (gamma 5) |
| Own embed / lm_head | uses target's (vocab 248320 checked) | not stated | none; vocab 248320, mask token 248077 |
| Tensors | 81, all in `wanted()` | n/a | 65; missing `fc.weight`, `hidden_norm.weight`, all `candidate_selector.*`, all `*_conv.*` |

### Verdict

Outcome (c) from the plan.

1. **dymoo DFlash2: no usable checkpoint.** The repo has no weights at revision `efcd0b7c`. Even when weights arrive, its planned taps (1,10,19,28,38) and selector top_k 32 differ from ours (19..35, 16). The converter takes taps and top_k from the config, and the engine reads taps from `meta.dflash2`, so a trained checkpoint of this shape would probably load through a config-only path, but this is unverified and cannot be tested without weights. Re-check: `python3 tools/leviathan/lv03_resolve.py --json ...`.
2. **dymoo DFly2: incompatible, not implemented.** It is a different mechanism: it consumes the target's post-RoPE QSA K/V rather than tapped hidden states. The engine would need a new drafter class, exposure of QSA KV to the drafter and the hidden/attentive correction modules. `fc`, conv and selector tensors do not exist, so even a config rewrite cannot attach it. The KV exposure collides with LV-01's edits to KV storage and attention indirection (tiered KV with physical-row indirection changes exactly the K/V the drafter would read). Maturity is low: 550 steps, 9.0M tokens, and its own eval reports mean draft accept 12.4% at temperature 1 and decode 30-70 tok/s on a different target quantization. The author has abandoned it for DFlash2 (README "Why We Pivoted"). Not proportionate.
3. No pack copy was made and no matched comparison was run: nothing to attach. `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/` was not touched.
4. DMTP and MTP comparisons were not reopened.

Copies of the DFly2 files used for the analysis are on the Mac at `~/work/lv03-dymoo-drafters/` with `SHA256SUMS`. They are not under `/var/lib/foxfire/packs-candidates/lv03-dymoo-drafters/`: that directory is root:vllm 0750 on esnixi and my ssh user (celes, not in group vllm, sudo needs a password) cannot create it (see "Blockers").

## Training estimate (drafter only, from locally captured target hidden states)

No capture or training was started. Every figure is a formula from a stated source.

**Per-token capture size.** Taps are 5 layers, 4-stream hyper-connection mean applied before storage, BF16: 5 x 2048 x 2 B = 20,480 B (source: `fc.weight` [2048, 10240] and docs/DFLASH2_INTEGRATION.md). Plus the token id (4 B) = 20,484 B/token. If raw 4-stream HC were stored instead the figure would be 4x (81.9 KB).

| Rung (README ladder) | Tokens | Capture size | Capture time at 339 tok/s (R0M-KV native, one stream; ASCEND-02) |
|---|---|---|---|
| Proof gate | 35M | 717 GB | 28.7 h |
| v1 | 100M | 2.05 TB | 82 h (3.4 d) |
| v2 | 250M | 5.12 TB | 205 h (8.5 d) |
| v3 | 500M | 10.2 TB | 410 h (17 d) |

Disk: esnixi `/` has 368 GB free (df, 2026-12-10), i.e. at most 18M tokens on disk. Anything past that must be streamed to the trainer or stored on other media. Host RAM: 128 GB (directive) holds a 6M-token shuffle buffer (123 GB), which is too large next to the engine's host PLE and page cache; use an on-disk shard shuffle.

Capture throughput is the bottleneck. 339 tok/s is single-stream decode; teacher-forced prefill capture over already-generated text is faster but has not been measured on this engine (unknown: marked as an open measurement, not an estimate). Six concurrent sessions raise aggregate throughput; the aggregate rate for capture mode is also unmeasured. The GPU is shared with Inkling serving and the `a06-*` jobs.

**Training compute (assumption-driven).** Parameters: attention 2048x(2048+512+512+2048)=10.5M, MLP 3x2048x6144=37.7M, 48.2M per layer, 241M for 5 layers; `fc` 21.0M; the rest of the 395.2M is the selector codebooks (2 x 248,320 x 256 = 127.1M) and norms/convs. FLOPs per training token ~ 6 x 268M (layers + fc, forward and backward) + 4 x 508.6M (frozen target lm_head 248,320 x 2048: forward and input gradient only) = 1.61 + 2.03 = 3.6 GFLOP. Assumed sustained 30 TFLOPs on one RTX 5090 (assumption: 30% of a ~100 TFLOPs dense BF16 figure; not measured here). Result: 100M tokens 3.3 h, 250M 8.3 h, 500M 16.7 h per epoch, single epoch. These GPU-hours are small beside capture time (82 / 205 / 410 h at one stream).

**Dataset plan.** On-policy target generations from locally captured prompts (Inkling traffic logs and agent runs outside the evaluation set), mix per README: 75% thinking, 25% non-thinking, coding agents, tool calling/JSON, reasoning, long-context 4K-8K files. **Evaluation exclusion rule:** compute SHA-256 over the whitespace-normalized prompt text of every task in the 185-task corpus (145 tool calls, 10 needle, 30 code edits, `tools/ascend`/INTEGRATED corpus) and over each 13-token-gram of its prompt and expected output; drop any training sample with the same task id, the same prompt hash or any shared 13-gram. Also exclude the `spec_probe2.py` fixed prompts. The filter runs before capture, and the hash list is committed with the shards.

**Recommendation: no-go now.** Reasons: (1) the proof-gate rung alone needs 717 GB of captures, 2x the free disk, so it needs a streaming trainer that does not exist yet; (2) single-stream capture of the 100M rung takes 82 h of exclusive GPU time, which competes with the AS-06 and LEVIATHAN jobs; (3) the upstream DFlash2 proof-gate checkpoint was announced for 2026-12-05 plus ~8 h and is overdue, so waiting is cheap; (4) the existing RadixArk drafter already gives +8.6% over native (ASCEND-01). Go criteria: no dymoo DFlash2 weights by 2026-12-24, and a measured teacher-forced capture throughput of at least 3,000 tok/s (35M tokens then take 3.2 h) and a streaming trainer or 1 TB of free disk.

## Jobs and hashes

No gpuq job was submitted for LV-03. No engine was built. No pack was written.

## Blockers

See the end of `LV04_CAKE_PLE.md`; the same access limits affect all gpuq work.
