# FOXFIRE restoration verifier (arming lifecycle v2)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
Helper: `tools/deploy/foxfire-restoration-verify.sh`, evidence gate and verdict module `tools/wildfire/window_evidence.py`. Tests: `tests/wildfire/test_restoration_verify.py` (evidence and checks), `tests/wildfire/test_restoration_lifecycle.py` (arming, observations, verdict), `tests/wildfire/test_verifier_gate.py` and `tests/deploy/test_campaign.sh` (window gate). Fakes only. The helper passes `preflight.check_restoration_helper`.
## Why this exists
Campaign G's verifier was started after the window, so it refused (exit 3). Starting it was an operator step that nothing enforced. Version 2 makes the start a state the window checks: the window refuses to begin unless the verifier has armed.
## Lifecycle
| # | Directive requirement | Mechanism |
|---|---|---|
| 1 | Start before production is stopped | `arm` refuses (exit 3, `REFUSED_NO_EVIDENCE` verdict, no snapshot, no record) if the launch log already has `LAUNCHED` or `/run/qwen4-window/armed` exists |
| 2 | Record the pre-window snapshot | `arm` runs `snapshot` first (asserts ExecStart identity `d1d79869788401f4`, production active, never overwrites), then fixes `since` |
| 3 | Observe the exact launch | the background loop writes `launched` with its epoch to `<ARM_RECORD>.observations.jsonl` when the `LAUNCHED` line appears; `armed_seen` when `/run/qwen4-window/armed` appears |
| 4 | Observe the exact termination | `armed_removed` is written when the armed file disappears. The armed file must have been seen while watching, otherwise there is no termination observation and the verdict is `REFUSED_NO_EVIDENCE` |
| 5 | Verify the restored service independently | after the evidence gate, the unchanged `verify` checks run (service, identity, lease, GPU processes, endpoint, one 8-token request, no experimental process, profiling permissions) |
| 6 | Machine-readable verdict | `VERDICT_OUT` JSON, schema `foxfire-restoration-verdict/1` |
`arm` writes `ARM_RECORD` last and atomically, only after the loop has created `<ARM_RECORD>.ready`. The loop runs in its own process group (`set -m`, `nohup`), is not a child of the window script and is not started by it.
## Commands
```
foxfire-restoration-verify.sh arm MANIFEST WINDOW LAUNCH_LOG SNAPSHOT_OUT ARM_RECORD VERDICT_OUT   # 0 armed, 2 not armed, 3 late start
foxfire-restoration-verify.sh check-armed ARM_RECORD MANIFEST WINDOW                              # 0 armed, 2 not armed (reason printed); read-only
foxfire-restoration-verify.sh snapshot OUT | verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT            # as before; verify also writes a verdict if VERDICT_OUT is set
```
`ARM_RECORD` (`foxfire-restoration-arm/1`): `state` (`armed`), `pid`, `pid_starttime`, `since`, `window`, `manifest_sha256`, `snapshot`, `snapshot_sha256`, `launch_log`, `verdict_out`, `armed_epoch`.
`check-armed` exits 0 only if the record parses and is `armed`, the process with `pid` has the recorded start time and its command line is this script's `arm-loop`, `since` is not in the future, the window and the manifest hash match, the snapshot exists with the recorded hash and was taken before arming, the launch log has no `LAUNCHED` line and `/run/qwen4-window/armed` does not exist. Otherwise it prints the reason and exits 2.
## Operational sequence for a window
1. `arm` (host, as the operator, before anything else). Keep `ARM_RECORD` and `VERDICT_OUT` paths for this window.
2. `check-armed` (the `ch-authorize.sh` and `ch-window.sh` gates run it themselves).
3. `ch-authorize.sh N "<owner>" "<note>"`: refuses if not armed, so no authorization is recorded for an unarmed window.
4. `ch-window.sh N > LAUNCH_LOG`: refuses with exit 1 before stopping anything if not armed. The `LAUNCH_LOG` path is the one given to `arm`.
5. The loop observes launch and termination, verifies production, writes the verdict, exits.
6. Read `VERDICT_OUT`. `VERIFIED` is the only certification.
## Verdict (`foxfire-restoration-verdict/1`)
Fields: `schema`, `window`, `verdict` (`VERIFIED` exit 0, `RESTORE_FAILED` 1, `REFUSED_NO_EVIDENCE` 3, `DISARMED` 3), `exit_code`, `reason`, `launch_observed_epoch`, `termination_observed_epoch`, `armed_observed_epoch`, `since`, `outage_record`, `launch_log`, `manifest_sha256`, `snapshot` (`path`, `sha256`), `checks` (list of `name`, `result` pass or fail, `detail`), `observations`, `written_epoch`. `window_evidence.validate_verdict` enforces the schema: `VERIFIED` needs both observation epochs (termination not before launch), a snapshot hash and only passing checks. Observation epochs come only from the observation log; a missing observation is `null`, never a guess. `DISARMED` is written if the loop receives SIGTERM, SIGINT or SIGHUP before the window ends.
## Refuse-if-not-armed
Implemented in the new versioned scripts `results/wildfire/campaign-h/stage/ch-window.sh` and `ch-authorize.sh`, derived from the Campaign G scripts by names and identity placeholders plus one block (`# --- verifier arm gate begin/end`): bind the sha256 of the helper and of `window_evidence.py` (`@VERIFIER_SHA@`, `@EVIDENCE_SHA@`, bound after the host freeze), then `check-armed ... || fail "independent verifier has not armed"`. `preflight.check_window_template_gate` checks the block. Frozen and unchanged: `tools/wildfire/campaign.py` (`d37f3add...`), `tools/deploy/qwen4-campaign.sh` (`df6313e7...`), `tools/deploy/qwen4-window.sh` (`9fc19509...`) and the Campaign G scripts; a test asserts the hashes and a clean `git diff` against `ffedbb9`. No frozen controller was edited.
## Independence
| | Restoration mechanism | Independent verifier |
|---|---|---|
| Parts | `qwen4-window.sh close`, ExecStopPost `restore-prod`, `qwen4-window-deadman` timer, `foxfire-fl-watch` watcher | `foxfire-restoration-verify.sh` |
| Job | Restore production and compare identity with the armed file | Observe from outside, certify or refuse |
| Writes | Start/stop units, remove `armed` | Its own snapshot, record, observation, verdict files; one 8-token chat request |
| Depends on the other | No. None of them calls, reads or waits for the verifier | No. It only reads `is-active` of the deadman and watcher units |
| Verifier absent or failing | They run regardless | Reports only, cannot cause or prevent a restore |
The only coupling is the window gate, which runs before the window changes anything and only reads the arm record. A verifier that dies after the window started does not stop the window, the watcher or the deadman.
## Evidence required before any check
Unchanged: `LAUNCHED` line in a launch log modified after the verifier started; `outage-<t0>.txt` with t0 after the start and `result=verified`; `campaign-result.json` final, this window, this campaign, exactly this window's plan ids and host plan hashes, started plans inside [t0, deadline]; no armed file, deadman, watcher and `foxfire-fl` inactive; a snapshot taken before t0 whose MainPID differs from production's now.
## Campaign G is not certified
Campaign G window 1 (`cg-w1-r1`) ran with no pre-window snapshot and the verifier exited 3. Nothing in this change generates a snapshot, arm record or verdict for it, and `test_campaign_g_is_not_certified_retroactively` asserts that `results/campaign-g-cg-w1-r1` has none. Its exit 3 stands. The read-only production health check after it (`.agents/tasks/foxfire-breakthrough/notes/health-check-1.md`) describes production at that moment and is not a certification of that window.
## Limits
Tests use fakes; `arm` has not run on the host (no host access in this stage). The loop uses `ps` for process identity (start time and command line), and `set -m` for its own process group. A window shorter than the poll interval (default 5 s) could appear and vanish between polls; real windows last minutes, and the failure mode is a refusal.
