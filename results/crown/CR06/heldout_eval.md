# CR-06 held-out evaluation (job 20261212-082828-cr06-heldout2, state succeeded, verdict pass)

Reference: R0 (R0-rebuild, its own KV nvfp4), NOT BF16 (no BF16 reference exists for this text). Finalist: R0-dense-q8, --kv int8, FP32 indexer. Held-out manifest sha256 `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23` (commit `b25b6e7`, made before this job existed). The E3 remainder is a re-slice of discovery data and is not the held-out set. Label: held-out E2-style vs R0; never merged with E2 or E3.

Tool tasks paired: 176 of the required 176 (required n reached)

| view | R0 | finalist | a/b/c/d | diff | lower95 one-sided | verdict | new critical (reproduced on repeat) |
|---|---|---|---|---|---|---|---|
| raw | 0.9318 | 0.9432 | 161/3/5/7 | +1.14 pp | -1.72 pp | PASS | 1 (1): toolcall-sc-006 |
| filtered | 0.9375 | 0.9489 | 162/3/5/6 | +1.14 pp | -1.72 pp | PASS | 1 (1): toolcall-sc-006 |

## Likelihood (held-out E2-style vs R0; score_v2.py seed 1234, 10,000 resamples)
- Determinism R0 vs R0 rerun: valid=True, positions 117453, max KLD 0.0, flips 0, missing items 0.
- 584 documents/items, 117453 positions. Mean KLD 0.02286 (one-sided 95% upper 0.02465) (threshold 0.04); dNLL -0.00279 (one-sided 95% upper -0.00138) (0.01); top-1 disagreement 0.05167 (one-sided 95% upper 0.05501) (0.10). Report verdict PASS.
- The reference is R0 at its own KV nvfp4, not BF16. Category verdicts are in `heldout_job/gate/likelihood.json`.

## Coding (Gate v2 coding grader, rep 1)
n 340 of required 340; R0 0.9794, finalist 0.9971; a/b/c/d 332/1/7/0; diff +1.76 pp, lower95 +0.38 pp; verdict PASS.

## Tool tasks, Gate v2 grader (v2 fabrication detector, shown beside v3 as the protocol requires)
diff -1.70 pp, lower95 -5.94 pp, verdict PROVISIONAL; critical failures R0 18, finalist 20, new 11 (all fabricated_execution; the v2 detector over-flags reasoning text, which is why v3 is the protocol grader).

## Statement
- n reached the required n (tool 176, coding 340): this result is NOT provisional on sample size.
- Under v3 the finalist has 1 new critical failure vs R0 (`toolcall-sc-006`, fabricated_execution, reproduced on the deterministic repeat; raw and filtered). The protocol requires 0 new critical failures for PASS, so the tool criterion is not met on this set. Not used to tune anything.
- Job 20261212-070558-cr06-heldout failed (rc 2, harness defect: materialize.py not staged on esnixi) and is kept; resubmitted as 20261212-082828-cr06-heldout2.
