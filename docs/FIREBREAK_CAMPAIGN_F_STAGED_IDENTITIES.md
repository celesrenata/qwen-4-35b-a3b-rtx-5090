# Campaign F: staged identities on esnixi (2026-12-05 11:4x-12:1x PST)
Staging only: no authorization recorded, no window run, no GPU process started, no engine binary executed (not even `--help` or `--version`; `sha256sum`, `nix-store --verify-path` and `nix path-info` only read files). `inkling2-rtx.service` was `active` with MainPID **540931** before, during and after (read-only `systemctl show`, equal to `.agents/tasks/firebreak/prod-start.txt`). The only GPU compute process before and after: PID 541387 (`basalt-inkling2-ratfire-pool`, production). No Nix trust, profiling permission, driver, NixOS, OmniRoute or routing change. Nothing pushed. Machine-readable copy: `results/wildfire/campaign-f/staged-identities-v1.json`; the validate output is `results/wildfire/campaign-f/staged-validate-output.txt`.
## Repository
| Identity | Value |
|---|---|
| Archive | `git archive --format=tar b87b441c60aedbd932ac637d7439d1be1573df0d` (the code commit; the docs written after it are not in the archive), `/home/celes/foxfire-incoming/foxfire-repo-b87b441.tar`, root copy `/root/foxfire/foxfire-repo-b87b441.tar`; 1,342 files, 161 directories, no other entry types |
| Archive SHA-256 | `c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7` (Mac, and again on esnixi before extraction) |
| Tree digest (ledger and `.foxfire-archive-sha256` excluded) | `dbb14a5e21f44db93afde95f053aab82d2970a524c68991742b24d18fde50d95` (equal on the Mac from the tar and on esnixi from `/var/lib/foxfire/repo`) |
| Installed at | `/var/lib/foxfire/repo`; previous repository kept at `/var/lib/foxfire/repo.prev-9a2fb47360ab-20261205T114413` (the Campaign Q v2 archive) |
| Ledger | carried forward under the append-only check: live 394,748 bytes equal the committed 394,748 bytes, SHA-256 `e6eb5485...27c1` on both; no entry was written by staging. The Campaign Q v1 authorizations `aa1a64b5` and `d70391e4` are still in it, unconsumed, and bind no F plan (a test compares every F experiment id, step and hash with every ledger authorization) |
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` (unchanged) |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` (unchanged; `qwen4-window.sh` is the committed `25d361b` file) |
## CLI conformance gate (before the freeze)
`tools/wildfire/gen_campaign_f.py` runs `cli_conformance.gate` before it writes anything (CPU only, no binary executed): 44 engine and server commands in 10 plans, 0 errors. `cli_conformance.py check --plans recipes/foxfire/wildfire/campaign-f` reports the same, exit 0, on the archived tree as well as in the worktree.
## The new candidate engine UPDF
| Item | Value |
|---|---|
| Store path | `/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2` |
| Source and patches | UP (`bd262913`) + `series.upstream-dflash2` (0004, 0012, 0013, 0014); log-only or env-gated, compiled on gremlin-1 with CUDA 13.3, never run |
| `bin/basalt` SHA-256 | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` (builder and esnixi) |
| sm_120 SASS | re-read on gremlin-1 for this staging with `cuobjdump -lelf` (13.3.73, reads the file, runs nothing): 104 cubins, 100 `sm_120` and 4 `sm_120a`, plus 100 PTX; all 104 cubins are byte-identical to UP's (`results/wildfire/firebreak/updf-cubin-sha256.txt`) |
| NAR hash | builder `nix path-info`: `sha256-O6fAvJQ9UtyuwvmFhRQ/rRAlg5/LjTUBGPbB4tLkEC8=`; esnixi `nix path-info`: the same SRI hash (nix base32 `sha256:0bqhwk9f5hgn300kb3fbky1ja45d7wa8b1grqapdqlixjjyc19rv`); equal |
| Copy | by root on esnixi, `nix copy --no-check-sigs --from ssh-ng://gremlin-1 <path>` at nice 19 / ionice idle, then `nix-store --verify-path` exit 0 |
| Closure | `nix path-info -r --json` on esnixi equals `results/wildfire/closure/upstream-dflash2-closure-manifest.txt` (`closure_manifest.py check`: equal, 18 paths) |
| GC root | `/var/lib/foxfire/engine/basalt-updf` |
| `campaign.env` | three lines added (`FOXFIRE_ENGINE_BIN_UPDF`, `FOXFIRE_ENGINE_ROOT_UPDF`, `FOXFIRE_CLOSURE_MANIFEST_UPDF`), previous file kept as `campaign.env.prev-cf-*`; SHA-256 of the new file `1ab4270d...6546` |
Other requested engines, unchanged on the host and verified again with `nix-store --verify-path` and `nix path-info`: A `sha256-bEo3XNZ4Hanze4ZhZaI005RJPx8Lhmn40OxfHUzmDeg=`, UP `sha256-aJsZN/M0Q9M348UwSak7XED2d3dyguRshkl/C2x69VM=`, UPDIAG `sha256-zHyE7eMLdXQGLa0+4t4cTny2vPTNDNQF5YsAa+rFCNU=`.
## Packs
No new pack. R0 `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt` (44,442,523,556 B) SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` and R0D `qwen4-radixark-nvfp4-text-dflash2.basalt` (45,241,546,237 B) SHA-256 `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141`, both re-hashed on esnixi during this staging and equal to the identities (the drafter section of R0D equals the pinned checkpoint, `docs/FIREBREAK_DFLASH2_RECOVERY.md` section 3).
## Host manifest and plans
Host manifest `/var/lib/foxfire/stage/cf-host-frozen-plans.json` (root:vllm 0640), SHA-256 `7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896`, from `campaign.py freeze` as `vllm` (nice 19, ionice idle) on the committed `results/wildfire/campaign-f/frozen-plans.json` (campaign `foxfire-firebreak-f-v1`); 409 s for 10 plans.
| Gate | Plan | Window | Run root | Host plan_sha256 |
|---|---|---|---|---|
| F-01 | `f-01-loader-verification-v1` | 1 | `/var/lib/foxfire/runs/cf-w1-r1` | `8a51fd3fc0b71b5cd64747cc1650010b2758a884242be8bf42d7bf1f271f6abc` |
| F-02 | `f-02-first-draft-capture-v1` | 1 | `.../cf-w1-r1` | `13a7c1110540df16f8468fffb7f582bbf7b311e605ffa0fcb295d5bc08d7a413` |
| F-03 | `f-03-dflash2-bf16-v1` | 2 | `.../cf-w2-r1` | `e2802b5f452af6c87c99242391e5fb3ea967552f714a9d9ab3f74773c7ee3f89` |
| F-04 | `f-04-dflash2-nvfp4-v1` | 2 | `.../cf-w2-r1` | `bf007c26aad1a6365167a57a833765ca6eaf9e141f2de986352d8c1eaffbc5f1` |
| F-05a | `f-05a-mtp-novel-8k-v1` | 3 | `.../cf-w3-r1` | `d1d075dbec135561876517a8572f289a0b66c2ab23b9c80d31c743eb0131a4f4` |
| F-05b | `f-05b-mtp-novel-32k-v1` | 4 | `.../cf-w4-r1` | `78f2ec507cfb73e58ffde68d866472ea392761ce809d9774c29a8896b7911ae6` |
| F-05c | `f-05c-mtp-novel-128k-v1` | 5 | `.../cf-w5-r1` | `fbd23bb8f176f3fb38d379448bd665c9c5af42cc3e4a7fd2877e93b38c709211` |
| F-06 | `f-06-six-agent-sustained-v1` | 6 | `.../cf-w6-r1` | `bf63526bed7938c4a87d2446756e36c2c0dc20dac9fa7587a4028e0ae7002c99` |
| F-07a | `f-07a-fidelity-v1` | 5 | `.../cf-w5-r1` | `fe2f70d5778c98f29fdbf9e6d1d78d3f93d454eb71957c602d9c4a3f6621bd1c` |
| F-07b | `f-07b-task-quality-v1` | 7 | `.../cf-w7-r1` | `487b05ead1ba785670efaed60e4f1e232507a55a1c6b626069026e126aa1f27a` |
## Identity-binding stage scripts (`/var/lib/foxfire/stage`, root:root 0500)
| Script | Bound SHA-256 | Template in archive (`results/wildfire/campaign-f/stage/`) |
|---|---|---|
| cf-authorize.sh | `d73d411cde5bfa2cb69e95ed04512c4b28b056f6581fddee73c23c6249e1acb0` | `e1bef070bfc3b8458223c23a6edf88bd677bbb96d46129286ff3a5a92e6246e8` |
| cf-window.sh | `3d836d08fab1ed9afc7dd7dc9b87f8527cbacc54cd81e60b933d0196c1f2f191` | `731ece33b869e2117aabf70463ff4c3ba6ae41250ee6bbde3fe32c99ef7356d8` |
Only three lines differ from the templates (`MANIFEST_SHA`, `ARCHIVE_SHA`, `TREE_SHA`). Their read-only identity checks (ledger and window `exec` lines cut off) passed with exit 0 for both. They were not run for real.
## Validation (as vllm; `qwen4-campaign.sh validate` per window)
Ten failures in seven windows, every one `no unconsumed authorization for this experiment`; exit 1 for each window; the run roots `cf-w1-r1` .. `cf-w7-r1` do not exist. Full output: `results/wildfire/campaign-f/staged-validate-output.txt`.
```
window 1: FAIL f-01-loader-verification-v1, f-02-first-draft-capture-v1
window 2: FAIL f-03-dflash2-bf16-v1, f-04-dflash2-nvfp4-v1
window 3: FAIL f-05a-mtp-novel-8k-v1
window 4: FAIL f-05b-mtp-novel-32k-v1
window 5: FAIL f-05c-mtp-novel-128k-v1, f-07a-fidelity-v1
window 6: FAIL f-06-six-agent-sustained-v1
window 7: FAIL f-07b-task-quality-v1
```
## Page cache and production
The freeze and the validations hash every plan input in full (packs included, about 44 GB per plan). To keep that from evicting anything, both ran inside a transient memory-limited scope (`systemd-run --scope -p MemoryHigh=2G -p MemoryMax=4G -p MemorySwapMax=0`, nice 19, ionice idle): pages it reads are charged to its own cgroup and reclaimed there. This is the one step beyond what Campaign Q v2 used (file copies, `nix copy`, the freeze under nice/ionice). Measured with `free` and `fincore`: before the freeze free 34,255 MiB, cache 72,298 MiB, available 104,251 MiB; after the freeze free 32,072, cache 74,319, available 104,088; after the seven validations free 18,019, cache 88,328, available 104,045. The cache grew by the pages the scopes read (about 2 GiB per scope, left behind as reclaimable cache), available memory stayed within 0.2 % and the cache did not shrink at any point sampled (`fincore`: R0 24.5 -> 26.4 GiB resident, R0D 25.3 -> 25.3 GiB). Residency of files other than the two packs was not measured. Production PID and the GPU process list are unchanged.
