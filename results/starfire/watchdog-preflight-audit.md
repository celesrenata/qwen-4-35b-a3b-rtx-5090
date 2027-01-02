# OPERATION STARFIRE S0.6 — FOXFIRE restore watchdog pre-flight audit

Audit-only. No watchdog code modified. Scope: map existing fault-injection coverage
(`tests/deploy/test_restore_watchdog.py`, 11 scenarios, all passing) against the six new
requirements (a)–(f) for [`foxfire-restore-watchdog.py`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py).

Test run (re-verified in this worktree, round 2): `python3 tests/deploy/test_restore_watchdog.py`
→ **11/11 scenarios passed** (10 scenarios + `refuses_obsolete_primary_env`), exit code 0.
Per-scenario results: orchestrator_termination, candidate_crash, candidate_startup_timeout,
failed_health_endpoint, oom_simulation, interrupted_benchmark, expired_maintenance_lease,
failed_first_restore, duplicate_restoration_requests, reserve_before_deadline (60.5s),
refuses_obsolete_primary_env — all PASS.

## Verdict table

| # | Requirement | Verdict | Evidence |
|---|-------------|---------|----------|
| a | Survive termination of the orchestrator's entire process group / service cgroup | **PARTIAL** | `detach()` [`foxfire-restore-watchdog.py:574`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:574): double-fork + `os.setsid()` puts the watchdog in a new session/pgroup, so a process-**group** kill (`kill -TERM -PGID`) of the orchestrator's group does NOT reach it; SIGHUP/SIGQUIT are ignored ([`foxfire-restore-watchdog.py:608`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:608)). BUT: (1) `--daemon` is optional ([`foxfire-restore-watchdog.py:613`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:613)) — without it a group kill reaches the watchdog; (2) a systemd **cgroup kill** (`KillMode=control-group`, SIGTERM to the cgroup) reaches every process in the orchestrator's cgroup regardless of session/pgroup — `setsid` does not escape a cgroup, and cgroup membership is inherited at fork; (3) scenario `scenario_orchestrator_termination` ([`test_restore_watchdog.py:253`](../../tests/deploy/test_restore_watchdog.py:253)) proves only a **single-PID** `os.kill(orch.pid, SIGKILL)` ([`test_restore_watchdog.py:273`](../../tests/deploy/test_restore_watchdog.py:273)) with `--daemon=True` and `start_new_session=True`; no group-kill or cgroup-kill test exists. |
| b | No dependency on OmniRoute inference for LIVENESS (may use it for restoration verification) | **PARTIAL** | Restoration verification legitimately requires OmniRoute ([`foxfire-restore-watchdog.py:330`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:330)). But the periodic LIVENESS poll calls `status()` ([`foxfire-restore-watchdog.py:364`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:364)) which unconditionally calls `inference_ok()` against OmniRoute ([`foxfire-restore-watchdog.py:366`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:366)), and the steady-state exit condition requires `st["inference_ok"]` ([`foxfire-restore-watchdog.py:437`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:437)). An OmniRoute outage alone flips the poll into the fault branch → spurious restore attempts (bounded by `max_attempts`, then backoff). No test exercises OmniRoute-down-with-healthy-engine. |
| c | Privileges: root or authorized systemd control to `start foxfire-qwen4.service` | **MISSING** | Restoration invokes bare `systemctl start/stop` ([`foxfire-restore-watchdog.py:313`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:313)–[316](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:316)) with no privilege mechanism: no sudo, no polkit check, no bus/policy verification anywhere in the file. `unit_exists()` shells `systemctl cat` ([`foxfire-restore-watchdog.py:359`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:359)). Host constraint: sudo is password-gated, so a plain `systemctl start` of a system unit will fail with polkit auth unless the unit is user-scoped or polkit-authorized. All tests use `WD_FAKE_SYSTEMCTL` ([`test_restore_watchdog.py:193`](../../tests/deploy/test_restore_watchdog.py:193)) — test-only; no test asserts or simulates real systemd authorization, and no test covers the argv-fallback path under a non-root user. |
| d | Monotonic deadlines | **PARTIAL** | Docstring/design implies monotonic behavior, but the deadline/reserve/lease logic is **entirely wall-clock epoch** (`time.time`): `now_epoch()` ([`foxfire-restore-watchdog.py:72`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:72)), deadline compare ([`foxfire-restore-watchdog.py:421`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:421)), reserve horizon ([`foxfire-restore-watchdog.py:457`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:457), [`452`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:452)), lease expiry ([`foxfire-restore-watchdog.py:148`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:148)). Only the two internal poll loops use `time.monotonic()` (`_wait_healthy` [`338`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:338), `_wait_inference` [`348`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:348)). A forward wall-clock jump (NTP step) past `deadline_epoch` terminates the loop with `deadline_reached` possibly before restoration completes; a backward jump extends the window / freezes lease expiry. `_sleep` clamps backoff against the wall-clock horizon ([`451`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:451)–[455](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:455)), which is jump-sensitive. No test injects a clock jump. |
| e | Candidate dead + VRAM freed before incumbent restoration | **MISSING** | `candidate_running()` only checks a candidate command exit code or marker file ([`foxfire-restore-watchdog.py:261`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:261)–[279](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:279)). `restore()` stops only the **unit** (`systemctl stop foxfire-qwen4.service`) then starts it ([`foxfire-restore-watchdog.py:309`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:309)–[316](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:316)); it never kills the candidate process, never waits for it to die, and performs no GPU/VRAM check (no nvidia-smi, no memory probe). If a candidate still holds VRAM, the incumbent start fails on OOM with no detection path — the fake systemctl simply touches `healthy` ([`fake-services.sh:202`](../../deploy/foxfire/watchdog/fake-services.sh:202)–[208](../../deploy/foxfire/watchdog/fake-services.sh:208)) so tests cannot surface this. The expired-lease path restores even while the candidate is live ([`foxfire-restore-watchdog.py:408`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:408)) without stopping it first. |
| f | Returned-model validation through OmniRoute nonce; fresh nonce per attempt; fake echoes it | **COVERED** | Nonce is fresh per attempt and per poll iteration: `nonce=f"wd-{self.attempts}-{self._now()}"` ([`foxfire-restore-watchdog.py:353`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:353); status uses `st-{now}` at [`367`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:367)). `inference_ok` sends the nonce in the payload and requires it in the completion body or raw response ([`foxfire-restore-watchdog.py:186`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:186)–[217](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:217), check at [215](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:215)). The fake OmniRoute echoes `msg["nonce"]` into the completion content ([`fake-services.sh:148`](../../deploy/foxfire/watchdog/fake-services.sh:148)–[155](../../deploy/foxfire/watchdog/fake-services.sh:155)) and 502s unless `omni-ok` exists, so stale-cache/wrong-backend responses fail the check. All 11 scenarios exercise this path via restoration + verdict assertions. |

## Top 3 gaps to close before the maintenance window

1. **(e) Candidate/VRAM exclusion is entirely absent.** Before any incumbent start, the
   watchdog must confirm the candidate process is dead AND VRAM is released (process check +
   GPU-memory probe, e.g. nvidia-smi free-memory threshold), and the expired-lease restore
   path must stop the candidate first. This is the highest-severity gap: a live candidate
   holding VRAM makes every restoration attempt fail silently behind a fake-healthy path.
2. **(c) No privileged path to `systemctl start foxfire-qwen4.service`.** On a host where
   sudo requires a password, bare `systemctl start` will fail polkit auth. Decide and
   implement the authorization mechanism (passwordless polkit rule / user unit / delegated
   systemd scope) and test it outside the fake-systemctl path.
3. **(a) Group/cgroup kill unproven.** Scenario 1 only kills one PID with `--daemon` armed.
   Add a fault-injection scenario that sends SIGTERM/SIGKILL to the orchestrator's process
   GROUP (`killpg`) and, if the watchdog runs under systemd, a cgroup-scoped kill; also
   decide whether `--daemon` must be mandatory (currently optional at
   [`foxfire-restore-watchdog.py:613`](../../deploy/foxfire/watchdog/foxfire-restore-watchdog.py:613)).

Secondary (not in top 3 but flagged): (b) liveness poll depends on OmniRoute — a routing
outage alone triggers spurious restore attempts; (d) all window deadlines are wall-clock,
so an NTP step can end or extend the maintenance window incorrectly.

## Changed files

- `results/starfire/watchdog-preflight-audit.md` (new; owned output). No watchdog or test
  code was modified.

## Validation

- `python3 tests/deploy/test_restore_watchdog.py` run in this worktree (round 2 re-verification):
  `11/11 scenarios passed`, exit code 0. All ten numbered scenarios plus
  `refuses_obsolete_primary_env` reported PASS; total runtime ~83 s (reserve_before_deadline
  dominated at 60.5 s).
- Audit-only scope honored: no changes to `deploy/foxfire/watchdog/foxfire-restore-watchdog.py`,
  `deploy/foxfire/watchdog/fake-services.sh`, or `tests/deploy/test_restore_watchdog.py`.
  Only this audit file was created/edited.
