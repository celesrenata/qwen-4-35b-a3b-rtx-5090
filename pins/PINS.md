# Pins (every external input, by immutable identifier)
Captured 2026-12-04 (host `stabulous`). Upstream moves hourly; re-verify before any build.
Three independent dependency profiles resolve these into complete sets: `pins/reference.lock`, `pins/radixark-repro.lock`,
`pins/foxfire-candidate.lock` (file manifests in `pins/manifests/`, verifier `tools/quantize/lockfiles.py`).
Rule: the **Active baseline pins** table has exactly one row per input name. A newer upstream revision never replaces a
baseline row; it goes in **Observed upstream state** and enters a profile only by an explicit decision.

## Active baseline pins
| Input | Identifier | Status |
|---|---|---|
| jesdga95/basalt `main` | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` | contains PR #1242 (merge `16f92be45711c44076f46e86e43707903792739b`, 2026-12-04T01:17:57Z); engine and converter baseline |
| basalt PR #1257 (F32 PLE scale) | `378b60aa5962bbc01d092641959018cb6d7216de` | head the patch series was taken from; carried as `patches/basalt/0001-*.patch` (SHA-256 in `pins/radixark-repro.lock`). Required to convert the RadixArk checkpoint |
| basalt PR #1258 (qwen4exp GGUF) | `5772b8e84038064f86d54643faea5e9a91197cc3` | GGUF path only, not on the safetensors path; not applied |
| Qwen/Qwen4-35B-A3B | `c06f0c19d9411aba77f8d5948f69ae825c7161cb` | 33 shards, 105.87 GiB; per-file SHA-256 in `pins/manifests/qwen4_c06f0c1.manifest` |
| RadixArk/Qwen4-35B-A3B-NVFP4 | `7d83fac3c8f038eebf69d6373e332853fb5001a7` | 11 shards, 43.70 GiB; all shards verified locally against the manifest |
| local-inference-lab/Qwen4-35B-A3B-NVFP4 | `42496ec4a707b56858943534cf3cd5b5aab93f15` | 7 shards, 42.54 GiB; comparison point only |
| inkling-2-mini-rtx-5090 | `d69eaae` (branch `ratfire3-dspark-nvfp4`) | RATFIRE series source |
| NVIDIA/Model-Optimizer | `3ef84ecd95b4ffa8fa8f972b2dde8231ca0fe8e2` | registry baseline (2026-12-04 02:44Z). Adapter work uses the profile commits below, not this row |
| ModelCloud/GPTQModel | `1c34e2fbbf75739a19fb7921544370897431c0ff` | survey only |
| vllm-project/llm-compressor | `258560ba1a598d9e2bb6f6dcaedd46adea8b6d4c` | survey only |
| li-yifei/gguf-to-nvfp4 | `9a9b33f328c61bf4256a14c49ca2198d8acf91c2` | survey only |
| IteraCompute/qwen4-27b-nvfp4 | `9a118da85382d53b4527e688e56d0e75c9277e5f` | unreachable (HTTP 401) at registry time; unverified |
| Qwen/Qwen4-35B-A3B-FP8 | `4d35041fcd017a5608bd83bb65388757919d029c` | comparison point only |
| nvidia/Qwen3.8-Flash-Next-NVFP4 | `fc694b54fb0174e0913e6adf86691ef85a4ead47` | comparison point only |
| NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments | `1355db6a052410cfd62085d94b58866fd0f2c3c5` | registry could not confirm QAD content; unverified |

## Profile-specific ModelOpt commits (not duplicates of the row above; each belongs to one profile)
| Profile | Identifier | Meaning |
|---|---|---|
| reference | `e2f328a19de789e73b91aca2908042388cf6d496` | tag `0.48.0` (identical to tag `0.48.0rc2`) |
| radixark-repro, foxfire-candidate | `56e8d564db99ef02b7a8caf672c13e026a59ee4b` | commit RadixArk's README names as `v0.48.0`; not the tag. 463 ahead, 11 behind `e2f328a`, merge base `e862bdf` (`0.48.0rc0`) |

## Observed upstream state (not adopted; recorded 2026-12-04)
| Input | Observed identifier | Relation to baseline |
|---|---|---|
| jesdga95/basalt `main` | `59183ab50d5614fcc93497a2f79a9947c10e573e` | 1 commit ahead of baseline |
| basalt PR #1257 head | `8e6e9af396a3efe89d7f062203096bfa565d6542` | head moved: `378b60aa` (baseline), then `4e83ad12`, now `8e6e9af`; 3 files changed |
| Qwen/Qwen4-35B-A3B | `849378c8db0d4537b7c6731738147378729d8920` | content-identical to baseline except README.md (docs/CHECKPOINT_COMPARISON.md) |
| NVIDIA/Model-Optimizer `main` | `8667e5dff0629dc0e7546e4ef73d416c2ffe4d46` | newer than every ModelOpt pin above |
## Observed upstream state, PHOENIX (recorded 2026-12-06; not adopted into the control or UP profiles)
| Input | Observed identifier | Relation to baseline |
|---|---|---|
| jesdga95/basalt `main` | `a8c99e072946458da9744423202cb2d3795cefa9` | PHOENIX UP07-R0D candidate source (`pins/upstream.lock`, `phoenix_*` rows); 478 commits after UP `bd262913`, 122 after tag `v0.7.0` |
| jesdga95/basalt `v0.7.0` | `bf55f01d0fcaa512f683524e24eaae744f4209d8` | not selected: lacks `97c10413a41a014a9163adab86623cc8c01d2a07` (hc-read scratch overlap, #1540) |
| basalt PR #1494 / #1445 / #1554 heads | `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9` / `bb0270b3072124695c035294e596919919582046` / `12188917f1fd661dd59e5cf9653580fc773e1998` | all open; GRIDLOCK candidates, analysed in FEAT-002 |
| basalt PR #1257 head | `f7d1c1af14a4394c23c0685234e369fb80d76144` | head moved again; equivalent behavior already on main via `de4fbc0df1f1a2e36be9c14385870226bad103d3` |
| HF jesdga/Qwen4-35B-A3B-Basalt | `8d5b27684bcfd9c4950f443ac727a8802716aa4d` | moved from `5ce31031...`; a different (calibrated-expert) pack, not R0 |
