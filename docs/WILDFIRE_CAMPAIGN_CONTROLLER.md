# WILDFIRE campaign controller
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
`tools/deploy/qwen4-campaign.sh` over the unchanged `tools/deploy/qwen4-window.sh`, and `tools/wildfire/campaign.py` (tests: `tests/wildfire/test_campaign_rehearsal.py`, `tests/deploy/test_campaign.sh`).
FIRST LIGHT's `executor.py`, `ledger.py`, `qwen4-window.sh` and `serve_probe_v2.py` are not edited (their hashes are part of FIRST LIGHT's plan hashes).

## Flow of one window (`qwen4-campaign.sh run MANIFEST WINDOW`)
1. Before T0, as the precheck of `qwen4-window.sh run`: `campaign.py validate` for every plan of the window: spec text hash, host `plan_sha256` re-frozen with `hash_inputs` (drift refuses), binaries and inputs present, authorization present and unconsumed. A failure changes nothing.
2. `qwen4-window.sh run <W>`: T0, one absolute deadline, deadman and watcher armed, production stopped within its budget, the controller started as the sandboxed unit `foxfire-fl.service` under the 5090 lease (`flock -n`), which it holds while it lives.
3. `campaign.py run`: for each plan in manifest order: deadline check (the plan's worst case + restore budget + kill grace must fit, else stop launching; the authorization stays unconsumed), authorization check (read-only), then `exec-plan` in its own process group, where `executor.execute_gpu` re-freezes, compares, consumes the single-use authorization and runs the steps. The controller polls the group: plan time limit, host RSS ceiling and GPU memory ceiling (SIGINT, then SIGKILL after the kill grace). After each plan it kills leftovers in the group and verifies the engine is gone: the plan's ports are free and `nvidia-smi` lists no compute process (a failed query counts as not released).
4. The controller ends (all plans done, no time left, a fatal condition, SIGTERM or SIGINT): the window watcher closes the window, restores Inkling and verifies health, ExecStart identity, GPU ownership and `/v1/models`; the outage record says MET, MISSED or NOT MET. The deadman and `ExecStopPost` cover a dead controller.

## Statuses (`<run root>/campaign-result.json`)
`evidence_complete` (every required `FOXFIRE_MEASURE` line present; acceptance still unevaluated), `missing_evidence` (the plan completed but a required line is absent: not a pass), `failed`, `refused` (authorization or drift; nothing ran), `not_started`. Fatal (end the window): `timeout`, `deadline`, `memory_limit`, `release_failed`, `interrupted`.
Exit codes: 0 all plans ran, 1 a plan failed, lacked evidence or was refused, 2 fatal, 3 not enough time for the next plan.

## Plan hashes
The executor hashes the pack and the engine tree, which exist only on the host. `frozen-plans.json` carries `plan_sha256_precomputed` (host variable values, `hash_inputs=False`, host Python 3.14.10: drift detection only) and `plan_sha256: null`. `campaign.py freeze` on the host fills the real hash into `host-frozen-plans.json`, which `validate` and `run` require.

## What it never does
Record or widen an authorization, edit the ledger beyond the executor's own consumption entries, touch Inkling's unit, files or routing, stop anything by process name, or write outside the window's run root and the ledger.
