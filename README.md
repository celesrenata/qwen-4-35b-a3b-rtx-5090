# qwen-4-35b-a3b-rtx-5090
Inference engine work for Qwen4-35B-A3B on one RTX 5090 (SM120), successor to the Inkling 2 Mini RATFIRE program.
Status: Phase 00 complete, Phase 01 preparation in progress. Nothing here has run on a GPU. Nothing is deployed.
Start with `docs/PHASE00_REPORT.md`. Claims in `docs/` carry one of five tags: **[V]** verified (source/metadata read, check reproducible), **[M]** measured (a run happened), **[C]** calculated, **[H]** hypothesis, **[U]** unknown.
Production (`inkling2-rtx`, port 18081) is untouched. The experimental service is `qwen4-rtx-exp` on port 18082 and is never enabled by default.
