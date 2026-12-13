### Family B: FAIL

| # | criterion | status | detail |
|---|---|---|---|
| 1 | Corpus >= 157/185 | met | 170/185 (needs 157) |
| 2 | BF16 fidelity (E3) | unmeasured | E3 not run at this pack and KV |
| 3 | Gate v2 metrics (E2) | met | KLD 0.010798 (ref 0.01128), dNLL -0.001572 upper -1e-05 (ref 0.00105), top-1 disagreement 0.032879 (ref 0.038) |
| 4 | Reasoning retrieval (E4) | unmet | 703/720 (needs 705), McNemar p 0.1917 (needs >= 0.05) |
| 5 | New genuine critical tool regressions = 0 (raw and filtered) | unmet | raw ['toolcall-act1-027', 'toolcall-ch-015', 'toolcall-ch-016', 'toolcall-sc-018'], filtered ['toolcall-ch-015', 'toolcall-ch-016', 'toolcall-sc-018'], reproduced on repeat ['toolcall-act1-027', 'toolcall-ch-015', 'toolcall-ch-016', 'toolcall-sc-018'] |
| 6 | Cross-session contamination = 0 | met | contamination = 0 |
| 7 | Incorrect speculative rollback = 0 | met | incorrect rollbacks = 0 |
| 8 | Silent context corruption = 0 | met | corruptions = 0 |
| 9 | Held-out set | unmet | tool lower95 -4.86 pp (n 176), coding lower95 -1.07 pp (n 340), new critical ['toolcall-ch-015', 'toolcall-ch-016', 'toolcall-sc-018'] |
| 10 | Full-vocabulary scoring | met | scored 1433, missing 0, R0 vs R0 KLD 0.0 flips 0 |

Unmet: [4, 5, 9]. Unmeasured: [2].

### Family C: FAIL

| # | criterion | status | detail |
|---|---|---|---|
| 1 | Corpus >= 157/185 | met | 162/185 (needs 157) |
| 2 | BF16 fidelity (E3) | unmeasured | E3 not run at this pack and KV |
| 3 | Gate v2 metrics (E2) | met | KLD 0.010087 (ref 0.01128), dNLL -0.005445 upper -0.004038 (ref 0.00105), top-1 disagreement 0.033212 (ref 0.038) |
| 4 | Reasoning retrieval (E4) | unmet | 695/720 (needs 705), McNemar p 0.0073 (needs >= 0.05) |
| 5 | New genuine critical tool regressions = 0 (raw and filtered) | unmet | raw ['toolcall-act1-027', 'toolcall-ch-016', 'toolcall-rs-017', 'toolcall-sc-006'], filtered ['toolcall-ch-016', 'toolcall-rs-017', 'toolcall-sc-006'], reproduced on repeat ['toolcall-act1-027', 'toolcall-ch-016', 'toolcall-rs-017', 'toolcall-sc-006'] |
| 6 | Cross-session contamination = 0 | met | contamination = 0 |
| 7 | Incorrect speculative rollback = 0 | met | incorrect rollbacks = 0 |
| 8 | Silent context corruption = 0 | met | corruptions = 0 |
| 9 | Held-out set | unmet | tool lower95 -3.94 pp (n 176), coding lower95 -0.04 pp (n 340), new critical ['toolcall-ch-016', 'toolcall-rs-017', 'toolcall-sc-006'] |
| 10 | Full-vocabulary scoring | met | scored 1433, missing 0, R0 vs R0 KLD 0.0 flips 0 |

Unmet: [4, 5, 9]. Unmeasured: [2].

### Family A: FAIL

| # | criterion | status | detail |
|---|---|---|---|
| 1 | Corpus >= 157/185 | unmet | 156/185 (needs 157) |
| 2 | BF16 fidelity (E3) | met | KLD 0.072744 (ref 0.084618), dKLD upper -0.010537, top-1 93.5269% |
| 3 | Gate v2 metrics (E2) | met | KLD 0.008121 (ref 0.01128), dNLL -0.001863 upper -0.00045 (ref 0.00105), top-1 disagreement 0.031069 (ref 0.038) |
| 4 | Reasoning retrieval (E4) | unmet | 700/720 (needs 705), McNemar p 0.0669 (needs >= 0.05) |
| 5 | New genuine critical tool regressions = 0 (raw and filtered) | unmet | raw ['toolcall-act1-027', 'toolcall-sc-006'], filtered ['toolcall-sc-006'], reproduced on repeat ['toolcall-act1-027', 'toolcall-sc-006'] |
| 6 | Cross-session contamination = 0 | met | contamination = 0 |
| 7 | Incorrect speculative rollback = 0 | met | incorrect rollbacks = 0 |
| 8 | Silent context corruption = 0 | met | corruptions = 0 |
| 9 | Held-out set | unmet | tool lower95 -1.72 pp (n 176), coding lower95 0.38 pp (n 340), new critical ['toolcall-sc-006'] |
| 10 | Full-vocabulary scoring | met | scored 1433, missing 0, R0 vs R0 KLD 0.0 flips 0 |

Unmet: [1, 4, 5, 9]. Unmeasured: none.

