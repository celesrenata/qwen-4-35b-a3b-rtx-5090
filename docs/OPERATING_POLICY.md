# FOXFIRE operating policy (homelab), effective 2026-12-09
Owner directive, 2026-12-09. This is a personal homelab. Inkling is an experimental inference service, not a business-critical dependency. The priorities are autonomous development, fast experiments, engineering correctness and useful GPU time. This policy supersedes every earlier operational directive that conflicts with it.

## Removed (do not reinstate, do not shorten, remove)
Maintenance windows. Quiet periods. Cooldowns. Per-experiment GPU authorization. Mandatory service restoration between experiments. Production-protection deadman timers. Availability preflight and postflight ceremonies. Waiting for user traffic to idle. Arbitrary experiment duration limits. Arbitrary VRAM reservation floors. Manual completion-marker dependencies. Approval to retry a failed experiment. Restrictions on deploying experimental engines. Asking the owner before stopping Inkling.

## GPU execution
- Use the queue on esnixi: `gpuq submit NAME SCRIPT [--after JOBID] [--cap SECONDS]`, `gpuq status`, `gpuq wait JOBID`, `gpuq log JOBID` (`tools/gpuq/`, deployed at `/var/lib/foxfire/gpuq`, runner unit `foxfire-gpuq`). One job at a time, in submission order. The runner takes `/run/foxfire-gpu.lock` for each job, stops `inkling2-rtx` if it is running, runs the job at once, kills what the job left behind, records the outcome and starts the next. It never restores Inkling and never waits for quiet. Another holder of the lock is queued behind automatically.
- A job that needs the GPU does not ask. A job that fails for a driver, harness, configuration or implementation reason is investigated, fixed and resubmitted by the agent.
- Inkling may stay stopped for a whole campaign. FOXFIRE may be the primary endpoint during development. Switching engines stays possible; rollback after each experiment is not required. Starting Inkling again is `systemctl start inkling2-rtx` and needs no ceremony.
- Use the whole card. There is no VRAM floor: use the real allocation requirement, the measured workspace requirement and recoverable out-of-memory handling. An experimental OOM is recorded, recovered from, and the configuration adjusted.
- Use every Gremlin build worker (`tools/infra/sched.py`), and parallelize CPU preparation, builds, analysis and test generation while the GPU runs. Do not rebuild or re-qualify what gives no new information.

## Safeguards that stay (engineering, not availability)
GPU mutual exclusion where overlap would invalidate a measurement (the lock and the queue). Numerical correctness and task-quality validation. Immutable reference weights and reproducible artifact identities (hashes, build identities). Protection against filesystem corruption and accidental data destruction. Normal thermal and electrical safeguards. Cleanup of abandoned experimental processes. Accurate reporting of failed, incomplete and successful experiments.

## Workflow state
Completion is a state, not a manual marker. The queue records, per job, one of: `succeeded`; `unsuccessful` (it ran to the end and its own verdict is a failure); `failed` (non-zero exit); `retry` (exit 75, re-queued automatically up to three attempts); `blocked` (a job it is `--after` failed, was unsuccessful or was blocked: a technical prerequisite failed, so it cannot run). A failure never strands a chain: dependents are marked blocked with the reason, and unrelated jobs run. A workflow that has several GPU phases submits them all as jobs with `--after` and reads the states; it does not write a completion marker of its own.
The owner is involved only for a consequential architectural decision or when the evidence cannot settle a technical question.

## Historical documents
Documents and scripts dated before 2026-12-09 that describe windows, deadman timers, quiet periods, restoration verifiers, owner authorization requests, GPU gates or completion markers are historical evidence of how earlier results were produced. They are kept. Their operational rules are not requirements. A statement there such as "needs its own authorization", "restore after the window" or "wait for `gpu-done.json`" is superseded by this page. The superseded tooling is listed in `docs/SUPERSEDED_OPERATIONS.md`.
