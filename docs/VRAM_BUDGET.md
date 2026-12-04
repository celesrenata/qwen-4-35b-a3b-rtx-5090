# VRAM budget

Device: RTX 5090, 32,607 MiB (31.843 GiB) as reported by `nvidia-smi` on `esnixi` [V]. Target: **1,081,296 shared token positions**, **six concurrent sequences**, each capped at **262,144**. Six caps sum to 1,572,864, so the cap is per sequence and the pool is shared and oversubscribed, as on Inkling [V: inkling `docs/status-2026-12-01-ratfire5.md`, pool sized from free VRAM at engine start].

Everything below is **[C] calculated**. Nothing is measured on a Qwen4 GPU run. Inputs: checkpoint headers (weights), source-read cache formulas (ARCHITECTURE.md, KV cache geometry), and the stated assumptions. Regenerate with `python3 tools/recon/vram_budget.py` (output kept in `recon/vram_budget.out.md`).

## Weights (GiB, text-only; PLE table is host-resident, vision off)

| pack | text weights | + MTP (BF16) | n-gram table (host) | vision (off) |
|---|---:|---:|---:|---:|
| RadixArk | 22.138 | 1.599 | 19.074 | 0.832 |
| local-inference-lab | 20.984 | 1.599 | 19.074 | 0.832 |

## KV pool at 1,081,296 positions (GiB) = bytes per cell per layer × 10 QSA layers × positions

| KV format | B/cell/layer | main KV | + FP32 pooled index (Basalt) | + FP8 pooled index | + FP8 per-cell index |
|---|---:|---:|---:|---:|---:|
| BF16 | 2048 | 20.62 | 21.91 | 20.95 | 21.91 |
| FP8 E4M3, no scales | 1024 | 10.31 | 11.60 | 10.63 | 11.60 |
| Basalt INT8 (FP16 scale per 64) | 1056 | 10.63 | 11.92 | 10.96 | 11.92 |
| Basalt NVFP4, rotated (144 B per head per K or V) | 576 | 5.80 | 7.09 | 6.12 | 7.09 |
| vLLM native NVFP4 (vendor: 3.6× smaller than BF16) | 569 | 5.73 | 7.02 | 6.05 | 7.02 |

Index rows: Basalt stores FP32 pooled keys, 128 B per cell per layer. FP8 pooled = 32 B per cell per layer, scales ignored. "Per-cell" would be uncompressed (compression ratio 1).

GDN recurrent state per sequence: 60.0 MiB state + 2.8 MiB conv = 62.8 MiB. Six slots: 377 MiB (host checkpoints excluded).

## Headroom after weights, KV (main + FP8 pooled index) and GDN state, before CUDA context, graphs and prefill workspace (GiB)

| weights | BF16 | FP8 | INT8 | NVFP4 rotated | NVFP4 native |
|---|---:|---:|---:|---:|---:|
| RadixArk (22.14) | -11.61 | -1.30 | -1.62 | +3.21 | +3.28 |
| RadixArk + MTP (23.74) | -13.21 | -2.90 | -3.22 | +1.61 | +1.69 |
| local-inference-lab (20.98) | -10.46 | -0.14 | -0.47 | +4.37 | +4.44 |
| local-inference-lab + MTP (22.58) | -12.05 | -1.74 | -2.06 | +2.77 | +2.84 |

Positions that fit, RadixArk text-only, FP8-index, by reserve for context, graphs and workspace:

| reserve | BF16 | FP8 | INT8 | NVFP4 rotated | NVFP4 native |
|---|---:|---:|---:|---:|---:|
| 1.5 GiB | 404,556 | 796,854 | 773,417 | 1,384,009 | 1,400,129 |
| 2.5 GiB | 352,934 | 695,173 | 674,727 | 1,207,407 | 1,221,470 |
| 3.5 GiB | 301,312 | 593,493 | 576,038 | 1,030,805 | 1,042,811 |

## What the numbers say

1. **The target requires an NVFP4-class KV cache.** With FP8 or INT8 KV the pool at 1,081,296 positions needs 10.6 to 11.0 GiB and leaves 1.3 to 1.6 GiB too little with RadixArk weights, before any runtime overhead. With 576 B per cell it leaves +3.2 GiB (+1.6 GiB with the BF16 MTP layer resident). BF16 KV holds roughly 0.30 to 0.40M positions.
2. **Positions are cheap compared with Inkling.** Only 10 of 40 layers keep per-token KV, with 2 KV heads each. NVFP4 costs about 5.8 KiB per position plus 0.3 to 1.3 KiB for the index. The binding constraint is weights plus the runtime reserve, not KV growth.
3. **The 21 GiB resident-weight objective is not met by RadixArk as published** (22.14 GiB text-only, 23.74 GiB with MTP). local-inference-lab reaches 20.98 GiB if Basalt's pack adds no overhead [U]. Levers for RadixArk:

| Lever | Saves (GiB) | Risk | Note |
|---|---:|---|---|
| Token embedding on host, gather rows | 0.947 | low | a lookup, no GEMM. Basalt support unverified [U] |
| FP8 `lm_head` | 0.474 | medium | touches every sampled token; needs top-1 and KLD gate |
| NVFP4 `lm_head` | 0.681 | higher | same gate, larger error |
| MXFP8 GDN and QSA projections (as local-inference-lab) | 1.154 | medium | in-pack evidence exists, no published quality numbers |
| MTP experts to NVFP4 | 1.08 | medium | changes acceptance, not target-model output |

   Embedding on host plus MXFP8 attention projections gives 20.04 GiB [C]. Only the embedding move carries no numerical risk.
4. **Mapped host memory costs VRAM.** `load/cache_size.cpp` states that page-locked mapped host memory "takes device memory per GiB mapped" and measures the rate with a 1 GiB probe [V]. Mapping the 19 to 20 GiB PLE table through `--ple-io ram` may therefore cost real VRAM [U]. The alternative `Direct` mode reads rows from SSD through a row cache [V]. Choosing between them is a first-light measurement (QUALIFICATION_PLAN, gate Q2).
5. **GDN state is small** (377 MiB for six slots [C]). Host-resident recurrent checkpoints (backlog #10) reduce recompute on prefix reuse; they do not matter for VRAM.
6. **The reserve is unknown.** Inkling needed measured values, and its patch 0048 re-sizes the pool after load from the card's real free memory. The qwen4exp build has a planner, `basalt-plan` [V: inkling `nix/wrappers.nix` comment]; running it is the first task once the build exists.
7. **Production cohabitation.** `esnixi` has about 26 GiB of VRAM in use by Inkling (25,094 and 26,194 MiB in two read-only readings on 2026-12-04) [M]. Qwen4 cannot load beside it. Every GPU figure here is a prediction until a stop-Inkling window is authorized.

## Budget to validate at first light (proposal, [C])

| Item | MTP-off | MTP-on |
|---|---:|---:|
| Text weights, RadixArk | 22.14 | 22.14 |
| MTP layer BF16 | 0 | 1.60 |
| KV pool, NVFP4 rotated, 1,081,296 positions | 5.80 | 5.80 |
| Index, FP8 pooled (FP32 pooled as Basalt stores it) | 0.32 (1.29) | 0.32 (1.29) |
| GDN state × 6 | 0.37 | 0.37 |
| **Sum** | **28.63** (29.60) | **30.23** (31.19) |
| **Left for context, graphs, prefill workspace, host mapping** | **3.21** (2.25) | **1.62** (0.65) |

Values in parentheses use the FP32 pooled index Basalt stores today. MTP-on with FP32 index leaves 0.65 GiB, which is unlikely to be enough. Expect the planner to size the pool below 1,081,296 for MTP-on until one of these is applied, in order of increasing risk: local-inference-lab weights (−1.15 GiB); embedding on host (−0.95 GiB); FP8 pooled index (needs engine work; −0.97 GiB). [C, H]

## Revision after the first conversion [M, C]

The converted RadixArk pack (`recon/pack_inventory_radix_text.md`) holds **20.060 GiB** of GPU-resident text weights (+0.275 GiB MTP), not the 22.138 GiB the checkpoint sums to, because the converter requantizes the dense tensors (TENSOR_INVENTORY.md). The 21 GiB objective is therefore met by default, at a numerical cost still to be measured. Recomputed headroom at 1,081,296 positions after weights, KV, index and GDN state, before CUDA context, graphs, prefill workspace and host mapping [C]:

| KV format | index | left, no MTP (GiB) | left, MTP (GiB) |
|---|---|---:|---:|
| FP8 | FP32 pooled | -0.19 | -0.46 |
| FP8 | FP8 pooled | 0.78 | 0.51 |
| INT8 | FP32 pooled | -0.51 | -0.78 |
| INT8 | FP8 pooled | 0.46 | 0.18 |
| **NVFP4 (rotated)** | **FP32 pooled (Basalt today)** | **4.33** | **4.05** |
| NVFP4 (rotated) | FP8 pooled | 5.29 | 5.02 |

- NVFP4-class KV remains the only format that leaves a usable reserve at the target pool. FP8 and INT8 do not fit with Basalt's FP32 index and leave under 1 GiB even with an FP8 index.
- With a 2.5 GiB reserve (assumption), positions that fit with FP32 index: NVFP4 ≈ 1,359,717; FP8 ≈ 830,938; INT8 ≈ 808,480.
- The earlier proposal table above used checkpoint-sized weights; this section supersedes its totals. The MTP-on over-budget worry applies only to the unrequantized checkpoint.
- Third-party report [reported, not reproduced]: X-15 saw 22.4 GiB VRAM in use after load with the FP8 checkpoint's pack, MTP and vision on, INT8 KV, at small initial KV.
