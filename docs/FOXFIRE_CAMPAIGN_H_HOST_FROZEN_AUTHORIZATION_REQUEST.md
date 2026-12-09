# FOXFIRE Campaign H: host-frozen owner authorization request
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Status: NOT AUTHORIZED.** This document requests authorization. It records no authorization, and nothing in it permits GPU use, a production stop or benchmark traffic. Campaign `foxfire-gridlock-h-v1`, host esnixi.
> Superseded by the targeted re-freeze: see `docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md`. This text describes the first freeze (host manifest `149abbd6...`, kept in `results/wildfire/campaign-h/host-superseded-149abbd6/`).
`tests/wildfire/test_foxfire_campaign_h_request.py` fails when any hash, plan id, window or budget below differs from the host-verified staging record `results/wildfire/campaign-h/host/host-staging.json` or the host manifest copy `results/wildfire/campaign-h/host/ch-host-frozen-plans.json`.
**Staged source commit:** the host archive and `/var/lib/foxfire/repo` were built from `7a7ea9f3ed3ebdd32c2f7ddbfad0ab8e4069c395`. The commit that adds this document, its test, the two host-record copies, the Stage E results and one ledger entry is newer and is **not** staged. It changes no staged artifact, so no re-staging is needed.
**Owner decision recorded:** the owner said outages do not matter on this homelab and asked for everything in a single window. Campaign H therefore has one window, not six, with a derived outage cap (section 7) instead of Campaign G's 2,700 s. Plans remain separately authorized, single-use and independently hashed.
## 1. Restoration helper identity, arming and certification
- Helper `tools/deploy/foxfire-restoration-verify.sh`: `6af6d3638cd87fcc6773d48f7dcab6c8df1cf5ef97a826cd21e9618c3d0de744` (host loose copy = CPU = archive). Evidence module `tools/wildfire/window_evidence.py`: `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9`.
- It is an independent read-only verifier, separate from the restoration mechanism (`qwen4-window.sh close`, ExecStopPost `restore-prod`, the `qwen4-window-deadman` timer and the `foxfire-fl-watch` watcher). Those are unchanged and do not depend on it. See `docs/FOXFIRE_RESTORATION_VERIFIER.md`.
- **Arming requirement for the window (W1):** the verifier must be started with `arm` **before** production is stopped. `arm` takes the pre-window snapshot, starts its watch loop in its own process group and only then writes the arm record `/var/lib/foxfire/stage/ch-arm-record-w1.json`. Both bound scripts (`ch-authorize.sh` and `ch-window.sh`) bind the helper and evidence hashes and run `check-armed` before anything else; without a live armed verifier for window 1 they exit 1 with `independent verifier has not armed` and nothing is recorded or stopped. The verifier observes the exact window launch (`LAUNCHED`) and the exact termination (armed file removed), verifies the restored service independently and writes a machine-readable verdict (`foxfire-restoration-verdict/1`: `VERIFIED`, `RESTORE_FAILED`, `REFUSED_NO_EVIDENCE` or `DISARMED`).
- Campaign G is **not** certified by this lifecycle: its window had no pre-window snapshot and none was generated afterwards.
## 2. Host manifest and archive
| Item | SHA-256 |
|---|---|
| Host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` (freeze exit 0, 299 s) | `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135` |
| CPU manifest `results/wildfire/gridlock-h/frozen-plans.json` | `a73534fb411b98858c93acad46e6de54360dc85dcbd7b599975bb9622ebced2f` |
| `frozen-identities.json` | `7bf68c53aa9e38aabdc1d95be05f1ad87352ab046e749c5b08e3be2b8240e7ab` |
| Archive `foxfire-repo-7a7ea9f.tar` (`git archive 7a7ea9f`, built twice, byte-identical) | `02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797` |
| Installed tree digest `/var/lib/foxfire/repo` (host = CPU) | `47f18683f8cfbe364ddf6d6ca1e5d18b60d06c9d6ed4def17287cfa61156c05b` |
The host manifest differs from the CPU manifest only in `host_frozen` (false to true) and `plan_sha256` (null to the host value). Spec hashes, the window and the budgets are unchanged.
## 3. Controller and stage scripts
| Item | SHA-256 |
|---|---|
| Controller `tools/wildfire/campaign.py` (frozen, unchanged) | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` |
| Wrapper `tools/deploy/qwen4-campaign.sh` (unchanged) | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
| Window script `tools/deploy/qwen4-window.sh` (unchanged) | `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d` |
| `ch-authorize.sh` template / bound in `/var/lib/foxfire/stage` | `e776bae87462fbaf2f0b53e794c2f878f3ae6c293218a2a844e0bc6eea554ad7` / `2fd58307238bf1e0b4c9b71c820fa3299e7b23b709a6185811dfaa775dd5a9c4` |
| `ch-window.sh` template / bound | `9d10f703b053a450b26a8be95d30548963842aa96e80c74d9538d4e1236cb7f9` / `c357def39130c782b27daf927b749551f592a1ed0550999e0471bc5a7ef3993f` |
| `campaign.env` (three UPGL lines appended, previous copy kept as `campaign.env.prev-ch-*`) | `9da950a9a43b4a38bfafba261a73819bb9c3142e233b4a6d39d78ec65e60727a` |
Binding changed exactly 5 lines per script: manifest, archive, tree, verifier and evidence hashes. Campaign G's `cg-authorize.sh` `800599bc1e72ba640a1b73d516be73b56cc169c3b577c3b0525916c8d8400653` and `cg-window.sh` `08229064f33e10c410f3dd0d9ed8b4c9c6106d757d40eb244b4cbad49c4f3640` (bound copies) are untouched. The templates differ from Campaign G's by names, the single window, the UPGL engine identity, the derived cap in the final `exec` and the arm gate; no change to the controller is made or needed.
## 4. Engines and packs
| Engine | `bin/basalt` SHA-256 | Store path |
|---|---|---|
| A | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` |
| UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2` |
| UPDF | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` | `/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2` |
| UPDIAG | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` | `/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2` |
| UPGL | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` | `/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2` |
UPGL is new in this campaign (patches 0015 to 0018 on UPDF; environment-gated, every variable unset dispatches as UPDF). It was copied to esnixi from gremlin-1 by this staging step with `nix copy --no-check-sigs` at nice 19 and idle I/O, `nix-store --verify-path` exit 0, NAR hash equal to the build record and its 18-path closure byte-equal to `results/wildfire/closure/upstream-gridlock-closure-manifest.txt`. The other four engines are unchanged.
| Pack | SHA-256 prefix | Bytes |
|---|---|---|
| R0 | `6dd4272a...` | 44,442,523,556 |
| R0D | `7782d445...` | 45,241,546,237 |
Pack sizes were re-read on the host; the contents are hashed in full by the freeze (they are inside the plan hashes below). Neither pack changed.
## 5. Eight host-frozen plan hashes
The authorization binds `plan_sha256` (host freeze, real inputs, packs included). None equals the CPU `plan_sha256_precomputed`, which was computed without reading the inputs; it is not an authorizable identity.
| Window | Gate | Plan id | Admission | Spec SHA-256 | Host plan_sha256 |
|---|---|---|---:|---|---|
| W1 | H-01 | `h-01-instrumentation-validation-v1` | 1,088 s | `116fe75df00ca9b62ecf001838edee1fe3900a758c85d8baa7f74c9fbf6b69b2` | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` |
| W1 | H-02 | `h-02-dflash2-natural-gate-v1` | 638 s | `3e2269a9320b146672cc4517b2d70d887165a8ee714017ac84a74c7d41c68a80` | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` |
| W1 | H-03 | `h-03-first-draft-capture-v1` | 608 s | `a0ab62961f9750ce58b51f115b973e1c83beeaf06478970cf48bdd9493012f7b` | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` |
| W1 | H-04 | `h-04-concurrency-s0-v1` | 3,048 s | `23d47bcb8a3a5323ac7a849a0d35efa24501a16bacda25a4cb1a7a1eda577458` | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` |
| W1 | H-05 | `h-05-concurrency-mtp2-v1` | 1,928 s | `f561fc04de0108b1a5d6441ee8efcc431b9da1d03956ef48bb4fcfba1fe304b8` | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` |
| W1 | H-06 | `h-06-mtp-8k-corrected-v1` | 968 s | `17ffdacb0afef72995a95627022cc1ed754e0c1c02d5b762374e274853ad663d` | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` |
| W1 | H-07 | `h-07-mtp-128k-corrected-v1` | 798 s | `fd8a89e79ce2e77b517ced432bc5587df3c6f70f1d55946ea4538c05bb97120d` | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` |
| W1 | H-08 | `h-08-level6-confirmation-v1` | 838 s | `e230da910f5269ebd434024a0f78740f18c3abc18f9eaee939bf91e78194c959` | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` |
## 6. One-window assignment
- W1: H-01, H-02, H-03, H-04, H-05, H-06, H-07, H-08
The window stops `inkling2-rtx.service` once and has an **absolute 11,200 s outage ceiling** derived as: the sum of the eight plans' full admission budgets (9,914 s) + the 210 s restoration reserve + the 30 s start margin = 10,154 s, plus 10 % for the unmeasured `est_s` assumption, rounded up to 100 s. The controller admits each plan only when its own full budget plus the reserve still fits before the deadline, so a late plan is deferred with its authorization unconsumed. Each authorization is single-use and binds one plan id and one host `plan_sha256`. The window is not extended.
Order inside the window (priority): H-01 instrumentation validation, H-02 DFlash2 natural-proposal gate, H-03 first-draft capture, H-04 concurrency without speculation (1, 2, 4 plus the bounded Nsight pair), H-05 concurrency with MTP 2, H-06 corrected 8K MTP, H-07 corrected 128K MTP, H-08 level 6 confirmation.
**Campaign F window 2 (DFlash2 performance gates F-03/F-04) remains HELD.** No DFlash2 performance plan is in Campaign H. The 8K and 128K no-speculation measurements and the Campaign G accounting are recovered offline (Stage A) and are not rerun.
## 7. Outage budgets
Expected outage is the manifest's `expected_s` plus the 210 s restoration reserve; `expected_s` takes half of each step's worst-case timeout, which is an assumption until a window measures it. Worst-case outage is the sum of the plans' full admission budgets plus the 210 s restoration reserve and the 30 s start margin.
| Window | Expected outage | Worst-case outage | Ceiling | Slack |
|---|---:|---:|---:|---:|
| W1 | 4,304 s | 10,154 s | 11,200 s | 1,046 s |
## 8. Live production check (read-only)
- Taken before staging (2026-12-06T06:22Z) and after it (see `.agents/tasks/foxfire-breakthrough/notes/health-check-2.md`): `inkling2-rtx.service` active/running, MainPID 498992 (unchanged through staging), NRestarts 0.
- ExecStart identity `d1d79869788401f4` (helper formula: first `argv[]=` of `systemctl show -p ExecStart --value`, SHA-256, 16 chars).
- GPU lease `/run/arcane-gpu/5090.lock` (inode 9674): `/proc/locks` shows the lock held by the main PID. `nvidia-smi --query-compute-apps` exit 0: one process, PID 499495, about 18.4 GiB. GPU idle (3 % util, P8).
- `/v1/models` on port 18081: HTTP 200. No armed file in `/run/qwen4-window/` (only `lock`). Deadman timer, watcher and `foxfire-fl` inactive. No `nsys`, `ncu` or experimental engine process.
- Profiling unchanged: `perf_event_paranoid=2`.
- **Chat completion: not run.** It would be production traffic, and the allowed read-only checks do not include it. The helper sends one 8-token request only after a window.
## 9. Remaining blockers
1. **Owner authorization.** `qwen4-campaign.sh validate` exits 1 for window 1 and the only failure is `no unconsumed authorization` for all 8 plans. The owner must start the verifier with `arm`, then record one single-use authorization per plan, bound to the host `plan_sha256` above, through `ch-authorize.sh 1`.
2. **GPU-only contracts** (engine-log lines, server done line, expert residency lines, decode-active overlap, Nsight overhead and the others in the manifest) can only be confirmed inside the window. Their gates stop or mark the plan on failure.
3. **Ledger.** The host keeps its live ledger (743,621 B, 153 entries, including Campaign G's authorizations and run records). It was carried forward byte for byte (sha256 `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` before and after). The CPU ledger (116 entries) does not contain those host entries and neither is a prefix of the other; the CPU ledger was not merged. This step's CPU ledger entry records no authorization.
4. **Not rechecked by this step:** the pack hashes (inherited from the Campaign G staging; the freeze did read both packs in full) and the contents of the root-only bound scripts beyond the identity checks recorded above.
5. **Unproven until the window:** every runtime behaviour of the UPGL instrumentation and its overhead, DFlash2 natural proposals, the 4,096-token first-draft context (a refusal at start falls back to 8,192 in a new plan), and the Nsight interval placement (an interval that misses decode is `diagnostic_only`).
## Rerun versus inherited
| Result | Status |
|---|---|
| Host hashes of the loose files (controller, wrapper, window script, helper, evidence module, templates, both manifests, identities, 8 recipes) | Rerun on esnixi, all equal |
| Host archive SHA-256 and the CPU tree digest | Rerun, equal |
| Engine `bin/basalt` hashes and `nix-store --verify-path` (exit 0 for all five), UPGL closure | Rerun on esnixi |
| Production read-only check | Rerun |
| `check_restoration_helper`, preflight on all 8 plans, deploy checks, `run_checks.sh` | Rerun on CPU; exit codes are in the commit message |
| Pack contents, bound-script identity checks | Freeze read the packs; identity checks rerun; the pack hash itself is inherited |
