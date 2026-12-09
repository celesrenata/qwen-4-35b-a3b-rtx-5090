# Campaign Q v2: owner request (nothing is authorized, nothing has run)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
Campaign Q v2 is staged and host-frozen on esnixi. It replaces the plans that failed in `cq-w1-r1` on generator defects (`docs/OVERDRIVE_CAMPAIGN_Q_W1_RESULTS.md`). Production (`inkling2-rtx.service`, MainPID 8324) was not touched, and no GPU process, authorization or window exists for v2. The old q-03/q-04 authorizations (`aa1a64b5`, `d70391e4`) bind the v1 hashes and match no v2 plan; do not use them.
## Decision asked
Authorize four single-use plans in two maintenance windows. Each window has an absolute outage ceiling of 2,700 s, and the unchanged controller reserves 210 s for restoration.
| Window | Plan (decides) | Host plan_sha256 |
|---|---|---|
| 1 | `q-01-upstream-correctness-v2` (token-20 divergence: no-speculation reference, teacher-forced control vs upstream, UPDIAG hc-off and mid-off alone) | `a09f65a1a4edfe5a76fb84b48df556e6fc41851280f469e0771bad5a513a3e96` |
| 1 | `q-02-dflash2-v2` (no speculation, MTP and BF16 DFlash2 on the same R0D pack) | `1f511599d77b669a89860c098c612b2d3a6471d73b666f5dbaa5dbf6dda21a8a` |
| 2 | `q-03-longctx-speculation-8k-v2` (server speculation at 8K against a fresh-server reference) | `aad33b371ab13c82b7f0b95f6390134511c04b2840d6ab7906e68302cc0f4325` |
| 2 | `q-04-multisequence-state-cache-v2` (six sessions, reused-slot PLE leak of PR 1349) | `fdb0236fa29b5c96dbae37968d25bc74fd9d84181d25d1d6ea2b109258e45394` |
Worst case: window 1 needs 2,668 s of 2,700 s, window 2 needs 2,576 s. A plan that no longer fits is not started and its authorization stays unconsumed. Reserve plans stay unrequested.
## What changed from v1
No-speculation arms of q-01/q-02 now use the engine's serve protocol (generate mode refuses `--spec < 2`); server cells use `--max-running` instead of the nonexistent `--batch`; the teacher-forced driver keeps stdin open until `DONE` and the plans require non-empty output; rehearsal stubs reject unknown flags. A CPU-only conformance gate checked all 69 engine and server commands against the option tables: 0 errors. Two open items need a GPU to settle: the q-01/q-02 no-speculation ids come from the serve protocol, and the verify width of `ppl_t=4` windows on a no-speculation server is unverified.
## Identities to check
- Archive of commit `5a8d0d6`: SHA-256 `9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b`; tree digest `0b990310198231d0f6a9b99ee9dd2287e4a243795062cf278b2e5c6d536370c2`.
- Host manifest `/var/lib/foxfire/stage/cq2-host-frozen-plans.json`: `ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6`.
- Stage scripts: `cq2-authorize.sh` `0505bbae693114b34c8d0ca904ecef2a606f155af617e40d24d3bffe5d82fd95`, `cq2-window.sh` `54ea46eb7255ef7bbf2bf31d90aa5cdaa670650670a8e948ded94a4f29f79672`.
- Unchanged: controller `campaign.py` `d37f3add...`; engines A `2a4a5a79...`, UP `91d60ed1...`, UPDIAG `3c730a72...`; packs R0 `6dd4272a...`, R0D `7782d445...`.
- Run roots: `/var/lib/foxfire/runs/cq2-w1-r1`, `/var/lib/foxfire/runs/cq2-w2-r1` (no collision with `cq-w1-r1`).
- Validation: only missing-authorization failures. Every other identity is in `docs/OVERDRIVE_CAMPAIGN_Q_STAGED_IDENTITIES.md`; plan contents are in `docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md`.
## Commands (owner only; the scripts refuse unless every identity matches)
```
/var/lib/foxfire/stage/cq2-authorize.sh "<owner name>" "<note>"   # records one authorization per plan
/var/lib/foxfire/stage/cq2-window.sh 1                            # window 1
/var/lib/foxfire/stage/cq2-window.sh 2                            # window 2
```
Run as root. Close Discord or any other desktop application using the GPU first; otherwise the controller stops with `gpu_not_exclusive`.
## Not asked
No root unit and no secret-masking drop-in. No change to Inkling, routing, drivers, NixOS, OmniRoute, profiling permissions or page cache, and no candidate promotion.
