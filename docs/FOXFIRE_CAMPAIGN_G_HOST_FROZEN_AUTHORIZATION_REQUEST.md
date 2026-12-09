# FOXFIRE Campaign G: host-frozen owner authorization request
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**

**Status: NOT AUTHORIZED.** This document requests authorization. It records no authorization, and nothing in it permits GPU use, a production stop or benchmark traffic. Campaign `foxfire-gridlock-g-v1`, host esnixi.

`tests/wildfire/test_foxfire_host_frozen_request.py` fails when any hash, plan id, window or budget below differs from the host-verified staging record `results/wildfire/campaign-g/host/host-staging.json` or the host manifest copy `results/wildfire/campaign-g/host/cg-host-frozen-plans.json`.

**Staged source commit:** the host archive and `/var/lib/foxfire/repo` were built from `768d4029a0ab4ed161b32df066987fa874881ad3`, which contains `f56a3f9` (helper) and `1e919d8` (runtime gates). The commit that adds this document, its test, the two host-record copies and one ledger entry is newer and is **not** staged. It changes no staged artifact, so no re-staging is needed.

## 1. Restoration helper identity and certification

- Helper `tools/deploy/foxfire-restoration-verify.sh`: `23c946637475298297dd6a0b29ccf449631cb6fa94921b5bf2a4d8c620279b83` (host loose copy = CPU = archive).
- It is an independent read-only verifier, separate from the restoration mechanism (`qwen4-window.sh close`, ExecStopPost `restore-prod`, `qwen4-window-deadman` timer, `foxfire-fl-watch` watcher). Those are unchanged and do not depend on it. See `docs/FOXFIRE_RESTORATION_VERIFIER.md`.
- Before any production check it refuses (exit 3) unless the specific window launched and ended after the verifier started: `LAUNCHED` line, `outage-<t0>.txt` with `result=verified`, a final `campaign-result.json` for this window number, plan ids and host plan hashes, no armed file, deadman and watcher inactive, and a production MainPID that differs from the pre-window snapshot. This covers the FIREBREAK premature check.
- Certification: `preflight.check_restoration_helper` returned no errors (exit 0). Helper review verdict APPROVED (inherited).

## 2. Host manifest and archive

| Item | SHA-256 |
|---|---|
| Host manifest `/var/lib/foxfire/stage/cg-host-frozen-plans.json` (freeze exit 0, 386 s) | `c8b18204dd1734d8c5aa4f5c2acc66c6e0e8194afcd511d627086a45b5539a8b` |
| CPU manifest `results/wildfire/gridlock/frozen-plans.json` (same as at 56dea12) | `4e9b202fef1cc3faf2ac31227820f200a54e7369a6e0c2cfed6c4f6aee7e7604` |
| `frozen-identities.json` | `80fe2b9c07a8a8686b7d8de14715ce5ba0a8a39f3070559b7ca74df4e199f649` |
| Archive `foxfire-repo-768d402.tar` (`git archive 768d402` minus `docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md`) | `6d70cd718770a44e73b3a57510d3112690c48e8a9400f10bed06ce4a86758f96` |
| Installed tree digest `/var/lib/foxfire/repo` (host = CPU) | `abcf74a1252a6aa24baaba9666c5be104d67279846caa1f64897198521b7f4bf` |

The host manifest differs from the CPU manifest only in `host_frozen` (false to true) and `plan_sha256` (null to the host value). Spec hashes, windows and budgets are unchanged.

## 3. Controller and stage scripts

| Item | SHA-256 |
|---|---|
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
| `cg-authorize.sh` template / bound in `/var/lib/foxfire/stage` | `d428324ce5d3cb60ce2b776899f4b78b5f6e765081df87f24fe1aa4f601300b9` / `800599bc1e72ba640a1b73d516be73b56cc169c3b577c3b0525916c8d8400653` |
| `cg-window.sh` template / bound | `43f233ced066d5122e46a1743cc92bcdbe248e46a9314e960d055307e0e40f10` / `08229064f33e10c410f3dd0d9ed8b4c9c6106d757d40eb244b4cbad49c4f3640` |
| `campaign.env` (unchanged) | `1ab4270d75770acfdd1416192293c691fb6c44d58dc9fc47f3071a05a8446546` |

Binding changed exactly 3 lines per script (manifest, archive and tree hashes). Campaign F's `cf-authorize.sh` `d73d411cde5bfa2cb69e95ed04512c4b28b056f6581fddee73c23c6249e1acb0` and `cf-window.sh` `3d836d08fab1ed9afc7dd7dc9b87f8527cbacc54cd81e60b933d0196c1f2f191` are untouched.

## 4. Engines and packs

| Engine | `bin/basalt` SHA-256 | Store path |
|---|---|---|
| A | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` |
| UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2` |
| UPDF | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` | `/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2` |
| UPDIAG | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` | `/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2` |

| Pack | SHA-256 | Bytes |
|---|---|---|
| R0 `qwen4-radixark-nvfp4-text.basalt` | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` | 44,442,523,556 |
| R0D `qwen4-radixark-nvfp4-text-dflash2.basalt` | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` | 45,241,546,237 |

## 5. Twelve host-frozen plan hashes

The authorization binds `plan_sha256` (host freeze, real inputs, packs included). None equals the CPU `plan_sha256_precomputed`, which was computed without reading the inputs; it was never an authorizable identity. No plan content changed.

| Window | Gate | Plan id | Admission | Spec SHA-256 | Host plan_sha256 |
|---|---|---|---:|---|---|
| W1 | G-01 | `g-01-loader-verification-v1` | 908 s | `86a998dce2761a72031ca87c3454f8c5a6c656ab758e15a794cd12ff8114c948` | `ea0a054015e3fee4bc5a6b2a29e8b62ac38a815617a752e06a950af50a60e337` |
| W1 | GL-A-s0 | `gl-a-decode-s0-v1` | 788 s | `1abf17f83c81ec1e2fd3166d8165337e5d1175d3a1cc367d6e04b9c788d6eb59` | `c81a3aa766317b96f5ae7a6904c39e65b631356a8207532774c260ba39bf2c6a` |
| W1 | GL-R | `gl-r-retrieval-v1` | 678 s | `e64233c046d5b5ae039d6fbd390aeed247eda62b343d335b9df41185dcdea96d` | `666bd95d498fdd47993efc80c789242df7413af03bf42feab1975cb1d32109fc` |
| W2 | G-02 | `g-02-first-draft-capture-v1` | 868 s | `032fddf3a392ee751b16a3a8e572544f59dea323e42ed87997f3785ca3059cce` | `b8930b411d255547823dd81ca8209eb2110c8943c8b9fe9f572ce9966f7562c5` |
| W2 | GL-A-mtp | `gl-a-decode-mtp-v1` | 1,298 s | `a4cdfe2f5a3a1d4729e139480378b58956f323b80a312e7e4548d3d639087c08` | `7899a95a54befd82957ff236d566636fecdf49e207f7f03d7b9fe820a49dfaa0` |
| W3 | GL-B-s0 | `gl-b-arrival-s0-v1` | 838 s | `e97e306badaa2018193ca5fd58f88cab3a5bda7b2658d35dc74d4a37e0b5d92c` | `c035356533ee895e316ee01e5f415350e0e6bc521629c402200962e61642d558` |
| W3 | GL-B-mtp | `gl-b-arrival-mtp-v1` | 1,398 s | `26e41cebe957ba42d81879b7a651a4973c834f20b52ab68da5804032e23b52ac` | `c75fb3aba8dd95470f3455f43f28edb156efc893132bdd4e66467a4584c0cd0d` |
| W4 | GL-C-s0 | `gl-c-f06-s0-v1` | 778 s | `1c61779646c3f36806ed550474e622d175cf034b9d40d5c531de8f3400c5a05c` | `6072d3761f07122c1567734a4c15bd14fb85e5c92442c023f0a7882bcff59a3b` |
| W4 | GL-C-mtp | `gl-c-f06-mtp-v1` | 1,278 s | `d0f58e338ec3aa14eb99edba19e788b4328c4c02f6495cf7b795b27cae0cd3ec` | `a35cdb38f367e6e6d8603d3468c72b4e7e3ba574b8bb2f5d0144735bae8a3235` |
| W5 | GL-T | `gl-t-trace-v1` | 1,018 s | `3033992ace02bd753f734d08a6f36879caae28be10f103338f625b7194be27eb` | `61cd7046a184c5797752d1ef044f19f0147cc8559f48bdcd1b26858a711ff4a5` |
| W5 | GL-M8K | `gl-m8k-mtp-v1` | 1,198 s | `3f0762001be1bfbf0b022a660f77d0230f8b0198e8178c0f835baf37231a119f` | `c2900a393496ed267b502a5d71d22aa5a9b2318dff4c9728597da41683cd06f3` |
| W6 | GL-M128K | `gl-m128k-mtp-v1` | 1,838 s | `694b41f30634d94ac349599d984abc20cba0a5f0c8a69387ce526be15d1f624a` | `60fecbbd4acfc01a70c13b2f086c43e86b746fc2c2ac6b78b7594559b3cc0d55` |

## 6. Six-window assignment

- W1: G-01, GL-A-s0, GL-R
- W2: G-02, GL-A-mtp
- W3: GL-B-s0, GL-B-mtp
- W4: GL-C-s0, GL-C-mtp
- W5: GL-T, GL-M8K
- W6: GL-M128K

Each window is independent, stops `inkling2-rtx.service` once and has an **absolute 2,700 s outage ceiling**. Windows are not combined and deadlines are not extended. Each authorization is single-use and binds one plan id and one host `plan_sha256`. A plan whose full admission budget plus the reserve no longer fits before the deadline is deferred, and its authorization stays unconsumed.

**Campaign F window 2 (DFlash2 performance gates F-03/F-04) remains HELD.** No DFlash2 performance plan is in Campaign G.

## 7. Outage budgets

Expected outage is the manifest's `expected_s` plus the 210 s restoration reserve; `expected_s` takes half of each step's worst-case timeout, which is an assumption until a window measures it. Worst-case outage is the sum of the plans' full admission budgets plus the 210 s restoration reserve and the 30 s start margin.

| Window | Expected outage | Worst-case outage | Ceiling | Slack |
|---|---:|---:|---:|---:|
| W1 | 1,050 s | 2,614 s | 2,700 s | 86 s |
| W2 | 1,051 s | 2,406 s | 2,700 s | 294 s |
| W3 | 1,131 s | 2,476 s | 2,700 s | 224 s |
| W4 | 1,431 s | 2,296 s | 2,700 s | 404 s |
| W5 | 1,121 s | 2,456 s | 2,700 s | 244 s |
| W6 | 1,038 s | 2,078 s | 2,700 s | 622 s |

## 8. Live production preflight (read-only, 2026-12-06T00:56:56Z to 00:58:51Z)

- `inkling2-rtx.service` active/running, MainPID 2542522, NRestarts 0.
- ExecStart identity `d1d79869788401f4` (helper formula: first `argv[]=` of `systemctl show -p ExecStart`, SHA-256, 16 chars).
- GPU lease `/run/arcane-gpu/5090.lock` (inode 9674): `/proc/locks` shows FLOCK WRITE held by PID 2542522.
- `nvidia-smi --query-compute-apps` exit 0: one process, PID 2542952, 18,460 MiB, cgroup `/system.slice/inkling2-rtx.service`. GPU memory.used 19,474 of 32,607 MiB.
- `/v1/models` on port 18081: HTTP 200.
- No armed file in `/run/qwen4-window/` (only `lock`). `qwen4-window-deadman.timer`, `foxfire-fl-watch` and `foxfire-fl` inactive. No `basalt-qwen4` or `foxfire-fl` process.
- Profiling unchanged: `perf_event_paranoid=2`, `RmProfilingAdminOnly: 1`.
- **Chat completion: not run.** It would be production traffic, and the allowed read-only checks do not include it. The helper sends one 8-token request only after a window.

## 9. Remaining blockers

1. **Owner authorization.** `qwen4-campaign.sh validate` exits 1 for every window, and the only failure is `no unconsumed authorization` for all 12 plans. The owner must record one single-use authorization per plan, bound to the host `plan_sha256` above, through `cg-authorize.sh`.
2. **Six GPU-only contracts** (engine-log lines, server done line, no-pool residency and the others in the manifest) can only be confirmed inside a window. Their gates stop the plan on failure.
3. **Ledger.** The host keeps the committed ledger from `768d402` (545,867 B). The pre-staging live copy (542,496 B) is saved at `/var/lib/foxfire/ledger-live-pre-cg-20261205T163519.md`. The CPU ledger now has one more staging entry, which is not on the host. That entry records no authorization.
4. **Not rechecked on the host by this step:** the pack hashes, the host manifest and the bound stage scripts are readable only by root. Their hashes come from the staging step. `cg-authorize.sh` rechecks them at authorization time.

## Rerun versus inherited

| Result | Status |
|---|---|
| Host hashes of the 19 loose files (controller, wrapper, helper, templates, both manifests, identities, 12 recipes) | Rerun on esnixi, all equal |
| Host archive SHA-256 and a CPU rebuild from `768d402` | Rerun, both `6d70cd71...` |
| Engine `bin/basalt` hashes and `nix-store --verify-path` (exit 0 for all four) | Rerun on esnixi |
| CPU copy of the host manifest hashes to `c8b18204...` | Rerun |
| Production preflight (section 8) | Rerun |
| `check_restoration_helper`, preflight on all 12 plans, deploy checks, `run_checks.sh` | Rerun on an extraction of the staged archive; exit codes are in the commit message |
| Pack hashes, host manifest and bound-script hashes on the host, freeze, `validate` windows 1-6, tree digest | Inherited from the staging step |
| Helper review APPROVED | Inherited |
