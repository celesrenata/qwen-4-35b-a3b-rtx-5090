# POSTINT build identities (compile-only, CUDA 13.5 mkCandidate "120-real", built on gremlins via tools/infra/sched.py)
Worktree `.worktrees/postint` (branch `postint`). Nothing pushed. `integrated` branch, R0M-KV/integrated worktrees and every GPU untouched. No persistent NixOS changes (builds use the nix user store; GC roots are bounded symlinks in `~/gcroots-foxfire-infra`).

## Base and pending rebase
- Base = the INTEGRATED series `patches/basalt/series.integrated` (upstream a8c99e07 + 0004, 0020-0023, 0040-0044, 0031, 0051, 0064), read from branch `integrated` @ 2c03955 (committed). It is carried into `postint` as a cherry-pick (fe6804d); the `integrated` branch was only read.
- `.agents/tasks/foxfire-integrated/build.md` does not exist yet and the integrated engine's nix build is still "pending" in 2c03955's message. **Pending: re-verify these sets (apply + build) if the integrated series changes after its own build/GPU gate.** The earlier plan to use phoenix @ 2da7470 was not needed because the series was committed.
- Each set is ONE patch set over series.integrated. No set contains another. Verified alone with `tools/postint/apply_alone.sh gremlin-4 <upstream clone>` (GNU patch 2.8.1, fresh a8c99e07 tree, series.integrated then the set): zero offsets, fuzz or rejects for all four (`logs/apply_alone.log`).
- Upstream SHAs: `.agents/tasks/foxfire-postint/upstream-shas.md`. Quarantine: `sched.py quarantine` after the builds: exit 0, no divergent copies; all output narHashes equal between holder and replica (replicate_roots.sh "narHash equal").

## Candidates
| Set | Patch (sha256) | Flake attrs | Upstream |
|---|---|---|---|
| PI-UNITY | `patches/postint/PI-UNITY/0070-...-issue1963.patch` (8e979449...) | basalt-pi-unity, basalt-pi-unity-cpu-tests | #1963 (issue, no patch). Local change: F8 `gr_up_mix_q` MMA -> unity-scale `kind::mxf8f6f4` (UE8M0 0x7F), `model_qwen4exp_prefill` built sm_120a. Prefill only; no decode/verify kernel is eligible (unity-findings.md). Hand-written, 2 files. |
| PI-DF2 solo | `patches/postint/PI-DF2/solo-1850/0071-...-pr1850-1ec35ea0.patch` (a3f875fc...) | basalt-pi-df2-solo, basalt-pi-df2-solo-cpu-tests | #1850 head 1ec35ea04 (aba97dbdd+1ec35ea04). 3-way cherry-pick, no conflicts, 4 files. |
| PI-DF2 batched | `patches/postint/PI-DF2/batched-1843/0072-...-pr1843-3702009d.patch` (956b2b1a...) | basalt-pi-df2-batched, basalt-pi-df2-batched-cpu-tests | #1843 head 3702009d8 (17decac is a superseded head). **Hand port**: cherry-pick conflicts because the PR sits on main commits a8c99e07 lacks (0a8fc0cae Leviathan draws, 52509a6f3 from_ guard, 017639cd6 #1725 checkpoint resume). Those were NOT pulled in: no `draws` parameter, integrated candidate_path_slots call kept, min_pos stays 0, the PR's from_-based eager-fallback clause dropped (no checkpoint resume on this base). |
| PI-I8HEAD | `patches/postint/PI-I8HEAD/0073-...-pr1961-736b1f97.patch` (bb351ae5...) | basalt-pi-i8head, basalt-pi-i8head-cpu-tests | #1961, the PR's 10 non-merge commits 747ee9de6..9449c4083; clean except one docs context line (#1725 sentence) omitted. **Off switch: `--exp mtp_i8screen=0`; screen is ON by default** (commit 8e45772f, `exp_flag("mtp_i8screen", 1)` in decode/mtp/head.cpp). Same binary for the A/B. |
PI-DF2 solo and batched are alternatives and are never combined (both rewrite dflash2.cpp `draft_pass`).

## Store paths, GC roots (14 days, expire 2026-12-22), closures
Closure: 18 store paths per engine, narSize ~1.06 GB, `nix-store --export` of the output alone 219 MB (zstd-3 44 MB); the other 17 closure paths are the shared CUDA 13.5 runtime set already exported for earlier candidates. Import on esnixi (the owner's step): `nix-store --export OUT | ssh root@esnixi nix-store --import` (or `-qR` for the full closure). esnixi was not touched.
| Attr | Output store path | narHash | Rooted on (root name) |
|---|---|---|---|
| basalt-pi-unity | /nix/store/4iw0fxsj29bi7q9brriyssp48f0dg0hz-basalt-qwen4-pi-unity-0.7.0 | sha256-Pex8FNOyhcKyunqwrH8LRj8Z/eFYk5rm6h05GZsbH2Q= | gremlin-4, gremlin-2 (`pi-unity`) |
| basalt-pi-df2-solo | /nix/store/d6vav58s7m7v19z32g27lshkmijgmibi-basalt-qwen4-pi-df2-solo-0.7.0 | sha256-mGb/E/uXQkYCi9o9mMN7f+Ez1MayT5zIV0l9B3hnTzs= | gremlin-2, gremlin-4 (`pi-df2-solo`); also present, unrooted by me, on gremlin-1 (nix offloaded the build there) |
| basalt-pi-df2-batched | /nix/store/108yyhb7vh9qhvhnk7rkwzi41ksc73zw-basalt-qwen4-pi-df2-batched-0.7.0 | sha256-m6piJw+NpXBJt6Rt9dH3FZWT+O8S7YagrxFALOe5bqA= | gremlin-3, gremlin-2 (`pi-df2-batched`) |
| basalt-pi-i8head | /nix/store/n0i5fsh6ybq3z4vqx98v850jcj7asb57-basalt-qwen4-pi-i8head-0.7.0 | sha256-redX2XofvA/DuIvY45Ww8FMU1GFkxcqSWOWcl8bIcs8= | gremlin-4, gremlin-2 (`pi-i8head`) |
| basalt-pi-unity-cpu-tests | /nix/store/s3m79m9p52wv5lqmxnappz1554rlpxjc-basalt-qwen4-pi-unity-cpu-tests-0.7.0 | sha256-NiqbmmUL64bTgbu2KXDor7+k1pjSfIUFP2okeR+ys4Q= | gremlin-2, gremlin-3 (`pi-unity-cpu-tests`) |
| basalt-pi-df2-solo-cpu-tests | /nix/store/shif7zmls566fghmb0r02pawih9q9cdb-basalt-qwen4-pi-df2-solo-cpu-tests-0.7.0 | sha256-xAOZnUW07RowklK7iZzRQyEZUC2VBgLnnOa1kpwA4Ok= | gremlin-2, gremlin-3 (`pi-df2-solo-cpu-tests`) |
| basalt-pi-df2-batched-cpu-tests | /nix/store/gpz4dwvsr14m1k010z5frvsw34clk456-basalt-qwen4-pi-df2-batched-cpu-tests-0.7.0 | sha256-KSYDLa3sg4b6wAv9sQN3psOBEcrQF9i0RslUi4mCzhg= | gremlin-3, gremlin-2 (`pi-df2-batched-cpu-tests`) |
| basalt-pi-i8head-cpu-tests | /nix/store/7xj4pv4ib71ld4aj7lxpnx3rb3rbfswj-basalt-qwen4-pi-i8head-cpu-tests-0.7.0 | sha256-jjl4kN+4sxPHSrCTfa1RthccZ3Tw3fTpCaxi93zRiyE= | gremlin-4, gremlin-2 (`pi-i8head-cpu-tests`) |
Derivations: unity /nix/store/85x5dbkhk2avp0ngc06nbhx21ixf2xg0-basalt-qwen4-pi-unity-0.7.0.drv; solo /nix/store/430iiz0bszbjlz47cffhz36m2a3qlmkz-...-df2-solo-0.7.0.drv; batched /nix/store/d5l8lxab4simj2hnwb3yjz316xmqcvlj-...-df2-batched-0.7.0.drv; i8head /nix/store/10p5zkj48r63x2azns4w63i10pqbh566-...-i8head-0.7.0.drv.
Roots listing: `ssh gremlin-N 'ls ~/gcroots-foxfire-infra | grep ^pi-'`. Extra roots named `loop-153542` (gremlin-2, gremlin-3, gremlin-4) and the scheduler's replica roots `loop-1556xx` come from source_to_closure.sh (3 days) and are redundant.
Scheduler caveat found: source_to_closure.sh names runs `loop-HHMMSS`, so jobs started in the same second collide (the first 4-attr `sched.py build` lost PI-UNITY's stage and PI-DF2-solo's root/replica step). Fixed operationally by rerunning staggered and adding the named roots above; the script was not changed.

## Build logs (`.agents/tasks/foxfire-postint/logs/`, node files `~/ff-meas/build/<loop>.log|json` on the building node)
| Attr | Node | Node log | rc / elapsed |
|---|---|---|---|
| pi-df2-solo | gremlin-2 | loop-153542 | 0 / 1153 s |
| pi-df2-batched | gremlin-3 | loop-153542 | 0 / 1161 s |
| pi-i8head | gremlin-4 | loop-153542 | 0 / 1151 s |
| pi-unity | gremlin-4 | loop-155601 | 0 / 1214 s |
| pi-df2-solo-cpu-tests | gremlin-2 | loop-155605 | 0 / 1299 s |
| pi-df2-batched-cpu-tests | gremlin-3 | loop-155609 | 0 / 1300 s |
| pi-i8head-cpu-tests | gremlin-4 | loop-155613 | 0 / 502 s |
| pi-unity-cpu-tests | gremlin-2 | loop-155617 | 0 / 861 s |
Also `logs/apply_alone.log`, `logs/first-sched-run.log`, `logs/sass-check.txt`.

## Test results (targeted CPU tests, `ctest -L cpu -R <list> --no-tests=error` in the nix checkPhase; all passed)
- PI-DF2 solo: qwen4exp_dflash2_checks_test, qwen4exp_dflash2_report_test: 2/2 passed.
- PI-DF2 batched: same two: 2/2 passed.
- PI-I8HEAD: qwen4exp_dense_i8_test, mtp_plan_bytes_test: 2/2 passed. `i8_proxy_parity` (new in #1961) is a GPU test: compiled in the tests build, NOT run.
- PI-UNITY: qwen4exp_dense_i8_test: 1/1 passed, but no CPU test exercises the changed kernel (`prefill_hc_up_mix_test` is GPU-labelled: compiled, not run). Compile-level evidence instead: SASS of `bin/basalt` (cuobjdump 13.5.37): pi-unity has 1392 `QMMA.SF` and 0 plain `QMMA`; pi-i8head (unchanged prefill) has 1296 `QMMA.SF` and 96 plain `QMMA`; the 96 are the F8 `gr_up_mix_q_kernel` instantiations (prefill_a3b `<true>`, prefill_moe `<true>`), now unity-scale.
- Not run anywhere: any GPU test, `mma_unity_bench --identity` (hardware bit-identity of QMMA vs QMMA.SF unverified), throughput, acceptance, rollback.
