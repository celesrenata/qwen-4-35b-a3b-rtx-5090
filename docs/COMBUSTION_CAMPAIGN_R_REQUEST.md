# COMBUSTION Campaign R: owner authorization request, re-staged with the controller fix (NOT AUTHORIZED, NOT RECORDED)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Re-staged 2026-12-04 14:47.** The first approval was not recorded: preflight found that admission did not count the plan's 60 s allowance or the release wait, and clipped the limit to fit. The controller was corrected (commit `84dd84b`), the repository restaged and every plan re-frozen. The ten plan hashes and the host manifest are byte-identical. The controller, repository archive and stage scripts are new, and the scripts refuse unless all of them match (section *Corrected controller*).

One maintenance window on esnixi. It stops `inkling2-rtx.service` once and runs the frozen plans below in order on GPU 0 under the campaign controller. Production is restored and verified on any end. Nothing is authorized until the owner approves these exact identities. Approving this request covers recording the 10 single-use authorizations (`cr-authorize.sh`) and running one window (`cr-window.sh`).

## Identities

| | |
|---|---|
| Host manifest | `/var/lib/foxfire/stage/cr-host-frozen-plans.json`, SHA-256 `d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a` (written by `campaign.py freeze` on esnixi; `validate` re-froze every plan with no drift) |
| Host repository | `/var/lib/foxfire/repo` = commit `84dd84b`, archive SHA-256 `ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252`, tree digest `e23a903665b3cb5c1cea05d9a7ec84f45be971974b1f6e051d0a508e670b370e` (= archive; ledger excluded). Previous tree kept at `repo.prev-32e6704b9026-20261204T144741` |
| Controller | `tools/wildfire/campaign.py` SHA-256 `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5`; wrapper `tools/deploy/qwen4-campaign.sh` `df6313e7...` (unchanged) |
| Stage scripts | `cr-authorize.sh` `7e125516f17d23bbf7edc346ee6ac1c88c7ca8858b551e32ca6a7d5d63348cc9`, `cr-window.sh` `299e4b204773a4ef30f083f299158b917a5daac0db0e924578efa3cd67b508cd` (copies in `results/wildfire/campaign-r/stage/`); the superseded pair is in `stage/superseded-32e6704b9026/`, not executable |
| nvidia-smi | `/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi` `256b7508...`, the target of both `/run/booted-system` and `/run/current-system` |
| Engine (all plans) | control, CUDA 13.3, `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2`, `bin/basalt` `2a4a5a79...`, closure = FIRST LIGHT's (`2aefbff0...`, 18 paths) |
| Pack | R0-Basalt `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt`, SHA-256 `6dd4272a...` (unchanged) |
| Nsight Systems | `/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425` (closure `212bb586...`, 304 paths, NAR-verified on esnixi) |
| Interpreter | `/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env` (FL-01's) |
| Window script | `/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window` (FL-01's) |
| Host | esnixi, booted generation 487, current 488, driver 620.85.02, kernel 7.3.7, RTX 5090 `GPU-e01f787f` (only NVIDIA GPU). 488 differs from 487 only by libjpeg-turbo in the nix-ld library set; kernel, modules, systemd, the production unit, `/run/opengl-driver` and every recovery-path binary are the same store paths |
| Ledger | `/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md` SHA-256 `e759d1d0...` (= main; FIRST LIGHT history intact) |

## Plans, in execution order

The run root is `/var/lib/foxfire/runs/cr-w1-r1`. The memory ceilings for every plan are host RSS 48 GiB and whole-card GPU memory 31,744 MiB. The maximum duration is the plan's limit: worst case + 60 s, after which it is killed and the window ends.

| # | Experiment id | Host plan SHA-256 | Steps | Worst case | Expected |
|---|---|---|---|---:|---:|
| 1 | `cr-01-kv-nvfp4-smoke` | `66c87545baa160b10e08683ac79e9a7b9b0e7da1ed66777c85c15d1590b091e6` | 16K prompt, `--kv fp16` vs `--kv nvfp4`, 64 new | 380 s | 99 s |
| 2 | `cr-02-rollback-smoke` | `e09ae5e461486f956ca640349d19429030ac195e736168bb3b18f88bf819497d` | 16K, nvfp4 KV, `--spec-corrupt 3` | 250 s | 66 s |
| 3 | `cr-03-baseline` | `7178ac44e6b0d4114b30d28fc2126171354108be434a09dc2691fd4c67eeb27b` | FL-01 flags, 8K x2 (256 new), 32K (128 new) | 530 s | 135 s |
| 4 | `cr-04-prefill-c256` | `755e6716b1ea489a1f92e0851664c284dc3fd7103cf13295c847bc9922eecb24` | 8K/16K/32K prompts, chunk 256 | 520 s | 136 s |
| 5 | `cr-04-prefill-c1024` | `49d57a65f522e4bd191655bfcb9b5b60bd1653138071fcddfbe65cb29b518e06` | same, chunk 1024 | 520 s | 136 s |
| 6 | `cr-05-nsys` | `a8cd9e068c401b2e64232f4837543d267990bde2f488c2c9b32b0fb126d87ab6` | nsys: 16K prefill c256, c1024; 8K decode spec 2 | 810 s | 315 s |
| 7 | `cr-04-prefill-c2048` | `5c9897b9762450bd330e0d15c4318213f2f726ed0800479335131d9b44769598` | 8K/16K/32K, chunk 2048 | 520 s | 136 s |
| 8 | `cr-04-prefill-c4096` | `7ae631d04dc68b53e39ca7ee4b192605d2d40c8c5720f46410f6fd47579bf3f6` | 16K/32K, chunk 4096 | 410 s | 107 s |
| 9 | `cr-04-prefill-c512` | `02b092695c24ea10ec8dac184496055e0cd7e5b9c220e6aa8584af4973d6b990` | 8K/16K/32K, chunk 512 | 520 s | 136 s |
| 10 | `cr-06-prefill-c8192` | `935c2a11497f9a45194e204c9ee7d64518e6e0a51150d044370cd5a293b896d5` | 32K, chunk 8192 (conditional, last) | 280 s | 74 s |

**Absolute maximum outage: 1,800 s** (deadline fixed at T0, before anything is stopped). Expected outage with the corrected admission: about 1,040 s, with plans 1 to 7 completing and plans 8 to 10 deferred (unconsumed). `cr-05-nsys` is admitted with about 35 s of slack, so it is deferred if plans 1 to 5 together run more than about 35 s over their expected times.

Cost model: worst case per step = 90 s + prompt/500 tok/s + new/20 tok/s, and per plan = steps + 60 s freeze + 30 s release. Expected per step = 25 s + prompt/2,000 tok/s + new/200 tok/s, and per plan + 27 s freeze + 5 s release. The measured FIRST LIGHT inputs are: stop 3 to 6 s, restore and verify 3 to 6 s, freeze 27 s per plan (measured again on esnixi: 273 s for 10 plans), warm load step 17.8 s, decode 251 to 258 tok/s. No long-prompt prefill rate has been measured, so 2,000 tok/s is an assumption, and Campaign R replaces it with a measured rate.

## Restoration and early abort

* Before each plan, the controller launches only if the plan's worst case fits before the 180 s restore budget. Otherwise it stops launching. Later authorizations stay unconsumed and the completed evidence is kept.
* The window ends at once on any of these:
  * a plan over its limit (`timeout`), or the absolute deadline closer than the plan's remaining tail after a clock discontinuity (`deadline`);
  * a failed GPU memory query during a plan (`monitor_failed`);
  * host RSS or GPU memory over its ceiling (`memory_limit`);
  * a failed step whose stderr shows an allocation failure (`allocation_failure`) or non-finite values (`numerical_failure`);
  * the engine not released between plans: port busy, or a GPU compute process or failed `nvidia-smi` query (`release_failed`);
  * any GPU compute process present when the controller starts (`gpu_not_exclusive`, nothing runs);
  * SIGTERM or SIGINT (`interrupted`).
* On any end, `qwen4-window` restores Inkling and verifies health, the ExecStart identity recorded at T0, GPU ownership and `/v1/models`. The deadman and `ExecStopPost` cover a dead controller. The record is `/var/lib/qwen4-rtx-exp/window/outage-<t0>.txt` (MET, MISSED or NOT MET), with per-plan results in `/var/lib/foxfire/runs/cr-w1-r1/campaign-result.json`.
* Manual stop at any time: `sudo /nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window close --reason manual`.

## Precondition (owner)

**Close Discord, or any other desktop application using the RTX 5090, before the window.** On 2026-12-04, Discord's GPU process held a 135 MiB context on the 5090 after each reboot. With that process present, the controller refuses to start (`gpu_not_exclusive`), so nothing runs and no authorization is consumed.

## Commands (root on esnixi; both scripts check the manifest, the repository archive and tree, the controller, the wrapper and nvidia-smi first; every authorization note records manifest, archive and controller)

```
sudo /var/lib/foxfire/stage/cr-authorize.sh "<owner name>" "COMBUSTION Campaign R"   # 10 ledger entries, one per plan; touches only the ledger
sudo /var/lib/foxfire/stage/cr-window.sh                                              # one window, 1,800 s absolute deadline
```

## Not authorized by this request

Any other plan, a second run of any plan, Campaign O or Q, Nsight Compute, the CUDA 13.5, FP4, spectre or server engines, any change to Inkling's unit, files or routing, the driver, NixOS, OmniRoute, or the page cache.
