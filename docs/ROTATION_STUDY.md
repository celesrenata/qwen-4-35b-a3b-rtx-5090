# Rotation and long-context correctness (IGNITION section 6)
Code: `tools/quantize/rotation_study.py`; tests `tests/quantize/test_rotation.py` (27); data `results/ignition_kv/rotation_study.json`. CPU only, float64 for the equivalence tests.

## Physical layout, from the engine [S]
`src/models/qwen4exp/kernels/native_rope.cu:49-66`: head_dim 256, `n_rot = 64`. Rotary pair `p` (0..31) is channels `(p, p + 32)`; channels 64..255 are copied through. IMRoPE (sections 11/11/10/0, `mrope.hpp`) only chooses the position stream (t, h or w) of each pair, and for text all three are equal. This is the half-split pairing, not interleaved pairs; a rotation study that assumed interleaved pairs would put its subspace boundary in the wrong place.
What the engine does today with `--kv nvfp4` (`decode/layer.cpp:1176-1240`): K is RMS-normalised, RoPE'd, then passed through a 256-point Hadamard `H` over **all 256 channels**; V goes through `H`; Q is normalised, RoPE'd, then `H`; the attention output goes back through `H` before the output projection. So the native rotation is r256 applied **after** RoPE to K, V and Q. `--kv nvfp4` has no r0 option.

## Mathematics that decides what is allowed
- Scores: for any orthogonal `T`, `(Tq).(Tk) = q.k`. A transform applied to q and k **after** RoPE is exact. The cache stores post-RoPE keys, so position is already baked in, and `T` (position independent) can be applied at write time.
- A transform applied **before** RoPE is exact only if it commutes with `R(pos)` for every position. That holds when `T` acts inside the non-rotary subspace, where `R` is the identity. A Hadamard over any rotary channel does not commute.
- Values: `out = sum p_i v_i`, so rotating V by `T_v` and the output by `T_v^T` is exact for any orthogonal `T_v`, independent of the Q/K transform.
- A block of the transform is defined only where it fits inside the chosen subspace: a 128-point or 256-point Hadamard cannot be restricted to the 64 rotary channels, and a 256-point one cannot be restricted to the 192 non-rotary channels. Those variants are reported as **not justified**, not evaluated.

## Unquantised equivalence, established before any quantization measurement [S, float64]
Every justified variant reproduces plain attention to 1e-15 when applied after RoPE (all 7 justified variants; the table's first columns). Applied before RoPE, only the two non-rotary-only variants stay exact; all others differ by 0.6 to 0.7 (absolute, on unit-variance data). The tests assert both directions, so the study could not have passed with a wrong layout.

| variant | exact after RoPE | exact before RoPE | mixes rotary and non-rotary | f6 rel L2 | legacy rel L2 | legacy attn KL |
|---|---|---|---|---:|---:|---:|
| r0@all | yes (0e+00) | yes (0e+00) | no | 0.365 | 0.405 | 0.314 |
| r16@all | yes (9e-16) | NO (6e-01) | no | 0.358 | 0.431 | 0.690 |
| r16@rotary | yes (7e-16) | NO (6e-01) | no | 0.295 | 0.334 | 0.216 |
| r16@nonrotary | yes (1e-15) | yes (1e-15) | no | 0.408 | 0.475 | 0.703 |
| r128@all | yes (2e-15) | NO (7e-01) | yes | 0.235 | 0.351 | 0.190 |
| r128@rotary | not justified | | | | | |
| r128@nonrotary | yes (1e-15) | yes (1e-15) | no | 0.407 | 0.487 | 0.421 |
| r256@all | yes (2e-15) | NO (6e-01) | yes | 0.200 | 0.228 | 0.062 |
| r256@rotary | not justified | | | | | |
| r256@nonrotary | not justified | | | | | |

The error columns come from **synthetic** K/V/Q (per-channel scale spread, six outlier channels, partial RoPE applied; 4,096 keys, 64 queries, one seed). They show only that the harness runs and that, on data built to have outlier channels, the native r256 and f6 help. They say nothing about the real model, whose channel statistics are unknown until captured (KVX-03). Do not read the ordering of the variants as a result.

## Compatibility checks
| Concern | Finding |
|---|---|
| RoPE ordering | rotation after RoPE is exact; before RoPE only the non-rotary-only variants are. The engine rotates after. Tested. |
| Sparse indexer selection | The indexer scores FP32 pooled keys it builds from its own projection (`native_qsa_indexer_append`), not the quantized K cache, so KV rotation or writer policy does not enter the selection of a given layer directly. Quantization error in earlier layers changes later layers' activations and so their selections; that is an end-to-end effect and is not bounded by an operator test. |
| MTP | The drafter's K/V state is created with the same flags (`mtp/load.cpp`): under nvfp4 it uses the same rotated nvfp4 rows, so the rotation must be identical for drafter and backbone. Under k8v4/k8v5 the drafter uses INT8 with no rotation. |
| Prefix caching and checkpoint restore | Cells are stored rotated and quantized; `H` and the writer are position independent and a cell's bytes depend only on its own row, so restoring bytes is exact. A cache written under one (format, rotation, writer policy) must not be read under another: the cache identity has to include all three. F1 to F3 write different bytes into the same wire format, so a prefix cache that ignores the writer policy would silently mix them. |
| Speculative rejection and rollback | Scale groups and the Hadamard act within one cell's 256-channel row, so rewriting a cell cannot change another (tested). Rolled-back cells are overwritten whole. Bit-exact restore on a GPU is KVX-06. |

## Scope of offline comparisons
Offline comparison of captured Q/K/V at 512K and 1M establishes **local operator error only**: the error of attention and of K/V storage given fixed inputs. It does not establish that the quantized model behaves like the BF16 model end to end, because an error in layer *n* changes the activations, and therefore the keys, values and sparse-indexer decisions, of every later layer, and these cannot be reproduced from captured inputs. End-to-end long-context qualification stays a separate, mandatory requirement (`KVX-07`, `docs/QUALIFICATION_PLAN.md`): needle retrieval at 16K to 256K live, 512K and 1M by capture-replay with paired confidence intervals, and a 1M comparison that is explicitly not an equivalence claim.

## Candidate decision rule
A rotation variant becomes a candidate only if (1) its unquantised equivalence test passes in the order the engine uses, (2) it is compatible with the cache-identity and rollback rows above, and (3) captured real Q/K/V show a lower attention-output error and KL than r0 and than native r256 at equal bytes. None of the variants has real-data evidence yet. The engine's r256 stays the baseline; any change to it means an engine patch, since `--kv nvfp4` has no rotation switch.
