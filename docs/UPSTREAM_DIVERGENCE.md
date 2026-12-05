# Source delta: control 53aa09a6 versus upstream bd262913 (OVERDRIVE phase 2, FEAT-001)

Question: UP (bd262913 + patch 0004, 91d60ed1) and the control (A, 53aa09a6) produce the same first 20 generated ids and then differ at index 20 (0-based, of 128) on the 8K coding prompt at c256 with MTP speculation on. Draft acceptance is 0.766 (UP) against 0.871 (control). Which source difference can cause it, and what does each candidate predict?

Evidence classes used below: **source-derived** (read from the two trees, `git diff`, `CMakeLists.txt`), **engine-log claim** (stdout/stderr of Campaign O o-07, parsed by `tools/wildfire/divergence.py`, results/wildfire/overdrive2/divergence-existing.json), **CPU model** (`tools/wildfire/hc_contracts.py`, results/wildfire/overdrive2/hc-contracts.json; synthetic activations, a bound and not production error). Nothing in this document is a measured GPU result of phase 2. `git diff 53aa09a6 bd262913` touches 178 commits; the qwen4exp, kernel and prefill paths are about 70 of them.

## What the existing runs establish (engine-log claim, measured ids)

| Fact | Source |
|---|---|
| Same prompt (7663 ids), same flags, same pack. First differing generated index is 20 (control id 369, UP id 3425; the three ids before it agree). After index 20 only 5 of the next 107 positions agree, so the texts differ for the rest of the run. | divergence-existing.json |
| Control against ghostwire (patch 0005) at c1024, 32 ids: identical. The control is self-consistent across a prefill chunk change and a source-only patch over index 20. UP has no c1024 run. | same |
| Placement is equal: 10240 resident experts, `on the CPU 0`, 30 prefill chunks, 10240 cache slots on both. PR 1337's expert-placement explanation (a CPU expert rounds differently from the GPU) does not apply to this pair. | stderr of both runs |
| The log line `decode device-planned tail + grouped kernels` (UP) against `decode grouped kernels` (control) is **not** a runtime difference: both runs log `the device-planned MoE tail is off: every expert is resident`. The line reports `dec_moe_layer_ok`, which PR 1293 widened. | stderr line 251 of both |
| Captured verify windows: UP records 229 programmatic dependent launches for every window width (1..4, stderr lines 253..256); the control records 360 (1 token) and 410 (2, 3 and 4 tokens). The graphs differ in structure, consistent with the fused hc read and the mid chain replacing separate kernels. | stderr lines 253..256 |
| The stdout carries no per-round order, only histograms. For UP, index 20 lies in round 8..19 of 70 and for the control in round 6..18 of 67 (earliest/latest from the accepted-per-round histograms). Whether it sits in a T>1 or a prompt-lookup window cannot be decided: 5 of UP's 70 windows are T1 and 9 are lookup windows. `--draft-log FILE` (one line per window: width, accepted, ms) would settle it and is already a flag of both engines. | divergence.py `round_bounds` |
| The acceptance gap is not like-for-like: after index 20 the runs generate different text, so 0.766 and 0.871 describe different continuations. UP also proposed 77 drafts against 70, so its windows differ. Drafting numerics (UP drafts through `dec_draft_hcf`) can change acceptance without changing any verified token. | divergence.py `acceptance_note` |

PR 1349 (PLE leak on slot reuse) is irrelevant to a single `generate` request: no slot is reused. PR 1341/DFlash2 is not used: the R0 pack has no DFlash2 section and the log shows MTP drafting (`mtp ... ms/round`, 279 MiB). PR 1227 (chunk_plan tail) is discussed in the table below.

## Candidate causes, ranked

Ranking key: (a) can the difference flip a greedy token (is it arithmetic on the verified path, applied at every token), (b) would it also move acceptance, (c) what the evidence rules out. A "near tie" is required for any rounding-level difference to flip a greedy token; the stdout has no logits, so the margin at index 20 is unknown (the teacher-forced cells record it).

| Rank | Candidate | Control | Upstream | Can flip a token | Moves acceptance | Class and status |
|---|---|---|---|---|---|---|
| 1 | Recurrent state through the mid chain and `dec_gdn_rec` (`a9e55be2`, `828a8296`) | at 2048 wide the GDN middle is seven kernels (conv, gates, z, gdn step-norm, q8_1 ... per the message of `828a8296`) from the `native_*` files compiled with `--use_fast_math` | `mid_chain_a3b.cu` includes hc_fused.cu, dense_tc.cu and gdn_window.cu in one translation unit built WITHOUT fast math, with `div_approx_ftz` redefined to `div_approx_ftz_rec` in the recurrence; the fallback `dec_gdn_rec` is a three-kernel middle. Both upstream commit messages state "greedy output is unchanged" (a claim from their hardware, not reproduced here) | yes. The GDN state is carried from token to token, so a per-step rounding difference accumulates with position; this is the only candidate whose error grows with decode position by construction | yes, for the draft rows that share the kernels | source-derived. Isolated on GPU by the `gen-updiag-nomid-*` and `tf-updiag-nomid-*` cells |
| 2 | Dense projections on tensor cores (`9b716a9e`, `828a8296`): GDN z and QSA k/v (and the mid chain's qkv, z, ssm_out) run on `dense_tc` | `native_mmvq` dp4a, fast math | `dense_tc.cu` int8 `mma.sync`; header: "the terms are the native kernels' math with fewer roundings, not their bits" | yes, at near ties, in every layer and window | yes | source-derived. The `nomid` switch does not isolate it (the batch window still uses `dense_tc`); only a build that disables `dense_tc` would. Not written: it needs a per-shape fallback that the source does not expose, see Open items |
| 3 | Fused hyper-connection read (`14ce5c12`): `hc_fused_a3b.cu` replaces the three `hc8_gr` kernels, 2 reads per layer | fp32 activation x int8 weight, sequential fp32 fma per group of 32 (4 per chunk in the up kernel), `expf` (accurate, `hc8_gr.cu` is not on the fast-math list) | the up read is `mma.sync.m16n8k16` f16: the int8 weight converts exactly, the activation is split into f16 hi + f16 lo (about 21 bits), hi and lo chains per group, `acc = fma(scale, gh + gl, acc)`; sigmoid with `__expf`; whole file built without fast math. It is **not** an 8-bit activation: the header's "8-bit" refers to the weight copies, and the header's own wording is that the outputs "are not the bf16 kernels' bits" | yes at near ties; CPU model bound below | yes | source-derived + CPU model. Isolated on GPU by the `gen-updiag-nohc-*` and `tf-updiag-nohc-*` cells |
| 4 | Prefill chunk plan (PR 1227, `3536659f`): `one_card_chunks` keeps the original balanced chunk when the head chunk is not smaller | tail rule `head = head_chunk` unless `head >= want` | `tail_want > head_chunk` gate | only through the prefill state; both runs split the prompt in 30 chunks and the first 20 ids agree | no | source-derived; not excluded. The `pf-*` cells compare the distribution after the identical prompt at c256 and c1024 |
| 5 | Solo versus batch GDN bits (`9c51e137`) | n/a | chain stops after the recurrence where `dense_tc_layout` differs from the one-tile order, which happens below 160 SMs | **no on this hardware**: the RTX 5090 has 170 SMs, so the chain's output order is dense_tc's | no | source-derived, excluded |
| 6 | Device-planned MoE tail (PR 1293) | grouped kernels | the same grouped kernels: dm_ is null in both runs | no | no | engine-log claim, excluded for this run (all experts resident) |
| 7 | Slot PLE leak (PR 1349), DFlash2 (PR 1341) | n/a | n/a | no | no | not exercised by a single `generate` request with the MTP drafter; excluded |
| 8 | Speculative sampling error | spec 0 and 2 identical per the engine's contract | same | would show as UP spec 0 differing from UP spec 2 | n/a | no UP spec 0 run exists: **the first cell to run** (`gen-up-c256-s0`) |

## CPU bound for candidate 3 (hc_contracts.py)

Models of the two contracts on the real hc8 tensors of layers 0, 19, 39 and the output hc, float32 emulation against a float64 oracle (T=4 synthetic N(0,1) activations; with the previous write applied; sigmoid `expf` against `__expf`; reduction orders not emulated). Per read, relative L2 over all elements, worst of the 7 (layer, half) cells:

| Output | control vs UP model | model vs float64 on the same int8 weights | int8 weights vs bf16 weights (shared by both contracts) |
|---|---|---|---|
| lo | 1.7e-7 | 1.3e-7 (control), 1.3e-7 (UP) | 8.6e-3 |
| mixed | 1.3e-7 | 1.0e-7, 1.1e-7 | 7.9e-3 |
| inject | 1.9e-7 | 1.4e-7, 1.6e-7 | 8.3e-3 |

The arithmetic difference between the two contracts is fp32 rounding noise (a few tens of fp32 ulps where a dot product cancels; max 88 ulps on `mixed` over elements above 1% of the maximum), four orders of magnitude below the 8-bit weight rounding that both share. A single read therefore cannot be the cause by itself unless the margin at index 20 is below about 1e-6 relative. Across about 80 reads per token and the recurrence the effect is larger, but the CPU model gives no support for ranking candidate 3 above candidate 1. Two limits of the model are stated, not hidden: the cn (down) item accumulation order in `hc_fused.cu` is modelled as the control's group contract (the header says it forms R' and x itself), and the hardware `rsqrt` and `ex2.approx` errors are not emulated.

The f16 hi/lo split loses precision for small lo values: a lo part under 6.1e-5 (|x| below about 0.1) falls in the f16 subnormal range, giving an absolute error floor of 2^-25 next to the relative 2^-21. Both are far below the int8 weights' rounding.

## What the CPU evidence supports and rules out

Supports: the divergence is a numerical difference on the verified decode path, not a prefill or placement difference, and not a speculation-protocol difference unless UP spec 0 also differs from UP spec 2 (untested). The recurrent-state and tensor-core projection candidates (1 and 2) are the only ones whose per-token error is not bounded by the CPU model above, and candidate 1 is the one that grows with position.

Rules out for this pair (source-derived or engine-log): expert placement and cache residency (1337 controls hold), the device-planned MoE tail, PR 1349 slot state, DFlash2, solo-versus-batch GDN bits on a 170-SM GPU, the prefill chunk count.

Does not rule out: prefill chunk shapes (candidate 4), the dense_tc projections (2), near-tie flips from any of 1-3 combined. A greedy token flip at one near tie is not corruption; state corruption would show as error growing with position or a flip at a window boundary with unrelated text after it. The text after index 20 is entirely different, which is expected after any flip.

## Open items and decisions for the GPU window

1. Run `gen-up-c256-s0` and `gen-up-c256-s2` first: UP spec 0 equal to UP spec 2 removes speculation as a cause; both different from control spec 0 at index 20 confirms numerics.
2. the `*-updiag-*` cells (switch bisect) use patch 0011 (BASALT_QWEN4_DIAG_DISABLE=hc, mid, hc,mid); flake output `basalt-upstream-diag`, compiled on gremlin-1 (CUDA 13.3), store `/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2`, `bin/basalt` SHA-256 `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` (engine key UPDIAG; the env name is present in the binary; compiled, not run). The patch is 18 lines: `diag_disabled("hc")` gates `dec_hc` in `record.hpp`, `diag_disabled("mid")` gates `mid_ok` in `record_layer.cpp`; it applies after 0004 on bd262913 (`git apply --check`). With both off, the window records the control's unfused read kernels and the unfused GDN middle; whatever difference remains is `dense_tc` and the other 178-commit changes.
3. A `dense_tc` disable switch and a layer dump were not written: dense_tc has no fallback selector exposed per shape in the source (`dense_tc_supported`, `dense_tc_mask`) and a layer dump needs device-to-host copies inside captured verify graphs, neither of which can be exercised on this host.
4. Later upstream main contains `ed511041` (a pinned algorithm per dense prompt product shape so a token's bits do not depend on chunk width). It is outside the owner's PR list and is only a candidate if the `pf-*` cells show a chunk dependence.
