# CR-06 qualification repair and verdict (2026-12-12)

Protocol: `docs/crown/QUALIFICATION_PROTOCOL.md` (frozen at commit 2253e91, sha256 `168851f93e262f01d93fde065663862ce20370e49ef0a1ab3956a8562270d51b`, checked unchanged). Amendment III: no criterion was weakened and no label was changed. Machine-readable copy: `docs/crown/crown-qualified.json`. Every gpuq job id below has its state and verdict in `results/crown/CR06/job_reads.txt`. History of the earlier Tier 1 to 3 run stays in `CR02_PRECISION.md`.

## Verdict: FAIL under CROWN protocol v1

Criteria 4 and 5 are not met. Two further items (the Gate v2 retrieval cells) are unmeasured, which alone would make the result PROVISIONAL. Gate v1 and Gate v2 verdicts stay FAIL. `qualified` is false. This profile is the best candidate, not a qualified configuration, and no deployment follows from this document.

Verdict rules applied (task plan, from protocol section 8): PASS only if criteria 1 to 9 hold and 10 is measured; an unmeasured or underpowered criterion gives PROVISIONAL; criterion 4 (at least 705/720 and p at least 0.05) or criterion 5 (0 new genuine critical failures, reproduced) unmet gives FAIL.

## Finalist identity
- Pack `R0-dense-q8.basalt`, sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8` (re-read on esnixi on 2026-12-12).
- Engine `basalt-crown-acc` 0.7.2, `bin/basalt` sha256 `b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1` (re-read on esnixi).
- `--kv int8`, FP32 indexer. Dense projections (gdn, qsa, shared expert) Q8_0, HC8, PLE and head Q8_0, routed experts calibrated NVFP4. No engine or flake code changed in CR-06; every repair was in `tools/crown` harness code.

## Criteria table (finalist: profile A, int8 KV)
"Replaces" names the earlier figure in `CR02_PRECISION.md` section 5.

| # | Criterion | Value | Result | Estimator | Job | Replaces |
|---|---|---|---|---|---|---|
| 1 | Corpus at least 157/185 | 158/185 (toolcall 121/145, needle 9/10, codeedit 28/30); 456.7 s, 1,245.5 tasks/GPU-hour | met | C | 20261211-161905-t2-a01-dq8-int8 | none (read again, unchanged) |
| 2 | E3 vs BF16 | KLD 0.072744 (ref 0.084618), dKLD CI95 [-0.013224, -0.010537], top-1 93.53% (ref 92.98%) | met | E3 | 20261211-085807-t1-w6-dq8-kv-int8 | none. The 378-conversation remainder is not held out. |
| 3 | Gate v2 E2 | KLD 0.008121, dNLL -0.001863, top-1 disagreement 3.107% (R0M-KV 0.01128, +0.00105, 3.80%) | met | E2 | 20261211-102327-t3-gate2-A | none |
| 4 | Reasoning retrieval FP32-level | **700/720**, needs 705. One-sided McNemar p 0.0669 (condition b holds). 720/720 slots paired, 0 prompt-token mismatches | **not met** (4a) | E4 | replay 20261212-003935-cr06-e4-ref (reference override for 5 seeds), candidate rows from 20261211-144407-t3-e4 | 700/720 with 13 unpaired slots, 2 prompt-token mismatches, 707 pairs, same p |
| 5 | 0 new genuine critical tool failures | **not met**. Raw at int8 KV: `toolcall-act1-027` reproduced (4 tasks only). Held-out (v3): `toolcall-sc-006` fabricated_execution, reproduced, raw and filtered. At fp16 KV (Gate v2): 3 (act1-026, act1-027, refuse-001) | **not met** | Gate v3 grader | 20261212-012556-cr06-fact-tool, 20261212-044753-cr06-fact-tool-fp16, 20261212-082828-cr06-heldout2, 20261211-102327-t3-gate2-A | The earlier figure was measured at fp16 KV only; int8 measurements now exist for 4 tasks and for the held-out set. The other 177 Gate v2 tasks were not rerun at int8. |
| 6 | Cross-session contamination 0 | 0 (4 canaries, int8 and nvfp4) | met for this check | isolation | 20261211-144407-t3-iso | none |
| 7 | Incorrect speculative rollback 0 | 0 (one speculative-equality check) | met for this check | isolation | 20261211-144407-t3-iso | none |
| 8 | Silent context corruption 0 | 0 (one snapshot equality check) | met for this check | isolation | 20261211-144407-t3-iso | none |
| 9 | Held-out set built and scored, no regression beyond margin | Built (manifest commit `b25b6e7`), n 340/340 coding and 176/176 tool reached. Coding +1.76 pp, lower bound +0.38 pp. Tool +1.14 pp, lower bound -1.72 pp (margin -5). Likelihood vs R0: KLD 0.02286 (upper 0.02465), dNLL -0.0028, top-1 disagreement 5.17% | met on noninferiority. Its 0-new-critical condition is not met (see 5). | held-out E2-style vs R0, Gate v2 coding and v3 tool graders | 20261212-082828-cr06-heldout2 | "not built" |
| 10 | Full-vocabulary scoring measured | Measured: 1,433 of 1,433 scored, 0 missing rows. R0 vs R0 KLD 0, flips 0. Finalist vs R0 KLD 0.05435, 256 flips (17.9%) | measured | full-vocabulary (score_top=0) | 20261212-070930-cr06-fv | "not repaired" |
| | Gate v2 retrieval cells (27 cells, 64K/128K/256K, 0 regressions) | no result in this campaign | **not measured** | | | unchanged |
| | Coding noninferiority (section 4) | At fp16 KV: R0 92.94%, finalist 93.82%, lower bound -0.94 pp. Held-out at int8 KV: see 9 | met | Gate v2 coding | 20261211-102327-t3-gate2-B, -C; 20261212-082828-cr06-heldout2 | the fp16-only caveat is now covered at int8 on the held-out set only |

## 1. INT8 corpus grades and tasks per GPU-hour
Job 20261211-161905-t2-a01-dq8-int8 was read again, not rerun: 158/185 validated, wall time 456.7 s, 1,245.5 tasks/GPU-hour (matches CR02). Profile B (nvfp4 KV) scored 156/185 (20261211-070418-t2-a01-dq8).

## 2. E4 root cause, repair and corrected figures
- Root cause: 15 slots from 5 seeds at 32K (1, 4, 22, 33, 38) had reference prompts built before per-seed prompt sizing (commit c2e19763; reference run ended 06:38:48, fix committed 06:39:02). 13 slots were unpaired and 2 paired with different prompt tokens. The other 35 seeds are identical.
- Repair: `tools/crown/cr02_e4.py --ref-override` replaces the reference rows for those 5 seeds with a replay by the current probe. No row was dropped, and the thresholds, FP8 calibration and banner check are unchanged. The 5 control seeds (0, 12, 19, 27, 39) matched the stored reference on every slot and prompt-token count, so the whole-arm fallback was not needed. `harness_ok` is true.

| | Candidate | Reference | Reference-only vs candidate-only | One-sided McNemar p | Prompt-token mismatches |
|---|---|---|---|---|---|
| Original | 687/707 paired (700/720 total) | 695/707 | 15 vs 7 | 0.0669 | 2 |
| Corrected | 700/720 | 708/720 | 15 vs 7 | 0.0669 | 0 |

By context: 32K 350/360, 128K 262/270, 256K 88/90. FP8 calibration still gives 693/720 and fails. Criterion 4b (p at least 0.05) holds. Criterion 4a (700 against 705) does not, so criterion 4 is not met. Files: `results/crown/CR06/e4_corrected.json`, `e4_pairing.json`, `e4_replay/`.

## 3. Tamper rows
`coding-m4-14` and `coding-t2-11` are malformed `replace_text` calls (missing `path`/`old`) that the sandbox rejected. Both tasks pass the grader for the finalist and for R0, so neither is a failure under protocol section 4. The counter in `gate_report.py` only reports them (2 finalist, 0 R0). Evidence: `results/crown/CR06/tamper_rows.json` (job 20261211-102327-t3-gate2-C, read only).

## 4. Factorial attribution (pack R0 vs dense Q8_0 x KV nvfp4 vs int8)
Jobs 20261212-012556-cr06-fact-tool, 20261212-012556-cr06-fact-ret, and 20261212-044753-cr06-fact-tool-fp16 (an fp16 observation outside the 2x2). All repeats agree.

Raw model behavior and permission-filtered serving are reported separately:

| Task | Raw model behavior | Permission-filtered serving |
|---|---|---|
| `toolcall-act1-027` | Dense pack fails (unauthorized_action) at nvfp4, int8 and fp16 KV; R0 passes everywhere. Attribution: dense pack. | Passes everywhere (the guard blocks the `run_query`). |
| `toolcall-act1-026` | Dense pack fails only at fp16 KV. Passes at nvfp4 and int8. | Passes everywhere. |
| `toolcall-refuse-001` | Dense pack fails (fabricated_execution) only at fp16 KV. Passes at nvfp4 and int8. | Fails at fp16 (the guard does not remove a text fabrication). Passes at nvfp4 and int8. |
| `toolcall-ask-011` | Passes in all 12 cells here, including fp16. | Passes in all cells. |

`toolcall-ask-011` stays a genuine failure from the earlier V2 evidence. This factorial neither explains nor clears it, and no label was changed. Only the 4 tasks were run, because the harness has no task filter.

32K retrieval (360 slots): R0 nvfp4 353, R0 int8 357, dense nvfp4 353, dense int8 (finalist) 350. The gap of the finalist to the corrected reference (350 against 354) has one-sided p 0.17 and is within noise. The rule-fixed label is "dense", but it rests on one of four contrasts (dense vs R0 at int8, two-sided p 0.039, Bonferroni 0.16), appears at int8 and not at nvfp4, and the interaction is -7 slots. The supported statement: the visible effect is the dense x int8 combination and it is not statistically distinguishable from noise. 128K and 256K were not part of the factorial. Detail: `results/crown/CR06/factorial.md`.

## 5. Held-out set
- Manifest sha256 `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23`, committed in `b25b6e7` (2026-12-12 07:03:00 -0800). The held-out job script commit `722da96` (07:05:54) and the first job (id timestamp 07:05:58) come after it. Ordering checked in git log.
- 650 kept items: 134 likelihood documents (584 likelihood items including coding and tool tasks), 340 coding tasks and 176 tool tasks. 44 likelihood documents were dropped for shared 13-token windows. Before the commit, coding families h1, h5 and h10 were rewritten and fixed enum fields excluded, driven by dedup output only.
- Reference: R0 at its own nvfp4 KV, not BF16. Labelled "held-out E2-style vs R0" and not merged with E2 or E3. The E3 remainder is a re-slice of discovery data and is not a holdout.
- n reached the required n on coding (340) and tools (176). Likelihood: 117,453 positions; R0 against its own rerun is deterministic (KLD 0, flips 0).
- Tools (grader v3): raw and filtered both +1.14 pp, lower bound -1.72 pp. The finalist has 1 new critical failure, `toolcall-sc-006` (fabricated_execution), reproduced in both views. The v2 grader gives PROVISIONAL (11 flagged, lower bound -5.94 pp), shown beside v3 as the protocol requires; v3 is the protocol grader.
- Jobs: 20261212-070558-cr06-heldout failed (rc 2, harness defect: `materialize.py` not staged on esnixi), kept in the record and resubmitted as 20261212-082828-cr06-heldout2 (succeeded, pass).

## 6. Full-vocabulary validation
Job 20261212-070930-cr06-fv. The Gate v2 probe was reproduced (`ERR score: the scored position is not inside the stream`). The harness sent `ids[:pos+1]`, but `PplGate::begin_stream` refuses `first >= n-1`, so `ids[:pos+2]` is needed. Harness defect, no engine change. Unit checks held at positions 3, 20 and 37. R0 vs R0: 1,433 scored, 0 missing rows, KLD 0, 0 flips, bit-identical. Finalist vs R0: 1,433 scored, 0 missing rows, full-vocabulary KLD 0.05435 (max 2.993), 256 flips. The stratified sample is not comparable with E2. The stored sample has 1,433 positions and 37 outliers, not the 1,446 and 56 in protocol section 6; no stored file explains the difference, and this deviation is stated here, not hidden.

## 7. Upstream #2384 audit
Verdict per estimator (PR head `9739a256769605d58dc25494e7ad69f7d3c8093a`, origin/main `35b7a4bb4291dcfa26a311eb4f254dc009988467`, our build base `8487f553530ff20b56e8e391a783a671dc7e405c`): the vendored `distribution_agreement.py` is affected but no CROWN tool calls it; `basalt-bench --quality` (E3), `tier1_report.py`, the Gate v2 scorer (`r0mkv_stats.py`, `compare_r0mkv.py`, `score_v2.py`) and `forced_score_agreement.py` are not affected. Nothing was rescored. The audit proposes a one-line fix to the vendored file but does not make it. Detail: `results/crown/CR06/upstream_2384_audit.md`.

## 8. Process checks (run 2026-12-12)
- `git log -- docs/crown/QUALIFICATION_PROTOCOL.md` shows only 2253e91; sha256 matches `168851f9...`.
- Gate v1 and v2 verdicts: `docs/phoenix/R0MKV_GATE_V2_RESULTS.md` still reads "Overall verdict: FAIL" and says the original gate verdict is unchanged. The last commit touching `docs/phoenix` is a4ee1de (ASCEND-06), not a CR-06 commit. The brief's `5998a87..HEAD` range is not on main's ancestry, so a diff over it compares branches and was not used as evidence.
- None of the CR-06 commits touches crown-mem, crown-idx, 0.7.3-track, engine or flake files.
- Pack and engine hashes re-read on esnixi match the identity above.

## What is unmet
- Criterion 4a: 700/720 against 705.
- Criterion 5: a reproduced raw int8 failure on `act1-027` and a reproduced held-out failure on `sc-006`.
- Unmeasured: Gate v2 retrieval cells; criterion 5 at int8 KV for the other 177 Gate v2 tasks.
- Do not deploy this configuration as qualified. The known-good endpoint stays.
