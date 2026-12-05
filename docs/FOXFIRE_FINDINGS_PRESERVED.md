# FOXFIRE findings preserved from Campaign F (not re-measured, not overwritten)

Source: `docs/FIREBREAK_CAMPAIGN_F_RESULTS.md` (evidence commit `f945ad3`), UP engine, server mode, per-request `[server] sN done ... t/s` lines. Campaign G plans (`docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md`)
extend these numbers; none of them replaces one. The machine-readable copy is `preserved_findings` in `results/wildfire/gridlock/gridlock-cells.json` (`tools/wildfire/gen_gridlock_cells.py`).

## MTP speculation, 32K novel coding

| Arm | Novel classes, aggregate tok/s | Copy-heavy `repo_copy` tok/s |
|---|---:|---:|
| No speculation | 292.0 | 296.0 |
| MTP depth 2 | **456.5** (1.56x) | 674.0 |
| MTP depth 8 | 450.3 (1.54x) | **810.2** |

Depth 2 is the **current reference for novel coding workloads, not a universal optimum**: it is 1.4 % faster than depth 8 on novel text and 17 % slower on copy-heavy text (674.0 vs 810.2). The corrected 8K and 128K plans
(`GL-M8K`, `GL-M128K`) extend the cost model; they do not change this table. 8K and 128K MTP were never measured in Campaign F (items exceeded the context by 1 and 7 tokens); only their no-speculation rows exist (293.2 and 290.1 tok/s).

## Six agents (F-06, 16K context, six slots, 240 s measured)

Aggregate 65.4 (no speculation), 110.1 (MTP 2) and 114.1 tok/s (MTP 4); Jain fairness at least 0.9993; 92 % of verify windows wider than 1 for MTP; inter-token time 72 ms at p50 with speculation off;
no isolation or cache error. This is the blocker GRIDLOCK investigates. The unproven part, whether six sequences share one target invocation per round, is in `docs/FOXFIRE_UPSTREAM_BATCHING_AUDIT.md` rows 5, 7, 8 and 9.

## Fidelity

- Greedy output is identical with the GDN mid-layer (`k_mid`) on and off (64 tokens, same hash); 1,140 `mkmid_a3b::k_mid` launches when on, none when off; decode 264.1 vs 248.3 tok/s under nsys.
- Teacher-forced scoring at verify widths 1, 4 and 8 on UP is bit-identical (max |dNLL| 0). Verify cost: 3.1 ms at width 1, 4.3 ms at width 4, 6.2 ms at width 8 (Campaign Q).
- The token-20 divergence of Campaign Q is a near-tie, not corruption.

## Task quality

12 of 12 runnable tasks passed in every arm (no speculation, MTP 2, MTP 2 with native NVFP4 KV), plus two invalid harness cases (`rt-32k-d25`, `rt-32k-d75`: 64.8K-token prompts mislabelled 32K, over the 40,960 context).
**There is no 14/14 result and no production-parity claim.** One run per arm; a one-task difference is not a finding. The corrected retrieval tasks (`rt-*-v2`, 8,113 to 32,684 tokens) are the plan `GL-R`; its result will be reported separately and never merged into the 12/12 sample.

## DFlash2 loader and dispatch (BF16)

Campaign F window 1, F-01 BF16 arm, from the engine log (`home/.cache/basalt/*/engine.log`): `dflash2: weights requested=bf16 loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0`, then
`dflash2: dispatch big=bf16 small=bf16 selector=bf16` at the first draft call. The loader and the runtime drafter dispatch work in server mode. The DFlash2 verdict stays **inconclusive**: no real auxiliary
features, proposals reaching the verifier, or NVFP4 arm were established. The two harness defects (repr check reading stdout, `--no-capture` without `--no-pool`) are repaired and certified by `preflight.py`;
the BF16 evidence in `results/campaign-f` still passes the repaired `serve-check`. Campaign F window 2 (DFlash2 performance gates) was never authorized and stays held.

## Memory model (unchanged)

NVFP4 KV: 73,575,424 B fixed plus 7,310 B per position (main) and 705 B per position (draft); card peaks 22.1 to 22.6 GiB; experts fully resident (10,240 slots) in every Campaign F run.
