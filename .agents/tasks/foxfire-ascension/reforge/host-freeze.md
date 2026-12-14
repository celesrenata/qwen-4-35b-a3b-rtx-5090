# PHOENIX Stage 1 REFORGE: host freeze record

Branch `reforge`, staged tree commit `f6da79d701b41bb6fc8dcb1fda084b1bd7a15360`. Host: esnixi (root@192.168.133.3). No GPU use, Inkling not stopped, 0 authorizations recorded or consumed, no push.
Re-verified live on esnixi in this step (host manifest, scripts, env, ledger, engine, closure, packs, Inkling); the freeze and preflight runs are the records in `results/phoenix/reforge/host/` and `/var/lib/foxfire/phoenix/reforge/freeze/`.

## Hashes
| Item | sha256 |
|---|---|
| CPU-certified manifest `results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans.json` | `2b81211ed88661ff2c8e6e8837846c2ad2523fc19cf923fd7bb6bce44c691324` |
| Host-frozen manifest `/var/lib/foxfire/stage/ph-host-frozen-plans.json` | `4a2492d623b6025568551dd46031543a97b081f40c0fe921849ab3c901d7b33a` |
| Plan W1 `phoenix-stage1-w1-v2` (cap 6,100 s) | `3fea3538551c4e787bd4dc4d194e3e638ff790730c0f5020f4bcb716c9ac1698` |
| Plan W2 `phoenix-stage1-w2-v2` (cap 4,900 s) | `3c5ed25dff0869912b002f6b06ae493b8c81d68756bd5dc5cc78d009c2cad73b` |
| Plan W3 `phoenix-stage1-w3-v2` (cap 5,700 s) | `62eb356fd742804f6f8ff9eeba99318a2dab7fb1bd4b8a358e60eed1aa2b09e9` |
| Archive `foxfire-phoenix-f6da79d.tar` | `1f252625ef912157eaaf912537c32f6f76ccaccbbc911d5075d903a2ec9abd55` |
| Tree (fc-window rule) | `c2e1357097f239a52b31bd60be7eced418ec68fe0524f16faaf7b3051d2a6aed` |
| `ph-campaign.env` | `1eb6cc3ebb03df368bb61b2834afebe1f10f496b003e55f3acc5442e5829d79a` |
| `ph-authorize.sh` | `1c2b62793bffff6b88fd209d7273260bae26db01a536689fab54872562782f66` |
| `ph-window.sh` | `b761909553e9fa5774a928388b14f2b52f0aa57dcae73aa59c05ee7a9a0c3721` |

The host manifest differs from the CPU manifest only in `plans[].plan_sha256` and `host_frozen`. Windows total 16,700 s against the 17,200 s ceiling.

## Verification
- Engine `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0`: `bin/basalt` sha256 `8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297`; `nix-store --verify-path` rc 0; closure 18 paths, equal (paths, narHash, narSize) to `results/phoenix/ignition/u7-closure-manifest.txt`.
- Pack R0 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (44,442,523,556 B), full sha256 recomputed on host.
- Pack R0D `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` (45,241,546,237 B), full sha256 recomputed on host.
- Double freeze (`campaign.py freeze` as vllm, rc 0 both): `freeze-a.json` and `freeze-b.json` both `4a2492d6...7b33a`, byte-identical.
- Preflight (`campaign.py validate` windows 1..3, authoritative ledger): only failure is `no unconsumed authorization for this experiment`. `ph-window.sh s1 1..3` passes all identity checks and stops at the verifier arm gate.
- Ledger `/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md`: vllm:vllm 0640, inode 820033, nlink 3, sha256 `16c2802f...f3174c74`, unchanged. No recursive chown or chmod anywhere.
- Inkling `inkling2-rtx.service` active, MainPID 3909065, throughout.

## Staged paths (esnixi)
- `/var/lib/foxfire/phoenix/reforge/foxfire-phoenix-f6da79d.tar`
- `/var/lib/foxfire/phoenix/reforge/tree` (root:vllm, dirs 0750, files 0640)
- `/var/lib/foxfire/phoenix/reforge/freeze/` (freeze-a/b, validate-w1..3)
- `/var/lib/foxfire/stage/ph-host-frozen-plans.json`, `ph-campaign.env`, `ph-authorize.sh`, `ph-window.sh`
- Old package left in place and marked: `/var/lib/foxfire/phoenix/stage/SUPERSEDED-NOT-EXECUTABLE.txt`
