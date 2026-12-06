# Campaign H preflight: ledger reconciliation (directive section 1)

Status: single-use integrity ESTABLISHED. Verdict: **DIVERGED, not a prefix in either direction; no merge performed; histories preserved; nothing in the staged tree/manifest changed.**

## Immutable copies (taken 20261206T073053Z, read-only 0444)
| Copy | Path | SHA-256 | Bytes | Entries |
|---|---|---|---|---|
| local (repo @ 005b8f9) | .agents/tasks/foxfire-h-preflight/ledger-copies/local-20261206T073053Z.md | a1263ee2debddfef44e80540ef924948203acb9e94fa1d2480a436869c6d741c | 551038 | 117 |
| host live ledger | .agents/tasks/foxfire-h-preflight/ledger-copies/host-20261206T073053Z.md (pulled from host) | e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703 | 743621 | 153 |
| host pre-Campaign-G copy | .agents/tasks/foxfire-h-preflight/ledger-copies/host-pre-cg.md | 98c6c2688e3be236bf32c7a9d6f88cee17aa8b869297a0896d43dcbb0dc00d39 | 542496 | 113 |

Host immutable copy: esnixi:/var/lib/foxfire/ledger-host-immutable-20261206T073053Z.md (0444, same sha256 e8e88e0f...). Host live ledger /var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md was not modified (sha256 unchanged).
Entry count note: counting `## Entry` blocks the local ledger has 117, not the 116 previously reported (the 117th is the Stage E "Campaign H prepared" run entry, 2026-12-06T06:41:26Z).

## Prefix tests (exact bytes)
- local is prefix of host: **False**. Host is prefix of local: **False**.
- The pre-Campaign-G host copy (113 entries) is a byte prefix of BOTH ledgers. It is the common ancestor.
- Entry-wise: first 115 entries (indices 0..114, through 2026-12-05T23:13:56Z "FOXFIRE Phase 2") are identical. Last common entry: `## Entry 2026-12-05T23:13:56Z (run)`.
- Because neither is a prefix, the "carry host history back by append" path is not applicable as a pure append. The ledger.py API has no merge function, only append_run/record_authorization/consume; none was used.

## Divergent records
Local only (2, both CPU-only `run` entries, no authorization/consumption):
- 115: 2026-12-06T01:02:05Z run, Campaign G host-frozen authorization request (CPU docs)
- 116: 2026-12-06T06:41:26Z run, Stage E: Campaign H prepared, host-frozen

Host only (38): 
- 115..126: 12 Campaign G authorizations at 2026-12-06T01:18:39Z (g-01, gl-a-decode-s0, g-02, gl-a-decode-mtp, gl-r-retrieval, gl-b-arrival-s0, gl-b-arrival-mtp, gl-c-f06-s0, gl-c-f06-mtp, gl-t-trace, gl-m8k-mtp, gl-m128k-mtp), owner note records the single-window re-freeze (9 plan hashes changed via run_root unification cg-w1-r1; manifest 453fdd56..., archive 6d70cd718770..., controller d37f3add...).
- 127..128: authorizations for gpu:f-03-dflash2-bf16-v1 and gpu:f-04-dflash2-nvfp4-v1 (2026-12-06T01:25:22Z), never consumed.
- 129..152: 12 consumptions (one per G authorization, 01:39:36Z to 02:21:54Z) interleaved with 12 run records (last run 02:24:05Z).

## Single-use checks (run on both ledgers, parsed with tools/quantize/ledger.py read_entries)
| Check | Local | Host |
|---|---|---|
| authorizations / unique auth_ids | 35 / 35 | 49 / 49 (no duplicate ids) |
| consumptions / unique | 33 / 33 | 45 / 45 (no authorization consumed twice) |
| consumption without authorization | 0 | 0 |
| consumption step/plan_sha256 mismatching its authorization | 0 | 0 |
| Campaign G authorizations (12) | absent | all 12 consumed exactly once |
| outstanding (unconsumed) | 2 | 4 |

Outstanding on host: gpu:q-03-longctx-speculation-8k (aa1a64b5..., plan 829558e8...), gpu:q-04-multisequence-state-cache (d70391e4..., plan d33b7a0e...) (both old, shared with local), gpu:f-03-dflash2-bf16-v1 (08d6d5f8..., plan dc6d5766...), gpu:f-04-dflash2-nvfp4-v1 (a11c45d0..., plan b5b9a66f...) (Campaign F held plans, which the owner keeps unauthorized; they stay outstanding and are not part of Campaign H).
Also: gpu:fl-01-load-greedy has two authorizations with different plan hashes in both ledgers (identical history, both consumed); not a conflict.

Campaign G re-freeze: all 12 G authorizations were recorded at 01:18:39Z against the re-frozen hashes; no authorization exists for any pre-re-freeze G hash, so no stale-hash authorization is outstanding. All 12 were consumed once; `require_scoped_authorization` on the host ledger for gl-m128k-mtp-v1 with its recorded plan hash raises AuthorizationRequiredError (no unconsumed authorization), and `consumed` matching is by auth_id, which is unique.

## Campaign H
- No ledger entry (either ledger) has a step beginning `gpu:h-` or a plan_sha256 equal to any of the eight Campaign H plan hashes (CPU manifest a73534fb... and the host-frozen hashes in the authorization request): intersection is empty. `require_authorization('gpu:h-01-instrumentation-validation-v1')` raises AuthorizationRequiredError on both.
- No Campaign G authorization is reusable for H: different step names, experiment ids and plan hashes, and every G authorization is consumed.
- The only mentions of "Campaign H" are the local run entry 116 (CPU, informational).

## Decision
- The live execution authority is the **host ledger** (the controller consumes there; it is a superset of the common history plus all G records). It stays byte-identical, and the install script's "carry host ledger forward" rule keeps it so on restage/installation.
- The two local-only entries are CPU run narratives with no authorization effect; the 38 host-only entries are fully enumerated above and preserved in the copies. Neither ledger was altered, so the committed archive, tree digest, and manifest are unchanged. Campaign H authorizations must be recorded in the host ledger (single-use is enforced there); recording them locally only would not be consulted by the host controller.
- Not done (deliberately): appending host entries into the local ledger. That would be a bulk copy of 38 records under new timestamps and would change the archive/manifest identities; the exact copy with sha256 is preserved instead.
