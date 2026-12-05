# Campaign Q: owner request (nothing is authorized, nothing has run)
Campaign Q is staged and host-frozen on esnixi. Production (`inkling2-rtx.service`, main PID 2318374) was not touched, and no GPU process, authorization or window exists.
## Decision asked
Authorize four single-use plans in two maintenance windows. Each window has an absolute outage ceiling of 2,700 s, and the unchanged controller reserves 210 s for restoration.
| Window | Plan (decides) | Host plan_sha256 |
|---|---|---|
| 1 | `q-01-upstream-correctness` (token-20 divergence: UP without speculation, teacher-forced control vs UP, UPDIAG hc-off and mid-off alone) | `1dadc92917b0327ed6b1585d322e30abf939f713c719bc5d3f763f51fd4dde9d` |
| 1 | `q-02-dflash2` (no speculation, MTP and BF16 DFlash2 on the same R0D pack) | `b394d0156820843dd9cda43e07dcb1e314655edeeda6e485646703b5fadbae5e` |
| 2 | `q-03-longctx-speculation-8k` (server speculation at 8K against a fresh-server reference) | `829558e8c31487d5afc0bd99a56e09969c73fc8c9fae11d6b97bcab0db4fe2bd` |
| 2 | `q-04-multisequence-state-cache` (six sessions, reused-slot PLE leak of PR 1349) | `d33b7a0e723cc68a40f93b1008e73db7edd544fbe0ba768deb919fae269f294c` |
Worst case: window 1 needs 2,668 s of 2,700 s, window 2 needs 2,576 s. A plan that no longer fits is not started and its authorization stays unconsumed.
## Identities to check
- Archive of `12cab7a`: SHA-256 `dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66`; tree digest `c02c0fe88b3305c10267325aa76c2bdf011be84b1af6457a3ec307106fb7a4bf`.
- Host manifest `/var/lib/foxfire/stage/cq-host-frozen-plans.json`: `9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d`.
- Controller `campaign.py` `d37f3add...` (unchanged since Campaign O). Engines: A `2a4a5a79...`, UP `91d60ed1...`, UPDIAG `3c730a72...` (NAR equal to the builder's). Packs: R0 `6dd4272a...`, R0D `7782d445...` (hashed on esnixi).
- Every other identity is in `docs/OVERDRIVE_CAMPAIGN_Q_STAGED_IDENTITIES.md`. Details and plan contents are in `docs/OVERDRIVE_CAMPAIGN_Q_REQUEST.md`.
## Commands (owner only; the scripts refuse unless every identity matches)
```
/var/lib/foxfire/stage/cq-authorize.sh "<owner name>" "<note>"   # records one authorization per plan
/var/lib/foxfire/stage/cq-window.sh 1                           # window 1
/var/lib/foxfire/stage/cq-window.sh 2                           # window 2
```
Run both as root. Close Discord or any other desktop application using the GPU first; otherwise the controller stops with `gpu_not_exclusive`.
## Not asked
No root unit and no secret-masking drop-in (the plans use no profiler). The eight reserve plans (CUDA 13.5, prefill quality, KV components, Four Over Six, Nsight Compute redesign, expert end-to-end) are generated but not requested. No change to Inkling, routing, drivers, NixOS, OmniRoute, profiling permissions or page cache, and no candidate promotion.
