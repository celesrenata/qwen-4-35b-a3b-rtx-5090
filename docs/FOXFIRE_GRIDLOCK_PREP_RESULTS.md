# FOXFIRE GRIDLOCK and FIREBREAK recovery: preparation results (CPU only)

Nothing here ran on a GPU. No engine was executed, no ssh to esnixi was made, production was not touched, nothing was pushed, and the ledger gained one appended entry. The R0 and R0D packs, every engine identity
(A `2a4a5a79`, UP `91d60ed1`, UPDF `1aa0d213`) and Campaign F's frozen plans are unchanged. Campaign F window 2 (DFlash2 performance gates) stays held.

## What was built

| Area | Result | Where |
|---|---|---|
| DFlash2 serve-check | Reads the engine log the server names, under the cell's own HOME; one load line, stamps inside the cell window, the real engine SHA-256, the request's pid and done line, at least 3 consumed natural DFlash2 windows. The Campaign F BF16 log still passes (result preserved) | `tools/wildfire/dflash2_repr_check.py`, `gen_dflash2_cells_g.py` |
| Capture config | `--no-pool` next to every `--no-capture`; cells are `diagnostic_only` and never compared with the captured path | `results/wildfire/gridlock/dflash2-cells-g.json` |
| NumPy replay | `dflash2_oracle.py` replay; `f_gates.py write-verdict-g02` refuses without a complete replay | `tools/wildfire/dflash2_oracle.py`, `f_gates.py` |
| Pre-freeze gate | Authoritative encoder per request, `prompt + max_new + CTX_SLACK <= context`, CTX_SLACK = 8 derived from `src/program/serve/request_image.cpp:42` (pin and upstream `bd262913`), runtime, evidence, manifest and restoration-helper rules, GPU-only contracts | `tools/wildfire/preflight.py`, wired into `cli_conformance.gate` |
| Corrected inputs | 5 over-context items rebuilt from the same recipes; retrieval v2 tasks fitted to 8,113 to 32,684 tokens | `results/wildfire/gridlock/workloads-v2`, `task-subset-v2.json` |
| GRIDLOCK cells | A decode saturation (nearest valid equivalent), B synchronized arrival, C exact F-06; s0, MTP 2, MTP 4; concurrency 1, 2, 4, 6; corrected MTP 8K and 128K; two nsys trace cells | `gen_gridlock_cells.py`, `gridlock-cells.json` |
| Trace analyzer | Classifies the 12 candidate causes and batched vs per-session target path on synthetic nsys fixtures | `tools/wildfire/gridlock_trace.py` |
| Upstream audit | Nine selector rows with file:line, verdicts and an instrumentation plan | `docs/FOXFIRE_UPSTREAM_BATCHING_AUDIT.md` |
| Designs | Matched Inkling design (not executed), scheduling candidates (not implemented), preserved findings | `docs/FOXFIRE_INKLING_MATCHED_DESIGN.md`, `FOXFIRE_SCHEDULING_CANDIDATES.md`, `FOXFIRE_FINDINGS_PRESERVED.md` |
| Frozen plans | 12 independent plans in 6 windows, each gated by `preflight.py` and `cli_conformance` before it was written | `tools/wildfire/gen_campaign_g.py`, `recipes/foxfire/wildfire/campaign-g/` |
| Authorization request | Generated from the manifest; a test compares every plan id, SHA-256, window and budget | `docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md`, `tests/wildfire/test_foxfire_request.py` |

## Regression coverage

15 fixtures in `tests/wildfire/fixtures/preflight` reproduce the known harness failures of Campaigns F (10), Q (4) and O (1); Campaign R recorded none. The gate rejects each with its reason
(`tests/wildfire/test_preflight_regressions.py`), the corrected inputs and every frozen cell are accepted (`tests/wildfire/test_campaign_g.py`). The map from failure to fixture is `docs/FOXFIRE_REGRESSION_COVERAGE.md`.

## Replay result

The Campaign F F-02 dump is empty (the server refused `--no-capture` without `--no-pool`), so the replay on it reports `no_evidence` (`results/wildfire/gridlock/dflash2-replay-campaign-f.json`) and gives no verdict.
The replay with the real drafter weights on a synthetic input is complete with no divergence (`dflash2-replay-selfcheck.json`): it proves the replay runs, not that the engine is correct. The DFlash2 verdict is therefore still open and needs G-02.

## Frozen identities

Manifest `results/wildfire/gridlock/frozen-plans.json` SHA-256 `4e9b202fef1cc3faf2ac31227820f200a54e7369a6e0c2cfed6c4f6aee7e7604`. Identities file `results/wildfire/gridlock/frozen-identities.json` SHA-256 `80fe2b9c07a8a8686b7d8de14715ce5ba0a8a39f3070559b7ca74df4e199f649`. Also in `results/campaign-g/*.sha256`.
`Recipe SHA-256` is the canonical hash of the plan recipe; `Host plan hash (precomputed)` is the hash the controller will compute; the host-frozen `plan_sha256` is bound at staging and is empty in the manifest.

| Plan | Plan id | Window | Recipe SHA-256 | Host plan hash (precomputed) |
|---|---|---:|---|---|
| G-01 | `g-01-loader-verification-v1` | 1 | `86a998dce2761a72031ca87c3454f8c5a6c656ab758e15a794cd12ff8114c948` | `b00a9d0d77ec0defe1210292dfdefdac0babbf8ca7ff3f11e4f205800df328a5` |
| GL-A-s0 | `gl-a-decode-s0-v1` | 1 | `1abf17f83c81ec1e2fd3166d8165337e5d1175d3a1cc367d6e04b9c788d6eb59` | `a299cf14f0feab91263e80f92686011b40959076565b6b2d1e5b45c8314f587c` |
| G-02 | `g-02-first-draft-capture-v1` | 2 | `032fddf3a392ee751b16a3a8e572544f59dea323e42ed87997f3785ca3059cce` | `a18e723dceda9ded9a6d114018783d741a7a74c40fde4bb4b61efc9ddeaacb34` |
| GL-A-mtp | `gl-a-decode-mtp-v1` | 2 | `a4cdfe2f5a3a1d4729e139480378b58956f323b80a312e7e4548d3d639087c08` | `eb52a82baf0d39ba035a1b47e5a8a40cb4065272de68e005bed93a438c6c6855` |
| GL-R | `gl-r-retrieval-v1` | 1 | `e64233c046d5b5ae039d6fbd390aeed247eda62b343d335b9df41185dcdea96d` | `c578e8bad4428697b2ac71bebb571a915d945466b1852734ff93e57522f19f72` |
| GL-B-s0 | `gl-b-arrival-s0-v1` | 3 | `e97e306badaa2018193ca5fd58f88cab3a5bda7b2658d35dc74d4a37e0b5d92c` | `8aa4a15202e2676564e54000a43dcad4e499981696d3ac8a0bf1342fe8dffc66` |
| GL-B-mtp | `gl-b-arrival-mtp-v1` | 3 | `26e41cebe957ba42d81879b7a651a4973c834f20b52ab68da5804032e23b52ac` | `c8beea5bf1bfd5429a7aff98a60b474be470a4020eff7d5ed649ecf0d6c51768` |
| GL-C-s0 | `gl-c-f06-s0-v1` | 4 | `1c61779646c3f36806ed550474e622d175cf034b9d40d5c531de8f3400c5a05c` | `c592200858fd192f9cc898d07224813c835f4186ab0a08aff0a1960522cc34b3` |
| GL-C-mtp | `gl-c-f06-mtp-v1` | 4 | `d0f58e338ec3aa14eb99edba19e788b4328c4c02f6495cf7b795b27cae0cd3ec` | `fbf0d0bfbd4237c714a7bc8992efd77b13221c1c7ac9dfe6d9352c99b26bfae2` |
| GL-T | `gl-t-trace-v1` | 5 | `3033992ace02bd753f734d08a6f36879caae28be10f103338f625b7194be27eb` | `4e95a6bb231107a8d2799b3dc6d14f1f17dcb77e064661be71eaaa8e5c2775ec` |
| GL-M8K | `gl-m8k-mtp-v1` | 5 | `3f0762001be1bfbf0b022a660f77d0230f8b0198e8178c0f835baf37231a119f` | `63c68de32cab9232e3a4b2c3beda9157d946687171c04d3390f1d0e8de0bcab9` |
| GL-M128K | `gl-m128k-mtp-v1` | 6 | `694b41f30634d94ac349599d984abc20cba0a5f0c8a69387ce526be15d1f624a` | `f62074e4294798ab049d81c9f2bb49095f5dcc3231aa954a46ffeb6652b5dd96` |

Window content and budgets are in `docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md` (worst case 2,078 to 2,614 s of the 2,700 s cap, including the 210 s restoration reserve and 30 s start margin).

## Limits

- Staging is not done: no stage scripts, no host freeze, no restoration helper ships with Campaign G. The helper that runs the windows must pass `preflight.check_restoration_helper` first.
- Contracts only the GPU can establish (engine-log format, serve-mode proposal log, no-pool residency, done-line format, context allocation, nsys overhead) are listed with their diagnostic gate cell in the request.
- `est_s` is half of `worst_s`, an assumption until a window measures it. s0 and MTP arms of GL-A, GL-B and GL-C run in different windows (same engine, pack, seed and budgets).
- The audit's verdicts that need runtime values are marked unproven; nothing was inferred from merged upstream PRs.
- No Inkling benchmark was prepared as a plan; the design needs its own request.

## Verification

`bash tools/wildfire/run_checks.sh` (foreground, exit code checked): exit 0, pytest 1339 passed, 2 skipped, deploy 18/18 (before the ledger append and again after it, same counts).
`preflight.py` exit 0 (CERTIFIED, 0 defects); `gen_gridlock_cells.py --check` 0; `gen_campaign_g.py --check` 0.
