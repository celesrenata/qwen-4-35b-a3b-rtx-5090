# FOXFIRE Restoration Watchdog

`deploy/foxfire/watchdog/foxfire-restore-watchdog.py` — an independent, stdlib-only
watchdog that restores the **live incumbent** inference service when a maintenance
window goes wrong, and records an auditable verdict either way.

Companion documents:

* [`docs/FOXFIRE_RESTORATION_VERIFIER.md`](FOXFIRE_RESTORATION_VERIFIER.md) — the
  restoration verifier this watchdog implements on top of.
* [`docs/WILDFIRE2_RESTORATION_VERIFIER_AND_WINDOW.md`](WILDFIRE2_RESTORATION_VERIFIER_AND_WINDOW.md)
  — window semantics (MAX_WINDOW) that the deadline/reserve parameters mirror.
* [`results/foxfire-production-provenance-20261228.md`](../results/foxfire-production-provenance-20261228.md)
  — the December 2026 incumbent facts, used when the host does not name its profile.

## What it restores (and what it refuses)

The watchdog restarts `foxfire-qwen4.service`. It arms only when the launch record names
the profile this host is deployed with, taken from the first of:

1. `--expected-profile P` (and `--expected-kv-resident N` to check the cap too);
2. the first line of `/etc/foxfire/profile`, which the NixOS module writes;
3. `f8h-hc16x256k` with `--kv-resident 35260`, from the provenance report.

Any other record is refused with exit code **3**. That includes the **obsolete** OC-00
`oc-c072w` stack in `deploy/foxfire/primary.env`.

## Survival model: why it outlives the orchestrator

The watchdog must remain effective when the orchestrator that started the maintenance
crashes, disconnects, or is terminated. It achieves this by:

1. **Detaching** (`--daemon`): a double fork into a new session, with stdio redirected
   to `/dev/null`. SIGHUP/SIGTERM aimed at the orchestrator's session cannot reach it.
   `SIGHUP` and `SIGQUIT` are additionally ignored in the loop.
2. **Never depending on the orchestrator**: `--orchestrator-pid` is informational
   only (an `orchestrator_gone` event is recorded when it dies); no code path waits
   for the orchestrator or treats its death as fatal.
3. **Never dying on a service fault**: every probe is wrapped so a dead/failing
   fake/real service produces an event and a retry, not an exception.
4. **Bounded termination**: the loop always ends with a recorded verdict
   (`verdict.json`) at or before the absolute deadline — restored or failed.

## CLI

```text
arm     --state-dir D --restore-cmd JSON --deadline-epoch E --lease-file F
        [--expected-profile P] [--expected-kv-resident N] [--candidate-cmd JSON]
        [--candidate-marker PATH] [--lease-ttl S] [--reserve-s N] [--poll-s N]
        [--stop-timeout-s N] [--start-timeout-s N] [--health-timeout-s N]
        [--inference-timeout-s N] [--max-attempts N] [--orchestrator-pid N] [--daemon]
status  --state-dir D
disarm  --state-dir D [--wait-s N]
all:    [--engine-url URL] [--omniroute-url URL] [--model M] [--inference-prompt P]
        [--api-key-file PATH]
```

Exit codes:

| Code | Meaning |
|---|---|
| 0 | verdict `RESTORED`, healthy `status`, or disarmed |
| 1 | verdict `RESTORE_FAILED` (or status unhealthy) |
| 2 | missing launch record / invalid options / deadline in the past |
| 3 | launch record is **not** the deployed incumbent |
| 4 | duplicate restoration request rejected (a live watchdog is already armed) |
| 5 | `disarm`: the watchdog has not exited yet; its files are kept |

Defaults mirror the production facts: engine health on `127.0.0.1:18083/health`,
OmniRoute inference verification on `127.0.0.1:20128/v1/chat/completions` with model
`vllm/qwen4-35b-a3b`. `status` uses the addresses of the armed watchdog when there is one.

`disarm` sends SIGTERM to the recorded watchdog after checking that the pid is still that
process. A restart in progress is finished first. The files are deleted once it has exited.

`--api-key-file` names a file holding the OmniRoute key. The key itself is never recorded.

## Restoration success: engine health AND OmniRoute inference

A restoration counts as successful only when **both** hold:

1. **Engine health** — the engine health endpoint answers HTTP 200 with a body
   reporting `status: ok` / `loaded: true`.
2. **OmniRoute inference** — a `POST /v1/chat/completions` against the OmniRoute
   route returns 200 **and the reply is exactly the one-time string the prompt asked for**.
   The string is only in the prompt, and thinking is turned off so the reply fits in
   64 tokens. This proves a live completion, not a cache.

A `start` that exits 0 but leaves the engine unhealthy is a **failed** restoration:
the failed `start` is never masked by the recorded-argv fallback.

## Restoration mechanism

1. `systemctl stop` / `systemctl start foxfire-qwen4.service` when the unit exists
   (or `WD_FAKE_SYSTEMCTL` in tests).
2. Otherwise `--restore-cmd`, else the `argv` in the launch record, is launched detached
   (host without the unit). Its output goes to `fallback.log`. It may keep running or exit 0;
   health decides. It is stopped before another attempt launches a new one.
3. Health is then polled until `--health-timeout-s` (plus `--start-timeout-s` for a direct launch), then inference is verified
   until `--inference-timeout-s`.

## Launch record — the only external contract

The watchdog reads `<state-dir>/launch-record.json`, written by whoever arms the
window. This is the **only** external dependency:

```json
{
  "schema": "foxfire-launch-record/1",
  "incumbent": {
    "profile": "f8h-hc16x256k",
    "kv_resident": 35260,
    "engine": "/nix/store/...-basalt-qwen4-phx-fp8h-0.7.2",
    "argv": ["<frozen incumbent launch argv>"]
  }
}
```

* `profile` must match the deployed profile (else exit 3, see above).
* `argv` is the fallback launch command used only when no systemd unit exists.
* `engine` is recorded for provenance; the watchdog does not execute it directly.

## Maintenance lease semantics

* `--lease-file` holds a `foxfire-maintenance-lease/1` JSON document with
  `expiry_epoch`, `renewed_epoch`, `ttl_s`.
* On arm, an **existing lease is adopted as-is** (`lease_adopted` event) — even when
  expired, so the loop can act on the expiry. A fresh lease is issued only when none
  exists (`lease_issued` event).
* An **expired lease while a candidate is live** is itself a restoration trigger: the
  watchdog restores immediately on its first iteration (`lease_expired` event),
  before the generic fault poll can classify the same outage.
* While healthy, the lease is renewed when less than half its TTL remains
  (`lease_renewed` event).

## Reserve window before the absolute deadline

`--deadline-epoch` is the absolute maintenance deadline. `--reserve-s` (default
900 s) is time reserved for restoration **before** that deadline:

* `--max-attempts` limits the attempts before the reserve window. Inside the window
  (`epoch >= deadline - reserve_s`) it makes one bounded final attempt, also when that
  limit is used up, and then records the verdict. Both limits also apply after the lease expires.
* No attempt starts at or after the deadline. Sleeps and timeouts are cut to the time left.
* At the deadline the verdict is the last observation: `RESTORED` when the incumbent is
  healthy and alone, also when it never needed a restart.
* `--reserve-s 0` is permitted (logged as below the 900 s default) for tests that
  need immediate restoration.

## Evidence files (state dir)

| File | Contents |
|---|---|
| `events.jsonl` | append-only audit trail, one JSON object per line, schema `foxfire-restore-watchdog-event/1` |
| `verdict.json` | final verdict, schema `foxfire-restore-watchdog-verdict/1` (`RESTORED` / `RESTORE_FAILED`, `exit_code`, `epoch`, `why`) |
| `status-latest.json` | last `status` probe result |
| `watchdog.json` | arm record: full config, `armed_epoch`, watchdog `pid` (duplicate-request detection) |
| `fallback.log` | output of a directly launched incumbent |
| `watchdog.log` | human-readable log lines |
| `launch-record.json` | the incumbent record (input contract, see above) |

Event vocabulary (non-exhaustive): `armed`, `lease_issued`, `lease_adopted`,
`lease_expired`, `lease_renewed`, `status`, `fault_detected`, `restore_attempt`,
`restore_started`, `health`, `inference`, `restored`, `reserve_window`,
`restore_backoff`, `disarmed`, `orchestrator_gone`, `deadline_reached`, `verdict`.

## Failure-injection tests

`tests/deploy/test_restore_watchdog.py` runs ten scenarios plus the obsolete-stack
refusal test against **disposable fake services only**
(`deploy/foxfire/watchdog/fake-services.sh`): no real engine, GPU, systemd unit, or
OmniRoute route is ever touched.

| # | Scenario | What it proves |
|---|---|---|
| 1 | `orchestrator_termination` | watchdog (own session) survives SIGKILL of the orchestrator and restores |
| 2 | `candidate_crash` | candidate dies; watchdog detects the fault and restores the incumbent |
| 3 | `candidate_startup_timeout` | candidate never becomes healthy; watchdog restores anyway |
| 4 | `failed_health_endpoint` | engine answers 503; the failing endpoint is observed in the poll audit and restoration follows |
| 5 | `oom_simulation` | incumbent SIGKILLed; watchdog detects and restores |
| 6 | `interrupted_benchmark` | benchmark killed mid-run; restoration proceeds |
| 7 | `expired_maintenance_lease` | expired lease + live candidate triggers immediate restoration |
| 8 | `failed_first_restore` | first `systemctl start` fails; the watchdog retries and succeeds |
| 9 | `duplicate_restoration_requests` | a second concurrent arm is rejected (exit 4); one restoration |
| 10 | `reserve_before_deadline` | restoration time is reserved before the deadline; no attempt starts inside the reserve window beyond the bounded final one; verdict lands before the deadline |
| - | `refuses_obsolete_primary_env` | a launch record for the obsolete `oc-c072w` stack is refused (exit 3) |

`tests/deploy/test_restore_watchdog_regressions.py` covers the faults fixed on 2027-01-02.

Run:

```sh
python3 tests/deploy/test_restore_watchdog.py        # standalone
python3 -m pytest tests/deploy/test_restore_watchdog.py -q   # under pytest
```

Test-only environment hooks (never used in production): `WD_SLEEP_CMD`,
`WD_FAKE_SYSTEMCTL`, `WD_NOW`, `WD_RETRY_AFTER_S`, `WD_NO_STATUS_EVENTS`,
`WD_CANDIDATE_MARKER`, `WD_NO_DEDUP`.

## Integration contract (for the parent orchestrator)

1. Write `launch-record.json` (contract above) into the state dir.
2. `arm` the watchdog with `--daemon --deadline-epoch <absolute> --reserve-s <s>
   --lease-file <path> --restore-cmd <JSON argv> --engine-url <health> --omniroute-url <inference>`.
3. The orchestrator may then die; the watchdog continues independently.
4. Poll `verdict.json` (or `status`) for the outcome; `disarm` stops it and cleans the state dir.
