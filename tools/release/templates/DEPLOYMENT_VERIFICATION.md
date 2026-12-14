# Deployment verification (2026-12-14)

## What was changed

* `esnixi/foxfire.nix` in the host flake repo (commit `9eed0db`, that file only; unrelated working-tree changes in that repo were not touched): default `my.foxfire.profile` is now `f8h-hc16x256k`. The repository copy is `deploy/foxfire/nixos/foxfire.nix`.
* The F8-H, F8-20 and F8-12M profiles no longer set `BASALT_QSA_FP8_BUDGET_MULT` (the qualified runs did not); the profile notes were updated.
* NixOS generation 494 (`/nix/store/yrvv7c7k…-nixos-system-esnixi-27.05.20261201.c555305`) was built from the flake and switched in at a `gpuq` job boundary with `switch_at_boundary.sh` (switch rc 0). The closure differs from the previous generation only in the `foxfire-qwen4` unit (`nix store diff-closures` printed nothing; the unit diff lists `foxfire-qwen4.service` only).
* OmniRoute: the shared `vllm` provider connection `maxConcurrent` 6 → 16; `context_length` for `vllm/qwen4-35b-a3b` and `vllm/inkling-2-mini` 148,992 → 261,632.

## Service checks

| Check | Result |
|---|---|
| Active generation | 494, `/run/current-system` = the built path |
| `/etc/foxfire/profile` | `f8h-hc16x256k` |
| Services | `foxfire-qwen4`, `foxfire-front`, `foxfire-gpuq`, `foxfire-telemetry` active; model state `loaded`, `n_ctx` 262,144 |
| Engine | running executable SHA-256 `14b9ff52…159f32b` (engine process) |
| Pack | `Qwen4-35B-A3B-NVFP4.basalt` (launcher passes the hash-pinned path; benchmark jobs verified `713ac2fb…8cd646c`) |
| Expanded FP8 budget | engine line `indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048`; banner `indexer-fp8` |
| Minimum ring | `BASALT_QWEN4_OWN_MIN_RING=1` in the service process and the engine process environments |
| 16-session capacity | banner `slots 16 × up to 262144 ctx`, `slot-contexts=262144x16`; ledger `logical 4194304 tokens` |
| NVFP4 main KV | banner `kv=nvfp4` |
| BASIN | `kv-resident=40960`, `kv-ram-pool=49152MiB`; ledger lines show `hot 40960 cells per layer = 3600.0 MiB` and the 49,152 MiB host budget |
| DFlash2 | banner `drafter=dflash2 … spec=8`; draft head line in the engine log |
| Prefill | `prefill=8192` |
| Expert residency | `expert cache auto … -> 10240 slots` at load; 10,240 minimum in the capacity run |
| Guard events since the switch | none (no RAM-low, OOM or pool-wait line; the only errors are the deliberate over-length rejections) |
| VRAM / host after load | 3,590 MiB VRAM free after load; about 29 GB used on the GPU at idle with the engine loaded (the 32 GB card), 101 GiB host RAM available |
| Rollback profiles | `crown-rc2-pf8192`, `crown-rc2-hc16x256k`, `f8d-pf8192`, `f8-20x256k`, `f8-12x1m` all present in the module; rc2 (`54917840…`), fp8b (`db185cb2…`) and fp8h engines each have a root under `/var/lib/foxfire/gcroots`; the previous generations 492 and 493 remain in the system profile |
| Queue | empty; the runner restarts the serving engine whenever it is idle |

The final running configuration is F8-H; F8-D was not restored.

## OmniRoute validation through the real endpoint (`results/release/raw/omniroute_release.json`)

| Check | Result |
|---|---|
| Metadata | both aliases report `context_length` and `max_input_tokens` 261,632 (the 262,144 engine context less the 512-token generation reservation) |
| Normal inference, both aliases | 200, 64 tokens each |
| Streaming, both aliases | 200, 63 SSE content chunks and a usage record each |
| Near-boundary | a 260,988-token prompt (advertised limit minus max tokens and margin) plus 69 generated tokens: 200 in 9.9 s |
| Over-length | a 268,131-token prompt: HTTP 400 `request exceeds the context window` in 0.14 s |
| Sixteen distinct simultaneous requests (8 per alias) | 16 × 200, 16 in flight together, longest 9.3 s |
| Seventeen simultaneous | 17 × 200; the extra request's first token arrived at 6.45 s, after the first completion at 4.46 s, so it queued |
| Cancellation and slot recovery | two of four streamed requests closed after 3 chunks; the other two completed; the next 16 requests all returned 200 with 16 in flight |
| Long-context prefix reuse | a 100,083-token conversation, then a follow-up turn: 100,079 of 100,111 prompt tokens cached, 0.22 s against 3.45 s |
| Shared accounting | both aliases use one provider connection, so its `maxConcurrent` 16 applies to the pair; the 17-request test mixed both aliases |

The first complete run (`omniroute_release_run1.json`) differed in one respect: 2 of its 16 simultaneous requests returned HTTP 429. The over-length rejection had run immediately before. Four later bursts of 16 and the full rerun above returned 200 for every request. The cause was not established, and the raw record of the first run is kept.

## Downstream metadata

Menagerie reads model metadata through OmniRoute's `/v1/models`, which now reports 261,632; the Menagerie source tree contains no hard-coded copy of the old context or concurrency values (searched), and no Menagerie file was modified.

## Image input (added after the release verification)

* `esnixi/foxfire.nix` commit `ccbe496`: `--vision dynamic` added to `f8h-hc16x256k` only. NixOS generation 495 built and switched at a `gpuq` boundary; the engine log shows `weights loaded, ctx=262144 images=on`; the closure differs only in the `foxfire-qwen4` unit.
* OmniRoute: two custom model entries (`POST /api/provider-models` for `vllm/qwen4-35b-a3b` and `vllm/inkling-2-mini`, `supportsVision` true) were required; without them OmniRoute answers image requests with HTTP 400 "Provider 'vllm' does not support vision". Metadata after: `capabilities.vision` true, `input_modalities` text and image, `context_length` 261,632 unchanged, `tool_calling` and `reasoning` unchanged.
* Image requests through OmniRoute: 10 of 10 correct (both aliases, 8 concurrent). Corpus rerun with vision on: 148 / 185, 362.6 s, 0 loans, 0 failed requests. Details: `results/release/vision.json`.
* Combos: `hybrid/code` mixes vision and text-only targets, so OmniRoute's vision bridge describes each image as text before routing. Its describe model defaulted to `openai/gpt-4o-mini`, which has no credentials here, so images arrived as "(unavailable)" stubs. Setting `modalityBridgeVisionModel` = `vllm/qwen4-35b-a3b` fixed it: `hybrid/code` image requests now answer correctly. In that path the model sees a text description of the image, not the image itself; requests to `vllm/qwen4-35b-a3b` directly still pass the raw image.
* To revert: remove `"--vision" "dynamic"` from the profile, rebuild and switch; delete the two custom model entries in OmniRoute (or set `supportsVision` false).

## Rollback

Set `my.foxfire.profile = "crown-rc2-pf8192"` (FP32 default) or `"f8d-pf8192"` in `esnixi/foxfire.nix`, rebuild, and switch with `/var/lib/foxfire/gpuq/switch_at_boundary.sh <generation>`; or `nixos-rebuild switch --rollback` to generation 493 (F8-D default). Restore OmniRoute with `maxConcurrent` 6 and `context_length` 148,992 for the F8-D or rc2 default profiles (`results/release/local/omniroute_*_before.json` records the previous values).
