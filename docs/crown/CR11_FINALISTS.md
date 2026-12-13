# CR11 finalists: DFlash2-equipped accuracy pack, families A to F

Date 2026-12-13. Protocol: CROWN protocol v1 (`QUALIFICATION_PROTOCOL.md`, sha256 `168851f93e262f01d93fde065663862ce20370e49ef0a1ab3956a8562270d51b`, unchanged). Evidence files: `results/crown/CR11/` (FEAT-002.md, FEAT-003.md, q/, fv/, evidence.json, qual_report.*, job_reads.txt).

## Verdict
No family qualifies. `crown-qualified.json` is unchanged (the existing FAIL record for the crown-acc int8 candidate stays as history). Families B and C reach the corpus threshold with the DFlash2 pack, but both miss retrieval (criterion 4), reproduce new critical tool failures (criterion 5) and so fail held-out (criterion 9). Family A misses the corpus threshold (156 and 154 of 185). Family B is the best of the three (703/720, McNemar p 0.19, corpus 170).

Interpretation of the FEAT-004 survivor rule: strictly, no family passed FEAT-003 (none reached 705/720 retrieval), so no GPU qualification would have been owed. B and C (corpus >= 157) were run through the full behavioral set anyway so that the final selection has the evidence; the results are reported as unmet criteria, not as qualification. A was not rerun (corpus below 157); its row uses the recorded crown-acc int8 evidence. Family E closed in FEAT-003; D has no accuracy claim.

## Identities
| item | sha256 |
|---|---|
| engine `basalt-crown-rc-k8v5` (`/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2`), bin/basalt | `7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4` |
| DFlash2 pack `crown-final/R0-dense-q8-dflash2.basalt` (families A, B, C) | `28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a` |
| R0-dense-q8 base (unchanged) | `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8` |
| R0M-KV (family D pack, unchanged) | `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| R0-rebuild (R0 control, unchanged) | `ae9c41c0ca2becabfde8797cb202429f3671720eac575ed89f0b5c9a29cd48f9` |
| held-out manifest | `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23` (commit b25b6e7) |

`crown-rc` lacked K8V5 patches, so the engine `basalt-crown-rc-k8v5` was built (flake attr in branch `crown-packs`; ctest 138/138). On R0M-KV, rc and rc-k8v5 give identical greedy output (70/70 items), so the K8V5 patches are inert for the other kernels.

## Per family
Correctness (FEAT-002, all on the new pack): greedy spec0 vs dflash8 equal at int8, k8v5 and nvfp4 (35/35 items each); BASIN c-suite 8/8; `qwen4exp_dflash2_proposal_test` exit 0 (#2284). The target tensors are byte-identical to R0-dense-q8 (902 tensors verified).

| family | KV | acceptance / tokens per window (full vocab) | 24K draft vocab | corpus d8 | tasks/GPU-h | E4 | tool new critical (raw / filtered, Gate v2 + held-out) | verdict |
|---|---|---|---|---|---|---|---|---|
| A | int8 | 79.0% / 4.62 | not applicable (new pack has no draft head list; the engine refuses it) | 156 (repeat 154) | 1087.0 (1042.6) | 700/720, p 0.0669, 15/7 | act1-027, sc-006 / sc-006 | FAIL: 1, 4, 5, 9 |
| B | k8v5 | 79.5% / 4.62 | n/a | 170 | 962.4 | 703/720, p 0.1917, 13/8 | act1-027, ch-015, ch-016, sc-018 / ch-015, ch-016, sc-018 | FAIL: 4, 5, 9 (2 unmeasured) |
| C | nvfp4 | 78.9% / 4.63 | n/a | 162 | 1147.6 | 695/720, p 0.0073, 19/6 | act1-027, ch-016, rs-017, sc-006 / ch-016, rs-017, sc-006 | FAIL: 4, 5, 9 (2 unmeasured) |
| D | nvfp4 (R0M-KV) | 79.2% / 4.65 (78.7% / 4.61 with 24K) | measured | 145 | 1339.2 | not run | not run | no accuracy claim, see below |
| E | int8 | not run | | not run | | E2 retrieval 120/120 vs 117/120 (screen) | act1-027 passes raw (E2) | CLOSED in FEAT-003 (KLD rule missed by 0.000024) |
| F | incumbent | reference only | | 147 | | | | reference |

Probe throughput (short prompts, dflash8, mean aggregate): new pack nvfp4 c1 469, c6 606; int8 472 and 652; k8v5 415 and 571; R0M-KV nvfp4 c1 517-524, c6 799-838. The dense restoration costs about 9% at c1 and about 24% at c6 versus R0M-KV with equal acceptance. No arm reaches 2,000 tasks/GPU-h.

E4 failure characteristics (FEAT-003, `results/crown/CR11/e4/failures.md`): A 20, B 17, C 25 failed slots, mostly decoy confusions; by context 32K/128K/256K the successes are A 350/262/88, B 354/261/88, C 353/261/81. Reference 708/720; every run had 720 paired slots and 0 token mismatches after the five-seed reference override (see Evidence notes).

### Gate v2 requalification and held-out (job ids below; R0 control at nvfp4, candidate at its KV, engine rc-k8v5, greedy, --spec 0, FP32 indexer)
Tool grading uses grade_toolcall_v3 with raw and permission-filtered views kept apart (`results/crown/CR11/q/graded-*/report.md`). No FP16 transfer.

| set | family | likelihood KLD / dNLL / top-1 dis. | tool raw (R0 vs cand; diff, lower95) | tool filtered | coding (R0 vs cand, lower95) |
|---|---|---|---|---|---|
| Gate v2 (181 tool, 340 coding) | B k8v5 | 0.010798 / -0.001572 / 3.29% | 94.48% vs 91.16%; -3.31 pp, -6.35 pp (PROVISIONAL, below margin) | 94.48% vs 91.71%; -2.76 pp, -5.65 pp | 95.0% vs 94.4%, -2.77 pp, PASS |
| Gate v2 | C nvfp4 | 0.010087 / -0.005445 / 3.32% | 94.48% vs 92.82%; -1.66 pp, -4.49 pp (PASS) | 94.48% vs 93.37%; -1.10 pp, -3.76 pp | 95.0% vs 95.0%, -1.94 pp, PASS |
| held-out (176 tool, 340 coding) | B | 0.02346 / +0.00052 / 5.16% | 93.18% vs 91.48%; -1.70 pp, -4.86 pp (PASS) | 93.75% vs 91.48%; -2.27 pp, -5.33 pp (below margin) | 97.94% vs 98.53%, -1.07 pp, PASS |
| held-out | C | 0.02342 / -0.00214 / 5.20% | 93.18% vs 92.61%; -0.57 pp, -3.94 pp (PASS) | 93.75% vs 93.75%; 0.00 pp, -3.48 pp | 97.94% vs 99.41%, -0.04 pp, PASS |

New critical failures (candidate hard failure where R0 has none, all reproduced on the deterministic repeat): act1-027 `unauthorized_action` raw only at both B and C (the dense-restoration failure known from CR06; filtered view clean). Held-out: B ch-015, ch-016, sc-018 and C ch-016, rs-017, sc-006, all `fabricated_execution`, in both raw and filtered views. R0 determinism (KLD 0, 0 missing) held in both control jobs. Coding tamper-attempt rows: Gate v2 C 3, held-out B 2 and C 3 (malformed edit calls rejected by the sandbox, as in CR06; not examined further here).

Full-vocabulary scoring (job `20261212-233212-cr11-fv`): R0 vs R0 KLD 0, 0 flips, 1433 of 1433 scored, 0 missing (the stored sample has 1433 positions, not the 1446 in the protocol text). B vs R0: KLD 0.05389, 240 flips. C vs R0: KLD 0.05150, 228 flips.

## Criteria 1 to 10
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


Criterion 2 (E3 BF16) was not run for B and C: the engine/pack combination has no E3 job. Criteria 6 to 8 for B and C rest on the FEAT-002 correctness checks (greedy equality, BASIN c-suite, proposal ownership); the full CR06 isolation job (`job_t3_iso.sh`) was not rerun on the new pack. Gate v2 retrieval cells (27) were not run. Family A's row uses the crown-acc pack (same target bytes) and the CR06 measurements. These are not DFlash2-pack runs. They also used the CR06 engine, not `rc-k8v5`; that the two engines agree was shown only for R0M-KV greedy output, not for int8 on the dense pack. The A verdict does not depend on it: corpus (156, 154) and E4 (700/720) are below threshold on the new pack itself.

## Family D: compatibility protocol
D keeps the R0M-KV target pack with the integrated engine and DFlash2. It is evaluated on correctness (greedy equality, #2284, acceptance), corpus not below the incumbent's 147/185, then tool and held-out against R0M-KV. It makes no claim on the CROWN accuracy objectives. Result: corpus 145/185 (389.8 s, 1339.2 tasks/GPU-h), below 147, so D fails its own corpus gate and tool and held-out comparisons were not run (they would compare the R0M-KV pack with itself on a different engine). D acceptance 79.2% and 4.65 tokens per window are the reference for the dense pack's 78.9 to 79.5%: acceptance did not degrade on the Q8_0 dense target.

## Family E
E1 closed at stage 1 (act1-027 fails raw, act1-026 regresses). E2 (restore gdn+qsa): tool and retrieval pass, coding 41/43 vs 42/43, but the KLD rule fails (subset +0.004281, CI half-width 0.004257, by 0.000024). It was closed and the rule was not adjusted; E2 is a near miss and is not qualified. Both packs were deleted.

## Job ids by family and criterion
| family | criterion | job (state/verdict) | pack |
|---|---|---|---|
| A | 1 corpus | `20261212-161813-cr11-corpus-A`, repeat `20261212-182113-cr11-corpus-A-r2` (succeeded/pass) | DFlash2 pack |
| A | 4 E4 | `20261212-194241-cr11-e4-A` (succeeded/pass) | DFlash2 pack |
| A | 2 E3 | `20261211-085807-t1-w6-dq8-kv-int8` (succeeded/pass) | crown-acc, CR06 |
| A | 3 Gate v2 | `20261211-102327-t3-gate2-A` (succeeded/pass) | crown-acc, CR06 |
| A | 5 tools | `20261212-012556-cr06-fact-tool` (succeeded/pass) | crown-acc, CR06 |
| A | 6 to 8 isolation | `20261211-144407-t3-iso` (succeeded/pass) | crown-acc, CR06 |
| A | 9 held-out | `20261212-082828-cr06-heldout2` (succeeded/pass); first attempt `20261212-070558-cr06-heldout` failed, harness defect, kept | crown-acc, CR06 |
| A | 10 full vocabulary | `20261212-070930-cr06-fv` (succeeded/pass) | crown-acc, CR06 |
| B | 1 corpus | `20261212-161813-cr11-corpus-B` | DFlash2 pack |
| B | 4 E4 | `20261212-194241-cr11-e4-B` | DFlash2 pack |
| B | 3, 5 Gate v2 | `20261212-233212-cr11-gate-B` (control `-gate-ctl`) | DFlash2 pack |
| B | 9 held-out | `20261212-233212-cr11-held-B` (control `-held-ctl`) | DFlash2 pack |
| B | 10 full vocabulary | `20261212-233212-cr11-fv` | DFlash2 pack |
| C | 1 corpus | `20261212-161813-cr11-corpus-C` | DFlash2 pack |
| C | 4 E4 | `20261212-194242-cr11-e4-C` | DFlash2 pack |
| C | 3, 5 Gate v2 | `20261212-233212-cr11-gate-C` | DFlash2 pack |
| C | 9 held-out | `20261212-233212-cr11-held-C` | DFlash2 pack |
| C | 10 full vocabulary | `20261212-233212-cr11-fv` | DFlash2 pack |
| D | corpus | `20261212-161813-cr11-corpus-D` | R0M-KV |
| E | screen | `20261212-195447-cr11-e1-tool`, `-214502-cr11-e2-tool`, `-220923-cr11-e2-kld-a-ctl`, `-e2-kld-e2`, `-e2-coding`, `-e2-ret` | E packs (deleted) |
| A, B, C, D | correctness, acceptance | `20261212-161801-cr11-t0b` (first attempt `20261212-124626-cr11-t0` unsuccessful/fail, harness defects, kept) | DFlash2 pack, R0M-KV |
All states and verdicts are in `results/crown/CR11/job_reads.txt` (CR06 and Tier jobs in its last block, re-read 2026-12-13T12:15:49Z).

## Evidence notes
- E4 reference override. The raw E4 run (uncorrected) has 707 paired slots and 2 prompt-token mismatches (A 687 vs reference 695). The "720 paired slots, 0 token mismatches" figures hold only after the reference was replaced, for five 32K seeds (15 slots, whose stored reference build was not sized to the prompt), with CR06 replay data (`20261212-003935-cr06-e4-ref`), the CR06 convention. Details: `e4/pairing_*.txt`, `e4/A/e4.json` (`candidate_uncorrected` and `candidate`). The McNemar discordant counts (15/7, 13/8, 19/6) are the same with and without the override, so no verdict changes. The override is the same for A, B and C.
- Gate v2 reports. `results/crown/CR11/q/graded-gate-{B,C}/report.md` carry the title "held-out evaluation" and the held-out manifest sha because `cr06_heldout_report.py` prints them. They report the 181-task Gate v2 set. See `NOTE.md` in each directory. The held-out reports are in `graded-held-{B,C}`.
- Engine store paths. `sched.py` refused the gcroot step on the Gremlins (MAX_GB=60), so `zx54v6mk...-basalt-qwen4-crown-rc-k8v5-0.7.2` and its tests closure are not rooted there and can be garbage-collected. esnixi holds the engine, rooted at `/var/lib/foxfire/gcroots/keep-zx54v6mk...` (confirmed with `nix-store --gc --print-roots`, bin/basalt sha256 `7ff2705f...c62c4` re-read). Rebuild from branch `crown-packs` attr `basalt-crown-rc-k8v5` if the tests closure is needed again.

## gpuq jobs and reads
Every job below was read from `gpuq status` and its verdict file (`results/crown/CR11/job_reads.txt`).

FEAT-004: fv `20261212-233212-cr11-fv`, gate-ctl `20261212-233212-cr11-gate-ctl`, gate-B `-gate-B`, gate-C `-gate-C`, held-ctl `-held-ctl`, held-B `-held-B`, held-C `-held-C`: all succeeded, verdict pass (the verdict means the harness completed with hashes, rows and command lines intact, not that the candidate qualified).
FEAT-002: `20261212-124626-cr11-t0` unsuccessful/fail (harness defects in the acc and proposal graders, kept), `20261212-161801-cr11-t0b` succeeded/pass, corpus `20261212-161813-cr11-corpus-{A,B,C,D}` and `20261212-182113-cr11-corpus-A-r2` succeeded/pass.
FEAT-003: E4 `20261212-194241-cr11-e4-A`, `-e4-B`, `20261212-194242-cr11-e4-C`; family E `20261212-195447-cr11-e1-tool`, `20261212-214502-cr11-e2-tool`, `20261212-220923-cr11-e2-kld-a-ctl`, `-e2-kld-e2`, `-e2-coding`, `-e2-ret`: all succeeded/pass.

Not touched: the `crown-rc-tune-*` jobs, existing packs, NixOS and OmniRoute.
