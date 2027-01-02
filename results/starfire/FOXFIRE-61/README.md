# FOXFIRE 61 · Qwen4 overnight evaluation

Both candidates use the original 0.7.2 FP8H engine and model pack and incorporate FOXFIRE 60 adaptive mixed scheduling and the reasoning-off opening optimization. No change to the weights. No production deployment. The live service had 35,260 resident cells. Paired release comparisons use the published 40,960 setting in both arms.

## Patch selection and use

Each patch is complete against the pinned Basalt tree in path.sh. Choose one. The compact candidate uses update.patch. The history experiment uses enhanced.patch and also copies selected earlier tool observations into a clearly marked section of the latest tool response. Treat this as experimental and restrict to trusted read-only histories. Repeating untrusted content may increase its influence or confuse provenance. No prompt is shared across requests. No expected values, answer keys or client-side fixes are used by the server.

From this directory run the following in a fresh shell. This checks the exact files against the tested copies without touching the Nix store.

    source path.sh
    "$py" package.py

To reproduce in a separate writable checkout of the same source, apply one patch with git apply and enable FOXFIRE_RECALL=compact and FOXFIRE_ADAPTIVE_MIXED=1 in the test server environment. Leave the variables unset for the ordinary path. The wrappers updated/bin/basalt and enhanced/bin/basalt select the candidate and turn on adaptive scheduling. Set FOXFIRE_RECALL separately. Do not run a second server during the campaign.

The long-text path looks up rare identifiers in a single long user message. It inserts short quoted excerpts before the final question, keeps the source intact and skips insertion when the exact token count leaves insufficient room. This targets explicit identifiers with short matching lines. Questions spanning multiple paragraphs, heavily repeated names, implicit references and long lines may not benefit. Quoted text is still untrusted. The API count endpoint measures the original request. Completion usage can include added tokens. Compare cache and latency as well as accuracy.

## Evidence and limits

- selected.json records the early screen. The first focused run hit a startup check for a route absent from raw Basalt. common-initial.py preserves that implementation. The corrected local check requires a loaded model and the expected context. Only completed screens are scored.
- decision.json selects based on historical C6 performance. That comparison is selection data. Inspect the separate holdout, changed-format ticket tests, E4, isolation and C16 before making a release decision.
- The recovered corpus grader reproduced the archived 148/185 result. Current code-edit checks run confined. Layer 5 verifies the frozen manifest and requires network and filesystem confinement under the unprivileged worker account. D4 uses the shared raw engine. The direct API adaptation of the OmniRoute probe uses one loopback model and the raw n_ctx field. It cannot validate live router aliases, limits or routing while production is offline.
- REPORT.md and summary.json summarize completed stages. Rebuild with python3 report.py. Consult runs/<stage>/run.log, invocation.json and result files for errors, boundary behavior and incomplete runs. A successful process alone does not imply its metrics passed. Keep raw inputs and responses private.
- The original and candidate use the same 16 × 262,144 and experimental 12 × 1,048,576 capacities. Occupancy targets leave eight tokens free per lane. Concurrent retrieval uses shorter prompts with response space. They are separate measurements.
- guard.log and health.csv record thermal and memory decisions. The external guard freezes the entire benchmark cgroup above 90 °C for at least 300 seconds and checks again. Sensor, memory and time limits terminate the campaign. Production recovery belongs to gpuq. Check restored.txt and service.txt for the independent service identity and streaming check.
