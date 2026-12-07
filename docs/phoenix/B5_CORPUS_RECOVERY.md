# B5: historical evaluation corpus recovery

Verdict: **RECOVERED** for the historical Inkling qualification fixture (profile `full3`, split `qualification`, seed 2000). The prompts regenerate byte-identically on CPU, and all 185 recorded prompt hashes match. The recovered corpus is tokenizer-bound to Inkling-2-Mini, so S1-20 (a Qwen cell) stays blocked on a different, narrower condition (below).

All reads were read-only. Nothing under `inkling-2-mini-rtx-5090` or `qwen3-27b-5090` was modified (`git status` unchanged). Nothing ran on a GPU.

## Where it is

| Item | Location and identity |
|---|---|
| Generators and graders | `inkling-2-mini-rtx-5090/tools/inkling2-quality/` (`iq/`, `codeedit/`, 402 files). Git tree `ec8b42ef7e60e9c2a43ae499edd45a8211dd42b3` at HEAD `d69eaae00ab1d5ffd5bf91fe22a723504cd2632d` (branch `ratfire3-dspark-nvfp4`), which is the `harness_git_rev` the 2026-12-01 run recorded. |
| Filler corpus | `tools/inkling2-quality/corpus/` (276 MIT/BSD files from basalt `6035661e`, qwen `3f259077`, click 8.5.1 `cf19179e`). Git tree `f2303dae91310a99016fa431cf4fdd05dfbd7247`. `MANIFEST.json` sha256 `ac23aee3ffe74530ecb834dee321b19ff72a2dfc5b7575f4293a1d9512119abb`. All 276 per-file sha256 values verified (0 mismatches, 0 unlisted files). |
| Test generators | needle (3 needles per prompt), toolcall v3 (12 tool schemas), codeedit v2 pool (`codeedit/tasks2.json`, `tests2/`, graded by running the test files) in `iq/tests/`. Profile `full3` in `iq/profiles.py`; splits in `iq/splits.py`. |
| Qualification run that used it | `results/prod-bench-20261201/qual/results.json` (sha256 `08ff82ba87b8107d69c6face0dcd40be4662d2b1110c388ab71d4e56e8516927`), driven by `tools/ratfire5/prod-bench-18082.sh` (script sha256 `17b1bd5d6bbbb6c86fa425d3efb24d1c8945218f4760590040222b86cd5ecb34`). Untracked in the sibling repo, so the binding copies its 185 hashes. |
| Earlier qualification runs, same seed | `results/ratfire2/qual-1/{N,qual-a1m-q}`, `af6-toolcall`, `af6/qual-codeedit-af6`, `window-8/qual-codeedit` (seed 2000), `af6-seeds/codeedit-*-s2001/s2002` (seeds 2001, 2002). Their toolcall and codeedit hashes equal the regenerated ones (145/145, 30/30). |
| Tokenizer | `thinkingmachines/Inkling-2-Mini` @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195`, `tokenizer.json` sha256 `7f332727f9a3f093dd452a39cc978e6757627e5dad1b0673aa4e75174f236dd6` (fetched from the public repo into `/tmp`, 200,058 ids, pre-tokenizer `inkling2`), driven by Basalt `tools/tokenizer.py` (sha256 `441ba12c...b5eb`, nix store `4qqr30v3...-source`). The harness counts through the engine's `/tokenize`, which parses control literals. |

The exact corpus path the directive asked about is therefore not one data file. The "corpus" is the deterministic recipe (generators + MANIFEST + tokenizer + profile + seed) plus the recorded prompt hashes that prove it.

## Verification (CPU, 18 processes)

1. `b5_scan.py`: hashed all 402 harness files and verified the 276-file corpus manifest in 18 processes (0.3 s), and indexed 446 result files carrying prompt hashes across the sibling repos, their worktrees and `qwen3-27b-5090` (541 `results.json`/`plan.json` candidates).
2. `b5_regen.py`: rebuilt `full3`, seed 2000, qualification split, tests needle/toolcall/codeedit at 32K and 128K with the Inkling tokenizer, one process per cell.

| Test | Regenerated | Recorded | Match |
|---|---|---|---|
| needle (6 at 32K, 4 at 128K) | 10 | 10 | 10 |
| toolcall (125 at 32K, 20 at 128K) | 145 | 145 | 145 |
| codeedit (20 at 32K, 10 at 128K) | 30 | 30 | 30 |

Tokenizer control experiment: with `parse_special=False` only 124 of 185 hashes match (needle 4, toolcall 98, codeedit 22). The engine's `/tokenize` behaviour is part of the fixture identity.

Prompt hash set digest (sha256 of sorted `test/id=hash` lines): `67f777f59b725c149af7b9d1c316c2d65a4c966c649c68fa3cd721cd0b2caa55`.

## Calibration versus held-out

| Role | Definition | Status |
|---|---|---|
| Qualification | split `qualification`, seeds 2000-2009, code-edit buckets {1,2} | Recovered (seeds 2000 for all three tests, 2001 and 2002 for codeedit only). |
| Development (calibration for tuning) | seeds 100-199, bucket {0}; e.g. `ratfire2/quality-3` seed 101 | Present, not usable as qualification. |
| Regression / screening | seed 1234, every archived `full`, `full2`, `full3` result incl. `2026-11-29-qwen-screen` (Qwen tokenizer, digest `e003d3b53e9f`) | Present, screening only. |
| Holdout | seeds 9000-9004, bucket {3}, once per label in `results/holdout-ledger.json` | No ledger, no results, never run. Not recovered because it was never produced. |
| `results/ignition_calibration` (this repo) | weight/KV calibration text | Unrelated dataset. |

The corpus filler (basalt, qwen, click sources) is shared by all splits. Splits are disjoint by seed and by code-edit function bucket, not by repository for the v1/v2 code-edit pool (as `iq/splits.py` states).

## Fixture binding

`results/phoenix/ignition/b5/b5-corpus-binding.json` (sha256 in the commit message) pins: sibling repo HEAD and the harness and corpus git trees, MANIFEST sha256, 71 generator/grader fixture file sha256 values, the tokenizer identity, the 185 prompt hashes with their set digest, the corroborating runs, and the data-role table above.

## What this means for S1-20

- The "corpus not found" reason in `IGNITION_STAGE1_PLAN.md` and `IGNITION_STAGE1_AUTHORIZATION_REQUEST.md` is superseded for the corpus itself. I did not edit the generated plan, to keep its hashes and the other Stage 1 cells unchanged. Rewording the blocked reason belongs to the next plan regeneration.
- S1-20 is still not executable as written. The recovered fixture is tokenizer-bound (see above). A Qwen run needs (a) an OpenAI-compatible chat endpoint with `/tokenize` for the Qwen engine, (b) its own prompt hashes registered from a first `--dry-run`/run with the Qwen tokenizer, and (c) the chat-template and tool-call parser for Qwen (`tool_calls` grading). None exist in the Phoenix engine commands. Until then S1-20 stays blocked, now with the reason "adapter and Qwen-tokenizer hash registration missing".
- The Inkling hashes must not be used as Qwen pass criteria. The Qwen-side regression-split screen (seed 1234) is not a qualification result.
- Other Stage 1 numerical gates are unaffected and continue (S1-19 firebreak workloads remain the runnable coding-agent evidence).
- Representative coding-agent qualification remains a production promotion requirement. The fallback corpus path in the directive was not needed, so no substitute dataset was created and none is claimed to be the original.

## Reproduce

```
python3 b5_scan.py scan.json
python3 b5_regen.py <Inkling tokenizer.json> regen.json 18   # parse_special is on by default; B5_PARSE_SPECIAL=0 gives the 124/185 control
python3 b5_build_binding.py scan.json regen.json binding.json
```
Scripts: `tools/phoenix/b5/`. Raw outputs: `.agents/tasks/foxfire-convergence/phoenix/b5-*.json`.
