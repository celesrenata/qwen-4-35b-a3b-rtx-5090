# CR-01 evidence index (Operation CROWN)

Index only. No data is copied. Paths are relative to the qwen repo root unless marked `[wt:NAME]`, which means `.worktrees/NAME/` (the file lives on that branch, not on main). Hashes are the first 16 hex characters of SHA-256 of the file as of 2026-12-10 unless the source states a full hash. Frozen gate documents (`docs/phoenix/R0MKV_FIDELITY_GATE.md`, `docs/phoenix/R0MKV_GATE_V2.md`) are cited, never edited.

Use column: **D** = Tier 1 discovery (historical failures may be mined to choose candidates), **Q** = reference only, usable for qualification comparison but not for candidate selection, **X** = not usable for either (diagnostic or different estimator). A final qualification set must beUse column: **D** = Tier 1 discovery (historical failures may be mined to choose c(never mix columns across rows with different estimators)

| Id | Estimator | Used by |
|---|---|---|
| E1 | Gate v1 paired KLD/dNLL/top-1, R0 vs R0M-KV, frozen text, 191 clusters | R0MKV_QUALIFICATION |
| E2 | Gate v2 shared-top-256 KLD (distributions renormalised on ids in both top-256 lists), cluster bootstrap seed 1234 | R0MKV_GATE_V2_RESULTS |
| E3 | Independent BF16 suite: top-256 plus leftover bucket, assistant rows, conversation bootstrap, `--quality-max-context 5120` | NUMERICAL_REFERENCE |
| E4 | Exact-string slot grading, McNemar | LV05 retrieval |
| E5 | Proxy-activation projection error on weights (CPU, no model-level divergence) | ASCEND05 |
| E6 | Synthetic-block byte/value agreement (CPU) | F6 |

## Index

| Artifact | Experiment id | Representation | Estimator | Positions / n | Outcome | Failures | Location / sha256 | Use |
|---|---|---|---|---|---|---|---|---|
| Gate v1 verdict | R0MKV gate v1 | R0M-KV vs R0 | E1 | 54,040 positions, 191 clusters | FAIL (two criteria, one PROVISIONAL) | dNLL and tool regressions (see doc); dNLL FAIL largely scoring bias toward R0 text | `docs/phoenix/R0MKV_QUALIFICATION.md`; `docs/phoenix/R0MKV_FIDELITY_GATE.md` (frozen, blob `aeb0d06c`, sha256 `9400493502c6bf07d03b3c1b6bb4f7ccdb9d6301800fd2bb3bfd67741c97d24c`); data `[wt:revised-exec] results/r0mkv/gate/gate-all.json` (`f2a0bd14467c7751`) | Q |
| Gate v1 attribution | R0MKV attribution V1-V4 | one factor from R0 (dense_i8, hc_fp8, head_i8, IQ4_NL PLE) and all | E1 | 15,365 positions | KLD 0.0220 / 0.0181 / 0.0017 / 0.0170, all 0.0269; non-additive residual -0.0319 | none (measurement) | `[wt:revised-exec] results/r0mkv/gate/attribution.json` (`5c06c38351d08834`), `[wt:revised-exec] results/r0mkv/gate/attribution.md` | D |
| Gate v2 results | R0MKV gate v2 | R0M-KV vs R0 | E2 | 48,055 positions, 491 clusters; tool n=181; coding n=340 | Overall FAIL; every scored criterion PASS; mean KLD 0.01128, independent-text dNLL +0.00105, top-1 disagreement 3.80% | 5 new critical tool failures (4 evaluator false positives, `toolcall-ask-011` genuine); full-vocab KLD PROVISIONAL (engine refused `score_top=0`) | `docs/phoenix/R0MKV_GATE_V2_RESULTS.md`; `docs/phoenix/R0MKV_GATE_V2.md` (frozen); `[wt:revised-exec] results/revised/gate/report.json` (`73a308721e2f035f`); corpus manifest `[wt:revised-exec] results/revised/corpus-manifest.json` (`a7e4521fb95d97ec`) | Q for metrics; D for flips and failures |
| Gate v2 likelihood flips | same | same | E2 | 43 flips with R0 margin >= 1 nat; 17 positions |dNLL| >= 3 | listed in `report.json` `likelihood.flips_margin_ge_1`, `likelihood.extreme_dnll`; unclassified (artifact vs near-tie vs representation) | `[wt:revised-exec] results/revised/gate/report.json` | D (Tier 1 flip and extreme-dNLL positions) |
| Gate v2 full-vocab probe | same | same | none | 1,446 positions selected, 0 scored | probe error `ERR score: the scored position is not inside the stream` | engine refused `score_top=0` | `[wt:revised-exec] results/revised/gate/fv-probe.json` (`266f0293bc4299d5`), `fv-sample-summary.json` | X (repair required, protocol section 6) |
| Gate v2 coding and tool corpus | gate v2 corpus | n/a | n/a | 340 coding tasks (20 families x 17), 181 tool tasks, 30 likelihood documents | frozen by manifest | none | `[wt:crown-acc] results/revised/corpus-manifest.json`, `[wt:crown-acc] results/revised/corpus` | Q (already seen by every candidate-selection loop; see protocol section 3) |
| Gate v3 prospective grader replay | NIGHTWATCH gate v3 | R0 and R0M-KV traces re-graded | grader only | 181 tasks | v3 outcomes a/b/c/d 160/3/6/12; hard failures 5 / 5; new critical = ask-011 only | genuine fabrications `destr-009/010/011` (both packs); `nocap-001` v3 false positive | `docs/nightwatch/GATE_V3_AND_TOOL_PERMISSIONS.md`; `tools/nightwatch/gate_v3/grade_toolcall_v3.py`; `tests/nightwatch/test_grade_toolcall_v3.py`; `results/nightwatch/gate_v3/regrade-information-only.json` (`3175225c63dbd190`) | D (tool failure cases) |
| Tool-permission replay | ASCEND A07 | guarded replay of R0 and KV | v2/v3 grader | 181 tasks | see `a07_permission_replay.json` | see file | `results/ascend/a07_permission_replay.json` (`7adc72f994ee28e0`), `results/ascend/a07` | Q |
| Independent BF16 reference | upstream #2139, job `qref` | R0M-KV pack (`713ac2fb`) with c072w engine | E3 | 417 conversations, 201,448 assistant rows scored (410 conversations scored, 7 skipped) | KLD 0.08462 +- 0.00431, median 0.000524, p99 1.362, top-1 92.98 +- 0.27%, PPL ratio 1.0620 | none; FP8 indexer arm byte-identical | `docs/aftershock/NUMERICAL_REFERENCE.md`; reference `esnixi:/var/lib/foxfire/quality/qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors` sha256 `6ad492ae43420865c5fa0fb73b1fab16a71a2c285f7ed9028a2293cf3dee3957`, `corpus.jsonl` `73ceaac2...b42b38`, `SHA256SUMS` in that directory; tokenizer check `tools/aftershock/qref_tokcheck.py`; job `tools/aftershock/jobs/job_qref.sh` | Q for final KLD; D for Tier 1 (16-32 conversations picked from per-row high-KLD conversations) |
| BF16 paired at 34K | LV05 `qref34k` | FP32 vs FP8 indexer | E3 | 1 conversation, 4,034 rows | KLD 0.084427 vs 0.084457 (se 0.0041), null | none | `docs/leviathan/LV05_QUALITY.md`; `tools/leviathan/data/lv05_qref_paired.json` (`33f12f18d0785976`) | X (single conversation) |
| Forward ablation table | R0MKV attribution | see Gate v1 attribution | E1 | 15,365 | INT8 dense 0.0220, FP8 HC 0.0181, IQ4_NL PLE 0.0170, INT8 head 0.0017, all 0.0269 | none | same as Gate v1 attribution | D (do not sum) |
| HC precision study | ASCEND-05 | BF16, FP8 row, NVFP4 ordinary/F6/MSE of HC matrices | E5 | 162 matrices, 339.7 M parameters | composed error FP8 3.1%, NVFP4 9.8% to 11.0%; BF16 648 MiB, FP8 325 MiB | no model-level divergence measured (stated gap) | `docs/ascend/ASCEND05_HC_PRECISION.md`; `tools/ascend/hc_study.py`; `results/ascend/a05_hc_study.json` (`30be1d3a41583689`) | D |
| Decode attribution | ASCEND-02 | R0, V1-V4, V13, R0M-KV | wall time per token | 3 prompts x 3 repeats, 512 tokens | R0 2,739 us, R0M-KV 2,947 us (+208); V1 +226, V2 +39, V3 +125, V4 +61, V13 +251; interaction -243 us | none | `docs/ascend/ASCEND02_DECODE_ATTRIBUTION.md`; `results/ascend/a02` | D (speed cost of restoring each representation) |
| Indexer score isolation | LV05 H1-H6 | FP32 vs FP8 indexer | score equality | 10,920 layer-rows; 1,230 layer-rows overlap study | E4M3 rounding of pooled keys CONFIRMED; FP32-vs-FP8 scores equal in none | corpus 147 vs 145 validated, sign test p 0.815 | `docs/leviathan/LV05_QUALITY.md`; `tools/leviathan/data/lv05_hypotheses.json` (`880a912bbefccee7`) | D (CR-03, other track) |
| Reasoning retrieval | LV05 ctxprobe | FP32 vs FP8 indexer | E4 | 720 reasoning slots (708 vs 693 ok); 1,050 non-reasoning slots (851 vs 851) | reasoning arm separates FP32 from FP8 (McNemar p 0.0015); non-reasoning does not | FP32 misses about 19% of non-reasoning slots (grader can fail) | `docs/leviathan/LV05_QUALITY.md`; `tools/leviathan/lv05_ctxprobe.py`; `tools/leviathan/lv05_mkjobs.py`; `tools/leviathan/lv05_taskdiff.py`; `tools/leviathan/data/lv05_ctx_analysis.json` (`78bcc4610974c615`) | D for indexer candidates; Q for the prospective retrieval tolerance |
| NVFP4 KV writer characterization | IGNITION section 5 | F0-F3 writer policies | E6 | 3,300,000 synthetic blocks (11 families) | 0 scale or value mismatches after sign-of-zero fix | none | `docs/F6_NUMERICAL_CHARACTERIZATION.md`; `tools/quantize/f6_investigation.py`; `results/ignition_kv/f6_characterization.json` (`7938f53729d909fa`) | X (no model-level data) |
| Checkpoint tensor-class precision map | FIRST LIGHT | R0-Basalt vs R0-HF | tensor comparison | 30,720 routed-expert matrices bit-exact; Q2_0 MTP experts, Q6_K attention/GDN/shared, Q8_0 head/embedding/PLE | map of what the converter changes | none | `docs/CHECKPOINT_IDENTITIES.md`; `docs/NATIVE_ARTIFACT_INSPECTION.md` | D (candidate list) |
| Precision policy | requirements 8.x | n/a | n/a | n/a | layer-streaming design, source sizes | design only, no GPU run | `docs/PRECISION_POLICY.md` | X |
| KTOP-NORM bounded experiment | CR12 | R0-dense-q8, INT8 KV, opt-in routed top-12 with token_alpha weights (behavior-changing, not a restoration) | greedy, 40-task coding slice, 240 retrieval slots | s2: 40 coding, 240 slots | CLOSED at gate G2: coding validated 31 vs 35 (K8), tasks/GPU-hour 0.80 x K8; K16n not run | none; job `20261212-193047-crown-ktop-s1` succeeded with no work done (script defect, rerun) | `docs/crown/CR12_KTOP_NORM.md`; gpuq `20261212-194731-crown-ktop-s2` | X (Tier 1 discovery only) |

## Counts named in the directive and where they come from

| Directive figure | Source in this index |
|---|---|
| Gate v1 54,040 / Gate v2 48,055 / attribution 15,365 | rows above |
| BF16 reference 417 conversations, 201,448 assistant positions | independent BF16 reference row (410 scored, 7 skipped) |
| 162 HC matrices | HC precision study row |
| 340 coding and 181 tool tasks | Gate v2 corpus row |
| 10,920 indexer layer-rows, 720 reasoning slots | indexer isolation and reasoning retrieval rows |
| 3.3 million synthetic KV blocks | KV writer row |

## Identities and locations

| Item | Identity | Location |
|---|---|---|
| R0-HF | `RadixArk/Qwen4-35B-A3B-NVFP4@7d83fac3c8f038eebf69d6373e332853fb5001a7`, 11 shards | `docs/CHECKPOINT_IDENTITIES.md` |
| R0 (R0-Basalt) | sha256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`, 44,442,523,556 B | `esnixi:/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt`; never modify |
| R0M-KV pack | `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt@3d7ac37200e3fd38219cca163f1fd4c3261b807d`, sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` | esnixi `kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt` (path from `docs/aftershock/AS03_GDN_PROJECTION.md`, `docs/phoenix/R0MKV_QUALIFICATION.md`) |
| Variant packs V1-V4, V13 | built by splice from R0 | `esnixi:/var/lib/foxfire/packs-candidates/r0mkv-variants` (about 170 GB, kept for attribution); `docs/phoenix/R0MKV_QUALIFICATION.md` |
| BF16 source checkpoint | `Qwen/Qwen4-35B-A3B`, 33 shards, 105.842 GiB | `docs/PRECISION_POLICY.md`; header in `recon/raw/hdr_base.json` |
| Converter | Basalt checkout directory tools/convert (`convert.py`, `hc8.py`, `checkpoint_qwen35moe.py`, `qwen4moe_spec.py`, `stq_pack.py`; tests `test_hc8.py`, `test_checkpoint_qwen4moe.py`, `test_convert.py`) | `/tmp/wt-crown-acc/tools/convert` (branch crown-acc of the Basalt checkout) |
| Gate v2 scorer | freeze commit `e738fa05`, blob `d0c22b93` | `[wt:crown-acc] results/revised/scripts/score_v2.py` |
| Control engines | c072w-d8 `9450ff8a`; AFTERSHOCK arm F `dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619` | `docs/leviathan/LV05_QUALITY.md`, `docs/crown/DIRECTIVE.md` |

## Known gaps (not filled by this index)

- No BF16 reference exists beyond 34,000 tokens of context. Million-token behavior has no reference.
- Gate v2 flip and extreme-dNLL positions are not classified as tokenizer artifact, near-tie or representation error.
- Full-vocabulary scoring has no result (engine rejected `score_top=0`).
- The R0M-KV drafter is the old MTP, not MTP1207; this does not change target logits.
- HC NVFP4 has no model-level divergence measurement, only proxy projection error.
