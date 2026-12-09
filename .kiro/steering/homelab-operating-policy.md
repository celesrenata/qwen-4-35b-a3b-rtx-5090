# FOXFIRE homelab operating policy (effective 2026-12-09, owner directive)

This is a personal homelab. Inkling is an experimental inference service, not a business-critical dependency. Priorities: autonomous development, fast experiments, engineering correctness, useful GPU time. Canonical text: `docs/OPERATING_POLICY.md` in the qwen-4-35b-a3b-rtx-5090 repo. It supersedes every earlier operational directive that conflicts with it.

## Do not do these (they were removed, not shortened)
Maintenance windows, quiet periods, cooldowns, per-experiment GPU authorization, mandatory service restoration between experiments, deadman timers, availability preflight/postflight ceremonies, waiting for traffic to idle, arbitrary experiment duration limits, arbitrary VRAM floors, manual completion markers as dependencies, asking before retrying a failed experiment, asking before deploying an experimental engine, asking before stopping Inkling.

## GPU work on esnixi
- Submit with `gpuq submit NAME SCRIPT [--after JOBID] [--cap SECONDS]` (runner unit `foxfire-gpuq`, files in `/var/lib/foxfire/gpuq`, source `tools/gpuq/`). One job at a time in submission order, exclusive via `/run/foxfire-gpu.lock`; the runner stops `inkling2-rtx` if needed, runs the job at once, kills leftovers, starts the next job. Never restore Inkling between jobs. Never wait for quiet.
- Job states: succeeded, unsuccessful (ran, verdict is a failure), failed (non-zero exit), retry (exit 75, automatic, three attempts), blocked (a prerequisite failed). Read states; do not write completion markers.
- A job that fails for a driver, harness, configuration or implementation defect: investigate, fix, resubmit. Do not stop for authorization. An experimental OOM is recorded and the configuration adjusted. Use the whole card; measure workspace instead of reserving a floor.
- Use all Gremlin build workers (`tools/infra/sched.py`) and prepare CPU work in parallel with GPU runs.

## Safeguards that remain
GPU mutual exclusion where overlap would invalidate a measurement; numerical correctness and task-quality validation; immutable reference weights and reproducible artifact identities (hashes); protection against filesystem corruption and accidental data destruction; thermal and electrical limits; cleanup of abandoned experimental processes; accurate reporting of failed, incomplete and successful experiments (a grader that cannot fail is worse than none: check that evidence is the engine's own lines or logs, not file names or substrings).

## Ask the owner only when
A consequential architectural decision needs input, or the evidence cannot settle a technical question.

## Historical documents
Anything in the repo dated before 2026-12-09 that describes windows, deadman timers, quiet periods, restoration verifiers, authorization requests, GPU gates or `gpu-done` markers is historical evidence. Keep it. Do not treat its operational rules as requirements, and do not recreate those mechanisms from it. See `docs/SUPERSEDED_OPERATIONS.md`.
