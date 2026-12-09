# FOXFIRE FIRST LIGHT: authorization proposal (NOT AUTHORIZED, NOT EXECUTED)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
> **Superseded in part (see `docs/FIRST_LIGHT_READINESS.md` and `docs/FL01_OWNER_AUTHORIZATION_REQUEST.md`).** The FL-01 command line in this proposal was wrong: `basalt generate` is not a subcommand, `--spec` needs an `--expert-profile` for this pack, stdout bytes cannot be identical across runs, and the 15 GiB delta is not proof of residency. The corrected plan, its identity, the staging procedure and the maintenance procedure are in those two documents. D1 to D4 are answered there as proposals only.

First light is the first real Qwen4 inference on the verified R0 pack. It optimises for correctness and compatibility: one sequence, 8K to 32K context, no aggressive quantization, no 1M context, no concurrency. No GPU workload is authorized by anything in this repository. Each of the four experiments below is a separate plan with its own authorization; authorizing one authorizes nothing else, and an authorization is used up by the run it covers.

## What exists, and what it proves
| Piece | State | File |
|---|---|---|
| R0 pack, reproducible and inspected | CPU-verified | `docs/NATIVE_ARTIFACT_INSPECTION.md`, SHA-256 `6dd4272a…` |
| Prompt set from the authoritative encoder (4 conversations, 3 context ramps), hashed | CPU-built | `results/firstlight/prompts.json` (SHA-256 `54697b3d…`), `results/firstlight/ids/*.txt` |
| Step wrapper (GPU memory samples, stdout hash, dispatch-evidence counts, SIGINT-first shutdown) | CPU-tested | `tools/firstlight/fl_step.py` |
| Server probe (health, tokenize parity, completions, JSON, tool call, shutdown) | CPU-tested against stubs; **not run against the real server**; response field names (`/tokenize` key) are unconfirmed | `tools/firstlight/serve_probe.py` |
| Acceptance evaluator (passed / failed / unevaluable) | CPU-tested | `tools/firstlight/validate.py` |
| Frozen-plan executor with scoped single-use authorization | CPU-tested, never run on a GPU | `tools/quantize/executor.py` |
| Four experiment specs | validated by freezing | `recipes/foxfire/firstlight/fl-0{1,2,3,4}-*.yaml` |

## Findings that shape the plan
1. **The pack has no chat template.** Neither `meta` nor a `tokenizer/chat_template.jinja` section exists. The checkpoint's compat template needs the Hugging Face `generation` Jinja extension; Basalt's `serve/chat_template.jinja` renders a different prompt from the authoritative encoder (`encoding_qwen4.py`) on all four test conversations (e.g. 62 tokens vs 36 for a two-message chat: it prepends a long reasoning-effort block). So first-light correctness runs use **token ids from the authoritative encoder**; the chat-endpoint tests (FL-03) measure whatever the server does and report the difference, they do not hide it.
2. **MTP cannot be turned off in `basalt generate`.** The pack has MTP sections, so the engine enables the drafter (`qfn_run.cpp:64`), and a qwen4exp model "runs its experts in verify windows: it needs `--spec T` (T >= 2)" (`load/model.cpp:67`). `--spec 0` exists only in `--serve`. MTP off versus on is therefore tested through the server (FL-02).
3. **Greedy output is not guaranteed bit-stable across batch shapes** (engine docs, `docs/running.md:226`). Determinism is defined as: the same command twice gives byte-identical stdout. MTP on versus off is reported with its first divergence, not failed automatically.
4. **The engine writes protocol data to stdout and logs to stderr.** The wrapper hashes stdout; dispatch evidence is counted in stderr. Log wording is unverified, so the dispatch checks are "reported" evidence, not proof of correct output.
5. Capacity: R0 with the engine's `--kv nvfp4` at 32K context is far below the memory limit (`docs/KV_ALLOCATION_MODEL.md`); first light does not need the memory model to be right to be safe, and FL-04 measures it.

## Decisions needed from the owner before any request can be authorized
| # | Decision | Why it is open |
|---|---|---|
| D1 | **Which GPU host.** The only known RTX 5090 is `esnixi`, where Inkling is in production. This work may not touch it. A first-light window needs either another 5090 or the owner stopping Inkling and returning it afterwards | `docs/DEPLOYMENT_AND_ROLLBACK.md`; nothing here stops or starts a service |
| D2 | **Where the engine is built.** `nix build .#qwen4` for `x86_64-linux` with CUDA 13.3 (`flake.nix`); the binary path becomes `FOXFIRE_ENGINE_BIN`. The binary's SHA-256 is part of the plan | the build host and who runs it are not decided |
| D3 | `FOXFIRE_PACK` (the R0 pack copied to the host; the plan hashes it) and `FOXFIRE_RUN_ROOT` (a new, empty directory; outputs are never overwritten) | host-specific |
| D4 | Whether the Python server's default template is acceptable for FL-03, or a template is supplied | FL-03 measures; it does not choose |

## The sequence (each its own authorization)
| ID | What it proves | Wall limit | GPU memory budget | Stops on |
|---|---|---|---|---|
| **FL-01** `fl-01-load-greedy` | The pack loads; GPU residency is consistent with 20.06 GiB; the engine reports NVFP4 expert, PLE, GDN, QSA and hc8 components; a 64-token greedy completion of one 33-token prompt (8K context, fp16 KV, MTP as the pack provides it) is byte-identical across two runs | 1 h | 31 GiB | any command non-zero, timeout (1,800 s per step), free VRAM below the engine's own floor |
| FL-02 `fl-02-mtp-off-on` | Server up with `--spec 0` and with `--spec 2`; same prompt; both shut down on SIGINT; outputs compared, first divergence reported | 1 h | 31 GiB | as above |
| FL-03 `fl-03-tokenizer-chat-tools` | Server `/tokenize` ids equal the encoder ids; chat completion with `response_format` yields JSON; a tool call parses to one `get_weather` call | 1 h | 31 GiB | as above |
| FL-04 `fl-04-kv-allocation-rollback` | `--kv nvfp4` at 32K context: measured KV allocation against the derived model; a forced draft rejection (`--spec-corrupt 3`) produces the same text as a clean run; shutdown | 1.5 h | 31 GiB | as above |
FL-02 to FL-04 are requested only after FL-01 has run and its result has been read. Their specs are frozen here so they can be reviewed now; the host-dependent hashes are computed on the host.

## What the owner is asked to authorize for FL-01
> Run the frozen plan `fl-01-load-greedy` once, on the single host named in D1, with the engine binary, pack and run root named in D2 and D3. Commands: `basalt --version`; then three `basalt generate` runs through `tools/firstlight/fl_step.py` (1 token, 64 tokens, 64 tokens) with `--max-context 8192 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024`, prompt `results/firstlight/ids/greedy_short.txt`. No network, no remote launcher, no write outside `FOXFIRE_RUN_ROOT`, no other process started. Rollback: none needed; the run leaves only logs; if the run is interrupted the engine receives SIGINT first and SIGKILL after 30 s; the owner restarts whatever the owner stopped.

### How to authorize (the owner does this, on the host; an agent must not)
1. Set the four variables, then freeze: `FOXFIRE_ENGINE_BIN=... FOXFIRE_PACK=... FOXFIRE_PY=... FOXFIRE_RUN_ROOT=... python3 tools/quantize/experiments.py freeze fl-01-load-greedy --write plan.json`. This prints and records the plan, including SHA-256 of the engine, pack, prompt files and lock files, and its `plan_sha256`. Read it.
2. Record the authorization for exactly that hash: `python3 -c "import sys; sys.path.insert(0,'tools'); import foxfire_env; from foxfire_quantize import ledger; ledger.record_authorization('gpu:fl-01-load-greedy', '<name>', note='<window>', experiment_id='fl-01-load-greedy', plan_sha256='<hash from step 1>')"`
3. Run: `python3 tools/quantize/experiments.py execute fl-01-load-greedy`. Before any process starts the executor re-freezes, requires an unused authorization for that experiment and that exact hash, checks the plan (no forbidden target, outputs absent), and only then consumes the authorization and runs.
Changing any command, input file, lock file or environment value changes the hash and the authorization no longer matches. A second run needs a second authorization.

## Validation after the run (CPU)
`python3 tools/firstlight/validate.py results/experiments/fl-01-load-greedy/<timestamp>/result.json` returns, per check, **passed**, **failed** or **unevaluable**: all commands exit zero; weight residency (memory delta over baseline above 15 GiB); the five dispatch-evidence patterns; deterministic completion; and, for later experiments, MTP on/off, structured JSON, tool-call parsing, KV allocation and graceful shutdown. A check without its evidence is `unevaluable`, never `passed`. The executor records `acceptance_evaluated: false`; nothing marks first light as passed except this evaluation read by a person.

## Not covered, on purpose
1M context, KV-resident streaming, six concurrent agents, f6 or any non-native KV writer, any quantization change, throughput claims, quality benchmarks, and any end-to-end claim about long-context equivalence. First light shows that the pack runs and that the pieces named above are exercised, nothing more.
