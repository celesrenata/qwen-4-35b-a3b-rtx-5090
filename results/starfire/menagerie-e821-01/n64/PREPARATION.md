# STARFIRE E821 · shared N64 · paired inference pending

CPU preparation only. No GPU trial was submitted. The sole local RTX 5090 had 4,057 MiB free with FOXFIRE loaded. The [prior engine measurements](../../fixed28-validation/README.md) used 20,808 MiB (fixed FP32) and 20,768 MiB (fixed packed 28-bit) at full reservation. Those were separate workloads and cannot establish E821 quality or speed.

## Frozen design

Use the [deployed worker contract](inputs/config.json) with scripted supervision and the Menagerie native parser, normalizer, compact parent report and verification gate. Run identical packet bases, prompt IDs, seed 4468 and 512-block selection on both [verified binaries](engines.lock). Use separate local STARFIRE servers, shared STQ pack, NVFP4 KV, 10,240 expert slots and full 262,144-token reservation. The client has no production endpoint or fallback.

Seventeen packets per condition include 13 repairs (five require a final LF) and four diagnostic controls. Planned order is short FP32, short packed, long packed, long FP32. Long adds a fixed synthetic telemetry prefix. [Offline first-turn token counts](inputs/tokens.json) from the pack tokenizer and Qwen4 renderer span 3,060–3,107 and 17,021–17,066. Actual request usage must be recorded separately. All 17 fixture bases and the prompt contract passed CPU preflight. All [30 parser and file-ending controls](inputs/byte_controls.json) passed. These are harness checks only.

## Run boundary

The existing GPU queue interrupts FOXFIRE and resumes it after draining. Do not submit while uninterrupted availability is required. The staged job runs as the workspace user inside the queue, checks the frozen inputs and binaries, and requires the conflicting service to be inactive. No service configuration edits are included. The launch path has not been tested on GPU.

Rebuild the native parser via bash bundle.sh from this directory with sibling Menagerie fbd6e2e25, then verify inputs.lock and engines.lock. CPU checks use python3 -B preflight.py. After a permitted queue run, python3 -B compare.py JOB_DIRECTORY checks attribution, independent patch replay, worker observations and evidence. It records first-pass and final verified acceptance, failure-inclusive wall time, median request prefill and decode rates, post-task process MiB, and paired action equality. Inspect discrepancies before drawing conclusions.
