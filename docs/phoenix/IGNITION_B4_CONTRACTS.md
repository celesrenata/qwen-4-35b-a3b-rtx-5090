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

## 2. Result of the 31 generated engine commands (rerun, fix of review finding B4-31-commands-not-passing)
Command: `gen_stage1_authorization.py`, which calls the adapter and writes `results/phoenix/ignition/stage1-certification.json`. Adapter status **CERTIFIED**, exit code **0**: 31 of 31 supported, 31 of 31 pass, 0 unsupported.
The first version classified a command "unsupported" when the stub refused it, so 0 of 31 were validated. Support is now decided independently of the stub's refusal. Each command runs three checks:
1. **Direct run** of the command as generated against the certified stub (informational): exit 2 with the stub's own refusal "generate mode is a GPU-only contract" for all 31. The stub implements only `serve PACK` and `--version`.
2. **Engine flag grammar** (`tools/phoenix/stage1_engine_grammar.py`): the flags, completed with `--model PACK --tokens-file IDS`, are parsed against the flag grammar read from the pinned upstream source `a8c99e07`
   (`src/program/cli/arguments.cpp` blob `bdf7dc70`, `src/models/qwen4exp/flags.cpp` blob `611760e8`, each also pinned by sha256; read with `git show`, `work/upstream/basalt`). It checks flag names, value arity,
   integer values, `--drafter mtp|dflash2`, `--prefill auto|auto:N|N` and `--eos-ids` lists. All 31 are accepted. A negative test (`--bogus`) fails with `unknown flag --bogus`.
3. **Serve projection through the certified stub**: `<stub> serve PACK --port P` plus the command's flags that the stub's flag table accepts (`--gpu`, `--vram-reserve-mib`, `--spec`, `--prefill`, `--kv`, `--max-context`, `--max-running`, `--drafter`).
   Passes when `/health` answers 200 and SIGTERM ends the process with exit 0 (`[server] stopped`). 31 of 31 pass.
A command passes only when checks 2 and 3 pass. The remaining flags (`--greedy`, `--eos-ids`, `--max-new`, `--diag-logits`, `--spec-corrupt`) are generate-mode; their execution and effect are GPU-only contracts (section 4).
Finding recorded, not changed: the generated commands are flag templates. They carry no `--model` and no token input (the real engine needs `--model FILE` and one of `--tokens`/`--tokens-file`); the Stage 1 driver binds the cell's pack and ids per prompt, as `tools/wildfire/gen_baseline_specs.py` does. This is checked in the grammar test by `bind_inputs`, not asserted by the commands themselves.
What this establishes: the argv is valid for the pinned engine's parser and the serve-compatible flags are accepted by the certified stub. It does not establish any numerical or GPU result.
No second stub exists: the only engine stand-in executed is FLIGHTCHECK's `stub_engine.py` at 5926c37 (its own `FLAGS_VALUE` selects the projected flags).
| command | direct (as generated) | grammar | serve projection through the stub | GPU-only flags |
|---|---:|---|---|---|
| S1-01 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-02 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-03 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 1` |
| S1-04 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 1` |
| S1-05 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-06 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 16 --diag-logits ${OUT}/logits.bin` |
| S1-07 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| S1-08 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| S1-09 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-10 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| S1-11 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| S1-12 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-13 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 192` |
| S1-14 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 256` |
| S1-15 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --spec-corrupt 3 --max-new 64` |
| S1-16 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-17-8K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-17-16K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-17-32K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-17-64K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-17-128K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-17-256K | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 32` |
| S1-18 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 64` |
| S1-19 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044 --max-new 512` |
| P-01 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-02 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-03 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-04 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-05 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-06 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
| P-08 | exit 2 (stub generate-mode refusal) | accepted | exit 0, health 200 | `--greedy --eos-ids 248046,248044` |
The authorization package is therefore FROZEN (a frozen identity, not an authorization: the request document stays NOT AUTHORIZED and records none).
## 3. Host-independent stages (against main 5926c37)

| stage | status | exit | record |
|---|---|---:|---|
| `gen_flightcheck_campaign.py --check` in main (read-only; main HEAD later 58c8b84, the pinned commit is 5926c37) | rerun (twice) | 0 | b4-gen-check-main.txt: "flightcheck frozen outputs are current" |
| `pytest tests/wildfire/test_flightcheck_{stub,plans,regressions,authorization_request}.py` in a clean clone at 5926c37 | rerun | 1 (57 passed, 3 skipped, 1 failed) | b4-pytest-fc.txt; the failure is `test_freeze_generator_check_passes`, which needs the untracked `work/packs` that exist only in main |
| `pytest tests/wildfire/test_flightcheck_plans.py::test_freeze_generator_check_passes` in main | rerun | 0 (1 passed) | b4-pytest-freeze-main.txt |
| `pytest tests/wildfire/test_flightcheck_certify.py` in the clean clone (A3, C, E-A, D1-A graphs in full, B1 lifecycle part, certification binding) | rerun | 0 (9 passed, 421 s) | b4-pytest-certify.txt |
| Full five-plan `certify.py` (complete 22-step B1 graph, about 13 min) | inherited from main's `certification.json` (2026-12-07T07:47Z, git_head c78bfab7, all_ok true); its bound inputs are pinned above | n/a | not rerun |
| `pytest tests/phoenix` (adapter, generator and the rest of the phoenix suite) | rerun | 0 | commit message |

Execution graph preserved: the manifest still lists the 31 engine commands in plan order, the 3 windows, and the 5 host steps (`host-arm-verifier`, `host-check-armed`, `host-window-run-deadman`, `host-verify-restoration`, `host-scan-experimental`) as `host_steps_not_run`.

## 4. GPU-only contracts (not provable on the CPU stub)

- Generate-mode execution of the engine (`--greedy --eos-ids --max-new ...`; only the argv grammar is CPU-checked, section 2) and the numerical outcomes of all 31 cells.
- Real VRAM, residency, the 1,024 MiB free-VRAM reserve under load, kernel timing, throughput and the Stage 1 thresholds. Rates printed by the stub are fixture settings.
- CUDA 13.3/13.5 behavior, the PDL four-function discrepancy at runtime, NVFP4/FP4 kernels, batched-NVFP4 eligibility, GDN recurrent-state isolation, speculative rollback on hardware.
- Engine-written log fidelity and engine binary identity (the stub's `--expected-sha256` is the wrapper's hash, not the frozen engine hash).

## 5. Linux host-only contracts (not provable on this macOS host)

- `/proc` listener-to-pid resolution and `/proc/<pid>/environ` nonce reads (the harness used `ps` and `lsof` here).
- Process-group termination and GPU-release timing under systemd's empty signal mask.
- The window path on the host: `qwen4-window.sh` deadman, production stop and restoration, `foxfire-restoration-verify.sh arm/check-armed/verify/scan-experimental`, ledger write and single-use consumption. The scripts are hashed in the manifest, never edited or run by CPU preparation.
- Nix store paths of the engines and packs (the engine binary sha256 is recorded builder-side).
