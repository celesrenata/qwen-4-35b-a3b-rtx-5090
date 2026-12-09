# Superseded operations (as of 2026-12-09)
`docs/OPERATING_POLICY.md` removed the production-protection rules for this homelab. The mechanisms below implemented them. They are kept as historical evidence of how earlier results were produced. None of them is a requirement, and none is wired into anything that runs.

| Mechanism | Where | Status |
|---|---|---|
| Window tool: preflight, open, close, deadman timer, restore-prod | `tools/deploy/qwen4-window.sh`, tests `tests/deploy/test_window.sh` | inert, bannered; the flake package `window` and the NixOS module's use of it are removed |
| Campaign wrappers around the window tool | `tools/deploy/qwen4-campaign.sh`, `qwen4-campaign-v2.sh`, `tests/deploy/test_campaign.sh` | inert, bannered |
| Independent restoration verifier and arming lifecycle | `tools/deploy/foxfire-restoration-verify.sh`, `tools/wildfire/window_evidence.py`, `tests/wildfire/test_restoration_*.py`, `docs/FOXFIRE_RESTORATION_VERIFIER.md` | inert, bannered |
| Root stage helper tied to windows | `tools/deploy/foxfire_root_stage.sh` | inert, bannered |
| Experimental unit guards: refuse while Inkling is active or GPU memory exceeds 1,500 MiB, `ExecStopPost` restore, `RuntimeMaxSec` | `nix/module.nix`, `nix/checks.nix` | **removed**; the check now asserts their absence (module evaluation passes on a gremlin) |
| Wildfire campaign controller, preflight, owner-authorization generators | `tools/wildfire/campaign.py`, `preflight.py`, `gen_*campaign*.py`, `gen_owner_request.py` | inert; their output documents are historical |
| Owner authorization requests, window plans, host-frozen requests | `docs/*AUTHORIZATION_REQUEST.md`, `docs/*_REQUEST.md`, `docs/FIRST_LIGHT_*`, `docs/DEPLOYMENT_AND_ROLLBACK.md`, and the other files listed in the 2026-12-09 banner commit | bannered |
| GPU gate on `gpu-done.json` markers | `tools/infra/gpu_gate.py` on the `integrated`, `phoenix` and `revised-exec` branches; `launch_revised.sh` | historical; not carried to main; workflows use queue states |
| NW-01 smoke1 mechanics: quiet-period gate, deadman, restore, restoration check, manual marker collector | `tools/nightwatch/gpu/superseded/` | kept as the record of smoke1 |
| Session scripts with stop, deadman, restore and verify on the host | `/var/lib/foxfire/revised/scripts/session_revised.sh`, `/var/lib/foxfire/r0mkv/scripts/session_r0mkv.sh`, `/root/integ/tools/integrated/session_remote.sh` | files on esnixi left in place, never started again; the NW-01 copies were deleted |

## What replaced them
`tools/gpuq/` (deployed on esnixi at `/var/lib/foxfire/gpuq`, runner unit `foxfire-gpuq`): a FIFO job queue that holds `/run/foxfire-gpu.lock` per job, stops `inkling2-rtx` if it is running, runs the job at once, kills leftovers, records the state (`succeeded`, `unsuccessful`, `failed`, `retry`, `blocked`) and starts the next job, with no restore, no quiet period, no deadman and no marker to write. The workspace steering file `.kiro/steering/homelab-operating-policy.md` carries the rules to agents.

## Reading older documents
A requirement in an older document to restore production, wait for quiet, hold a window, obtain authorization or write a completion marker is superseded. The measurements, hashes, designs and results in those documents stand on their own evidence.
