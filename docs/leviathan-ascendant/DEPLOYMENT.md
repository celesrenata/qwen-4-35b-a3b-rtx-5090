# Deployment (LEVIATHAN ASCENDANT)

## What is deployed

* **Active, default profile: `f8d-pf8192` (F8-D).** esnixi NixOS generation `/nix/store/jig42rypf3f4njxrhm434flrdb16jcv9-nixos-system-esnixi-27.05.20261201.c555305`, switched at a gpuq job boundary with `/var/lib/foxfire/gpuq/switch_at_boundary.sh` (switch rc 0, 2026-12-14 03:02). `foxfire-qwen4`, `foxfire-front` and `foxfire-gpuq` are active; `/etc/foxfire/profile` reads `f8d-pf8192`.
* The engine banner of the running service reads `ctx=149504 ... prefill=8192 indexer-fp8 max-running=6 spec=8`, and the engine log reads `indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048`.
* The closure differs from the previous generation only in the `foxfire-qwen4` unit (`nix store diff-closures` printed nothing; the systemd unit diff lists only `foxfire-qwen4.service`).
* esnixi flake repo commit `7c47db8` (`esnixi/foxfire.nix` only; the other uncommitted changes in that repo were not touched). The repo copy is `deploy/foxfire/nixos/foxfire.nix`.

## Profiles installed

| Profile | Engine (sha256 prefix) | Shape | Flags beyond the rc2 line | Level | Routed automatically |
|---|---|---|---|---|---|
| `f8d-pf8192` | fp8b `db185cb2` | 6 × 149,504 | `--indexer-fp8`, `--prefill 8192` | **deployed, qualified** | yes (default) |
| `f8h-hc16x256k` | fp8h `14b9ff52`, `BASALT_QWEN4_OWN_MIN_RING=1` | 16 × 262,144 | `--kv-resident 40960 --indexer-fp8` | qualified, selectable | no |
| `f8-20x256k` | fp8h, ring | 20 × 262,144 | same, 20 slots | qualified for selection with limits (loans persist, 1,335 tasks/GPU-h) | no |
| `f8-12x1m` | fp8h, ring | 12 × 1,048,576, pool 70,000 MiB | same, 12 slots | demonstrated, partly checked, **not fully qualified** | no |
| `crown-rc2-pf8192` | rc2 `54917840` | 6 × 149,504 FP32 | unchanged | rollback, rooted | no |
| `crown-rc2-hc16x256k` | rc2 | 16 × 262,144 FP32 (Profile H) | unchanged | rollback, rooted | no |

The earlier profiles (`c072w-d8`, `af-*`, `integrated-d8`) are unchanged. All engine store paths are rooted under `/var/lib/foxfire/gcroots`. Only one GPU-owning engine runs at a time; the queue runner stops the service for a job and restarts it when the queue is empty.

To select another profile: set `my.foxfire.profile` in `esnixi/foxfire.nix` (or in the host's own module) to the profile key, build the generation, and switch with `switch_at_boundary.sh GEN`. The rollback is `my.foxfire.profile = "crown-rc2-pf8192"` (or `nixos-rebuild switch --rollback`; the previous generation is still in the system profile).

## Why F8-D is the default

All Phase I constraints hold (148 / 148 / 148 validated, 1.029× productivity, throughput ratios 0.97 to 1.006, no context reduction, 10,240 experts, no new critical tool failure), native single-stream is 1.004× RC2, Layer 5 dev and the frozen final split are equal to RC2 (25 / 27 each, same two failures), and the 17.9 % shorter completions come from shorter reasoning on tasks that still validate. The owner accepted the E4 703/720 trade-off. The 128K E4 bucket (261 / 270 against 267) remains a documented residual risk (`RETRIEVAL_AND_CORRECTNESS.md`).

## OmniRoute

The active profile has the same shape as the previous default (6 × 149,504), so no OmniRoute change was needed: `vllm/qwen4-35b-a3b` and `vllm/inkling-2-mini` advertise 148,992 tokens and 6 concurrent. Validated against the running F8-D engine with `tools/phoenix/omniroute_validate.py` (nonce in the prompts; `results/foxfire/omniroute_f8d.json`):

* a prompt of 148,330 tokens through OmniRoute returned 200 (engine `usage.prompt_tokens` 148,330);
* an over-length prompt (153,654 tokens) was refused with the engine's 400 `request exceeds the context window`;
* 6 simultaneous requests: all 200, wall intervals overlap, 400 completion tokens each.

High-capacity profiles are not advertised. If one is made active, OmniRoute's `context_length` and `maxConcurrent` for the two aliases must be changed to match (`PATCH /api/model-capability-overrides`, `PUT /api/providers/<id>`) and revalidated; that was not done because none is active.

## Not tested

* Selecting `f8h-hc16x256k`, `f8-20x256k` or `f8-12x1m` through NixOS and booting that exact systemd unit. Their flags are the ones the probes used, but the unit has `--health-loading 503` and the launcher environment, which the gpuq runs did not.
* OmniRoute behaviour with any high-capacity profile active.
