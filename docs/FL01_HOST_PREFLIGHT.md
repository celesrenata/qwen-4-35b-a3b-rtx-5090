# FL-01 host preflight on esnixi (read-only; observed 2026-12-04 between 00:25 and 05:35 PST)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**

All checks ran as `celes` over SSH without sudo. Nothing was stopped, started, written outside `~/foxfire-incoming`, or run on the GPU.

## Host and driver

| Item | Observed | Verdict |
|---|---|---|
| OS | NixOS `26.11.20261121.2786a2a`, kernel 7.3.5 (the flake's nixpkgs pin is `2786a2a7`) | same nixpkgs as the build |
| GPU | RTX 5090, 32,607 MiB; 23,310 MiB used by production, 19 W, 5 % utilization at the time of the check | |
| Driver | 620.70.06 open kernel module; `nvidia-smi` reports CUDA UMD 13.5. `libcuda.so.1` from `/run/opengl-driver/lib` (`nvidia-x11-620.70.06`) | a 13.5 driver runs a 13.3 runtime (`libcudart.so.13`, 13.3.29): compatible within major version 13 |
| Device nodes | `/dev/nvidia0`, `/dev/nvidiactl` mode 0666 | `vllm` can open them |
| systemd | 262: transient units with `RuntimeMaxSec`, `ExecStopPost=+`, `KillSignal`, `TimeoutStopSec` are supported | |
| Tools the window script calls | `nvidia-smi ss flock curl systemd-run runuser ionice` all present; the window package also pins coreutils, util-linux, curl, iproute2, grep, gawk, sed, systemd | |
| Memory | 125 GiB total, about 69 GiB available with Inkling running | FL-01 host budget 48 GiB (PLE table 20.27 GiB + any host-tier experts) |
| `vm.max_map_count` | 1,048,576 | |

## Storage

| Filesystem | Free | Need |
|---|---|---|
| `/` = `/home` = `/var/lib` = `/nix/store` (`nvme1n1p3`, 2.0 T) | 247 GiB before staging, 226 GiB after all staging (pack, closure export, repository) | pack 41.4 GiB (already in `~/foxfire-incoming`, moved by rename: same device), closure import 0.22 GiB, run outputs under 1 GiB |
| `/var/lib/vllm` (`nvme1n1p4`) | 314 GiB | not used |

## Runtime closure

17 of the engine's 18 closure paths are already in esnixi's store (the shared nixpkgs revision); missing were only the engine output, the two Python environments and their two packages (`ml-dtypes`, `safetensors`), and the window tool: 6 paths, exported to `~/foxfire-incoming/foxfire-closure.nixexport` (230,341,424 bytes, SHA-256 `cea4bde4005e19fb56f4b83f5a1e6104a0eecce8dc872c4ab6f61aaf7e7b49ad`). `nix copy` from the builder failed with `lacks a signature by a trusted key`: esnixi trusts only `cache.nixos.org-1`, `trusted-users = root`, and the builder has no signing key. Import needs root (section "Blocker").

## Service account, lease and production

| Item | Observed |
|---|---|
| `vllm` | uid 987, gid 978 (`vllm`), shell nologin; production runs as `vllm:vllm` |
| Lease | `/run/arcane-gpu/5090.lock` root:vllm 0660; held now by production (`FLOCK ADVISORY WRITE` by PID 4180054, the Inkling server, inode 8955). FOXFIRE's `flock -n` will fail while production holds it, as designed |
| Production unit | `inkling2-rtx.service` active since 2026-12-01 04:30:42, `Restart=on-failure` 10 s, `KillSignal=SIGTERM`, `TimeoutStopSec` 10 min, `TimeoutStartSec` 1 min, `ProtectSystem=strict`, `ReadWritePaths=/run/arcane-gpu`, `LimitMEMLOCK` 8 MiB |
| Health | `GET /health` 200; `/v1/models` lists `inkling-2-mini`, `status: loaded`; 0 established connections on 18081 at the time of the check |
| Restart behaviour (journal) | idle stops took 2 s and 5 s (Dec 1 03:51:44 to :46, 04:30:33 to :38); start to `ready` 3 s, weights loaded 10 s after start (`loaded 15.2GiB 5.3s`) |
| Window tool state | `/var/lib/qwen4-rtx-exp` does not exist (no window has run); no `qwen4-window` on PATH; the staged package path is `/nix/store/73x5bi2hlr8k9hcaa9zpqyhb2vf353vj-qwen4-window/bin/qwen4-window` |

## Timeouts inside a 30-minute window

**Superseded** by `docs/FIRST_LIGHT_GATE.md` section 2 (one absolute deadline, budgeted phases, outage record). The table below is the earlier per-step arithmetic, kept for the record.

| Phase | Bound | Expected |
|---|---:|---|
| `--precheck` (`check-gpu`: freeze, hash the 44 GB pack, ledger) | none, runs **before** production stops | 1 to 3 min, outside the outage |
| Production stop | `TimeoutStopSec` 10 min; `run` requires 0 established connections | 2 to 5 s |
| GPU memory below 1,500 MiB | window script wait | seconds |
| Executor re-freeze inside the unit (hashes the pack again, from page cache) | part of `RuntimeMaxSec` | 20 to 90 s |
| `version` | 60 s | < 1 s |
| `load`, `greedy_run_1`, `greedy_run_2` | 420 s each | load dominated; the 2nd and 3rd read a warm page cache |
| Whole run | `RuntimeMaxSec=1500`, then SIGINT, SIGKILL after 90 s | |
| Restore | `ExecStopPost` starts production at once; deadman at 1,500 + 300 = 1,800 s | production ready in about 10 s |

Worst case is 1,590 s to kill the run plus production's start. The deadman is the backup at 1,800 s. The window can exceed 30 minutes only if production itself fails to start, which `close` then reports as `RESTORE FAILED`.

**Repeated loading.** The plan loads the pack three times (one-token smoke, two 64-token runs). It is kept: the smoke is the cheapest abort point and the determinism check needs two separate processes. The cost is reduced by the page cache, not by changing the experiment, so the identity is unchanged.

## Write boundaries

**Superseded** by `docs/FIRST_LIGHT_GATE.md` section 3: bookkeeping now goes to the declared `run_dir` inside the run root, and the unit is sandboxed.

| Writer | Where | Declared |
|---|---|---|
| Engine commands (via `fl_step.py`) | `FOXFIRE_RUN_ROOT` = `/var/lib/foxfire/runs/fl-01-r1` (stdout, stderr, GPU samples, `HOME`, `TMPDIR`) | `write_prefixes` of the spec |
| Executor bookkeeping | `/var/lib/foxfire/repo/results/experiments/fl-01-load-greedy/<UTC time>/` (plan.json, step logs, result.json) and the ledger `/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md` (consume, append run) | not in `write_prefixes`; inside `/var/lib/foxfire`, recorded here |
| Window tool (root) | `/run/qwen4-window/` (state, lock), `/var/lib/qwen4-rtx-exp/window/` (window.log, prod-record), transient units `qwen4-window-deadman`, `foxfire-fl-watch`, `foxfire-fl.service` | its own state; no `/etc`, no unit files, no OmniRoute |
| Python bytecode | disabled (`PYTHONDONTWRITEBYTECODE=1` in the unit and in `fl-01.env`) | |

`foxfire-fl.service` has no filesystem sandbox (`ProtectSystem` is not set), so these boundaries are enforced by the code and by `vllm`'s permissions, not by systemd.

## Authorization ledger

`docs/QUANTIZATION_EXECUTION_LEDGER.md` holds 12 entries, all `run` records from CPU work; no authorization has ever been recorded. Git history shows only additions to it. The staged copy is byte-identical to the committed file.

## Restoration tooling

`qwen4-window` (`run`, `close`, `restore-prod`, `watch`, `status`, `record-prod`): 41 of 41 offline tests pass (`tests/deploy/test_window.sh`). Host-local: the deadman timer, watcher and `ExecStopPost` need no SSH session.

## Blocker: Part A root steps (still open; see docs/FL01_OWNER_AUTHORIZATION_REQUEST.md)

The authorized account on esnixi (`celes`, group `wheel`) has no passwordless sudo and is not a Nix trusted user. Creating `/var/lib/foxfire`, importing the six store paths and running as `vllm` need root. Everything that did not need root has been staged in `~/foxfire-incoming` and verified. The remaining root step is one script: `tools/deploy/foxfire_root_stage.sh`.
