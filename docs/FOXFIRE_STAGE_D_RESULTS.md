# FOXFIRE Stage D results: restoration-verifier lifecycle (directive section 9)
Base `06fe76d` (Stage C). CPU only, fakes only; no host access, no production traffic, no push. `tools/wildfire/campaign.py` (`d37f3add...`), `tools/deploy/qwen4-campaign.sh` (`df6313e7...`), `tools/deploy/qwen4-window.sh` (`9fc19509...`) and the Campaign G stage scripts are unchanged.
## Built
| Item | Where |
|---|---|
| `arm`, `check-armed`, `arm-loop` (internal), verdict and observation log | `tools/deploy/foxfire-restoration-verify.sh` |
| `write_verdict`, `validate_verdict`, `observations`, arm record helpers; evidence gate signatures unchanged | `tools/wildfire/window_evidence.py` |
| Refuse-if-not-armed in new versioned scripts | `results/wildfire/campaign-h/stage/ch-window.sh`, `ch-authorize.sh` |
| Preflight: `check_restoration_helper` requires `arm`, `check-armed` and the verdict; new `check_window_template_gate` | `tools/wildfire/preflight.py` |
| Documentation | `docs/FOXFIRE_RESTORATION_VERIFIER.md` |
## Commands and exit codes
| Command | Exit | Result |
|---|---|---|
| `R/.venv/bin/python -m pytest -q -p no:cacheprovider tests/wildfire/test_restoration_lifecycle.py tests/wildfire/test_restoration_verify.py` | 0 | 52 passed |
| `bash tests/deploy/test_campaign.sh` | 0 | passed 23, failed 0 (5 new gate cases) |
| `preflight.check_restoration_helper(foxfire-restoration-verify.sh)` | 0 | `[]` (lifecycle certification of the helper) |
| `bash tools/wildfire/run_checks.sh` | 0 | pytest exit=0 (1535 passed, 2 skipped), deploy exit=0 |
## Tests added
Lifecycle: arm order (snapshot, loop, record), process group, failed snapshot, no overwrite, `check-armed` failures (no record, dead pid, reused pid, foreign process, state, window, since, snapshot hash and absence, manifest change, window launched or armed, read-only), late-start refusal (launched, armed), full window `VERIFIED` with both observation timestamps, no launch observed, no termination observed, armed file never seen, `RESTORE_FAILED`, evidence refusal, `DISARMED`, verdict schema accept and reject cases, independence of the restoration mechanisms, Campaign G not certified. Gate: frozen hashes, clean `git diff` against `ffedbb9`, Campaign H scripts differ from Campaign G only by names, placeholders and the gate, gate position, shell behavior with the real helper (no record: exit 1 before the wrapper; live record: wrapper reached; dead loop and tampered helper: refused).
## Not done, by design
- Campaign G is not certified and no snapshot, record or verdict was generated for it.
- `arm` has not run on the host. The `@VERIFIER_SHA@` and `@EVIDENCE_SHA@` placeholders, and Campaign H's engine identities, are bound in Stage E.
- No host health re-check in this stage: it stages nothing on the host. The last read-only check (`notes/health-check-1.md`, 2026-12-06T03:48Z) postdates Campaign G; repeat it before Stage E host staging.
