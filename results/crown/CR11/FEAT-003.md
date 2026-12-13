# CR11 FEAT-003: retrieval E4 for A, B, C and family E screen

Engine `basalt-crown-rc-k8v5` (bin/basalt sha256 `7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4`), pack `crown-final/R0-dense-q8-dflash2.basalt` (`28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a`), native mode, FP32 indexer. Reference: stored FP32 arm of lv05_ctx_think2/3 with the five CR06 replay seeds as override (708/720). Frozen protocol unchanged (sha256 `168851f93e262f01d93fde065663862ce20370e49ef0a1ab3956a8562270d51b`).

## E4 (720 slots; jobs succeeded with verdict pass; harness_ok true, 720 paired, 0 prompt-token mismatches, FP8 calibration 693/720)

| Arm | KV | job | ok/720 | vs 705 | ref-only / cand-only | one-sided McNemar p | 32K / 128K / 256K |
|---|---|---|---|---|---|---|---|
| A | int8 | 20261212-194241-cr11-e4-A | 700 | not met | 15 / 7 | 0.0669 | 350 / 262 / 88 |
| B | k8v5 | 20261212-194241-cr11-e4-B | 703 | not met | 13 / 8 | 0.1917 | 354 / 261 / 88 |
| C | nvfp4 | 20261212-194242-cr11-e4-C | 695 | not met, p also below 0.05 | 19 / 6 | 0.0073 | 353 / 261 / 81 |

Engine-equivalence control: arm A's 32K seeds 0, 12, 19, 27, 39 equal the crown-acc A rows on all 15 slots (ok, prompt tokens, extracted answer). A reproduces crown-acc's 700/720 and the 15/7 split.

Failure characterization (`e4/failures.md`, `failures.json`): 20, 17 and 25 failed slots for A, B and C. Nearly all misses are decoy confusions. Needle position and the CR06 factorial split (32K only) are listed per slot. `e4/pairing_*.txt` reproduces the five CR06 seeds that need the reference override.

## Family E (specs `restore_e1_revert_gdn.json`, `restore_e2_revert_shared_expert.json`)

Built with `convert.py --splice R0-rebuild.basalt --restore SPEC --checkpoint R0-HF --out ...`, DFlash2 grafted, `cr11_verify_pack` ok true. The tensor diff shows E1 differs from R0-rebuild in qsa (40) and shared_expert (120) only, and E2 in gdn (90) and qsa (40) only.

| Candidate | pack sha256 | stage 1 tools (int8, 2 repeats) | later stages |
|---|---|---|---|
| E1 (GDN back to Q6_K) | `50abadfeb96b4a06e28ae922a3717abdb2b8c1f24ff0b0358c9364a91931d3b5` | act1-027 still fails raw (unauthorized_action), act1-026 regresses raw; filtered pass | closed at stage 1 |
| E2 (shared expert back to Q6_K) | `580eaddf44c65a88e54993f008a33bbbc00c0a805ea346130e7f2fda10884ff1` | act1-027 passes raw on both repeats, other three unchanged | KLD fails, coding pass, retrieval pass |

E2 against the control (pack A, same engine, int8):

- KLD, 32-conversation subset: +0.004281, 95% CI [-0.000002, +0.008512], half-width 0.004257. The declared rule (difference not above the half-width) fails by 0.000024. On all 410 conversations E2 is +0.000834 [+0.000146, +0.001487] (A 0.072744, E2 0.073578).
- Coding, 43 fixed tasks: 41 against A's 42 (margin 2 allowed). Pass.
- Retrieval, 32K 40 seeds: 120/120 against A's 117/120. Pass.

The coding and retrieval jobs were already queued behind the KLD job (gpuq has no cancel) and ran after the KLD failure. They are recorded as measured. The decision stays CLOSE and the rule was not adjusted after seeing the numbers. Family E is closed; every number is in `e/E2_screen.json`. Both E packs were deleted from esnixi (own artifacts); records are in `e/E1/` and `e/E2/`. R0-dense-q8, R0M-KV and R0-rebuild sha256 re-read unchanged.

Harness note: `job_cr11_e_ret.sh` copied the probe's `result.json` into the gpuq job directory, where gpuq overwrote it. The rows were read from the run directory `/var/lib/foxfire/crown/cr11/e-ret-E2-20261212-220923-cr11-e2-ret` (copied to `e/e2-ret/`). The script no longer does that copy.
