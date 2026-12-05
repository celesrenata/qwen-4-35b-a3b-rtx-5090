# Campaign Q: staged identities on esnixi (2026-12-05 06:10 PST)
Staged from branch `overdrive-cpu-phase2` HEAD `12cab7a1b707d577446f5c200f284a6b9b841a5a` (base `427b198`). Staging only: no authorization recorded, no window script run, no GPU process started, `inkling2-rtx.service` active with main PID 2318374 before, during and after (read-only `systemctl show` between steps). No Nix trust setting, profiling permission, driver, NixOS, OmniRoute or routing change. Nothing pushed.
## Repository
| Identity | Value |
|---|---|
| Archive | `git archive --format=tar HEAD`, `/home/celes/foxfire-incoming/foxfire-repo-12cab7a.tar` (celes), root copy `/root/foxfire/foxfire-repo-12cab7a.tar` (root:root 0640) |
| Archive SHA-256 | `dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66` (948 files, 118 directories, no other entry types; computed on the Mac and again on esnixi before extraction) |
| Tree digest (stage-script rule: ledger and `.foxfire-archive-sha256` excluded) | `c02c0fe88b3305c10267325aa76c2bdf011be84b1af6457a3ec307106fb7a4bf` (computed from the tar on the Mac and from `/var/lib/foxfire/repo` on esnixi; equal) |
| Installed at | `/var/lib/foxfire/repo` (root:vllm, ledger vllm:vllm 0640) |
| Previous repository | `/var/lib/foxfire/repo.prev-5c2bb3c2c2dd-20261205T054154` (Campaign O archive `5c2bb3c2...`) kept intact |
| Ledger | carried forward under the append-only check: live 255,692 bytes, committed prefix 255,692 bytes (no entries since the committed copy) |
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` (unchanged) |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
## Engines and harness closures
Copied from `ssh-ng://gremlin-1` by root on esnixi, one `nix copy --no-check-sigs --from ssh-ng://gremlin-1 <path>` per path (nice 19, ionice idle), each followed by `nix-store --verify-path` (all exit 0). `nix path-info -r --json` on esnixi equals each committed closure manifest (`closure_manifest.py check`, 18 paths, exit 0). Requested engines are marked; the others are reserve and are not bound into the stage scripts. A and UP were already on the host (Campaign O, unchanged).
| Key | Store path | `bin/basalt` SHA-256 | NAR (SRI, equals manifest) | NAR (nix base32 on esnixi) | Closure manifest SHA-256 | GC root (`/var/lib/foxfire/engine/`) |
|---|---|---|---|---|---|---|
| A (requested) | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | `sha256-bEo3XNZ4Hanze4ZhZaI005RJPx8Lhmn40OxfHUzmDeg=` | existing | `2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3` | `basalt (existing)` |
| E2E | `/nix/store/vm01f9yigxq5lqk1avqn418ng649gq72-basalt-qwen4-expert-e2e-0.6.2` | `2d3cfe6229d9531dae2900f04d870604c27d2bdd5149d8533017aaa2c65a493b` | `sha256-7c5OYt0h5vOPw2vT1GxOoEHmu7M2+RY6WWnLqPocb0A=` | `sha256:0h3g3kxaijv9b4x1dy9nnfxychd09rnd9lvbqf7z7ri1vmi4xkpd` | `0cba71791edab45e87efa06e6fc7e5dcf72a64ad2b493bdba6763a51573961ca` | `basalt-e2e` |
| NCUREPLAY | `/nix/store/f9ff4x7b3y24jkia5yvmb78mrhmlkxdv-basalt-qwen4-ncu-replay-0.6.2` | `b2cbeebdf4f82658f49cb11f4f62e646f9ad690c5c2e1a421f9048627d5d35fe` | `sha256-1DS9/bAXjXVlaokgVUE1NL6BImbmfLq59Tkuk5GQAII=` | `sha256:10h0j28r6birynwvlz76cqi83gil6m0ma849d9jpb38pn3yvsd6l` | `c2237e539b6cbb0e30e0551b11f0fdd27a8b0e9726505b9b6daefda94c8dd829` | `basalt-ncureplay` |
| OCC | `/nix/store/6mdciwwf9pfsrmgmdmywrdp7jyykivj8-basalt-qwen4-upstream-occupancy-0.6.2` | `38e9dd565748ce46665637c91a5461ab728640f7ebaa9132606558017893a3ba` | `sha256-MBpJIjmnD0KUGC4kdWerDWznBdiqc3h4Nd7rENXauxw=` | `sha256:075vvbai1syy6mw7hwxav02yfv0dmdkpa91f32a443x774i4j6ih` | `b84f50bf3292a5fabeba73718974a5e1eb920612cba0bc4ec15882a75b79f306` | `basalt-occ` |
| UP (requested) | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2` | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | `sha256-aJsZN/M0Q9M348UwSak7XED2d3dyguRshkl/C2x69VM=` | existing | `054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109` | `basalt-up (existing)` |
| UP135 | `/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2` | `e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79` | `sha256-i2xJVU/M46YueVLiu7A69ViwGzYTTf7WRY/Y5NZOqvM=` | `sha256:1wxa9vbf9n4g8pbgwk8k6qdv0n7m7aqbpqjjg4padqyc9xaljv4b` | `25d883b730329813ac38eabb05e780526159ecedbdb7907a8852b01d4cd209db` | `basalt-up135` |
| UPDIAG (requested) | `/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2` | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` | `sha256-zHyE7eMLdXQGLa0+4t4cTny2vPTNDNQF5YsAa+rFCNU=` | `sha256:1m88qpm6n04bwl2x836dyjybcz2f3kgf4gmd5l378x8bwgnq8z6c` | `061e861f3044302c47b1a11926633a5768b6e6c6d399f7b130d6b22fc85cd48a` | `basalt-updiag` |
| UPF6 | `/nix/store/3vjwi1013bdahzrydiqal6zqkqmhzgpv-basalt-qwen4-upstream-f6-0.6.2` | `48634215a609ebba4fba730d72a6048967b1fead01f907952eac044bfa4bd40a` | `sha256-c3MrNytXYPv79FLlu/kpZeJG1TEliNHV1xmb3rWe56U=` | `sha256:19g7kssxx6qrszax321567aldqk557wvprajykxznq2p5cvjnwvk` | `440ba3f5af32d6fc5f2b45e11028ab393af435feb7c21f393c040174de8eabad` | `basalt-upf6` |
| UPKV | `/nix/store/s65wg58sypdbwhqhw8d6x4q0zpw5my2d-basalt-qwen4-upstream-kv-0.6.2` | `506e2bb1c655a5b5cb724482c213356fb9c448c7f9dd7f6725a74c19d79d55f0` | `sha256-AYQUa2rFccTApeV7acpAHI/Prs3xyWKSz2yL6c8elLg=` | `sha256:1f4l3v7yk2vcry965jgirnpcz3qw8356jyz5lp0c8wf5d9mi9101` | `5e4758872011c68c0e7197797584172918254f8debb98f10fccac6019d5237a6` | `basalt-upkv` |
| UPKVREPORT | `/nix/store/1155khrcpwnkp8pg0rwx8s2dixa3vb5l-basalt-qwen4-upstream-kvreport-0.6.2` | `7124ced26e117b87acad649075847fe509bc4aa6a20a8075248df644856acadf` | `sha256-kZVcQSfPwsZtvTdpfKN4B5gdycsWsfStCJVyZWRG1iI=` | `sha256:08nn8rj6awlm12nz9c8nrg4iv607g2ipqs9ppmnwdhng4x0mr5ci` | `bdcc2783caed8cb83bc293d042dcafb64532e8e39ceb742e72e1a7753ee35b80` | `basalt-upkvreport` |
Also on the host from Campaign O and unchanged: B `5c5m225d...` (`86a4db34...`), GW `z25giglsyc...` (`717facad...`), ncu `z84w409g...`.
## Packs
| Pack | Path | Bytes | SHA-256 |
|---|---|---|---|
| R0 | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt` (existing, root:vllm 0440) | 44,442,523,556 | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (unchanged; size checked by the stage scripts, hashed by every plan freeze) |
| R0D (new, DFlash2) | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt` (root:vllm 0440) | 45,241,546,237 | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` (rsync from the Mac to `/home/celes/foxfire-incoming/packs`, size checked, moved on the same filesystem, ownership changed, SHA-256 recomputed on esnixi after the change; equals the value in the manifest) |
## Host manifest and plans
Host manifest `/var/lib/foxfire/stage/cq-host-frozen-plans.json` (root:vllm 0640), SHA-256 `9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d`, from `campaign.py freeze` run as `vllm` (nice 19, ionice idle; 167 s for 4 plans) on the committed `results/wildfire/campaign-q/frozen-plans.json` (SHA-256 `95f024ad6a2f65362cab1b8b3227f561eaa74f41b04cdab87b019d22c211b9b0`, unchanged by staging).
| Plan | Window | Run root | Host plan_sha256 | Precomputed (drift check) |
|---|---|---|---|---|
| `q-01-upstream-correctness` | 1 | `/var/lib/foxfire/runs/cq-w1-r1` | `1dadc92917b0327ed6b1585d322e30abf939f713c719bc5d3f763f51fd4dde9d` | `16cc9468fbdc656b...` |
| `q-02-dflash2` | 1 | `/var/lib/foxfire/runs/cq-w1-r1` | `b394d0156820843dd9cda43e07dcb1e314655edeeda6e485646703b5fadbae5e` | `a066ac05ac4c8953...` |
| `q-03-longctx-speculation-8k` | 2 | `/var/lib/foxfire/runs/cq-w2-r1` | `829558e8c31487d5afc0bd99a56e09969c73fc8c9fae11d6b97bcab0db4fe2bd` | `7ef0b50789fa159f...` |
| `q-04-multisequence-state-cache` | 2 | `/var/lib/foxfire/runs/cq-w2-r1` | `d33b7a0e723cc68a40f93b1008e73db7edd544fbe0ba768deb919fae269f294c` | `d4f05407462a0213...` |
The host and precomputed hashes differ by design: the host hash covers the pack and engine trees, which exist only there. The eight reserve plans are not in the host manifest and have no host hash.
## Identity-binding stage scripts (`/var/lib/foxfire/stage`, root:root 0500)
| Script | Bound SHA-256 | Template in archive (`results/wildfire/campaign-q/stage/`) |
|---|---|---|
| cq-authorize.sh | `cce9956a1819562f73e407a4bcf1272b18c8609df72214ad4712812054026fca` | `22431c812480a151d2571a178ca2c12ca0c0a14639eef17b0ab2c3d48cf717e9` |
| cq-window.sh | `a85d8d718c6e7463161651a0b995655edf8e14e46b78e0b3a17e137ad14be724` | `25583aa55ef54533d179dd30c4db8813efcb79cf59914a609141ef5c29ac1960` |
The only change from template to bound script is three lines, the placeholders `MANIFEST_SHA=9e914dc9...`, `ARCHIVE_SHA=dd72b4c3...`, `TREE_SHA=c02c0fe8...`. Their read-only identity checks (manifest, archive, tree, controller, wrapper, three engine binaries, both pack sizes, nvidia-smi path and hash, driver 620.85.02) were run alone, without the ledger and window `exec` lines, and passed (exit 0) for both scripts. The Campaign O and R scripts remain untouched.
`/var/lib/foxfire/stage/campaign.env` (root:vllm 0640), SHA-256 `8d1a315d78d8d2a2e538eb0cbf4e20324f3c01c78f6dea7a0267941d08fc08b3`: the Campaign O file plus 26 appended `FOXFIRE_*` lines (closure manifest, engine bin and root for UPDIAG, UPF6, UPKV, UPKVREPORT, UP135, E2E, NCUREPLAY, OCC; `FOXFIRE_E2E_BIN`; `FOXFIRE_PACK_DFLASH2`); previous copy kept as `campaign.env.prev-co-20261205T054245`. The staging helper scripts are under `/root/foxfire/cq-*.sh`.
## Validation (as vllm; `FOXFIRE_RUN_ROOT` = the window's run root; env from `campaign.env`; `qwen4-campaign.sh validate`)
```
--- window 1
FAIL q-01-upstream-correctness: step 'gpu:q-01-upstream-correctness', experiment 'q-01-upstream-correctness': no unconsumed authorization for this experiment
FAIL q-02-dflash2: step 'gpu:q-02-dflash2', experiment 'q-02-dflash2': no unconsumed authorization for this experiment
validate: FAILED window=1
--- window 2
FAIL q-03-longctx-speculation-8k: step 'gpu:q-03-longctx-speculation-8k', experiment 'q-03-longctx-speculation-8k': no unconsumed authorization for this experiment
FAIL q-04-multisequence-state-cache: step 'gpu:q-04-multisequence-state-cache', experiment 'q-04-multisequence-state-cache': no unconsumed authorization for this experiment
validate: FAILED window=2
```
Exit code 1 for both. Every failure is a missing authorization. The run roots `cq-w1-r1` and `cq-w2-r1` do not exist yet.
## Notes
- The secret-masking drop-in is not needed by these plans. If a root unit is needed later, only the approved pattern applies: `results/wildfire/campaign-o/stage/foxfire-fl-no-secrets.conf` (SHA-256 `b09c5dd9...`).
- The request document is rendered from `results/wildfire/campaign-q/staged-identities.json` by `gen_campaign_q.py` and checked by `tests/wildfire/test_campaign_q.py`; the archive on the host contains the earlier, placeholder rendering.
- No GPU use: no `nvidia-smi`, engine, `ncu` or `nsys` ran on esnixi during staging.
