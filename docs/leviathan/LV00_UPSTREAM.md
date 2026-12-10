# LV-00 upstream acquisition (2026-12-10)

Repo `jesdga95/basalt`, clone `/Users/celes/work/basalt-up` (blob:none), fetched with plain `git fetch origin` and
`git fetch origin pull/N/head:refs/remotes/pr/N`.

## Reference points (full SHAs)
| point | SHA |
|---|---|
| upstream main now | `a27dfa97279c9cb8d8d2764560dab1d1c5eff40a` (2026-12-10T08:33Z, "community: add Qwen4-35B-A3B NVFP4 RTX 5060ti run (v0.7.2) (#2162)") |
| AFTERSHOCK acquisition point | `41f19c6da35f9d8924dd6d23d66bae3ecf86bbe0` |
| v0.7.2 | `c696074aa19b348df8efcdf2ce5da31f3a61293e` |

`git rev-list --count 41f19c6d..origin/main` = 1. `git diff --stat 41f19c6d origin/main` = one added file
(`community/runs/qwen4-35b-a3b/cb11abed1c51.json`, 35 lines). Main has no source change for qwen4exp, DFlash2, QSA, NVFP4, GDN or
memory allocation since AFTERSHOCK. Since v0.7.2: 128 commits, 41 of them matching qwen4/dflash/qsa/nvfp4/gdn/alloc under `src include`;
all of those were already in the AFTERSHOCK delta (UPSTREAM_DELTA_20261209.md). Upstream main is not worth a clean-candidate build:
nothing in it differs from what we carry.

## Heads
`git ls-remote origin 'refs/pull/*/head'` (2090 to 2162) against the AFTERSHOCK table: all 7 resolved heads are unchanged, so none was
re-acquired.

| PR | head now | AFTERSHOCK head | changed |
|---|---|---|---|
| #1739 | `dce3ae66cebe62195fc006e04d51a362ecf7820e` | same | no |
| #2118 | `dbd4100bd94edfe28cb0a544dd8a7d0e51b44eb6` | same | no |
| #2150 | `7c1e9c2222f23565a53ac89854a6ded84dd2052b` | same | no |
| #2123 | `855d91bc508bad0393c278defc0ba8e4207afa06` | same | no |
| #2138 | `ae8c25fdd7ba4f1d661f34cce8871b1c40269a7c` | same | no |
| #2141 | `803060cb5ca3f74790cf11cdfa18f42857d00a84` | same | no |
| #2139 | `09066e670804a89cb08f1ae8b59d37b746bac7dc` | same | no |

## Verdicts
| item | head / state | verdict | evidence |
|---|---|---|---|
| #2149 mark cut-off tool call response incomplete | `3d66c42b023c7a1a4cc41fc8274e4f1ca34545ab`, open | **acquired** | `serve/api/responses.py` +4/-3, test +23; `git apply --check` clean on the lv05 tree; `serve/tests/test_responses.py` 33 passed after the pick. Serve layer only. |
| #2148 honor Responses `allowed_tools` | `2e5e25bbc398b0496d3f0e45322cf5c4ff2646e4`, open | **acquired** | `responses.py` +30, `handler.py` +5/-3, docs +6, tests +50; applies clean. Today such a request is HTTP 400. Serve layer only. |
| #2156 final-layer drafter tap (fixes #2082) | `0b11e0c6a4fa3d201a13e86618caebf234b9f47c`, open | not applicable | Applies clean (7 files, +564/-68) but the defects do not trigger here. (1) False tap on split stages needs `l+1==LE` for a stage end below `n_layers`; we run one GPU, LE = 40, and Qwen4-35B-A3B DFlash2 target layers are 19,23,27,31,35, none is 39. (2) The null `xn16`/`lo16` crash needs `dense_i8` without `hc_fp8`; our pack has FP8 HC. (3) The `mixed_bf` overrun is on the same tap path, never reached. The PR was verified on 2 GPUs. Large prefill/layer.cpp change, no benefit, so not taken. |
| #2090 `--conversation-cache-total-mib` | `dd21e338cbb20f867befd2170efc98cdc78f15b9`, open | defer | Opt-in cap on parked conversation RAM (default 0). `git apply --check` of the PR diff fails on `conversation_cache.hpp:787`, `help.cpp:101` and `protocol.cpp:104` (the PR merged newer main). No throughput or numerical effect. Useful only to LV-01D host-RAM accounting, where parked RAM is bounded by `--conversation-cache-mib` plus one image per slot and can be counted instead. Revisit if LV-01D needs the cap. |
| #2101 batch slot draft K/V into main MTP store | issue, open | not applicable | Concerns the MTP drafter store (`MtpDrafter::kv_state_rw`, `use_main`). We run DFlash2. The issue states it changes only acceptance, not tokens. The one fixed route (#2128) is MTP-only too. No code to take. |
| #2155 sampled batch decode early EOS / wrong tokens | issue, open, last update 2026-12-10T06:17Z | defer, no fix upstream | Reporter: RTX 5060 Ti, int8/nvfp4 KV, 8 slots, temp 1.0 only, greedy batch and solo sampled clean. A maintainer replay (official 0.7.2, same pack, DFlash2 spec 8, 8 slots, 64 requests, with and without seeds) saw no failure. No root cause or patch exists. Our deployment's quality work is greedy (Gate v1/v2, equivalence probes), so nothing in LEVIATHAN depends on it; if a later step runs sampled batch DFlash2, treat it as a known open risk. |

Other PRs in 2090 to 2162: only head SHAs were enumerated; their diffs were not read except the six listed items, so no claim is made
about them beyond that main contains none of them (main moved by one doc commit). Forks: 90-odd forks pushed since 2026-12-08 are listed by the API;
almost all are untouched mirrors with the same push time as main. Named forks of interest (`hwchua/basalt-ampeer`, `whos-json/basalt-dual5080`,
`antoinewakim/Basalt-4090`, `parano666/basalt`) were noted, not diffed; the first two are multi-GPU. This is a title and push-time scan,
not a diff audit of every fork.

## What was acquired and where
Basalt branch `lv05` in `/tmp/wt-lv05` (repo `/Users/celes/work/basalt-up`), on top of `695fd52a`:
- `d55d27e9` serve: honor Responses allowed_tools choices (#2148) (FOXFIRE LV-00)
- `2d2ddaad` serve: mark responses with a cut-off tool call incomplete (#2149) (FOXFIRE LV-00)

Exported with `git format-patch` to **`patches/overclock/lv05up`** (Qwen lv05 worktree, commit `4197c70`). **Other LEVIATHAN steps that want
these stack `./patches/overclock/lv05up` after `asF`** (`lv05Up = asF ++ [ ./patches/overclock/lv05up ]` in `.worktrees/lv05/flake.nix`).
Both patches touch `serve/` only. No C++/CUDA source changes.

## Builds
Flake attrs `basalt-lv05-up` and `basalt-lv05-up-tests` (lines added next to `engineAsF`).
- `basalt-lv05-up`: `/nix/store/76wwzp89gfjx9j5gdyqwdsh2qnmv33rs-basalt-qwen4-lv05-up-0.7.2`, drv `pwbvx6dl0qn11lp70k0rak9fmg7fkb9p`,
  built on gremlin-4 in 958 s, `bin/basalt` sha256 `0130c123b5270ef3aa5855a628ac54dc71974045339c193f2dda94115b5b17fb`
  (control `basalt-as06-f` is `dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619`; the binary differs; cause not investigated, the equivalence job below is the check). Copied to esnixi with `nix-store --export | nix-store --import`, sha256 verified there.
- `basalt-lv05-up-tests`: ctest 132/132 passed (`/nix/store/vyll5rziqlb3b4vr6lr04j3fvpl0h6s9-basalt-qwen4-lv05-up-tests-0.7.2`, built and tested
  on gremlin-4 with `--builders ""`). Three earlier attempts through `sched.py build` were offloaded by nix to `ssh://gremlin-1` (load average
  23 to 43) and failed `conversation_store_test` and `ple_reader_concurrency_test` with 120 s timeouts (logs `gremlin-2:ff-meas/build/loop-010840.log`,
  `loop-013755.log`, `loop-021104.log`). Control `basalt-as06-f-tests` (same flake config, built on gremlin-4, `/nix/store/apxrsaj6spkdhg1iymbkjp9ky5xhzv66-basalt-qwen4-as06-f-tests-0.7.2`)
  passed 132/132 with those two tests at 8.6 s and 12.1 s; lv05-up on gremlin-4 passed them at 6.4 s and 11.2 s. No test was skipped or excluded.
  The timeouts follow the builder host, not the patch (the patch touches no C++).

## Results
gpuq job `20261210-013851-lv00eq` (script `tools/leviathan/jobs/job_lv00_eq.sh`): **state `succeeded`, attempt 1, rc 0, verdict `pass`**
(started 04:23:21, finished 04:26:02). It runs arm F (`basalt-as06-f`, hash-checked `dcf154e8...`) and `basalt-lv05-up` (hash-checked `0130c123...`)
back to back with the arm Fbal environment, modes spec0 and dflash8, kinds text/code/reasoning/json/tool, concurrency 1 and 6, 4 requests.
The grader reads each probe's recorded server command line (it must launch the engine under test), requires both modes loaded, and compares the
fixed-prompt greedy response sha256 per mode and kind; a missing, errored or differing hash fails it.
- All 10 (mode, kind) hashes are equal between control and candidate, and spec0 equals dflash8 per kind (first 10 hex: text `b1c2c209a1`,
  code `fe927bb4b6`, reasoning `1140dadb91`, json `b64e0afb20`, tool `935f5ab742`).
- Throughput at concurrency 1 (tok/s, control then candidate), a single short run with no repeats, so differences of a few percent are noise:
  spec0 text 259.2/260.8, code 268.6/270.3, reasoning 268.9/270.2, json 272.3/274.4, tool 273.9/277.1;
  dflash8 text 361.4/351.5, code 512.7/496.0, reasoning 489.8/530.5, json 660.3/660.7, tool 523.5/492.6. DFlash2 acceptance 80.1% / 78.2%.
- Effect: none intended or measured on numerics; the two changes concern Responses API handling only.

Note: the queue held a06-* jobs ahead of this job; none was cancelled.

## Final patch-dir inventory (LV-05, 2026-12-10)
All in `.worktrees/lv05/patches/overclock/`, stacked on `asF`:
- `lv05up`: #2148 and #2149 (serve layer). The only acquisition; `basalt-lv05-up` is the final engine of LV-00 and LV-05. No `lv05samp` or `lv05tool` dir exists: #2155 did not reproduce (`LV05_QUALITY.md` section 3) and the tool-call fixes are the #2148/#2149 patches.
- `lv05dbg`, `lv05dbgrnd`: debug-only FP8 score trace and rounding-only engines for the LV-05 root cause; not stacked in any default attribute.
- Final check: gpuq `20261210-081848-lv05-final` succeeded/pass (greedy equivalence and state probe of `basalt-lv05-up` against `basalt-as06-f`).
