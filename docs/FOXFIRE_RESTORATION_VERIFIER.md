# FOXFIRE restoration verifier (Campaign G)

Helper: `tools/deploy/foxfire-restoration-verify.sh`, evidence gate `tools/wildfire/window_evidence.py`. Tests: `tests/wildfire/test_restoration_verify.py` (fakes only). It passes `preflight.check_restoration_helper`.

## What it is, and what it is not

| | Restoration mechanism | Independent verifier (this helper) |
|---|---|---|
| Parts | `qwen4-window.sh close`, ExecStopPost `restore-prod`, `qwen4-window-deadman` timer, `foxfire-fl-watch` watcher | `foxfire-restoration-verify.sh` |
| Job | Restore production after the window and compare its identity with the armed file | Re-observe production from outside after the window and certify or refuse |
| Writes | Starts and stops units, removes `armed` | Nothing. No unit, drop-in, driver, routing or permission change; one 8-token chat request |
| Failure of the other | Runs regardless of this helper | Reports only; cannot cause or prevent a restore |

This helper is additive. It does not replace, wrap or modify the mechanism, and the mechanism does not depend on it.

## Usage (on the host, read-only)

1. Before the window: `foxfire-restoration-verify.sh snapshot OUT` (asserts identity `d1d79869788401f4`, records MainPID and profiling permissions; refuses to overwrite).
2. Start `foxfire-restoration-verify.sh verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT` before the window is authorized or launched. Its start time is the cut-off for all evidence. `LAUNCH_LOG` is the window script's stdout.
3. Exit 0 verified, 1 a restoration check failed, 2 usage, 3 evidence refused (nothing certified, no production request made).

## Evidence required before any check (the FIREBREAK defect)

Campaign F's helper ran its first check before launch and printed the identity without asserting it. Production before a window looks like production after it, so the helper refuses unless all of these hold:

- `LAUNCHED` line in the launch log, file modified after the verifier started.
- Outage record `outage-<t0>.txt` with t0 after the verifier started and `result=verified`.
- `campaign-result.json` in the manifest's run root: `final`, this window number, this campaign, exactly this window's plan ids with their host plan hashes, each started plan inside [t0, deadline] and after the verifier started.
- No `armed` file; deadman timer, watcher and `foxfire-fl` unit inactive.
- Pre-window snapshot taken before t0, and production's MainPID differs from the snapshot's (it was stopped and restarted).

## Checks after the evidence

Service active; ExecStart identity asserted equal to `d1d79869788401f4`; `5090.lock` held by the MainPID; GPU compute-app query exits 0 with finite pid and memory values, at least one process, all in production's cgroup; finite `memory.used`; `/v1/models`; one chat completion (`max_tokens` 8, non-streaming, no tools, no session); no `basalt-qwen4`/`foxfire-fl` process; no armed window; `perf_event_paranoid` and `RestrictProfilingToAdminUsers` equal the snapshot.

The window and its identity are bound by the host manifest (window number, plan ids, host `plan_sha256`). Fixed identities are unchanged.
