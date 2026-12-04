# Optimization backlog

Rule from the mission: rank by **measured** bottleneck contribution. No Qwen4 GPU measurement exists, so this ranking is a **prior from calculated bytes** and is explicitly provisional. The first task of the first GPU window is a per-kernel time breakdown (Nsight Systems timeline plus NVTX ranges, which Basalt builds by default: `BASALT_NVTX=ON`), after which this table is re-ranked from measured step-time shares. A prior is overturned by any measured share that disagrees with it by a factor of two.

## The byte prior [C]
`tools/recon/decode_bytes.py` (output `recon/decode_bytes.out.md`), RadixArk-style pack, every dense tensor read once per step, expected distinct experts for B independent tokens, 1.5 TB/s practical bandwidth (the figure Inkling's Viper work measured; not a Qwen4 number):

| B tokens per step | experts GB | dense BF16 GB | GDN state r/w GB | total GB | roofline tok/s (aggregate) |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.566 | 4.634 | 0.126 | 5.326 | 282 |
| 2 | 1.115 | 4.634 | 0.252 | 6.000 | 500 |
| 3 | 1.646 | 4.634 | 0.377 | 6.657 | 676 |
| 4 | 2.161 | 4.634 | 0.503 | 7.298 | 822 |
| 6 | 3.143 | 4.634 | 0.755 | 8.531 | 1,055 |
| 8 | 4.064 | 4.634 | 1.007 | 9.704 | 1,237 |

Dense share of 4.634 GB: GDN projections 43.7%, `lm_head` 22.0%, hyper-connections 14.8%, QSA projections 11.8%, shared experts 5.4%, rest 2.3%.

**Reading.** At one token per step the routed NVFP4 experts are **10.6% of the bytes**; the BF16 dense tensors are 87%. Speculation and batching raise the expert share (37% at B=6) because distinct experts grow, while the dense bytes are paid once per step. Consequences, all hypotheses until profiled:
1. Specialized expert kernels (item 1 below) can remove at most about 10% of single-stream step bytes even if they were free. They matter more at B≥4.
2. The cheapest large byte reduction is **dense precision**: GDN and QSA projections to MXFP8 (the local-inference-lab layout) would cut about 1.2 GB of 5.3 GB (−22%); an FP8 head cuts 0.5 GB (−9%).
3. MTP is worth more than any kernel: accepting 2.4 to 2.9 tokens per step amortizes 4.6 GB of dense bytes across them (vendor acceptance 2.88 and 2.42 [V, RadixArk card]).
4. Bytes are not time. GDN is sequential, GEMVs at M=1 are launch and latency bound, and hyper-connections are tiny matrices with several launches. A profile can contradict this prior in either direction.

## Experiments

Columns: **Prior** = calculated share or ceiling; **Needs** = what must exist first; **Gate** = how it is accepted (QUALIFICATION_PLAN.md); **Kill** = when to stop.

| # | Experiment | Prior (calculated) | Needs | Gate / kill |
|---:|---|---|---|---|
| 0 | **Profile first**: Nsight timeline of decode (B=1, B=6, MTP on and off) and prefill, per-kernel share | n/a | first-light window | Output is the re-ranking of everything below |
| 1 | SM120 native NVFP4 grouped MoE specialized to 2048→512→2048, 256 experts, top-8 | ≤10.6% of step bytes at B=1, 37% at B=6 | profile showing experts above that share, or at B≥4 | Q4 (bit-exact or documented tolerance vs generic path). Kill if measured expert time is within 15% of the byte floor already. Inkling's analogous bound was about 1% of a window |
| 2 | Fused routing, dispatch, activation quantization and output accumulation | launch and sync overhead, not bytes | profile showing gaps between expert kernels | Q4. Basalt has the Flash-Next fused routers (`fused_gr`, specialized for 512/256 × top-10/8); #1242 says they are Flash-only. Check whether the 256×top-8 router specialization is selected at all |
| 3 | GPU-resident execution with fewer host syncs (graph capture, doorbell step counts) | unknown | profile gap analysis | Q4 |
| 4 | `lm_head` FP8 / NVFP4 ablation (and embedding on host) | head = 22% of dense bytes; FP8 saves 0.5 GB per step (−9%) | converter option (`--head` exists for qwen35 checkpoints only [V]; Qwen4 support unverified) | Q5: top-1 agreement, KLD, tool-call and coding suites. Sensitive tensor: ablate, do not default |
| 5 | Dense projections to MXFP8 (the local-inference-lab layout) as a bandwidth lever | −1.2 GB per step (−22%), −1.15 GiB VRAM | Basalt kernel for MXFP8 GDN/QSA projections. Basalt has MXFP8 expert stages for Inkling, Qwen4 dense path unverified | Q5. Evaluate the local-inference-lab pack as is first |
| 6 | Native NVFP4 sparse attention (QSA readers on NVFP4 KV) | attention KV reads are tiny at budget 2048: 2048 cells × 576 B × 10 layers = 11.8 MB per token [C] | profile of QSA kernels at 262K and 1M | Q3. Matters for prefill and for long-context selection, not for decode bytes |
| 7 | QSA indexer compression, scoring and top-k | scoring is O(n/4 blocks × 4 heads × 128) per query [V]; at 262K that is 65K block-scores per head per layer per token | profile at long context | Q3. FP32 pooled index (1.29 GiB at 1.08M positions) could drop to FP8 (0.32 GiB) if the trained indexer representation is FP8 |
| 8 | Async n-gram row gathering and caching | 16 rows × 128 B per token (FP8) or 136 B (Q8_0); trivially small bytes, but a host or SSD dependency on the critical path | PLE I/O mode comparison (`ram` vs `Direct`, `--ple-inflight`, `--ple-row-cache`) | Q2. Latency, not bandwidth: measure p50/p99 of the gather per token |
| 9 | Adaptive MTP speculation with exact state restoration | amortizes 4.6 GB across accepted tokens: the largest single lever | MTP-on first light; acceptance by task type; GDN state restore cost (60 MiB state per sequence) | Q6: distribution equivalence with MTP off at T=0 (identical tokens) |
| 10 | Continuous batching and expert reuse across sequences | expert bytes per token fall from 5.3 GB (B=1) to 1.4 GB (B=6) [C] | multi-slot serve path | Q7. Distinguish aggregate from per-stream tok/s |
| 11 | Host-resident recurrent checkpoints | prefix reuse for agent loops; avoids re-running GDN over shared prefixes | Inkling's checkpoint/park work (0026–0032, 0050–0052) re-read against `qwen4exp/conversation` | Q8 |
| 12 | Sparse KV tiering and extended context (to 1M) | only 5.8 GiB at 1.08M positions in NVFP4 [C]; tiering is a capacity feature for >1.2M positions | none before the pool target is demonstrated | Q9 |

## Provisional order (to be replaced by item 0)
**0 → 9 (MTP) → 5/4 (dense precision) → 10 (batching) → 2/3 (launch overhead) → 1 (experts) → 8 → 7/6 → 11 → 12.** Rationale: bytes per accepted token, then bytes per step, then launch overhead, then expert kernels, which the prior puts last at B=1 and middle at B=6. This inverts the order in the mission text on purpose. The first profile decides.

## Out of scope until a gate passes
Requantizing sensitive tensors (PLE table, router, hyper-connections, indexer, embeddings) is never a default. Each is an ablation with a numerical gate.

## Revision after the first conversion (supersedes the BF16 byte table above for planning)

The byte table above assumed BF16 dense tensors as in the published checkpoint. The pack Basalt actually builds stores them as Q6_K/Q8_0 and reads an INT8 copy of the hyper-connections (TENSOR_INVENTORY.md, "Measured"). Recomputed with `tools/recon/pack_inventory.py` from the converted pack [C, same method]:

| B tokens per step | experts GB | dense GB | GDN state r/w GB | GB per step | roofline tok/s at 1.5 TB/s |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.566 | 2.192 | 0.126 | 2.885 | 520 |
| 2 | 1.115 | 2.192 | 0.252 | 3.559 | 843 |
| 3 | 1.646 | 2.192 | 0.377 | 4.216 | 1,067 |
| 4 | 2.161 | 2.192 | 0.503 | 4.857 | 1,235 |
| 6 | 3.143 | 2.192 | 0.755 | 6.090 | 1,478 |
| 8 | 4.064 | 2.192 | 1.007 | 7.263 | 1,652 |

Dense, GB per step: GDN 0.838, `lm_head` 0.540, hyper-connections (`hc8`) 0.377, QSA 0.224, shared experts and router 0.145, PLE projections 0.042, indexer 0.026.

What changed in the reading [C, H until profiled]:
1. Experts are **19.6% of step bytes at B=1 and 51.6% at B=6** (they were 10.6% and 37%). Expert kernel specialization (item 1) moves up, especially for MTP verification windows and six-slot batching, where B is effectively 3 to 6.
2. Dense bytes fell from 4.634 to 2.192 GB because the dense tensors are requantized. Dense precision levers (items 4, 5) now save less and buy less VRAM; their value as *quality-recovery* options goes the other way: restoring BF16 attention would add back bytes, so the speed cost of fidelity is now a number: about +2.4 GB per step, from 2.885 to about 5.3 GB at B=1.
3. Hyper-connections are 13% of step bytes at B=1 through `hc8`, as large as the whole QSA stack. They are a new target for fusion (item 2) and a new item for qualification: the INT8 decode copy approximates a tensor the model uses 80 times per token.
4. The roofline at B=1 is 520 tok/s before speculation. Inkling's 412 tok/s single-stream coding decode at 16 Ki context is a different model with its own bytes, so the two numbers are not comparable; the ratio of measured to roofline is what to compare.

**Revised provisional order (still to be replaced by item 0): 0 → 9 (MTP) → 10 (batching) → 1 and 2 (experts, fusion, launch overhead) → 4/5 as quality-versus-speed trades → 8 → 7/6 → 11 → 12.**
