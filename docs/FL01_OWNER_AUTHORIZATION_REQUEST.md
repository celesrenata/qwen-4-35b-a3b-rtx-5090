# FL-01 owner authorization request (NOT AUTHORIZED, NOT RECORDED)
Nothing in this repository records an authorization. An authorization covers one run of one frozen plan. Evidence: `docs/FIRST_LIGHT_READINESS.md`, `docs/FL01_HOST_PREFLIGHT.md`, `docs/SM120_BASELINE.md`.

## Accepted decisions
D1 GPU host `esnixi`. D2 build host `gremlin-1`. D3 artifacts `/var/lib/foxfire/`. D4 prompt authority `encoding_qwen4.py`. Toolchain CUDA 13.3 (13.5 is a separate candidate branch). Window: 30 minutes, `run 1500`, deadman at +300 s. Reference model R0-Basalt.

## Identities (built and recorded)
| | |
|---|---|
| Revision | the commit containing this file (main, not pushed); the staged tree records it in `.foxfire-revision`, and the LIFTOFF report states it |
| Engine | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2`, `bin/basalt` SHA-256 `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` |
| Runtime closure | 18 paths, manifest SHA-256 `2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3` (`results/firstlight/closure-manifest.txt`) |
| FL-01 interpreter | `/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env` |
| Window tool | `/nix/store/73x5bi2hlr8k9hcaa9zpqyhb2vf353vj-qwen4-window` |
| Serve interpreter (FL-02..04 only) | `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env` |
| Pack | `qwen4-radixark-nvfp4-text.basalt`, 44,442,523,556 bytes, SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (re-hashed on esnixi: match) |
| Closure export | `~celes/foxfire-incoming/foxfire-closure.nixexport`, SHA-256 `cea4bde4005e19fb56f4b83f5a1e6104a0eecce8dc872c4ab6f61aaf7e7b49ad` (6 store paths) |
| FL-01 spec | canonical SHA-256 `54e38ed1e477a09f47fbd972dbbf1d84936ed2ae55817aebb1f2bf4061c01b80` |
| FL-01 `plan_sha256` | `e0d0cb42f10d35e9624f3d4dc305564d0e8aa513b986216856beab1d7128a8bf` for `FOXFIRE_RUN_ROOT=/var/lib/foxfire/runs/fl-01-r1` |

## Part A: remaining root step (no GPU, production keeps running)
Done without root: build, tests, closure export, pack copy and hash, repository checkout, all under `~celes/foxfire-incoming` on esnixi. The account has no passwordless sudo and is not a Nix trusted user, so the owner runs, on esnixi:
```
cat ~celes/foxfire-incoming/repo/.foxfire-revision          # must equal the revision in the LIFTOFF report
sudo bash ~celes/foxfire-incoming/repo/tools/deploy/foxfire_root_stage.sh "$(cat ~celes/foxfire-incoming/repo/.foxfire-revision)" e0d0cb42f10d35e9624f3d4dc305564d0e8aa513b986216856beab1d7128a8bf
```
It imports the six store paths (root is trusted; no signature or configuration change), creates `/var/lib/foxfire/{repo,packs,engine,runs,stage}` as `vllm:vllm 0750`, moves the pack in by rename, copies the repository, adds GC roots in `/var/lib/foxfire/engine/`, runs the verifier as `vllm` (must print `STAGING OK`, hashing the pack), writes `/var/lib/foxfire/stage/fl-01.env`, freezes FL-01 to `/var/lib/foxfire/stage/fl-01.plan.json` and refuses if `plan_sha256` differs from the value above. It ends with `FOXFIRE PART A COMPLETE`.

## Part B: authorize (still no GPU; the owner only)
Read `/var/lib/foxfire/stage/fl-01.plan.json` first. Then:
```
cd /var/lib/foxfire/repo
sudo -u vllm env $(cat /var/lib/foxfire/stage/fl-01.env) /var/lib/foxfire/engine/foxfire-python/bin/python3 -c "import sys; sys.path.insert(0,'tools'); import foxfire_env; from foxfire_quantize import ledger; \
  ledger.record_authorization('gpu:fl-01-load-greedy', '<name>', note='<window>', experiment_id='fl-01-load-greedy', plan_sha256='e0d0cb42f10d35e9624f3d4dc305564d0e8aa513b986216856beab1d7128a8bf')"
sudo -u vllm env $(cat /var/lib/foxfire/stage/fl-01.env) /var/lib/foxfire/engine/foxfire-python/bin/python3 tools/quantize/experiments.py check-gpu fl-01-load-greedy   # READY, consumes nothing
```

## Part C: the maintenance window (separately approved; it stops Inkling)
Authorizes: stopping `inkling2-rtx.service` once, running the frozen FL-01 plan once on GPU 0, and the automatic restoration. Not: other experiments, OmniRoute, Inkling's unit or files, a second run.
```
W=/var/lib/foxfire/engine/window/bin/qwen4-window; P=/var/lib/foxfire/engine/foxfire-python/bin/python3; X=/var/lib/foxfire/repo/tools/quantize/experiments.py
sudo $W record-prod                                   # read-only record of production; read it
sudo env $(cat /var/lib/foxfire/stage/fl-01.env) $W run 1500 --precheck $P $X check-gpu fl-01-load-greedy -- -- $P $X execute fl-01-load-greedy
```
`sudo env $(cat ...)` matters: plain `sudo` drops the `FOXFIRE_*` variables, and the executor's re-freeze inside the unit would then fail after production had already stopped.

What happens, all on the host without SSH: (1) the precheck confirms the unconsumed authorization for exactly this plan, before anything stops; (2) `run` refuses unless production is active, healthy, has 0 established connections, nothing is armed, and the lease is held; it records production; (3) it arms the deadman (1,800 s) and watcher, stops Inkling, waits for GPU memory under 1,500 MiB; (4) it starts `foxfire-fl.service` as `vllm` under `flock -n` on the lease, `RuntimeMaxSec=1500`, SIGINT then SIGKILL after 90 s, `ExecStopPost=restore-prod`; (5) the executor re-freezes, requires and consumes the authorization, runs `--version`, the one-token smoke and two 64-token greedy runs; (6) on any exit `restore-prod` starts Inkling and the watcher verifies health, `ExecStart` identity, GPU ownership and `/v1/models`. Log: `/var/lib/qwen4-rtx-exp/window/window.log`. Manual stop: `sudo $W close --reason manual`. Status: `sudo $W status`.

## Afterwards (CPU)
```
$P tools/firstlight/validate.py /var/lib/foxfire/repo/results/experiments/fl-01-load-greedy/<UTC time>/result.json --json fl-01.validation.json
python3 tools/firstlight/decode_output.py /var/lib/foxfire/runs/fl-01-r1/fl-01 --pack <the pack>
```
`actual_gpu_weight_residency` stays `unevaluable` until a person reconciles the engine's `experts live in VRAM` line with the sampled memory. FL-02 to FL-04 need separate requests (`docs/FL02_04_CAMPAIGN.md`).
