# FOXFIRE regression coverage: known harness failures and their preflight fixtures

The pre-freeze gate is `tools/wildfire/preflight.py`. `cli_conformance.gate(..., preflight_cells=..., manifest=...)` runs it before a plan identity exists. Each failure below has a fixture in `tests/wildfire/fixtures/preflight/`. `tests/wildfire/test_preflight_regressions.py` asserts that the gate rejects each fixture with the stated reason, and that every fixture is listed here.

| Campaign | Failure | Fixture | Gate rule (reason substring) | Source |
|---|---|---|---|---|
| F | The DFlash2 representation check read `server.stdout`/`stderr`. The serve-mode engine logs only to `HOME/.cache/basalt/*/engine.log`, and the window shared one HOME across servers. | `f-repr-check-reads-stdout` | "reads server stdout/stderr", "isolated per-cell HOME" | FIREBREAK_CAMPAIGN_F_RESULTS.md section 2, Repair 1 |
| F | A check that accepts initialisation plus a first dispatch as proof that DFlash2 drafted. | `f-serve-check-without-proposals` | "serve-check without --proposals" | same, "Not established" |
| F | F-02 passed `--no-capture` without `--no-pool`, so the engine refused. | `f-no-capture-without-no-pool` | "--no-capture without --no-pool" (`load/token_path.cpp:129`) | same, Repair 2 |
| F | F-05a: `structured_json-8K-0` is 7,673 + 512 tokens, which exceeds 8,192 − 8. | `f-8k-item-over-context` | "over context ... (by 1)" | section 3 |
| F | F-05c: `novel_code-128K-0` is 130,559 + 512 tokens, which exceeds 131,072 − 8. | `f-128k-item-over-context` | "over context ... (by 7)" | section 3 |
| F | The v1 generator left no room for the 8-token reserve. Five items do not fit: the two above, plus `novel_code-8K-1`, `structured_json-8K-1` and `repo_copy-256K-0`, which were unscheduled. | `f-v1-workloads-over-context` | "over context" for each | gen_spec_workloads.py v1 RESERVE |
| F | F-07b: `rt-32k-d25`/`d75` are 64,781 and 64,815 tokens, labelled "32K", and exceed the 40,960 context. The "8K" retrieval tasks are 15.7K tokens. | `f-retrieval-32k-mislabelled` | "over context", "labelled 32K", "labelled 8K" | section 6 |
| F | The client's decode rate (event spacing) reads about 2× high. Output token counting was never declared. | `f-client-event-spacing-rate` | "decode rate source", "output token counting not declared" | section 3 |
| F | The window 1 restoration check ran before launch, because the helper did not wait for `LAUNCHED`. | `f-restoration-check-before-launch` | "does not wait for the window's LAUNCHED line" | section 1 |
| F | Found by this gate: the fixed helper prints the restored identity but never asserts ExecStart `d1d79869788401f4`. | `f-restoration-identity-only-printed` | "does not assert the production ExecStart identity" | results/campaign-f/cf-run-window.sh |
| Q | `gen-up-c256-s0` ran generate mode with `--spec 0`, which the engine refuses. | `q-generate-spec-0` | "generate mode runs its experts in verify windows" | OVERDRIVE_CAMPAIGN_Q_W1_RESULTS.md, root cause 1 |
| Q | Server steps passed `--batch`, which does not exist (concurrency is `--max-running`). | `q-server-batch-flag` | "unknown flag --batch" | root cause 2 |
| Q | A teacher-forced `serve_stdin` step could exit 0 with an empty output. | `q-teacher-forced-empty-output` | "serve_stdin without --require-done" | root cause 3 |
| Q | The "BF16" DFlash2 arm named no `--dflash2-weights` (the default is nvfp4) and ran in generate mode, which never drafts. | `q-dflash2-default-precision-and-generate` | "must name --dflash2-weights", "generate mode never drafts with DFlash2" | FIREBREAK_DFLASH2_RECOVERY.md section 1; OVERDRIVE_CAMPAIGN_Q2_RESULTS.md |
| O | The Nsight Compute steps `ncu_probe` and `ncu_decode` were killed at their 80 s and 170 s limits without the planned profiles. | `o-ncu-step-limits` | "Nsight Compute step" (GRIDLOCK uses Nsight Systems only) | OVERDRIVE_CAMPAIGN_O_RESULTS.md section 4 |

**Campaign R.** No harness failure is recorded. All ten steps of COMBUSTION_CAMPAIGN_R_RESULTS.md finished with evidence, so Campaign R has no fixture. Campaign Q's root cause 4 was rehearsal stubs that accepted any flag. That was fixed earlier (`cli_conformance.validate_argv` in the stub engines) and is covered by `tests/wildfire/test_cli_conformance.py`.

## What only the GPU can establish

`preflight.GPU_ONLY_CONTRACTS` lists these contracts. Each one is checked by a short gate cell that runs first in its plan:

- The engine-log line format.
- The serve-mode proposal log.
- `--no-pool` residency.
- The server done-line format.
- Context allocation next to the expert cache.
- Nsight Systems overhead.

## How the gate reasons

- **CTX_SLACK.** The reserve is derived from `src/program/serve/request_image.cpp:42` (`if (ctx < 8 || n > ctx - 8 || want > ctx - 8 - n)`) of the pin and of upstream bd262913, and is cross-checked against `prefix_anchor.hpp`. The derivation is recorded with the file's SHA-256 in `results/wildfire/gridlock/ctx-slack.json`.
- **Prompt counts.** Every prompt is re-encoded with the checkpoint's `encoding_qwen4.py` over the pack tokenizer, using the chat template and the generation prompt. The count is never taken from a label or from a declared number.
