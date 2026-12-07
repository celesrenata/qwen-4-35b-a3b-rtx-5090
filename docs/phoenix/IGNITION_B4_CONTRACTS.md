# IGNITION B4: FLIGHTCHECK harness integration and contracts

Directive B4 (foxfire-convergence). CPU only. No GPU, authorization, deployment or main-repo edit.

## 1. Exact source identity

The adapter `tools/phoenix/stage1_certify_adapter.py` no longer takes a worktree. It reads FLIGHTCHECK from the main repository at commit
`5926c37be5819cb2a6ed99510f8f364300281430` with `git rev-parse`, `git show` and `git archive` only (default repository: parent of this checkout's git common dir;
override with `FLIGHTCHECK_REPO` or `--flightcheck-repo`). The deleted temporary worktree is not referenced. Each run:

1. checks that the commit exists, that the git blob id of each of 13 harness files equals the pin, and that their sha256 equals the pin (`SOURCE_FILES` in the adapter);
2. checks `results/wildfire/wildfire2/flightcheck/certification.json` at that commit (`all_ok` and `negatives_all_caught` true);
3. extracts `tests/wildfire/flightcheck`, `tools`, `pins`, `results` of that commit into a private tempdir, re-verifies the sha256 of every pinned file there, runs the harness `plan_runner.Sandbox`, and deletes the tempdir.

Uncommitted edits in the main worktree cannot change the result. Pinned files: `stub_engine.py`, `plan_runner.py`, `certify.py`, `conftest.py`, `__init__.py`, shims `nsys.py`, `nvidia_smi.py`, `prod_guard.py`, and `tools/wildfire/{campaign,dflash2_reconcile,gen_flightcheck_campaign,proc_scope,runtime_context}.py`
(`campaign.py` sha256 `d37f3add...` is the controller digest recorded in the certification). The pinned values are embedded per file in `stage1-certification.json` under `harness.files`.
No second stub harness exists: the only engine stand-in executed is FLIGHTCHECK's `stub_engine.py`.

## 2. Result of the 31 generated engine commands (rerun)

Command: `gen_stage1_authorization.py`, which calls the adapter and writes `results/phoenix/ignition/stage1-certification.json`. Adapter exit code **5**, status **NO SUPPORTED COMMANDS**.
All 31 commands ran in the harness sandbox with `${FOXFIRE_ENGINE_BIN}` bound to the certified stub wrapper. All 31 exited 2 with the stub's own refusal
`the stub engine implements only serve and --version (generate mode is a GPU-only contract)`. The stub's own `parse_flags` rejects the first flag of each command (`--greedy`; the commands also use `--eos-ids` and `--max-new`, which the stub does not know).
The Stage 1 commands are generate-mode argv (no `serve PACK`), so the certified stub supports 0 of 31. Supported commands passing: 0 of 0. Nothing was certified by execution.
This is not a stub failure: the certified harness defines generate mode as a GPU-only contract. Extending the stub would change main's certified files (forbidden), and a private stub would be the incompatible harness the directive forbids.
Consequence: the authorization package stays NOT FROZEN with that exact blocker. The generator reports FROZEN only when at least one command is supported and every supported one passes.

| command | exit | classification | stub parse_flags |
|---|---:|---|---|
| S1-01 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-02 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-03 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-04 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-05 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-06 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-07 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-08 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-09 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-10 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-11 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-12 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-13 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-14 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-15 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-16 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-8K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-16K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-32K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-64K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-128K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-17-256K | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-18 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| S1-19 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-01 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-02 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-03 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-04 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-05 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-06 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |
| P-08 | 2 | unsupported (GPU-only contract) | unknown flag --greedy |

## 3. Host-independent stages (against main 5926c37)

| stage | status | exit | record |
|---|---|---:|---|
| `gen_flightcheck_campaign.py --check` in main (read-only; HEAD 5926c37) | rerun | 0 | b4-gen-check-main.txt: "flightcheck frozen outputs are current" |
| `pytest tests/wildfire/test_flightcheck_{stub,plans,regressions,authorization_request}.py` in a clean clone at 5926c37 | rerun | 1 (57 passed, 3 skipped, 1 failed) | b4-pytest-fc.txt; the failure is `test_freeze_generator_check_passes`, which needs the untracked `work/packs` that exist only in main |
| `pytest tests/wildfire/test_flightcheck_plans.py::test_freeze_generator_check_passes` in main | rerun | 0 (1 passed) | b4-pytest-freeze-main.txt |
| `pytest tests/wildfire/test_flightcheck_certify.py` in the clean clone (A3, C, E-A, D1-A graphs in full, B1 lifecycle part, certification binding) | rerun | 0 (9 passed, 421 s) | b4-pytest-certify.txt |
| Full five-plan `certify.py` (complete 22-step B1 graph, about 13 min) | inherited from main's `certification.json` (2026-12-07T07:47Z, git_head c78bfab7, all_ok true); its bound inputs are pinned above | n/a | not rerun |
| `pytest tests/phoenix` (adapter, generator and the rest of the phoenix suite) | rerun | 0 | commit message |

Execution graph preserved: the manifest still lists the 31 engine commands in plan order, the 3 windows, and the 5 host steps (`host-arm-verifier`, `host-check-armed`, `host-window-run-deadman`, `host-verify-restoration`, `host-scan-experimental`) as `host_steps_not_run`.

## 4. GPU-only contracts (not provable on the CPU stub)

- Generate-mode execution of the engine (`--greedy --eos-ids --max-new ...`) and the numerical outcomes of all 31 cells.
- Real VRAM, residency, the 1,024 MiB free-VRAM reserve under load, kernel timing, throughput and the Stage 1 thresholds. Rates printed by the stub are fixture settings.
- CUDA 13.3/13.5 behavior, the PDL four-function discrepancy at runtime, NVFP4/FP4 kernels, batched-NVFP4 eligibility, GDN recurrent-state isolation, speculative rollback on hardware.
- Engine-written log fidelity and engine binary identity (the stub's `--expected-sha256` is the wrapper's hash, not the frozen engine hash).

## 5. Linux host-only contracts (not provable on this macOS host)

- `/proc` listener-to-pid resolution and `/proc/<pid>/environ` nonce reads (the harness used `ps` and `lsof` here).
- Process-group termination and GPU-release timing under systemd's empty signal mask.
- The window path on the host: `qwen4-window.sh` deadman, production stop and restoration, `foxfire-restoration-verify.sh arm/check-armed/verify/scan-experimental`, ledger write and single-use consumption. The scripts are hashed in the manifest, never edited or run by CPU preparation.
- Nix store paths of the engines and packs (the engine binary sha256 is recorded builder-side).
