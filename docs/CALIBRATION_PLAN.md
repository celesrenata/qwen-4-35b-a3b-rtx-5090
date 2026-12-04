# Calibration plan

Defines the Calibration_Set and the Held_Out_Set for FOXFIRE quantization. Nothing here has been run on a GPU. Selection, packing and leak checks are implemented in `tools/quantize/calibration.py` (CPU-only).

## Calibration_Set

Purpose: activation statistics for PTQ (Hessians, amax, AutoQuantize sensitivity) on workloads matching the deployment target.

Packing (reference): 512 sequences of 2048 tokens, using Qwen4's own tokenizer. The recipe may override both numbers. Selection is seeded and independent of input order. The seed, sample count, token count and content hash are recorded in every Export_Bundle.

| Category | Content | Why |
|---|---|---|
| Repo-level coding | Multi-file source with surrounding repo context, diffs, build files | Dominant workload; exercises attention and expert routing | Repo-level coding | Multi-file source with surrounding repo context, diffs, builads | Constrained-format output is sensitive to router and head precision |
| Tool calls | Prompts and completions in the `qwen4` tool-call dialect, including tool results | Dialect tokens are rare in generic text |
| Multi-turn agent workflows | Think, call tool, observe, continue transcripts | Long dependency chains and thinking spans |
| Multi-file editing | Edit instructions with several files and patch-style outputs | Cross-file reference tracking |
| Long-context retrieval with distractors | Needle-style retrieval with similar-looking distractors, long filler | Covers long-range attention and GDN state paths |
| Speculative generation | Model-generated continuations at the target sampling profile | Matches the MTP draft/verify distribution |

Per-category sample counts are set by the recipe and recorded with the calibration identity. Every category must be non-empty. Samples are stored pre-tokenized (`tokens`) with a stable `id` and a `category`.

## Held_Out_Set

The Held_Out_Set is evaluation data never used for calibration or tuning. It reuses the RATFIRE qualification split definitions from `docs/QUALIFICATION_PLAN.md` (the "qualification split, seed 2000" referenced there for the 145-case tool-call set and the code-editing and needle suites). The RATFIRE_Split is the held-out part used for final qualification. This document does not redefine those splits. If they change in QUALIFICATION_PLAN.md, the held-out hash list below must be regenerated.

Held-out data is identified by content hash (`hash_tokens` over the token ids, SHA-256). The hash lists live outside the repo's calibration inputs and are passed to the leak check as `ratfire_hashes` and `held_out_hashes`.

## Leak check

- Every candidate is hashed and compared against both sets before selection (`check_overlap`, `assert_no_overlap`, `build_calibration_set`).
- Any overlap aborts the run with `CalibrationLeakError`, which lists the overlapping sample ids per split.
- `tests/quantize/test_leak_check.py` is the test entry point. It fails when any Held_Out_Set or RATFIRE_Split sample is in a Calibration_Set. It also checks a real calibration set when `FOXFIRE_CALIBRATION_JSONL` and `FOXFIRE_HELDOUT_HASHES` point at files (JSONL rows `{"id", "tokens", "category"}`; one hash per line).
- Hash matching is exact. Near-duplicate or reformatted copies of held-out samples are not detected. [U]
