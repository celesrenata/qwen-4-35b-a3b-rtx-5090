# WILDFIRE II section 10: restoration verifier and launch configuration
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**

## Campaign H facts (preserved, not rewritten)
- The Campaign H verdict `raw/stage/ch-verdict-w1.json` (sha256 b1169b49...) says RESTORE_FAILED. Its only failing check was `no_experimental_process`, which matched the
  operator's polling ssh shell (pid 3625675, `bash -c "sleep 1500; systemctl is-active foxfire-fl.service ..."`). All other checks passed. The file is not edited, re-run or
  overwritten, and this change does not reclassify it as an independent certification. A later window gets a new verdict from the repaired verifier.
- `ch-window.sh` never exported `MAX_WINDOW`; `qwen4-window.sh` refused the 11,200 s window at `300..7200`, and the relaunch used an undocumented `MAX_WINDOW=11200` environment override.

## Experimental-process detection
`tools/deploy/foxfire_experimental_procs.py` (called by `foxfire-restoration-verify.sh`, also `scan-experimental`) replaces `pgrep -fa "basalt-qwen4|foxfire-fl"`.
A process is experimental by identity: (1) its cgroup has a `foxfire-fl.service` or `qwen4-rtx-exp.service` unit component (service ownership); (2) its executable
(`/proc/PID/exe`) is a `basalt-qwen4*` engine; (3) it is a python interpreter running `campaign.py run`; (4) its parent chain reaches one of those. Processes in the
`inkling2-rtx.service` cgroup and the verifier's own ancestry are never matched. Command-line text is never matched, so an ssh shell, `grep`, `tail` or `vim` that names
`foxfire-fl` is not a hit, and no ssh shell is excluded wholesale: an engine started from an ssh shell is still found by its executable.
Fixtures: `tests/wildfire/test_experimental_procs.py` (fake /proc trees; the Campaign H shell, real engines, controller, children, production).

## MAX_WINDOW
`campaign.py`, `qwen4-campaign.sh`, `qwen4-window.sh` and `ch-window.sh` are frozen (hash-pinned by tests) and unchanged. The documented successors are:
- `tools/deploy/qwen4-campaign-v2.sh run MANIFEST WINDOW SECONDS --max-window N`: N is required and checked before the frozen wrapper runs (integer; 300 <= SECONDS <= N <=
  14,400; equal to the manifest window's `cap_s` when present; an ambient `MAX_WINDOW` must be unset or equal N). It exports `MAX_WINDOW` itself, then execs the frozen wrapper,
  which validates the manifest, runs the precheck and arms the window unchanged.
- `results/wildfire/campaign-h/stage/ch-window-v2.sh`: ch-window.sh plus the v2 launcher with `--max-window 11200`, binding of the v2 launcher and scanner hashes
  (`@WRAPPER_V2_SHA@`, `@PROCS_SHA@`, filled at freeze like the other identities), and `unset MAX_WINDOW`.
- The freeze path is unchanged: `campaign.py freeze` already writes the per-window `cap_s` that v2 checks against; no successor controller is needed.
Tests: `tests/deploy/test_campaign.sh` (MAX_WINDOW section) and `tests/wildfire/test_max_window_template.py`.

## Unchanged
The window script's restore, the foxfire-fl-watch watcher, the deadman timer and the restoration verifier's arm/verify lifecycle are not modified; the verifier only changes how its last-step process check identifies experimental processes.
