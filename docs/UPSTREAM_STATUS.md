# Upstream status

Captured 2026-12-04 (host `stabulous`). Tags: **[V]** verified from a primary source, **[M]** measured by us, **[C]** calculated, **[H]** hypothesis, **[U]** unknown. Raw API captures are in `recon/raw/` (git-ignored; regenerate with `tools/recon/refresh.sh`).

## Basalt (jesdga95/basalt, MIT)

| Item | State | Evidence |
|---|---|---|
| `main` HEAD | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` (merge of #1255) | [V] GitHub API `commits/HEAD`; local clone checked out at it |
| PR #1242 "Qwen4 prep: Qwen4-MoE and dense Qwen4 on the Flash-Next engine" | **merged** 2026-12-04T01:17:57Z, merge commit `16f92be4…`, 124 files, +9,697/-6,184 | [V] API |
| PR #1257 "convert: read an F32 PLE scale" | **open**, mergeable, head `378b60aa…`, 3 files in the diff (`checkpoint.py` docstring, `model_sections.py`, `test_convert.py`); applies cleanly to the pin; its three PLE tests pass [M] | [V] API + diff read |
| PR #1258 "qwen4exp: run llama.cpp's Qwen4-35B-A3B GGUFs" | **open**, mergeable, head `5772b8e8…`, 7 files, GGUF-only (drops the GGUF's next-n block; pack built `--no-draft`) | [V] API + diff read |
| Issue #1256 | open, a release announcement thread that also holds two real-weight run reports | [V] |

### What #1242 is, in its own words
[V] Qwen4 is "the Qwen4-Exp architecture at other widths"; it runs on the Flash-Next engine (`src/models/qwen4exp`), not a new model directory. One binary picks a *shape* from pack metadata (`shape_index`, `kShapes`); kernels with compile-time widths are built per shape. Validated only on tiny random checkpoints against transformers (KLD 0.0003–0.072, top-1 90–99.8%). The PR states "No real weights exist yet, so nothing here is measured on the real model." and lists as not done: real-weight conversion, KLD and speed, PLE on several layers, the CPU expert tier at Qwen4 shapes, and "speed work at the Qwen4 shapes (generic window path, the Flash-Next fused fast paths are Flash-only)".

**Consequence [V→H]:** the Qwen4 path is a *generic* path. The Flash-Next fast paths are not optimized for 2048/512 geometry. Our optimization backlog starts from a correct-but-generic engine.

### Real-weight evidence (issue #1256, third-party, unverified by us)
- **X-15**, official `Qwen/Qwen4-35B-A3B-FP8` on one RTX 5090, main @ `53aa09a6`, `--kv int8 --max-context 1048576 --vision dynamic`, MTP default `spec=8`, 22.4 GiB VRAM in use: 243–305 tok/s, acceptance 62–79%, 8/8 tool calls correct. Conversion: 16 sections, 42.24 GiB pack, 480 s with `--workers 8`. **No parity or quality run.** [reported, not reproduced]
- **ahostbr**, unsloth `UD-Q4_K_M` GGUF (PR #1258): 21.4 GiB loaded, ~205 tok/s, no drafter. [reported]
- No report covers either NVFP4 pack. [V by absence]

### Gaps blocking an NVFP4 first light (all reproducible without a GPU unless noted)
1. **F32 PLE scale (RadixArk only).** [V] RadixArk stores `ngram_embedding.weight_scale` as F32; local-inference-lab stores BF16 (inventory tables). `main` accepts BF16 only (`PleFp8` raised "not one BF16 value" before #1257). Fix = PR #1257; we carry it as a pinned patch until merged.
2. **No expert profile for `qwen4exp-40x256`.** [V from #1256] Serve refuses with `verify: needs the profile-filled VRAM expert tier`. The message blames VRAM; the cause is the missing profile. Workaround reported: a uniform placeholder profile (generator in the issue). A *measured* profile is a task for the first GPU run. The format is `<5I header, then <2H (layer, expert) pairs>`.
3. **`weight_scale_inv` in `CheckpointExperts` known-set.** [V from #1256] Affects the **FP8** checkpoint only. NVFP4 packs use `weight`, `weight_scale`, `weight_scale_2`, `input_scale`, all in the known set. Not needed for us.
4. **PLE layer id.** Resolved, see ARCHITECTURE.md §PLE. [V]
5. **Hardcoded Flash-Next PLE constants** in `kernels/ngram.cpp::ple_artifact_consts()` (head vocab 20,000,003…). [V] The Qwen4 load path reads constants from pack metadata (`ple_consts_from_meta`, `load/vision.cpp:27`, only when `blk.1.ple_key.weight` exists). [U] not yet executed on a real pack. Required first-light check: log the loaded constants and compare with `recon/raw/ple_consts.json`.
6. **NVFP4 KV semantics.** Open, see ARCHITECTURE.md §KV cache.
7. **How ModelOpt NVFP4 experts reach the engine.** [M] Converted on `stabulous`: expert codes and E4M3 scales are carried unchanged (16.875 GiB, identical to the header sum), `weight_scale_2` becomes a per-expert F32 tail, and the pack metadata states "`input_scale` unused". The engine therefore does not apply the calibrated static activation scales. KLD against the BF16 checkpoint is the open measurement.
8. **Default requantization of dense tensors.** [M] Q6_K attention/GDN/shared, Q8_0 embedding/head/PLE, INT8 hyper-connection copy, Q2_0 MTP experts. No BF16-dense option was found for the bare Qwen4 checkpoint path [U]. Not mentioned in PR #1242's description; it is visible in the pack metadata (`checkpoint.dense.projections`). See TENSOR_INVENTORY.md.
9. **PR #1257 verified on real data.** [M] Applied to the pin, the converter read RadixArk's F32 scale (0.005126953125, equal to the value in the shard) and produced the PLE table. The value happens to be exactly representable in BF16 (21/4096), so the patch was needed for the dtype check, not for precision.

### Conflicts between open PRs
[V] #1257 touches `tools/convert/model_sections.py` and `test_convert.py`; #1258 touches `convert.py`, `arch/qwen4exp.py` and engine files. No overlapping files. #1258 is irrelevant to the safetensors path; we do not carry it.

## Checkpoints

| Repo | Revision | Size | Notes |
|---|---|---:|---|
| Qwen/Qwen4-35B-A3B | `c06f0c19…` | 105.87 GiB, 33 shards | BF16, `Qwen4MoeForConditionalGeneration`, `qwen4_moe`, transformers 5.26.0.dev0 [V] |
| RadixArk/Qwen4-35B-A3B-NVFP4 | `7d83fac3…` | 43.70 GiB, 11 shards | ModelOpt 0.48.0, experts NVFP4 W4A4 (g16, E4M3 block scales, static activation scales), PLE table FP8 E4M3 + F32 scalar scale; everything else BF16 byte-identical; calibration 512×2048 Nemotron-PT-v3, `local_hessian` [V] |
| local-inference-lab/Qwen4-35B-A3B-NVFP4 | `42496ec4…` | 42.54 GiB, 7 shards | MIXED_PRECISION: experts NVFP4, GDN and QSA projections **MXFP8** (g32), PLE FP8 (BF16 scale), `kv_cache_quant_algo: FP8`; model card gives vLLM only [V] |
| vLLM recipe | page captured 2026-12-04 | – | official recipe uses `Qwen/Qwen4-35B-A3B-FP8` with `--kv-cache-dtype nvfp4 --attention-config.indexer_kv_dtype fp8`; GPU weights 39.7 GB (FP8) [V] |

### Published quality numbers (vendor, not ours)
RadixArk on 2×GB300 with SGLang: GSM8K 98.5% (BF16 99.0%, n=200), AIME25 88.33% (BF16 88.33%, 30×2), Terminal-Bench 2.1 67.42% (60/89), MTP accept length 2.88 (GSM8K) and 2.42 (TB 2.1). All text-only, KV cache not quantized. [V as published; unverified]
local-inference-lab publishes no quality numbers. [V]

## Qwen4 features relevant to engine choices [V]
- Default `reasoning_effort=high`, levels `xhigh|high|low|off`, `preserve_thinking` on by default. Recommended sampling: thinking T=1.0, top_p=0.95, top_k=20, min_p=0; non-thinking T=0.7, top_p=0.8, top_k=20, presence_penalty=1.5.
- `generation_config.json` EOS ids `[248046, 248044]`, BOS/pad 248044. The `config.json` EOS is 248044 only. An engine that honors only the config EOS may fail to stop on 248046. [H] must be tested at first light.
- Parser name `qwen4` in vLLM and SGLang for both reasoning and tools. The pack ships `encoding_qwen4.py` and `qwen4_detector.py`.
- Recommended output budgets: reasoning up to 262,144 tokens.
