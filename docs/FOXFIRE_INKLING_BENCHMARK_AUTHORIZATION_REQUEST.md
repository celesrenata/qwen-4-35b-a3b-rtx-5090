# FOXFIRE matched Inkling benchmark: separate authorization request (NOT AUTHORIZED, NOT FROZEN, NOT RECORDED)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
Prepared on the CPU. Nothing here authorizes any traffic to `inkling2-rtx.service`, any GPU use, or any change to production. It is **not a prerequisite for Campaign G** (`docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md`) and shares no plan, window or authorization with it. Design: `docs/FOXFIRE_INKLING_MATCHED_DESIGN.md` (with its amendments). Status: **NOT AUTHORIZED**.
## What would be asked
One benchmark run against the live Inkling production service, sent through the benchmark client only, using the matched request set of the design. Unlike a Campaign G window it stops nothing: the cost to production is load on a service that serves users. That is why it needs its own authorization, its own frozen plan and its own single-use ledger entry (plan id and plan SHA-256 bound at freeze; both are empty until the freeze step, and none is invented here).
## Frozen at authorization (all blank today)
| Item | Value |
|---|---|
| Plan id / plan SHA-256 | not assigned |
| Client, request set, seed (`20260101`), phases (30 s warmup, 240 s measure, 30 s drain) | bound by hash at freeze |
| Production unit / ExecStart identity | `inkling2-rtx.service` / `d1d79869788401f4` (asserted, not assumed) |
| Maintenance window | none: the service stays up; a time slot chosen by the owner |
## Load limits (hard, enforced by the client and by the abort rules)
- Concurrency at most 6 requests in flight (the design's maximum); levels run in order 1, 2, 4, 6, never above.
- Request budget fixed by the seeded schedule: no retries, no second pass, no extension of any phase. Absolute duration ceiling: 25 minutes from the first request, after which the client stops submitting.
- Output budget per request is the design's `max_new`; the whole run is bounded by the schedule's total token budget, printed before the run.
- Offered load is capped by the schedule. The client never raises its rate to catch up.
## Protection against unrelated production traffic contaminating the comparison
No routing change is made or permitted (OmniRoute, the unit and the driver stay as they are), so contamination is detected and invalidates the run instead of being prevented by rerouting:
1. Every benchmark request carries a fixed marker (header and a unique per-request id in the user field) and a cohort id; the client records what it sent.
2. Before the first request, a read-only 5-minute observation of the service's own per-request accounting (`[server] ... done` lines or the service's metrics, whichever the preflight confirms exists) establishes the unrelated request rate. If it cannot be observed, the run does not start.
3. During the run, the service's count of completed requests is compared with the cohort count each phase. Any request the cohort did not send is a contamination event, logged with its time.
4. The run is `contaminated` and its rates are not reported as comparison numbers when unrelated requests overlap the measure window (any count above zero is recorded; a threshold above zero needs the owner's explicit approval in this request). The raw data is kept.
5. The owner may name a quiet period; the run is scheduled inside it. This is a request to the owner, not a routing change.
## Service-health checks
- Before: `inkling2-rtx.service` active, ExecStart identity `d1d79869788401f4`, GPU lease held (`5090.lock`), GPU query finite with only the production process, `/v1/models` answers, one production chat completion works, baseline latency of a fixed short canary recorded.
- During: a canary request every 30 s outside the measured cohort (marked, excluded from every number). Abort at once (stop submitting, drain, no new load) when any canary fails, its latency exceeds 3 times the baseline for two consecutive canaries, the unit leaves `active`, the GPU query fails or shows a new process, or GPU memory rises above the baseline reading plus the allocation the unit already reports.
- After: the same checks as before the run, run by an independent step that must see this run's start and end markers (the restoration-verifier rule: the pre-run state is never accepted as the post-run result). Any failure is reported at once; the helper that restarts or repairs production is the existing mechanism, which this request does not change.
## Reporting (from the design amendments)
Total generated, visible completion and reasoning tokens separately where observable; one cohort across warmup, measurement and drain; unfinished, failed and timed-out requests with ids; offered versus completed request rate; source-text SHA-256 and each model's encoded token count; identical grading criteria; ungraded requests never counted as validated tasks; 629 tok/s only as a directional reference.
## Not authorized
Any traffic to Inkling before the owner records an authorization for the frozen plan; a second run of the plan; changes to Inkling, its unit, files, routing, OmniRoute, the driver, NixOS or profiling permissions; GPU use outside the production service itself; promotion; publishing.
## Update (Stage E of the FOXFIRE breakthrough workflow; CPU preparation only)
**Status remains NOT AUTHORIZED.** No plan id, plan SHA-256, authorization or frozen file exists for this request, and no traffic was sent to `inkling2-rtx.service`. Nothing in the Inkling repository was changed.
- **Accounting.** The request's reporting now follows `docs/FOXFIRE_INKLING_MATCHED_DESIGN.md` amendments 2 (items 8 to 11): decode-active interval from the server's own first token, numerator and denominator over the same interval, thinking tokens counted on both sides or neither, cold request excluded, one done-line parser (`spec_counters.parse_done_lines`) for both servers (Inkling's line is `serve/service.py:2064` `done_line`).
- **Levels.** Matched cells at concurrency 1, 2 and 4 with level 6 as confirmation, same prompt and 512-token budget per sequence, start barrier, at least 80 % decode-active overlap. The levels still never exceed 6 in flight and keep the 25-minute ceiling above.
- **Precision.** Each cell states its KV precision; 8K and 128K are not compared across precisions.
- **Read-only fact used here:** production was healthy and untouched at the last check (`.agents/tasks/foxfire-breakthrough/notes/health-check-2.md`): service active, ExecStart identity `d1d79869788401f4`, GPU idle with only the production process.
