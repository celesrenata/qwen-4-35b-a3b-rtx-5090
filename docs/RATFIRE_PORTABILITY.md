# RATFIRE portability

Scope: the 86 patches in `inkling-2-mini-rtx-5090/{patches,patches-expert,patches-fuse,patches-iq,patches-prefill,patches-ratfire-iq,patches-ultra}` at commit `d69eaae`, against Basalt `53aa09a6` (0.6.2) for Qwen4. The Inkling pin was `6035661e` (0.5.7).

**Evidence level.** The classification below is **path-level and title-level**, plus two mechanical checks. I have not read the diffs of individual patches. Every row is therefore a **[H]** hypothesis about portability with the evidence shown, and every row needs a diff read before it is carried. Mechanical checks (`tools/recon/patch_survey.py`, output `recon/patch_survey.json`):

- Of the 86 patches, **13 apply alone** to the Qwen4 pin with `git apply --check`. Most of those touch only `src/models/inkling2/**`, which exists in Basalt but is **not compiled into a `qwen4exp` build** (`BASALT_MODELS=qwen4exp`). "Applies" does not mean "useful" here. Cumulative patches fail alone by construction, so the 73 failures say little by themselves.
- Which shared code `qwen4exp` links (grep of the pin) [V]: `include/basalt/model/batch_driver.hpp` is used by `qwen4exp/serve`; `src/kernels/cuda/expert_tile.cuh` is **not** used by `qwen4exp` (users: `inkling2` and shared headers only); `core/alloc_trace.hpp` is a stand-alone force-included diagnostic with no source users.

## Classification

Classes: **D** directly reusable, **A** reusable after architectural adaptation, **S** already superseded upstream, **I** Inkling-specific and unsuitable, **Q** requires independent numerical qualification. A row can carry a class and Q.

| Patches | What they are (from titles and paths) | Class | Evidence and reason |
|---|---|---|---|
| 0001–0002 | PR #702: `--kv nvfp4` for `inkling2`, E2M1 + E4M3/16 | S, Q | `qwen4exp` already has `kv_fp4` (`QsaState.kv_fp4`, WHT-rotated, 144 B per cell-head). The Inkling variant is un-rotated by default. Whether the *un-rotated* form is closer to Qwen4's trained NVFP4 KV is the open question (ARCHITECTURE.md) |
| 0003–0008 | NVFP4 decode readers A, B, C, D1, D2, D3 (`attn_nvfp4_d.cu`, `cvt.rn.f16x2.e2m1x2`) | A, Q | Inkling attention geometry differs (Qwen4 QSA: head_dim 256, 2 KV heads, sparse blocks). Techniques (cp.async rings, hardware E2M1 decode, 4 blocks per SM) transfer; the kernels do not. D2 and D3 were **never run on a GPU** per the series README |
| 0009 | Reader X1: Q quantized to NVFP4, `mxf4nvf4` block-scaled MMA | A, Q | Changes numerics; "never a default" in the source series. Candidate for backlog #5 only after Q3 passes |
| 0010–0011 | KV dump; NVFP4 writer variants (four-over-six `f6`, MSE, rotation) | A, Q | The dump tool is the right instrument for Qwen4 KV representation study. The `f6` writer is Inkling production's choice and is a quantization-policy decision per model |
| 0012–0023 | K8V4 and KIVI-5 KV formats | I | Experiments for Inkling's cache pressure. Qwen4 has 10 QSA layers and an NVFP4 cache by design. Basalt already ships K8V4/K8V5 for `qwen4exp` (struct comments) |
| 0024 | Chat completions name `context_length_exceeded` | D | Touches `serve/api/handler.py`; applies alone on the pin [M]. Check for upstream overlap before carrying |
| 0025–0032, 0050–0052 | Serve: batch admission interleave, slot parking, structured cache lines, prefix-cache observability, stride and message-boundary checkpoints, shared checkpoint pool | A or S | Files are `src/program/serve/*` and `serve/*.py` (model-agnostic engine-side serve). `qwen4exp` also has its own `conversation_snapshot/state` and `serve/` (`qfn_*`). Overlap with upstream unknown [U]. Needs a per-patch diff read against `qwen4exp/serve` |
| 0033–0034, `patches-fuse/*` | `BASALT_INK_FUSE`: decode glue-kernel fusion (combine v2, ctrl chain, window combine) | A | Inkling decode graph. `qwen4exp` has `hc_fused.cu`, `fused_gr_body.inc`, `mid_chain.cu`. Fusion *ideas* port; code does not. Basis for backlog #2 and #3 |
| 0035–0038, 0040, `patches-expert/*` | XT: expert tile grid-stride, L2 bulk prefetch, multi-chunk NVFP4 and MXFP8 stages, small gate-up | I (technique A) | `expert_tile.cuh` is not linked by `qwen4exp` [V]. Qwen4 expert shape is 2048→512→2048, 256×top-8. These guide a new kernel (backlog #1); nothing is lifted |
| 0039, 0041 | Draft log traces; batch speculation bounds | A | MTP drafter differs from DSpark. Observability and bounds logic is generic. Read diff |
| 0042–0045 | `BASALT_DSPARK_KV` int8/nvfp4 drafter KV, `DSPARK_W f6` | I | DSpark is Inkling's drafter. Qwen4 uses its own 1-layer MTP with its own cache. `qwen4exp` already rings the drafter KV (`QsaState.kv_mode 2`) |
| 0046–0047 | `alloc_trace`: force-included cudaMalloc logger, graph-instantiate memory | D | Stand-alone header; would help the VRAM-reserve unknown (R) in VRAM_BUDGET.md. Check that 0047 applies on the pin (fails alone: it is cumulative on 0046) |
| 0048 | Size the KV pool again after load from the card's real free memory | S | `qwen4exp` has `KvArena` (elastic VMM-backed pages) and `cache_size.cpp`, which sizes sessions from free memory [V]. Compare behaviour before carrying anything |
| 0049, 0053 | Batch-window graph cache holds a byte budget; makes room before an instantiate | A | `batch_driver.hpp` is shared and linked by `qwen4exp/serve` [V]. Graph memory is exactly the unknown reserve. Candidate |
| 0054 | `BASALT_STALL_S` no-progress limit | D | `src/program/serve/protocol.cpp`; generic watchdog. Read diff |
| 0055–0071 (Viper) | Tiled NVFP4 expert layout, d1 attention probes and SoA reader, noise probes, experts bench | I (method A) | The method (probe, bound, then fuse) matters. Kernels target Inkling's experts and attention. Viper's own finding that fused experts are "bounded at about 1% of a window" for Inkling does not transfer; Qwen4's active experts are smaller, so the bound may differ [H] |
| 0201 (prefill) | Block-scaled FP8 QK and PV prompt attention | A, Q | Prefill throughput lever (Inkling baseline 12,123 tok/s at 39K cold). QSA prefill differs. Changes numerics |
| `patches-iq/*`, `patches-ratfire-iq/*`, `patches-ultra/*` | IQ/Q2_0 expert decode, GGUF converter for Inkling | I | Qwen4 experts are native NVFP4. `tools/convert` already has a Qwen4 checkpoint path |

## Summary [H]
- Carry now: nothing. The Qwen4 pin needs only PR #1257 (not RATFIRE).
- First candidates after a first-light run: 0046/0047 (allocation trace), 0054, 0024, 0049/0053.
- RATFIRE's value for Qwen4 is its **method and instruments**: the load and quality harnesses, the profile-then-bound discipline, and the KV dump and parity checks. Its kernels are mostly Inkling-geometry.
- Each carried patch needs: diff read, apply check on the pin, CPU tests, and (for Q rows) a numerical gate in QUALIFICATION_PLAN.md.

## Harness reuse (tools in the Inkling repo) [V: directory listing]
`tools/inkling2-load`, `inkling2-quality`, `inkling2-workload`, `inkling2-agentic`, `inkling2-metrics`, `inkling2-gpu`, `nvfp4-accuracy`, `kv-tier-arith`, `ratfire-*`. They assume Inkling's tokenizer, context length, reasoning dialect and speculative metrics. The corrections required are listed in QUALIFICATION_PLAN.md.
