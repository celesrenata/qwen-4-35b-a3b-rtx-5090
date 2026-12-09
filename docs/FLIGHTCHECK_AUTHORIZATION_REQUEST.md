# FOXFIRE FLIGHTCHECK: consolidated host-frozen authorization request, plans A3, C, E-A, B1, D1-A
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Status: NOT AUTHORIZED.** This document asks for authorization and records none. It does not permit GPU use, a production stop or benchmark traffic. No F-03, F-04, Q or WILDFIRE II authorization is used or consumed, and none of the five plans below has an authorization record. The host ledger was not written: its sha256 is `63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a` before staging, after the freeze and after validation (`63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a` on the final read).
A copy of this text is kept at `.agents/tasks/foxfire-flightcheck/authorization-request.md`. `tests/wildfire/test_flightcheck_authorization_request.py` fails if any hash, plan id, window, cap, estimate, ceiling or the D1-A gate below differs from the host manifests copied to `results/wildfire/wildfire2/flightcheck/host/`, from the staging record `host-staging.json` there, or from the ledger audit `host-ledger-audit.json` there.
## 1. How to authorize
Every plan is its own window, its own protected 210 s restoration reserve and its own single-use authorization. Plans run in this order, and a plan can be authorized alone: A3, C, E-A, B1, D1-A. Order matters only for D1-A (section 5). For plan `<g> 1` with `<g>` one of `a3`, `c`, `ea`, `b1`, `d1a`:
1. Arm the independent restoration verifier for that window. It writes `/var/lib/foxfire/stage/fc-<g>-arm-record-w1.json`.
2. Run `/var/lib/foxfire/stage/fc-authorize.sh <g> 1 "<owner>" "<note>"`. It records one authorization bound to the host `plan_sha256` below.
3. Run `/var/lib/foxfire/stage/fc-window.sh <g> 1`. It passes `--max-window <cap_s>` to `qwen4-campaign-v2.sh` after checking `300 <= cap_s <= 7200`, and before anything is stopped.
Both scripts refuse unless the manifest, archive, tree, controller, wrappers, engines, pack sizes, nvidia-smi and the armed verifier match the identities below. They are the WILDFIRE II scripts with the group table replaced; the launcher, controller, window script and verifier are the same files. The window unit must not block SIGINT (systemd does not by default); a blocked SIGINT only makes each server end by the 60 s SIGTERM escalation instead of the graceful path, which slows a plan and can leave profiled cells `diagnostic_only`.
## 2. Staged identities (all re-hashed on esnixi)
| Item | SHA-256 |
|---|---|
| Archive `foxfire-repo-9e2b42a.tar` (`git archive 9e2b42a`, built twice, identical) | `1454483b4747e5d4b1c7295a4d8213610f5fe8dd6767e8b9124f08856a23f2bc` |
| Installed tree `/var/lib/foxfire/repo` (host equals CPU; previous tree kept as `repo.prev-3a7e137-20261207T083243Z`) | `179b46370163f89f21d184d6f313a92e0a7cc690b09aa16952a974f9f97c960c` |
| Controller `tools/wildfire/campaign.py` (unchanged) | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` |
| Wrapper `tools/deploy/qwen4-campaign.sh` (unchanged) | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
| v2 launcher `tools/deploy/qwen4-campaign-v2.sh` (unchanged) | `9c364779e9edf7257b9cb24aeaf3c5d757001f261d68436aaf6e22d6161622fa` |
| Window script `tools/deploy/qwen4-window.sh` (unchanged) | `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d` |
| Restoration verifier `tools/deploy/foxfire-restoration-verify.sh` (unchanged) | `c9f9531b123a4b5f3c26396fd88f113e1212f2d9f16ac679e2029d972a22e1d9` |
| Experimental-process scanner `tools/deploy/foxfire_experimental_procs.py` (unchanged) | `ec8197085fec4abc9cb689e4af90f7c7cdc59a292c0381ff0fec89fea97476e2` |
| Evidence module `tools/wildfire/window_evidence.py` (unchanged) | `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9` |
| Gate module `tools/wildfire/wildfire2_gates.py` (read by the D1-A gate) | `bce6afaf32b425590ec26ad03b8e5fa18fefdfcf5c9056b3e3be83716014b959` |
| `fc-window.sh` template / bound copy in `/var/lib/foxfire/stage` (0500 root) | `ecd9d07715ebd235df4a351708d25f84eb4b8616f786db8918b480dcfabffa08` / `63c8a13091a2d28ffb09cc1d5559d0ab053bf3fbf1781915e87a5f97ad676f0b` |
| `fc-authorize.sh` template / bound copy in `/var/lib/foxfire/stage` (0500 root) | `280a5c004c19f872a512d7ce77eac6dae28c2da22d06a3fdcbd2172a6a27ec90` / `b171d361c6f92f6dae865981ea56820449267f90cee63bf33f6437320ed2b636` |
| `campaign.env` (unchanged; the UPW2 lines were already appended for WILDFIRE II) | `6a0f75c2006ea7f98b36e6e3336bfe4376355a49b46a8ebddc919ab030fe9bea` |
## 3. Host manifests
Each one equals its CPU manifest (`results/wildfire/wildfire2/flightcheck/frozen/`) in every field except `host_frozen` (false to true) and `plan_sha256` (null to the host value). `campaign.py freeze` exited 0 for all five plans (A3 30 s, C 59 s, E-A 30 s, B1 32 s, D1-A 60 s). The host plan hash differs from the CPU `plan_sha256_precomputed`, which is not an authorizable identity.
| Order | Plan | Host manifest `/var/lib/foxfire/stage/fc-<g>-host-frozen-plans.json` | Manifest sha256 | Run root |
|---|---|---|---|---|
| 1 | A3 | `fc-a3-host-frozen-plans.json` | `7b45c5cc4fa15bd0bed9c6561379eeece469d4ccc94c33d4621e48d5a9f24a76` | `/var/lib/foxfire/runs/wf2fc-a3-r1` |
| 2 | C | `fc-c-host-frozen-plans.json` | `398c5da73fb98e3907f84040eb4d315b57ffccb3405674751b2e73be6b07ba5f` | `/var/lib/foxfire/runs/wf2fc-c-r1` |
| 3 | E-A | `fc-ea-host-frozen-plans.json` | `940393a4caee5663858651b72b03642352bb9ef6bac837794dd5d3a2589525fa` | `/var/lib/foxfire/runs/wf2fc-ea-r1` |
| 4 | B1 | `fc-b1-host-frozen-plans.json` | `f20227a15cc4ca2e262d798f87c83ef9f0531b66c4914aff6d5032f664f7cfde` | `/var/lib/foxfire/runs/wf2fc-b1-r1` |
| 5 | D1-A | `fc-d1a-host-frozen-plans.json` | `15f86bda81343b93448e5d360c860f2f24869b36c097d67d3f9b4edfaf86a6ce` | `/var/lib/foxfire/runs/wf2fc-d1a-r1` |
## 4. The five host-frozen plans
"Estimate" is the measured-time estimate: the larger of the worst-case admission times the measured/admitted ratio of the analogous Campaign H plan and the measured WILDFIRE II analog (A1 147 s, C 115 s, E-A 90 s per cell), or for B1 the sum of the cells' estimates. "Freeze-rule" is the manifest's own `time_estimate.estimate_s` (Campaign H ratio only). "Admission" is the controller's worst-case budget for the plan. "Ceiling" is the absolute outage ceiling of the window: admission + 210 s restoration reserve + 30 s start margin, rounded up to 100 s. It equals the explicit `cap_s` that `fc-window.sh` passes as `--max-window`, at most 7,200 s. The controller does not start a plan whose full admission plus the reserve does not fit, and leaves the authorization unconsumed.
| Order | Plan | Engine / pack | Steps | Estimate s | Freeze-rule s | Admission s | Reserve s | Ceiling = cap s | Spec sha256 | Host plan_sha256 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 1 | A3 `wf2-a3-repro-config-v2` | UP / R0 | 5 | 157 | 74 | 908 | 210 | 1,200 | `75e9d78cf9c6adc69e480e75a0aacfb8c092259c27c83a7837e721e2e147e511` | `7ecba9f352014f4dee99c13c4d461ddddf09008467c14f7ed1344f93eafa217a` |
| 2 | C `wf2-c-proposal-reconcile-v2` | UPW2 / R0 + R0D | 10 | 137 | 137 | 1,068 | 210 | 1,400 | `8d7b3a84bca8c0f5c873e14a4b5121c22f17440e807e2e149ea2819a6b5adc42` | `ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e` |
| 3 | E-A `wf2-e1a-prefill-32k-v2` | UPGL / R0 | 26 | 950 | 950 | 4,778 | 210 | 5,100 | `e59228e4e797f39233370daca64c0c1b236050fe233bc5eb785fb511feb3b6da` | `c6f5cfafb10776185dc902bd56c494963db330d190e08b470efb5fe0cf6393f2` |
| 4 | B1 `wf2-b1-gridlock-traces-h-config-v2` | UPGL / R0 | 22 | 1,900 | 1,900 | 3,588 | 210 | 3,900 | `2c1d6a2d934653507422cd5fd4652168766f3a5197da17abde71e5787298cbb2` | `fee5145d6bb8c2119a5a662c883824967682034ae6e0c649b52dfebf0e363ef2` |
| 5 | D1-A `wf2-d1-dflash2-bf16-v2` | UPW2 / R0 + R0D | 36 | 701 | 701 | 5,458 | 210 | 5,700 | `211da3ebb816129e7a2933d33b35a61020f2dfcd59d3063e45613dfddc2526ee` | `9d3ebbc02c3b813c16ce1ba7d22cf1d447a141751098878c7420558bb3d5051d` |
Totals: estimates 3,845 s, absolute outage ceilings 17,300 s. These are five separate windows, never one combined window, and a plan that is not authorized costs nothing. D1-A is held conditional: it is authorized with the batch but never launched automatically.
What each plan runs:
- **A3** (`UP` engine, Campaign G workload): concurrency 1 and 2 under NVFP4 KV / 8,192 context, FP16 KV / 16,384 context and NVFP4 KV / 16,384 context (fresh reproduction), then `a3_geometry.py`. It records configured versus occupied context, prompt lengths, KV allocation, active sequences and scheduler geometry. Thresholds are unchanged: R21 >= 1.30 scales, < 0.60 collapses, otherwise unresolved. B2's trace is recorded as justified or not, and never authorized.
- **C** (`UPW2`, R0 and R0D): the Plan C cell set once, with the reconciler v3 (prefill mini-pass plus decode pass per logical pass) in `wf2c-requests`. PROCEED needs `wf2c-requests` rc 0, `wf2c-compare` rc 0 and the two repr cells rc 0, and the last step then writes the verdict naming `wf2-c-proposal-reconcile-v2`.
- **E-A** (`UPGL`): the prefill sweep at chunks 256, 1,024, 2,048, 4,096 and 8,192 on the 32K context with the 1,024 MiB free-VRAM gate, latency and quality cells per chunk, evidence paths derived from one runtime context. No chunk is promoted before its quality qualification.
- **B1** (`UPGL`): 14 server cells, each in an owned process group with a per-cell identity, with the profiler lifecycle labels, the speculation-off instrumentation-disabled control, the matched instrumentation-enabled controls, one- and two-session graph and node traces and node-level kernel enumeration. B2 is not authorized.
- **D1-A** (`UPW2`, R0 and R0D, BF16): the dependency gate, five quality-stage servers, 8K and 32K arms for DFlash2, direct, direct-control and MTP2, three equivalence verdicts and 12 VRAM checks.
## 5. Dependencies, the D1-A conditional gate and stop conditions
- **A3, C, E-A and B1** have no dependency on each other. B1 also expects B0b, the on-host `nsys profile --duration=3 --kill=none -- sleep 20` check, as its first act or its own authorization; it was **not run** here because it executes the profiler on the GPU host.
- **D1-A is held conditional.** It runs only after both of these hold:
  1. The actual Plan C v2 PROCEED. The owner reads `/var/lib/foxfire/runs/wf2fc-c-r1/wf2c-verdict/verdict.json`, and only if it is a `proceed` naming `wf2-c-proposal-reconcile-v2` copies it to `/var/lib/foxfire/stage/wf2c-v2-verdict.json`. A `stop` verdict, a verdict of another plan, the offline replay and the original WILDFIRE II failed verdict do not satisfy it.
  2. The applicable BF16 numerical qualification, `results/wildfire/wildfire2/numerical-bf16.json` (verdict `proceed`, weights `bf16`), which is part of the frozen tree and a bound input of the plan.
  The gate is enforced three times. `fc-window.sh d1a 1` runs `wildfire2_gates.py precondition` before anything is stopped and refuses with the authorization unconsumed. The controller then admits the plan, and its first step `wf2d1-precondition` runs the same check again and exits 5 without opening a server. The stub certification covered a missing verdict, a `stop` verdict and a verdict of another plan (each exit 5, no server started). On esnixi today the check was run read-only and exits 5: `REFUSED: Plan C verdict /var/lib/foxfire/stage/wf2c-v2-verdict.json is absent`.
- **D2-A stays blocked** until an independent NVFP4 numerical qualification exists. It is neither regenerated nor frozen here.
- **Held and not authorized:** A2, B2, B3, E-B, E-C, E2, D1-D3, D2-A and D2-D3. Every superseded or input-changed WILDFIRE II plan is listed in `stale_until_refrozen` of `identities-v2.json` as do-not-use.
- Common stop rules: a failed step ends the plan; restoration runs through the watcher, deadman and independent verifier, and any `RESTORE_FAILED` stops everything after it; a profiled cell that is not `qualified_eligible` is `diagnostic_only` and yields no rate; a cell with less than 1,024 MiB free VRAM or an allocation failure drops the larger chunks of its context in E-A.
## 6. Authoritative host ledger and authorization identities
The authoritative ledger is `/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md` on esnixi (the execution authority). Captured read-only on 2026-12-07: sha256 `63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a`, 1,080,282 bytes, 17,408 lines, 189 entries, last entry `2026-12-06T19:41:05Z`. The older snapshot cited by the WILDFIRE II results (`75eaf7e0...`) was the head before the four WILDFIRE II windows and is not the current head. `ledger_audit.py` (read-only) found no problems: timestamps never go backwards, every one of the 57 consumptions names one earlier authorization with the same step, experiment and plan hash, and none is consumed twice. The ledger extends the immutable snapshot `ledger-host-immutable-20261206T073053Z.md` and the pre-CG snapshot byte for byte.
| Campaign H step | auth_id prefix | Plan sha256 prefix | Consumed |
|---|---|---|---|
| `gpu:h-01-instrumentation-validation-v1` | `9fb56e0b` | `e272c77301` | 2026-12-06T09:30:26Z |
| `gpu:h-02-dflash2-natural-gate-v1` | `460166fe` | `5236eef5fb` | 2026-12-06T09:32:17Z |
| `gpu:h-03-first-draft-capture-v1` | `c4518a18` | `7df12246b7` | 2026-12-06T09:33:40Z |
| `gpu:h-04-concurrency-s0-v1` | `34242c86` | `5ddeb09ede` | 2026-12-06T09:34:32Z |
| `gpu:h-05-concurrency-mtp2-v1` | `3d6c80de` | `8228ecd7bd` | 2026-12-06T09:38:23Z |
| `gpu:h-06-mtp-8k-corrected-v1` | `46a197dc` | `eec1eb0f9f` | 2026-12-06T09:42:03Z |
| `gpu:h-07-mtp-128k-corrected-v1` | `938adaf0` | `ecc311cf64` | 2026-12-06T09:44:07Z |
| `gpu:h-08-level6-confirmation-v1` | `b60063ee` | `8d567ab772` | 2026-12-06T09:46:46Z |
| WILDFIRE II step | auth_id prefix | Plan sha256 prefix (equals the host manifest) | Consumed | Run outcome |
|---|---|---|---|---|
| `gpu:wf2-a1-repro-c1-c2-v1` | `49c922df` | `826a27b6a2` | 2026-12-06T19:22:38Z | completed |
| `gpu:wf2-c-proposal-reconcile-v1` | `d9c8eaee` | `db525aa7fb` | 2026-12-06T19:27:57Z | failed |
| `gpu:wf2-e1a-prefill-32k-v1` | `b0445183` | `0e84ee5e22` | 2026-12-06T19:31:11Z | failed |
| `gpu:wf2-b1-gridlock-traces-h-config-v1` | `125e7aaa` | `02bf04e099` | 2026-12-06T19:38:20Z | failed |
Each Campaign H and WILDFIRE II authorization is single use and consumed exactly once (8 and 4). The Campaign H `RESTORE_FAILED` verdict and the original Plan C failed gate verdict are preserved and not reinterpreted. All four WILDFIRE II restoration verdicts are `VERIFIED` and are untouched on the host: `wf2-a-verdict-w1.json` `c65f0931`, `wf2-b-verdict-w1.json` `47fa609e`, `wf2-c-verdict-w1.json` `1cd7ae4b`, `wf2-e-verdict-w1.json` `f730cf2b`.
Unconsumed authorizations older than this work remain in the ledger: `gpu:q-03-longctx-speculation-8k`, `gpu:q-04-multisequence-state-cache`, `gpu:f-03-dflash2-bf16-v1`, `gpu:f-04-dflash2-nvfp4-v1`. None of them is scoped to any plan above, and none is used or consumed. No authorization exists for `wf2-a3-repro-config-v2`, `wf2-c-proposal-reconcile-v2`, `wf2-e1a-prefill-32k-v2`, `wf2-b1-gridlock-traces-h-config-v2` or `wf2-d1-dflash2-bf16-v2`; `validate` says so.
The separate local ledger (`docs/QUANTIZATION_EXECUTION_LEDGER.md` in the repository, sha256 `d9c8eb6f636a861faf55fd57c716d185611aea32233c4dd2646bb3570e7954e4`, 123 entries) is preserved byte for byte and not merged: it shares 115 entries with the host ledger, holds 8 local-only entries and lacks 74 host entries. It is not an execution authority.
## 7. Pre-authorization validation (host, read-only)
`qwen4-campaign-v2.sh validate <manifest> 1` was run as `vllm` for all five manifests with each plan's run root, and exited 1 on every one. The only failure on each is `no unconsumed authorization for this experiment`: the plan hash, spec hash, binaries and bound inputs verify. Re-hashed in full on esnixi: all five engines (`sha256sum bin/basalt`, `nix-store --verify-path` rc 0) and both packs.
| Engine | `bin/basalt` SHA-256 |
|---|---|
| A | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` |
| UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` |
| UP135 | `e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79` |
| UPGL | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` |
| UPW2 | `910e21da34e47a53aff17fce8e937176b95bbb1cb430596bbae41c147fd7955b` |
| Pack | SHA-256 (full sha256sum on esnixi) | Bytes |
|---|---|---:|
| R0 | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` | 44,442,523,556 |
| R0D | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` | 45,241,546,237 |
Production was untouched throughout: `inkling2-rtx.service` stayed active with MainPID 3908342 and NRestarts 0, ExecStart identity `d1d79869788401f4`, and no armed window. No GPU process was started and no benchmark traffic was sent.
## 8. Not claimed
Nothing here is a performance result. The stub certification proves that each plan's complete execution graph finishes on the CPU against a stub engine; it measures no engine. DFlash2 performance is not qualified, GRIDLOCK is not resolved and no prefill chunk is promoted. No plan above has run.
