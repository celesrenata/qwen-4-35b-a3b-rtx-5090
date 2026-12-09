# Deployment and rollback
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**

Status: **prepared, tested offline, not installed on `esnixi`, never run against production.** Nothing in this document has been executed on the host. Tags: **[V]** verified, **[M]** measured, **[C]** calculated, **[H]** hypothesis, **[U]** unknown.

## Facts about the production host [M: two read-only `ssh root@192.168.133.3` readings, 2026-12-04]
- NixOS 26.11.20261121.2786a2a, kernel 7.3.5, driver 620.70.06, RTX 5090, Ryzen 9 3900X (12 cores, Zen 2), 125 GiB RAM.
- `inkling2-rtx.service` active, listening on 127.0.0.1:18081 and, via `socat`, 192.168.133.3:18081; `omniroute-inkling-proxy.service` exposes it over WireGuard. System generation 484 (current).
- GPU memory in use by Inkling: 25,094 and 26,194 MiB in two readings. Memory available 44 GiB of 125 (buff/cache 41). Disk: 302 GiB free of 2.0 TiB (86% used).
- Port 18082 is not listening. A previous benchmark used 18082 as a **drop-in on the production unit**, with production down for 23 minutes (Inkling `docs/handoff-2026-12-01-prod-bench.md`).
- The Inkling module serializes GPU access with an exclusive `flock` on `/run/arcane-gpu/5090.lock` and states that a start while another engine holds the lease "never stops the other engine" [V: `nix/module.nix`].

## Why the existing window tooling is not enough
Inkling's `tools/ratfire2/gpu-experiment.sh` is sound on the host side (preflight before stopping, a recorded identity, one restore attempt, no retry loop). Its guarantee that `restore` runs comes from a trap in the **Mac-side driver** `window.sh`, which calls the host over SSH. The handoff states the link "drops intermittently". If the Mac or the link dies mid-window, nothing on the host restores production. The Qwen4 tooling moves the guarantee onto the host.

## Components
| Piece | File | Role |
|---|---|---|
| Window tool | `tools/deploy/qwen4-window.sh` (installed as `qwen4-window`) | `preflight`, `open`, `close`, `restore-prod`, `status`; runs on the host, serialized by a lock |
| Service | `nix/module.nix`, unit `qwen4-rtx-exp`, port 18082, `wantedBy = []` | The experiment. No `Conflicts=`/`PartOf=` on production. `Restart=no`. `RuntimeMaxSec` |
| Guard | `ExecStartPre` in the unit | Refuses to start if production is active or GPU memory in use exceeds 1,500 MiB |
| Tests | `tests/deploy/test_window.sh` | 22 offline tests against stubbed `systemctl`, `systemd-run`, `nvidia-smi`, `curl`, `flock` |
| Flake checks | `nix/checks.nix` | Evaluates the module and asserts the safety properties (wantedBy, no Conflicts, Restart, restore hook, runtime cap, port, loopback) |

## Independent recovery mechanisms
Any one of these returns production without a person or an SSH session. They are layered so a failure of one does not remove the others.

1. **Deadman timer.** `open` arms a transient systemd timer (`systemd-run --on-active=max+grace`) running `qwen4-window close --reason deadman` **before** it stops production. If the timer cannot be armed, `open` stops nothing. [M offline: stub test `the deadman command alone restores production`; the real timer is U]
2. **Unit stop hook.** `ExecStopPost=+qwen4-window restore-prod`. Whenever the experiment stops for any reason (operator stop, crash, kill, `RuntimeMaxSec`), and a window is armed, production is started with `--no-block`. A close already in progress holds the lock and does the restore itself, so the hook returns at once instead of deadlocking `systemctl stop`. [M offline for both cases]
3. **Runtime cap.** `RuntimeMaxSec` (default 7,200 s, at most 14,400 s) stops a forgotten experiment, which triggers mechanism 2. [U: needs one real systemd drill]
4. **Reboot.** The experiment unit is wanted by nothing and the armed marker lives in `/run` (tmpfs). A reboot brings the host back to its normal configuration, i.e. production. [H, by construction]
5. **Operator.** `qwen4-window close` from any shell, idempotent; a close with no armed window changes nothing, so it cannot start a production the operator stopped on purpose. [M offline]

What the tool never does: edit the production unit or its drop-ins, use `pkill`/`killall`, loop on failure, touch the routing layer, or restart production more than once per restore (`reset-failed` at most once if the unit is in the failed state). Production's start limit is 5 starts per 600 s; a window uses two.

## Tested offline [M: `bash tests/deploy/test_window.sh`, 22 of 22 pass, `shellcheck -S warning` clean]
Preflight refuses on unhealthy production, missing unit, or a window already armed. `open` refuses windows under 300 s and stops nothing. The deadman is armed before production is stopped. A deadman that cannot be armed leaves production running. Experiment never healthy, experiment failing to start, and GPU memory not released each restore production. Close is idempotent. A changed production command line is reported as `RESTORE MISMATCH`, a failed production unit as `RESTORE FAILED`. The script contains no `pkill`, `killall` or routing references.

**Limits of that evidence.** The stubs model unit state, not systemd. Not covered: real `ExecStopPost` ordering and timeout behavior, `RuntimeMaxSec` delivery, a transient timer surviving a `systemctl daemon-reload`, `flock` semantics on the host's `/run`, how long the NVIDIA driver takes to release memory, and Inkling's real cold-start time. A drill on the host (below) closes these.

## Proposed rollout (none of it executed)

**Step 0, no host change.** Run `qwen4-window preflight` equivalent checks by hand (already done read-only, see facts above).

**Step 1, build (requires a decision).** `nix build .#basalt .#wrappers .#window` compiles CUDA for SM120 on `esnixi`: the same architecture as production, so the sandbox build is exact [H]. Compilation is allowed by the mission, but it competes for CPU and memory bandwidth with Inkling's host-side work. Mitigations: `--max-jobs 1 --cores 4` (the derivation also limits ninja to `-j8`), run under `nice`/`ionice`, watch `/health` latency of production, abort if its decode rate drops. Alternative: build on another x86_64-linux machine and copy the closure. Nothing here has been built yet. [U: compile time and memory; the Inkling build used 12 jobs]

**Step 2, stage the pack.** The converted pack (41.37 GiB, `work/packs/qwen4-radixark-nvfp4-text.basalt`, 64 s to produce on `stabulous`) is copied to `/var/lib/vllm/models/` on `esnixi` (302 GiB free). Disk and network only. The expert profile placeholder is generated by the 6-line script in issue #1256, stored beside it.

**Step 3, install the unit (production-impacting: modifies the host configuration).** Either (a) add the module to the host's flake input and `nixos-rebuild switch`, which leaves `inkling2-rtx` untouched if its definition is unchanged but is still a change of the production system generation (484), or (b) for the first window only, run the same unit definition transiently with `systemd-run`, which leaves the system configuration unchanged. Recommendation: (b) for first light, (a) after Gate DA.

**Step 4, drills before any real window (production-impacting).** Each drill is one short window (300 s) with the **experiment replaced by `sleep`**, so no GPU is touched and no model is loaded: open, close; open then `systemctl kill` the experiment; open then let `RuntimeMaxSec` expire; open then kill the SSH session; reboot-equivalent by deleting `/run/qwen4-window/armed`. Each ends with `status` showing production healthy and the recorded identity equal. Cost: production unavailable for about the restore time of Inkling per drill (2026-12-01 measurement: restore 10 s plus load; the window of 23 minutes was a benchmark, not a restore). These drills are the first production-impacting action and need authorization.

**Step 5, first-light window.** See PHASE00_REPORT.md, "Proposed first production-impacting experiment".

## Rollback matrix
| Failure | First responder | Expected result | Verify |
|---|---|---|---|
| Experiment fails to load or never healthy | `open` itself (exit 3) | production restored | `qwen4-window status`; `curl 127.0.0.1:18081/health` |
| Experiment crashes mid-window | unit `ExecStopPost` | production started within one poll | same |
| Operator or SSH lost | deadman timer | `close` at max+grace | same |
| GPU memory not released after production stop | `open` | closes the window and restores | `nvidia-smi` |
| Production fails to restart | `close` reports `RESTORE FAILED`, no retry | **manual**: `journalctl -u inkling2-rtx`; the NixOS generation 484 is the known-good state and `nixos-rebuild switch --rollback` is available | |
| Host reboot | normal NixOS boot | production by configuration | `systemctl status inkling2-rtx` |
| Routing layer sees 18081 down during a window | none by us: routes are not modified | clients see errors or fail over per their own configuration | note the window in the ledger |

## Not done, by design
Production service, its drop-ins and the routing layer are unmodified. Nothing was started, stopped or restarted on `esnixi`. No GPU process was run there. Only two read-only SSH sessions were opened.
