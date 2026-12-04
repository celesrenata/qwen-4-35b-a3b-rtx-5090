# FL-01 owner authorization request (NOT AUTHORIZED, NOT RECORDED)
Nothing in this repository records an authorization. The commands below are for the owner to run, or to authorize an agent to run, one part at a time. An authorization covers one run of one frozen plan. See `docs/FIRST_LIGHT_READINESS.md` for the reasoning and the evidence.

## Decisions needed first
| | Question | Proposed |
|---|---|---|
| D1 | GPU host | `esnixi`, with Inkling stopped for the window |
| D2 | Build host | an x86_64-linux builder, no GPU needed (`gremlin-1..4` are configured builders in `nixos-k3s-configs`; confirm which, and that they are the BeeLink systems) |
| D3 | Artifact path | `/var/lib/foxfire/` |
| D4 | Prompt authority | `encoding_qwen4.py`; the Basalt server template stays a diagnostic |
| W | Window | date, start time, maximum length (proposed 25 minutes of run time inside a 30-minute window: `run 1500`, deadman at +300 s), and who is available during it |

## Part A: build and staging (no GPU, production keeps running)
Authorizes: (1) one `nix build` of the pinned flake on the named builder; (2) on `esnixi`: creating `/var/lib/foxfire/*`, adding the engine, window tool and Python store paths with `nix copy`, copying the 44,442,523,556-byte pack and the repository checkout, and read-only checks. Does not authorize: stopping or restarting any service, using the GPU, editing `/etc` or any NixOS configuration, `nixos-rebuild`, touching Inkling's files or OmniRoute, or running the engine.
Builder:
```
git checkout <revision>; nix build .#basalt .#foxfire-python .#window --print-out-paths
nix build .#checks.x86_64-linux.basalt-cpu-tests .#checks.x86_64-linux.foxfire-tests     # engine CPU tests and this repository's tests on the pinned Python 3.14
python3 tools/deploy/foxfire_stage.py record-build results/firstlight/stage-manifest.json /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
python3 tools/deploy/foxfire_stage.py closure /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2 --out results/firstlight/closure-manifest.txt
```
Expected store paths: engine `fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2`; Python `lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env`; window `qwen4-window` (derivation `269fqwiiggm37xjnr9mzi48yr1jpc0fl`). A different engine path means the pins differ: stop.
Host (as a user who may write `/var/lib/foxfire`; nothing here needs the GPU):
```
df -h /var/lib /nix/store                         # 60 GiB free needed
sudo install -d -o vllm -g vllm -m 0750 /var/lib/foxfire/{repo,packs,engine,runs,stage}
nix copy --from ssh://<builder> <engine out> <python out> <window out>
nice -n 19 ionice -c3 rsync --partial <source>:work/packs/qwen4-radixark-nvfp4-text.basalt /var/lib/foxfire/packs/
git archive <revision> | sudo -u vllm tar -x -C /var/lib/foxfire/repo
cd /var/lib/foxfire/repo && <python out>/bin/python3 tools/deploy/foxfire_stage.py verify results/firstlight/stage-manifest.json --root /var/lib/foxfire --require-build
```
Part A is complete when `verify` prints `STAGING OK`: pack SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`, engine binary and closure hashes as recorded by the builder.

## Part B: freeze and authorize (still no GPU)
```
cd /var/lib/foxfire/repo
export FOXFIRE_ENGINE_ROOT=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
export FOXFIRE_ENGINE_BIN=$FOXFIRE_ENGINE_ROOT/bin/basalt
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3
export FOXFIRE_PACK=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt
export FOXFIRE_CLOSURE_MANIFEST=/var/lib/foxfire/repo/results/firstlight/closure-manifest.txt
export FOXFIRE_RUN_ROOT=/var/lib/foxfire/runs/fl-01-<YYYYMMDD>           # must not exist
$FOXFIRE_PY tools/quantize/experiments.py freeze fl-01-load-greedy --write /var/lib/foxfire/stage/fl-01.plan.json
```
Read the printed plan: argv of the four commands, the frozen environment, the SHA-256 of the engine binary, of the engine tree, closure manifest, pack, Python, wrapper scripts, prompt ids and profile, the lock files, write boundary `FOXFIRE_RUN_ROOT`, and `plan_sha256`. The owner then records, and only the owner:
```
$FOXFIRE_PY -c "import sys; sys.path.insert(0,'tools'); import foxfire_env; from foxfire_quantize import ledger; \
  ledger.record_authorization('gpu:fl-01-load-greedy', '<name>', note='<window>', experiment_id='fl-01-load-greedy', plan_sha256='<plan_sha256>')"
$FOXFIRE_PY tools/quantize/experiments.py check-gpu fl-01-load-greedy          # read-only: READY, and nothing is consumed
```

## Part C: the maintenance window (the owner must approve this separately; it stops Inkling)
Authorizes: stopping `inkling2-rtx.service` once, running the frozen FL-01 plan once on GPU 0, and the automatic restoration. Does not authorize: other experiments, OmniRoute changes, changing Inkling's unit or files, or a second run.
```
qwen4-window record-prod                       # read-only: read it before going on
qwen4-window run 1500 --precheck $FOXFIRE_PY /var/lib/foxfire/repo/tools/quantize/experiments.py check-gpu fl-01-load-greedy -- -- \
    $FOXFIRE_PY /var/lib/foxfire/repo/tools/quantize/experiments.py execute fl-01-load-greedy
```
What happens, all on the host without SSH:
1. `precheck` confirms the unconsumed authorization for exactly this plan and the plan's preflight; failure changes nothing.
2. `run` refuses unless production is active and healthy, has at most `ACTIVE_CONN_MAX` (0) established connections, nothing is armed, and **the lease `/run/arcane-gpu/5090.lock` is held**. It writes the production record.
3. It arms the deadman timer (+300 s after the maximum) and the watcher, then stops Inkling and waits for GPU memory to fall under 1,500 MiB.
4. It starts `foxfire-fl.service` as `vllm` with `flock -n` on the lease, `RuntimeMaxSec=1500`, SIGINT then SIGKILL after 90 s, `ExecStopPost=qwen4-window restore-prod`.
5. The executor re-freezes, requires the authorization for the same hash, consumes it, and runs `--version`, the one-token smoke test and the two 64-token greedy runs. Outputs go only under `FOXFIRE_RUN_ROOT`.
6. On completion, failure, timeout or a stop, `restore-prod` starts Inkling at once; the watcher then verifies unit health, `ExecStart` identity, GPU ownership, `GET /v1/models`, and an optional one-token probe, and disarms. The result line is `restored: ...` or `RESTORE FAILED / MISMATCH / RESTORED BUT NOT VERIFIED`. The log is `/var/lib/qwen4-rtx-exp/window/window.log`.
Manual stop at any moment: `qwen4-window close --reason manual` (idempotent). Status: `qwen4-window status`.

## Afterwards (CPU)
```
$FOXFIRE_PY tools/firstlight/validate.py <result.json under the repo's results/experiments/fl-01-load-greedy/> --json <out>.json
```
Each check is `passed`, `failed` or `unevaluable`. `actual_gpu_weight_residency` stays `unevaluable` until a person reconciles the engine's `experts live in VRAM` line with the sampled memory. Generated ids are decoded to text on a CPU machine with the pack's tokenizer:
```
python3 tools/firstlight/decode_output.py $FOXFIRE_RUN_ROOT/fl-01 --pack <the pack>        # writes decoded.json: prompt and output text, EOS position, how each run ended
```
FL-02 to FL-04 need separate, later requests.
