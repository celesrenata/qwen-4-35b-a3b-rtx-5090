# FOXFIRE WILDFIRE II: host-frozen authorization request, plans A to E
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**

**Status: NOT AUTHORIZED.** This document asks for authorization and records none. It does not permit GPU use, a production stop or benchmark traffic. No F-03, F-04, Q or older authorization is used or consumed. The host ledger was not written: its sha256 is `75eaf7e04919bb4bcdb0c9430265486f465b0dcce5b200f7fed75b34785c5282` before staging, after the freeze and after validation.

A copy of this text is kept at `.agents/tasks/foxfire-wildfire2/authorization-request.md`. `tests/wildfire/test_wildfire2_authorization_request.py` fails if any hash, plan id, window, cap or budget below differs from the host manifests copied to `results/wildfire/wildfire2/host/` or from the staging record `results/wildfire/wildfire2/host/host-staging.json`.

## 1. How to authorize

Every plan is its own window and its own single-use authorization. A plan can be authorized and run alone, and the owner may batch consecutive ones. For plan `<group> <window>`:

1. Arm the independent restoration verifier for that window. It writes `/var/lib/foxfire/stage/wf2-<group>-arm-record-w<window>.json`.
2. Run `/var/lib/foxfire/stage/wf2-authorize.sh <group> <window> "<owner>" "<note>"`. It records one authorization bound to the host `plan_sha256` below.
3. Run `/var/lib/foxfire/stage/wf2-window.sh <group> <window>`. It passes `--max-window <cap_s>` to `qwen4-campaign-v2.sh` after checking `300 <= cap_s <= 7200` and before anything is stopped.

Both scripts refuse unless the manifest, archive, tree, controller, wrappers, engines, pack sizes, nvidia-smi and the armed verifier match the identities below.

## 2. Staged identities (all re-hashed on esnixi)

| Item | SHA-256 |
|---|---|
| Archive `foxfire-repo-3a7e137.tar` (`git archive 3a7e137`, built twice, identical) | `5741ad4cb39b94b5f2a374db275ca88fa8336028edca00bce18511b6d4a25610` |
| Installed tree `/var/lib/foxfire/repo` (host equals CPU) | `77d948f085341eef7e54100a7d42ec6c14493eeefc026e76ec6a135574730eb1` |
| Controller `tools/wildfire/campaign.py` (unchanged) | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` |
| Wrapper `tools/deploy/qwen4-campaign.sh` (unchanged) | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
| v2 launcher `tools/deploy/qwen4-campaign-v2.sh` | `9c364779e9edf7257b9cb24aeaf3c5d757001f261d68436aaf6e22d6161622fa` |
| Window script `tools/deploy/qwen4-window.sh` (unchanged) | `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d` |
| Restoration verifier `tools/deploy/foxfire-restoration-verify.sh` | `c9f9531b123a4b5f3c26396fd88f113e1212f2d9f16ac679e2029d972a22e1d9` |
| Experimental-process scanner `tools/deploy/foxfire_experimental_procs.py` | `ec8197085fec4abc9cb689e4af90f7c7cdc59a292c0381ff0fec89fea97476e2` |
| Evidence module `tools/wildfire/window_evidence.py` | `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9` |
| `wf2-window.sh` template / bound copy in `/var/lib/foxfire/stage` (0500 root) | `e58bb46d2954ae6eb8a1f6c9d79b7efbd85ff61d02ed428277aebcf85e7c5711` / `3dba6c79a0bd50a2af25217022943b868820433ed72a6765390261145848852f` |
| `wf2-authorize.sh` template / bound copy | `5de501cc83bb16f140aa2652991b526341e55ea02bf5e09965036f3376d7a6f6` / `d0fb5c96365cf728a2f568ea1892ae2d2095fd043ebdf4364e50002b3994fbea` |
| `campaign.env` (three UPW2 lines appended; previous copy `campaign.env.prev-wf2-20261206T184007Z`) | `6a0f75c2006ea7f98b36e6e3336bfe4376355a49b46a8ebddc919ab030fe9bea` |

Host manifests. Each one equals its CPU manifest in every field except `host_frozen` (false to true) and `plan_sha256` (null to the host value). `campaign.py freeze` exited 0 for all six groups (88, 85, 61, 119, 119 and 115 s).

| Group | Host manifest `/var/lib/foxfire/stage/wf2-<g>-host-frozen-plans.json` | Run root |
|---|---|---|
| A | `2350921180b1437ab91ea4e74c69572ab8e9325b063ca169aada3826e6727e52` | `/var/lib/foxfire/runs/wf2a-r1` |
| B | `cc55c5a5165f0b37fa6a1f75731219d5c35f393d68f005c4ec487a97a8bf4747` | `/var/lib/foxfire/runs/wf2b-r1` |
| C | `9f3e60ab7cbfc601340b32f4cd50ec09d5fed4228da04d4053edfa7df2b7f5a1` | `/var/lib/foxfire/runs/wf2c-r1` |
| D1 | `bcdfca322382d1ac6b123c704d4bb5bb7398945d43975ca35b81b94cdd171db4` | `/var/lib/foxfire/runs/wf2d1-r1` |
| D2 | `148bd4e29a7137193786866a4605c8c26a76a87084130ff547282831aa88efc6` | `/var/lib/foxfire/runs/wf2d2-r1` |
| E | `e79f5b07cebe59d1e2a3e1ba9674aa890f5ef0a757b6b4b79fca2ae41a017f33` | `/var/lib/foxfire/runs/wf2e-r1` |

## 3. Engines and packs

| Engine | `bin/basalt` SHA-256 | Store path | Used by |
|---|---|---|---|
| A | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` | identity check only |
| UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2` | A, E2 |
| UP135 | `e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79` | `/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2` | E2 (existing build, reused) |
| UPGL | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` | `/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2` | A, B, E1 |
| **UPW2 (new identity)** | `910e21da34e47a53aff17fce8e937176b95bbb1cb430596bbae41c147fd7955b` | `/nix/store/6b5g6im8xwdcahpg874rd6kf04dgd11a-basalt-qwen4-upstream-wildfire2-0.6.2` | C, D1, D2 |

`nix-store --verify-path` exited 0 on esnixi for all five. UPW2 is UPGL plus patch 0019 (log-only proposal identities). It was built compile-only on gremlin-1 and has never run on a GPU. It was imported to esnixi with `nix-store --import` (export sha256 `a140a285...`, NAR `sha256:1zac3pm3...`). Its option table `results/wildfire/cli-options/engine-UPW2.json` was derived read-only over ssh. It equals UPGL's flag table.

| Pack | SHA-256 (full sha256sum on esnixi, rerun) | Bytes |
|---|---|---|
| R0 | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` | 44,442,523,556 |
| R0D | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` | 45,241,546,237 |

Both packs are unchanged. R0D was not rebuilt because no evidence of a weight-pack defect exists.

## 4. The fifteen host-frozen plans

"Estimate" is the measured-time estimate. For most plans it is the plan's worst-case admission times the measured/admitted ratio of the analogous Campaign H plan. Campaign H used 1,065 s of 10,814 s admitted, and the per-plan ratio is in the manifest. For plan B it is the sum of the cells' measured-burst estimates, because the capture window forces at least 62 s of decode per trace cell. "Cells" is the sum of the cells' own estimates. "Half-timeout" is the old rule, kept only for comparison. "Worst case" is the admission budget, and the cap is the window's absolute outage ceiling.

| Group | Window | Gate | Plan id | Mandatory | Estimate s | Cells s | Half-timeout s | Worst case s | Cap s (MAX_WINDOW) | Host plan_sha256 |
|---|---:|---|---|---|---:|---:|---:|---:|---:|---|
| A | 1 | A1 | `wf2-a1-repro-c1-c2-v1` | yes | 73 | 300 | 334 | 898 | 1,200 | `826a27b6a2b6bfd68abfc8645e9d103757b2e142843495f4d158a312049bb9a7` |
| A | 2 | A2 | `wf2-a2-repro-c4-c6-v1` | conditional | 110 | 525 | 559 | 1,348 | 1,600 | `6a676ad432988a7cd2dfc599ee754626c333ccda2e01b1d7ef7b7f07a7a0f73b` |
| A | 3 | A3 | `wf2-a3-repro-config-v1` | conditional | 56 | 200 | 233 | 678 | 1,000 | `687a10bbd994bac8d6735c0d412cb019b4e1ee2d158a7ea71bf3f51183ef78b4` |
| B | 1 | B1 | `wf2-b1-gridlock-traces-h-config-v1` | yes | 1,690 | 1,690 | 1,723 | 3,068 | 3,400 | `02bf04e09949dde3c30d25e46328f1148b40568da2d2ed9b85c94227046e544b` |
| B | 2 | B2 | `wf2-b2-gridlock-traces-g-config-v1` | conditional | 1,690 | 1,690 | 1,723 | 3,068 | 3,400 | `6f195ff466ce6f8de6de749444290b23e81e8302dc641fee5f7a3a12d034fc56` |
| B | 3 | B3 | `wf2-b3-gridlock-traces-level4-v1` | conditional | 850 | 850 | 883 | 1,688 | 2,000 | `e4cee3093fa03eaf24dcc2d3a2e685699411b0b7e73b2304ace26c15923c6691` |
| C | 1 | C | `wf2-c-proposal-reconcile-v1` | yes | 134 | 340 | 373 | 1,038 | 1,300 | `db525aa7fbc5a1c50948858d67111b31158cc66387569391223d179d18877748` |
| D1 | 1 | D1-A | `wf2-d1-dflash2-bf16-v1` | yes (after C) | 701 | 2,460 | 2,493 | 5,458 | 5,700 | `5aecaf17d2f557f6693b3e0a5cd0dd6ab3cc1149d9ca443e602a1520e51306c3` |
| D1 | 2 | D1-D3 | `wf2-d1-dflash2-bf16-128k-v1` | conditional | 408 | 850 | 883 | 2,048 | 2,300 | `fe39a933bd8969659ac746c807ea4645616767fbbe0a9c0bd1909b0246a8c71c` |
| D2 | 1 | D2-A | `wf2-d2-dflash2-nvfp4-v1` | yes (after C; blocked) | 701 | 2,460 | 2,493 | 5,458 | 5,700 | `b04ae8947be02f983117da0948ca532cb481dff17af31ef045866b8b116e9a04` |
| D2 | 2 | D2-D3 | `wf2-d2-dflash2-nvfp4-128k-v1` | conditional | 408 | 850 | 883 | 2,048 | 2,300 | `0d5b2ab07768528868d168e4c2748d6f4c4c3f80f06e4fb5a71f29431fe545e2` |
| E | 1 | E-A | `wf2-e1a-prefill-32k-v1` | yes | 950 | 2,200 | 2,233 | 4,778 | 5,100 | `0e84ee5e2287f8f66631deb1cff777477e605e52d0cd4fba5078eeba6fc96db8` |
| E | 2 | E-B | `wf2-e1b-prefill-128k-v1` | conditional | 1,049 | 2,450 | 2,483 | 5,278 | 5,600 | `a670de7fcc8aa19282699cee30147012e2cf172d04f5e4e797e85a24aa2459e2` |
| E | 3 | E-C | `wf2-e1c-prefill-dispatch-quality-v1` | conditional | 1,149 | 1,541 | 1,574 | 5,777 | 6,100 | `da96b255e921a2c93ec0bac28ce133edd8683182fec84495df72b6839b0248ff` |
| E | 4 | E2 | `wf2-e2-prefill-toolchain-v1` | conditional | 266 | 267 | 301 | 1,337 | 1,600 | `39bffe2c890eed4e7cdabcca752f3561e253da45a646ba08be2c9a39b22b9450` |

Totals: mandatory plans A1, B1, C, D1-A, D2-A and E-A have an estimate of 4,249 s, cells 9,450 s and caps 22,400 s. All fifteen plans have an estimate of 10,235 s, cells 18,673 s and caps 48,300 s. The Campaign H ratio (about 0.1) comes from one campaign whose budgets were half-timeouts. The cells column is the conservative expectation, and the cap is the only bound that is enforced.

Every cap equals the plan's admission plus the 210 s restoration reserve and the 30 s start margin, rounded up to 100 s. Each cap is at most 7,200 s, so the MAX_WINDOW default is not raised and no environment override exists.

## 5. Dependencies and stop conditions

- **A1** has no dependency and runs first. A2 runs only if rule R3 holds after A1. A3 runs only if rule R1 holds (M3 scales), to split KV precision from context. The thresholds were fixed before any run: R21 >= 1.30 scales, < 0.60 collapses, otherwise unresolved.
- **B1** depends on B0, the CPU profiler-lifecycle fixture, which passes in this repository. It also depends on **B0b**, a CPU-only check of the profiler on esnixi: `nsys profile --duration=3 --kill=none -- sleep 20` must leave the process running and export. B0b was **not run** by this step, because it would execute the profiler on the GPU host. It is the first act of an authorized B window or needs its own authorization. B2 depends on the A1 verdict (rule R1), and B3 depends on B1 completing. Each stage's label step reads the frozen copy of Campaign H's H-01 verdict (sha256 `6f2789c7...`, `instrumented_throughput_qualified: true`).
- **C** has no dependency. It reaches PROCEED only if both loader checks, `wf2c-requests` (v2 per-request closure) and `wf2c-compare` (drafter token-identical with the identities off and on) exit 0.
- **D1-A and D2-A**: the first step refuses with exit 5 unless the Plan C verdict at `/var/lib/foxfire/stage/wf2c-verdict.json` is `proceed` and the plan's own weight representation is qualified. D1 has `numerical-bf16.json` (H-03 arithmetic replay, BF16 scope). **D2 is blocked**: `numerical-nvfp4.json` does not exist, host `validate` reports the missing input, and producing it changes D2's plan hash, so D2 must be re-frozen first. D3 (128K) runs only after the 8K and 32K equivalence and bench gates pass (`d3-gate`). A started D plan with an unmet precondition consumes its authorization and does nothing else.
- **E-A, E-B and E-C** have no dependency on each other. E2 depends on the offline chunk selection (`prefill_select.py select` over the E-A and E-B summaries) naming 4096 or 8192. In every E window, a cell with less than 1,024 MiB free or an allocation failure drops the larger chunks of that context. Cells are dropped, never shrunk.
- Common stop rules:
  - The controller does not start a plan whose full admission budget plus the 210 s reserve no longer fits (the authorization stays unconsumed).
  - A failed step ends the plan.
  - Restoration runs through the watcher, deadman and independent verifier, and any `RESTORE_FAILED` stops everything after it.
  - A profiled cell that is not `qualified_eligible` is `diagnostic_only` and yields no rate.

## 6. Pre-authorization validation (host, read-only)

`qwen4-campaign-v2.sh validate` was run on all 15 windows with each group's run root, and it exited 1 on every window. On 14 windows the only failure is `no unconsumed authorization`. D2 window 1 also fails `preflight: input results/wildfire/wildfire2/numerical-nvfp4.json does not exist`, which is the designed block. Production was untouched throughout: `inkling2-rtx.service` stayed active with MainPID 3771634 and NRestarts 0, ExecStart identity `d1d79869788401f4`, and no armed window.

## 7. Not claimed

DFlash2 performance is not qualified. GRIDLOCK is not resolved. The Campaign H `RESTORE_FAILED` verdict is not reinterpreted and is untouched. No plan above has run.
