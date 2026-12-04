# Architecture: Qwen4-35B-A3B and the engine around it

Tags: **[V]** verified from checkpoint metadata or source we read, **[M]** measured, **[C]** calculated, **[H]** hypothesis, **[U]** unknown. Evidence paths are relative to the repo.

## Model structure [V: `recon/raw/Qwen_Qwen4-35B-A3B/config.json`, tensor headers]

| Item | Value |
|---|---|
| Layers | 40 text layers: 10 groups of (3 GDN, 1 QSA). QSA at layer indices 3,7,…,39; GDN on the other 30 |
| Hidden / vocab | 2048 / 248,320 (embedding and `lm_head` untied) |
| QSA | 16 Q heads, 2 KV heads, head_dim 256, rope on 25% (64 dims), interleaved mRoPE sections [11,11,10], θ=1e7. `q_proj` is 8192×2048, i.e. 2× the 16×256 query width, so the extra half is plausibly a sigmoid output gate [H]; `o_proj` 2048×4096 |
| QSA indexer | 4 heads × 128, 1 KV head, fused `index_qk_proj` 640×2048 = (4+1)×128; budget 2048 cells; compress ratio 4 |
| GDN | 16 key heads × 128, 32 value heads × 128; `in_proj_qkv` 8192×2048 (= 2×2048 + 4096), `in_proj_z` 4096×2048, `in_proj_a/b` 32×2048, conv1d 8192 ch × k4, `out_proj` 2048×4096, output gate sigmoid |
| MoE | 256 routed experts, top-8, expert FFN width 512; one shared expert (width 512) with a scalar sigmoid gate; router 256×2048. Every layer is MoE (no dense layers) |
| Hyper-connections | 4 residual streams, low-rank 256, one attn and one mlp instance per layer plus a global mixer (8192 = 4×2048) |
| PLE / n-gram | one module, on 0-indexed layer 1; 3-gram, 16 heads, 128 shards × 1,250,028 rows × 128 dims = 160,003,584 rows; key/value projections, short conv (k4) |
| MTP | 1 layer, hybrid with a QSA block, own 256 routed experts and shared expert (BF16 in every pack), `fc_embedding`/`fc_hidden`; reuses main embedding (`mtp_use_dedicated_embeddings: false`) |
| Vision | 27-block ViT, hidden 1152, merger to 2048 (0.83 GiB BF16). Off for text-only |
| Context | 1,048,576 native |

### Unstated configuration that the engine silently defaults [V from `tools/convert/qwen4moe_spec.py`]
`config.json` carries neither `norm_topk_prob` nor `seed`. Basalt fills them from transformers defaults: `norm_topk_prob=True`, `seed=1234`.
- `seed`: **verified.** Deriving the PLE multipliers, per-head vocab sizes, offsets and total rows with seed 1234 reproduces the I64 constant tensors stored in the checkpoint exactly (`tools/recon` run, `recon/raw/ple_consts.json`; seeds 0, 1, 42 fail). [V]
- `norm_topk_prob`: **unverified.** The router weights are not constants we can compare. A numeric router test against the BF16 reference is required before trusting expert-weight normalization. [U]

## PLE layer-id discrepancy: resolved [V]
`ple_layer_ids: [2]` in config; tensors are named `model.language_model.layers.1.ple.*`. Basalt's converter maps `ple_layers = tuple(i - 1 for i in ple_ids)` (`qwen4moe_spec.py`), so the config id is **1-indexed**, and the engine hard-requires the PLE on 0-indexed layer 1 (`meta.hpp`: "built for layer 1"). The two sources agree. The RadixArk model card's "layer 2" is the 1-indexed id. A converter that used the config id as a 0-indexed layer would read `layers.2.ple.*`, which does not exist, and would fail; the failure mode is loud, not silent. Residual risk [U]: whether transformers itself applies the PLE after layer 1 (0-idx) or after layer 2 (0-idx) in its forward. The tensor name says layer 1 holds the module; the application point in the residual stream needs the reference forward read.

## KV cache geometry (from source, not config arithmetic)

Source: `include/basalt/models/qwen4exp/decode/layer.hpp` (`QsaState`), `decode/kv_arena.hpp`, `kernels/qsa_select.cu`. [V]

- Only the **10 QSA layers** hold per-token KV. GDN layers hold constant-size state (below).
- Per token, per QSA layer: K and V, 2 KV heads, head_dim 256 → 4 × 256 elements.

| Format in Basalt | Bytes per cell per layer | Source of the number |
|---|---:|---|
| FP16 pools | 2048 | `k_pool`, `v_pool` are `uint16_t` |
| INT8 (`--kv int8`) | 1056 | codes + one FP16 scale per 64 [C from the struct comment] |
| NVFP4 or Q4_0, Walsh–Hadamard rotated | 576 | struct comment: "144 B per cell and head" [V]; ×2 heads ×2 (K,V) |
| K8V4 / K8V5 | 816 / 928 | struct comments [V]; not relevant here |

- The arena is **elastic**: virtual address range for the whole context, backed only for pages in use (`KvArena`, CUDA VMM). Pool capacity is a function of free VRAM at start, as on Inkling. [V]
- **Indexer cache** (`idx_pooled`): FP32, one 128-wide row per 4-cell block, plus a raw tail of ≤3 rows and one constant "dead" row. = 128 B per cell per layer. [V]
- **Does compression change storage, scoring, or both? Both, and neither touches KV storage.** Pooled rows are 1/4 of cells, so indexer storage is 4× smaller than a per-cell indexer and `block_scores_kernel` scores `n/4` rows (4 heads × 128 dims, ReLU then sum). The top-k is chosen over whole blocks (2048 budget = 512 blocks). The attention then reads the selected cells at full precision from the per-cell K/V. KV storage stays per cell. Decode attention cost is bounded by the budget, not the context; indexer scoring is O(n/4). [V from source, scoring cost not yet profiled → U]
- Basalt keeps pooled indexer keys in FP32. The vLLM and SGLang recipes use an **FP8** indexer cache (`indexer_kv_dtype fp8`, `--qsa-indexer-dtype fp8_e4m3`). FP32 storage is 4× the FP8 figure. Which representation the model was trained against is [U].
- **GDN state** per sequence: 30 layers × (32 value heads × 128 × 128 FP32 = 2 MiB) = 60 MiB, conv state 2.8 MiB. Six slots = 377 MiB. [C]

## Native NVFP4 KV cache: does the engine implement the trained representation?

- **Claim** [V, vendor]: vLLM's recipe states the model "is trained with quantization-aware training for a native NVFP4 KV cache … about 3.6x smaller than BF16 K/V; the QSA indexer cache uses FP8." 2048/3.6 = 569 B per cell, consistent with 4 × 144 B = 576 B (E2M1 + one FP8 scale per 16, 256 dims, no tensor scale). [C]
- **Basalt's NVFP4 KV** (`kv_fp4`, `kv_q4.hpp`) applies a **Walsh–Hadamard rotation** to K, V and queries before quantization. That is a different quantizer from plain per-16 E2M1/E4M3 unless the trained representation also rotates. [V that Basalt rotates; U whether Qwen4 does] The vLLM and SGLang source for the quantizer (rotation, global scale, scale rounding, which tensors) has **not** been read yet. This is the single most important open fidelity question for the KV cache; see QUALIFICATION_PLAN Gate Q3.
- The Inkling RATFIRE NVFP4 writer (E2M1 + E4M3/16, patches 0001–0011) is un-rotated by default with optional rotation variants, so it may be closer to the model's representation. [H]
- local-inference-lab's checkpoint declares `kv_cache_quant_algo: FP8`, a different (and larger) cache than the recipe's NVFP4. [V]
- Basalt PR #1242 reports parity only on random tiny models with no cache quantization noted; no Qwen4 KV-quantization parity exists anywhere we found. [V by absence]

## Execution path in Basalt for Qwen4 [V]
Qwen4 runs on the `qwen4exp` (Flash-Next) engine with a shape table. Flash-Next fused fast paths (`fused_gr`, `hc_fused`, `dec_moe`, `qsa_dec_fused`) exist in the tree, but #1242 states they are Flash-only; Qwen4's 2048/512 geometry uses the generic window path. [V from PR text] We have not read which kernels the 2048/256×8 shape actually selects. [U]

PLE I/O: the n-gram table is read either `ram` (mmap + mlock) or `Direct` (SSD reads with a row cache and inflight queue). A token needs 16 row reads of 128 values. [V from `load/vision.cpp`] The engine converts the FP8 table to **Q8_0** (default) or **IQ4_NL** rows at pack time (`PleFp8`). Q8_0 = 34 B per 32 values (20.3 GiB), IQ4_NL = 18 B per 32 (10.7 GiB). [C] Either is a requantization of a sensitive table: not applied without a parity test.

## Engine flags that decide the profiles [V from `src/models/qwen4exp/cli/options.cpp`, `flags.cpp`, `load/qfn_run.cpp`]
- `--kv` accepts `fp16 | int8 | q4_0 | nvfp4 | k8v4 | k8v5`; **the default is `fp16`** (about 20.6 GiB at the target pool, which does not fit). `nvfp4` sets `qsa_set_kv_q4` and `qsa_set_kv_fp4`: 4-bit codes **after a Hadamard rotation**.
- `--spec 0` or `--spec 1` with `--serve` disables speculation: the drafter is not loaded, prompt lookup is off, every step is a one-token window. Otherwise MTP drafts in windows of `--spec` (reported default 8) **and a separate prompt-lookup (suffix) drafter is on by default**. The MTP-off and MTP-on profiles therefore differ by two mechanisms, not one.
- `--ple-io direct | ram`: `ram` is mmap plus mlock, `direct` reads SSD rows through a row cache (`--ple-row-cache`, `--ple-inflight`, `--ple-delay-us`).
- `--vision` defaults to `off` in the server. `convert.py --no-vision` removes the vision section from the pack.
- `--expert-profile` is required for `qwen4exp-40x256` (issue #1256).

## What the converter does to the weights [M]
See TENSOR_INVENTORY.md, "Measured". In short: experts are carried bit-exact, but attention, GDN, shared experts, embedding and head are requantized to Q6_K/Q8_0, the PLE table is re-rounded to Q8_0, hyper-connections gain an INT8 decode copy, the MTP experts become Q2_0, and the checkpoint's static `input_scale` is not used. The engine therefore does not execute the checkpoint's numerics; Gates Q3 to Q5 measure the distance.

## Engine plan
1. Pin Basalt @ `53aa09a6`, carry #1257 as a patch, build text-only for SM120 (`BASALT_MODELS=qwen4exp`).
2. Convert RadixArk (text-only, MTP kept BF16) with Q8_0 PLE. Build both MTP-on and MTP-off serving profiles.
3. Run parity against BF16 on a CPU or a free GPU window before any claim of quality.
4. Optimize from measured bottlenecks (OPTIMIZATION_BACKLOG.md).
