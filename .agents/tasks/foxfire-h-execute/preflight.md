# Campaign H launch step 1: live pre-flight (read-only), 2026-12-06 ~09:18Z, esnixi
Authorization: .agents/tasks/foxfire-h-execute/authorization.md. Nothing was changed, armed, recorded or stopped.

## Identities re-hashed on the host (all match)
| Item | SHA-256 |
|---|---|
| Host manifest ch-host-frozen-plans.json | 1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a |
| Archive (.foxfire-archive-sha256 of /var/lib/foxfire/repo) | eb17a1be560ab15ad83dbfe32249aec36a9aadc8467181bb8870a3c36552640d |
| Installed tree digest (ch-authorize.sh recipe) | 1f5b49e40c1219bc0547254338c60190928da6413c5cfa3b276284edd67e3055 |
| ch-authorize.sh | 2fc4f96662ae6f628dd0d756250aaf629184cd75675beba45bced3aca87f2143 |
| ch-window.sh | a30264304c67dd99537f9b456b4e983065080bb5a1f7bc08165326e0400f7a38 |
| Engine UPGL bin/basalt (/nix/store/zaykqkfp...-0.6.2) | 19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca |
| Controller tools/wildfire/campaign.py | d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 |
| Wrapper qwen4-campaign.sh | df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791 |
| Restoration verifier foxfire-restoration-verify.sh | 6af6d3638cd87fcc6773d48f7dcab6c8df1cf5ef97a826cd21e9618c3d0de744 |
| window_evidence.py | 374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9 |
| Host ledger docs/QUANTIZATION_EXECUTION_LEDGER.md (execution authority) | e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703 |

## Eight plans in the host manifest (order, ids, hashes)
1 h-01-instrumentation-validation-v1 e272c773018bf22aacfbb4fa7bdb0a5b46928b624d13c54d9d9fdac5a25428d4
2 h-02-dflash2-natural-gate-v1 5236eef5fb10babaf1fa7bd51d78d0d3a2085dfbf624be337698738b9fe4d14c
3 h-03-first-draft-capture-v1 7df12246b7f245b31b86492bc9d5f19edee0f484414862ccccc6e2f5e59b4426
4 h-04-concurrency-s0-v1 5ddeb09ede913573424f4a7c17a6298afa667ee01fe4a67afb1c169c83a07040
5 h-05-concurrency-mtp2-v1 8228ecd7bd126de42f16d7caf8f5b14275a02d146ad4f314620edf823105f103
6 h-06-mtp-8k-corrected-v1 eec1eb0f9ff84c37bf7a75688619b919c16c720b7c6d88becb5a07ec2b8a4c38
7 h-07-mtp-128k-corrected-v1 ecc311cf6440c4da17310a377e00f56e2d0383d1938d5865e51f9f3891cb285a
8 h-08-level6-confirmation-v1 8d567ab7728b8d3d0ece66b0c4a92f7a7d7ee5b820ef6479d10b65b9b59ba698
Order, ids and hashes equal section 3/4 of docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md (73bb81c). Manifest budgets: plan admissions sum 10,814 s (plan_s 9,470 + per-plan overhead as frozen), reserve 210 s, start margin 30 s, worst case 11,054 s, cap 11,200 s, slack 146 s, exceeds_cap false, expected 4,514 s; one window, run_root /var/lib/foxfire/runs/ch-w1-r1.

## Production, lease, arming
- inkling2-rtx.service: active/running, MainPID 498992 (unchanged), NRestarts 0, since 2026-12-05 18:24:10 PST; ExecStart identity d1d79869788401f4 (recomputed with the verifier's formula); GET /health 200; /v1/models 200, model inkling-2-mini loaded, n_ctx 262144.
- GPU: RTX 5090, 19,502 MiB used of 32,607; one compute app (PID 499495, production basalt, 18,488 MiB).
- GPU lease /run/arcane-gpu/5090.lock: held by PID 498992 (lslocks FLOCK WRITE), as production requires.
- Armed window: no ch-arm-record-w1.json, no stage ch-arm*, no window/verifier/controller process. No window is armed. (The only failed foxfire unit is the historical foxfire-dropintest-2.service, unrelated.)

Result: PASS. Launch checks beyond this step (verifier arm, authorizations, window) not started.
