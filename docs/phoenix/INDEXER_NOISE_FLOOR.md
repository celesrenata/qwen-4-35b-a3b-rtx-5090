# PHOENIX D1: retrieval noise floor of the FP32 indexer

Pre-registered 2026-12-13 before the job. Supports directive section 5 (FP8 indexer) and workstream C.

## Existing evidence
- E4 (`QUALIFICATION_PROTOCOL.md` section 5): reasoning retrieval, 720 slots; FP32 reference 708/720; "FP32-level" = at least 705 **and** one-sided exact McNemar of arm-only-worse slots against FP32 p >= 0.05. FP8 calibration arm 693/720 (p 0.0015).
- CR-03 stage 1 (510 of those slots): FP32 498; plain E4M3 489 (p 0.035); row-scaled E4M3 `e4m3r` 493 (p 0.36); E4M3 4-group 491; **FP16 491 (p 0.21)**. CR-03: "the screen does not separate an essentially exact copy (f16) from scaled E4M3". By layer 7 every coded arm, FP16 included, diverges in selection about as much as plain E4M3.
- `e4m3r` is the storage layout of the external FP8 indexers (one scale per 128-wide key row, E4M3 codes).

## Hypothesis H-noise
Any numerical perturbation of the sparse indexer path, including one that does not change precision, moves E4 by several slots against the FP32 reference, because selections cascade across layers. If a neutral FP32 perturbation also falls short of 705 or of the McNemar test, the E4 rule measures sensitivity to perturbation, and an FP8 indexer's result must be read against that floor.

## Design
Engine: deployed rc2 (`54917840…`), R0M-KV pack (`713ac2fb…`), FP32 indexer, NVFP4 KV, native (no `--spec`), the CR-11 E4 harness unchanged (`lv05_ctxprobe.py` sha256 `ec2eaa32…e1`, `--decoys 4 --reasoning low --max-tokens 6000`, contexts and seeds of `job_cr11_e4.sh`, grader `cr02_e4.py` with the stored FP32 reference and the CR-06 replay override, 720 slots).
- Arm R0: `--kv nvfp4` (control: does rc2 reproduce the stored FP32 reference?).
- Arm R1: `--kv nvfp4 --prefill 8193` (neutral perturbation: same precision everywhere; prompt chunks end at 8193 x k, inside 4-cell blocks per the QSA fixture hypothesis; for prompts of at most 8193 tokens it changes nothing).

## Reading (decided now)
- R0 vs reference: an engine-equivalence measurement; a difference is reported as rc2's own noise and R1 is compared against R0 as well as against the reference.
- **H-noise supported** if R1 fails the FP32-level rule against the reference or against R0 (below 705, or McNemar p < 0.05), or if |R1 − R0| is at least as large as CR-03's e4m3r margin (5 slots of 510, scaled to 720: 7).
- **H-noise rejected** if R1 is within 3 slots of R0 and passes the rule.
- If supported, the FP8 track (D2) evaluates `e4m3r` against the FP32 noise distribution (R0 and R1 as FP32 replicates), not against bitwise FP32 alone. The existing 705/720 rule is not lowered and not edited; any change to the promotion rule for a compressed indexer is a separate, owner-level protocol change and is reported as such.
- Budget: 2 arms, about 50 GPU-minutes.

## Results
(appended after the job)
