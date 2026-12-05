# Campaign Q v2: staged identities on esnixi (2026-12-05 08:5x PST)
Re-staged from branch `cq-gen-fix` commit `5a8d0d6` (fixes of the cq-w1-r1 plan defects, `docs/OVERDRIVE_CAMPAIGN_Q_W1_RESULTS.md`). Staging only: no authorization recorded, no window run, no GPU process started, `inkling2-rtx.service` active with MainPID **8324** before, during and after (read-only `systemctl show`; the PID changed from 2318374 in the v1 doc because the earlier window restarted the unit; boot unchanged). Only GPU process before and after: PID 8830 (`basalt-inkling2-ratfire-pool`, production). No Nix trust, profiling permission, driver, NixOS, OmniRoute or routing change. Nothing pushed. The v1 stage scripts, manifest and `cq-w1-r1` run root are untouched; the v1 q-03/q-04 authorizations (`aa1a64b5`, `d70391e4`) bind v1 hashes and match no v2 plan.
The archive is built from the code commit, so it holds the earlier placeholder rendering of the docs; the owner request and this file were committed after staging.
## Repository
| Identity | Value |
|---|---|
| Archive | `git archive --format=tar 5a8d0d6`, `/home/celes/foxfire-incoming/foxfire-repo-5a8d0d6.tar`, root copy `/root/foxfire/foxfire-repo-5a8d0d6.tar` (root:root 0640); 1,011 files, 127 directories, no other entry types |
| Archive SHA-256 | `9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b` (Mac, and again on esnixi before extraction) |
| Tree digest (ledger and `.foxfire-archive-sha256` excluded) | `0b990310198231d0f6a9b99ee9dd2287e4a243795062cf278b2e5c6d536370c2` (equal on the Mac from the tar and on esnixi from `/var/lib/foxfire/repo`) |
| Installed at | `/var/lib/foxfire/repo` (root:vllm, ledger vllm:vllm 0640) |
| Previous repository | `/var/lib/foxfire/repo.prev-dd72b4c3150b-20261205T085139` (v1 archive `dd72b4c3...`) kept intact |
| Ledger | carried forward under the append-only check: live 303,911 bytes, committed prefix 303,911 bytes |
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` (unchanged) |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` (unchanged) |
## CLI conformance gate (before the freeze)
`python3 tools/wildfire/cli_conformance.py check` (CPU only, nothing executed) on the archived tree: `69 engine/server commands in 12 plans, 0 error(s)`, exit 0. `gen_campaign_q.make()` ran the same gate when the plans were generated.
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
Host manifest `/var/lib/foxfire/stage/cq2-host-frozen-plans.json` (root:vllm 0640), SHA-256 `ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6`, from `campaign.py freeze` as `vllm` (nice 19, ionice idle; 138 s for 4 plans) on the committed `results/wildfire/campaign-q/frozen-plans.json` (campaign `overdrive-q-v2`, SHA-256 `3d59d229d172588e33ac20f5c2c642e485575d3fab4fa2c0acf94c8edf9ff0f7`).
| Plan | Window | Run root | Host plan_sha256 |
|---|---|---|---|
| `q-01-upstream-correctness-v2` | 1 | `/var/lib/foxfire/runs/cq2-w1-r1` | `a09f65a1a4edfe5a76fb84b48df556e6fc41851280f469e0771bad5a513a3e96` |
| `q-02-dflash2-v2` | 1 | `/var/lib/foxfire/runs/cq2-w1-r1` | `1f511599d77b669a89860c098c612b2d3a6471d73b666f5dbaa5dbf6dda21a8a` |
| `q-03-longctx-speculation-8k-v2` | 2 | `/var/lib/foxfire/runs/cq2-w2-r1` | `aad33b371ab13c82b7f0b95f6390134511c04b2840d6ab7906e68302cc0f4325` |
| `q-04-multisequence-state-cache-v2` | 2 | `/var/lib/foxfire/runs/cq2-w2-r1` | `fdb0236fa29b5c96dbae37968d25bc74fd9d84181d25d1d6ea2b109258e45394` |
The eight reserve plans are not in the host manifest.
## Identity-binding stage scripts (`/var/lib/foxfire/stage`, root:root 0500)
| Script | Bound SHA-256 | Template in archive (`results/wildfire/campaign-q/stage/`) |
|---|---|---|
| cq2-authorize.sh | `0505bbae693114b34c8d0ca904ecef2a606f155af617e40d24d3bffe5d82fd95` | `c4e5dc298639abd21ef6fd4d46e34cf8f369e40d70ac2fce6a1900fc9b0b42f8` |
| cq2-window.sh | `54ea46eb7255ef7bbf2bf31d90aa5cdaa670650670a8e948ded94a4f29f79672` | `dce97d052b41b05e86d4d3fca8cba1a5cf4ef0769fa5d286e87e85f4d7db0a34` |
Only three lines differ from the templates (`MANIFEST_SHA`, `ARCHIVE_SHA`, `TREE_SHA`). Their read-only identity checks (ledger and window `exec` lines cut off) passed with exit 0 for both. `campaign.env` is unchanged from v1 (`8d1a315d...`). Staging helpers: `/root/foxfire/cq2-{repo-install,freeze,bind,validate}.sh`.
## Validation (as vllm; `FOXFIRE_RUN_ROOT` = the window's run root; `qwen4-campaign.sh validate`)
```
--- window 1
FAIL q-01-upstream-correctness-v2: ... no unconsumed authorization for this experiment
FAIL q-02-dflash2-v2: ... no unconsumed authorization for this experiment
--- window 2
FAIL q-03-longctx-speculation-8k-v2: ... no unconsumed authorization for this experiment
FAIL q-04-multisequence-state-cache-v2: ... no unconsumed authorization for this experiment
```
Exit 1 for both windows; every failure is a missing authorization. The run roots `cq2-w1-r1` and `cq2-w2-r1` do not exist yet.
## Notes
- No GPU use: only read-only `systemctl show` and a compute-apps query ran on esnixi; no engine, server, `ncu` or `nsys`.
- No profiler in the requested plans, so no root unit or secret-masking drop-in is needed.
