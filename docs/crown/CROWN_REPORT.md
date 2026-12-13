# OPERATION CROWN: final report (terminal directive section 14)

Date 2026-12-13 (esnixi clock 15:15Z at the last live check). Governing text: `docs/crown/TERMINAL_DIRECTIVE.md`. Nothing was pushed.

**QUALIFICATION VERDICT: NO. No candidate meets CROWN protocol v1 (`QUALIFICATION_PROTOCOL.md`, sha256 `168851f9...d51b`, unchanged). Gate v1 and Gate v2 remain FAIL. The live endpoint is the unchanged incumbent `c072w-d8`, which is a known-good operating configuration and not a qualified one.**

## 1. Executive summary

Completed work:
- Integrated engines were built, passed Tier 0 and are in the flake: `basalt-crown-rc` (base, #2284, #2385, #2387, memory work), `basalt-crown-rc2` (adds #2378, #2436, #2415) and the experimental `basalt-crown-rc2-pc` (adds #2434).
- Elastic memory (BASIN with a host-backed KV tier) and prefix reuse work on the CROWN engines (CR-07, CR-08). They are not in the live engine.
- Accuracy was mapped on the 185-task corpus, E4 retrieval, Gate v2 and held-out sets for four candidate families (A INT8, B K8V5, C NVFP4 on the dense Q8_0 pack with DFlash2; D the CROWN engine on the live R0M-KV pack), plus E (partial dense restoration), F6, normalized expert activation and compressed indexers.
- The incumbent was tuned and fully benchmarked (CR-14) and reproduced three times.

Unmet objectives (kept separate from the above):
- Mandatory: no candidate meets protocol v1. A fails criteria 1, 4, 5, 9; B and C fail 4, 5, 9. The incumbent validates 147 of 185 tasks against the 157 criterion.
- Stretch: 2,000+ validated tasks/GPU-hour (best 1,596; mean 1,590.8 tuned, 1,566.7 deployed), 400+ native tok/s (332.4), 2,000+ aggregate tok/s (1,342 at 6 streams). All three are missed.
- Prefix-reuse cold-versus-warm guard fails on the incumbent and on D (open, section 9).
- Nothing was deployed or switched. No CROWN configuration reached production.

"Completed requests are not validated tasks": every throughput figure below that says tasks/GPU-h counts only tasks whose items all scored 1.0 under `analyze.grade_one`. Completed requests (185 of 185 in every run) are reported separately.

## 2. Selected engine and pack identities

Selected default: incumbent F `c072w-d8` (CR-13, `docs/crown/CR13_SELECTION.md`). Ranked fallback list: [F]. Nothing else qualified.

| item | identity |
|---|---|
| live engine | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2/bin/basalt`, sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` (re-hashed on esnixi 2026-12-13; equals `engineSha256` in foxfire.nix) |
| live pack (R0M-KV) | `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`, sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (re-hashed, equals SHA256SUMS) |
| CROWN deploy-family engine `basalt-crown-rc2` | `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`, `bin/basalt` `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec`. Tier 0 pass (`20261212-171849-crown-rc2-tier0b`). Not used by any measured candidate and not deployed |
| `basalt-crown-rc` | `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2`, `11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc` |
| `basalt-crown-rc-k8v5` (engine of families A to D) | `/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2`, `7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4` (rooted on esnixi at `/var/lib/foxfire/gcroots/keep-zx54v6mk...`) |
| `basalt-crown-rc2-pc` (experimental) | `/nix/store/vrw2g8b3vj3p0qp5cj2hyc3nsyngx7bq-basalt-qwen4-crown-rc2-pc-0.7.2`, `01ba0b4a56d8d134b5f6bebbae195e2a3c0f3e5e7391ea74f9f15d603b2350cb` |
| dense pack `R0-dense-q8` | sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8` |
| dense pack with DFlash2 section (A, B, C) | `crown-final/R0-dense-q8-dflash2.basalt`, `28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a`. Target tensors byte-identical to R0-dense-q8 (902 tensors) |
| other packs | R0-rebuild `ae9c41c0ca2becabfde8797cb202429f3671720eac575ed89f0b5c9a29cd48f9`; held-out manifest `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23` |
| F6 test engine | `/nix/store/1xg3bwjy43l9vzkjwas8skap2d5sway7-basalt-qwen4-crown-f6-0.7.2`, `07e8e0246fd4b5781c9aa3a63c5cef788ef6e732081e983cfad14c05b8658c54` |
| K8V5 engine (CR-07B) | `/nix/store/2gbbr806idjyc1dwzma7dnifcsgcb7m8-basalt-qwen4-crown-k8v5-0.7.2`, `7f15a8b17edbeaee5648b4f896acfc0685658ffc1dee21bd64da7acaedd6a8cd` |
| CR-07/CR-08 memory engines | test `ni50hbaq...` `1f210cba...da063`; final `19i5ignc...` `3d0d664d87ab9443ce7e7bcfd657bdcba68797c16df214e1a4330c3cfbf482fb` |

Note: `final_bench_state.md` contains a garbled engine line (text spliced into the store path). The identities above come from CR13, CR14 and the live re-hash, not from that line.

## 3. Exact configuration

Live (deployed) command, read from `/proc/<pid>/cmdline` on esnixi:
```
BASALT_QWEN4_PROMPT_WHOLE=1
/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2/bin/basalt --serve \
  --model /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt \
  --max-context 149504 --spec 8 --kv nvfp4 --greedy --vram-reserve-mib 1024 \
  --drafter dflash2 --max-running 6 --gpu 0 --grammar on
```
Served by `foxfire-qwen4` through `serve.server` (alias `qwen4-35b-a3b`, port 18083, `--health-loading 503`); `foxfire-front` on :18081. Profile file `/etc/foxfire/profile` = `c072w-d8`.

Tuned variant measured in CR-14 and not deployed: same line plus `--prefill 8192` (+1.5 % tasks/GPU-h). It was not requalified (E4, tool and held-out gates ran on the default prefill).

## 4. Qualification verdict

Protocol v1 is frozen (one commit, 2253e91; no diff to HEAD; D protocol `CR13_D_PROTOCOL.md` committed at 81177b9 before any D grade was read). No criterion was weakened. CR-13 applied directive section 12 in order.

| family | KV | corpus (needs 157) | E4 (needs 705) | new critical tool failures | held-out | verdict |
|---|---|---|---|---|---|---|
| A R0-dense-q8 | int8 | 156 (repeat 154) | 700, p 0.0669 | act1-027 raw; sc-006 raw and filtered | fail | REJECTED, criteria 1, 4, 5, 9 |
| B R0-dense-q8 | k8v5 | 170 | 703, p 0.1917 | act1-027 raw; ch-015, ch-016, sc-018 raw and filtered | fail | REJECTED, criteria 4, 5, 9 (criterion 2 unmeasured) |
| C R0-dense-q8 | nvfp4 | 162 | 695, p 0.0073 | act1-027 raw; ch-016, rs-017, sc-006 raw and filtered | fail | REJECTED, criteria 4, 5, 9 (criterion 2 unmeasured) |
| D R0M-KV on CROWN engine | nvfp4 | 145 (r1), 147, 147 (CR-14 r2, r3) | not run | not run | not run | REJECTED by its own frozen protocol on r1 (D1 145 < 147, D2 0.854x); D3 to D8 never run; stays out of the fallback chain |
| E partial dense restoration | int8 | not run | E2 screen 120/120 vs 117/120 | E1: act1-027 raw fails, act1-026 regresses | | CLOSED in screen (E2 KLD rule missed by 0.000024, rule not adjusted) |
| F incumbent | nvfp4 | 147 x3 | reference | reference | reference | selected default, not protocol-qualified |

Unmeasured, reported as unmeasured and not as passes: criterion 2 (E3) for B and C; Gate v2 retrieval cells (27) for every candidate; criteria 6 to 8 for B and C rest on FEAT-002 correctness checks, not the full isolation job on the new pack. The prior profile-A record `crown-qualified.json` stays `qualified: false, FAIL`.

Profiles: default coding = F (the only entry in automatic routing). High-capacity and higher-fidelity: none qualified. Experimental, never routed: A, C, B (ordered by fewest critical failures), rc2-pc, KTOP-NORM (closed, opt-in).

Evidence notes carried from CR11: the E4 reference for five 32K seeds was replaced with CR06 replay data (the CR06 convention); discordant counts are identical with and without it. A's CR06 evidence is from the crown-acc pack (same target bytes), not a DFlash2-pack run, and A is rejected on the DFlash2 pack itself.

## 5. Matched baseline comparison

Same engine and pack as the live endpoint unless stated; corpus = 185 tasks, six workers, `inkbench_d.py`; baseline spread 0.4 %.

| arm | validated | tasks/GPU-h | relative to F deployed |
|---|---|---:|---:|
| F deployed (3 runs) | 147 x3 | 1563.4, 1569.2, 1567.4 (mean 1566.7) | 1.000 |
| F tuned `--prefill 8192` (3 runs) | 147 x3 | 1583.1, 1596.1, 1593.2 (mean 1590.8) | 1.015 |
| F-native `--spec 0` | 147 x3 | 1426.3, 1425.4, 1427.7 | 0.910 |
| D (CROWN engine, same pack) | 145, 147, 147 | 1339.2, 1558.8, 1565.1 | 0.855, 0.995, 0.999 |
| A int8, dense pack | 156 | 1087.1 | 0.69 |
| B k8v5, dense pack | 170 | 962.4 | 0.61 |
| C nvfp4, dense pack | 162 | 1147.6 | 0.73 |

Findings: spec versus native is +9.8 % tasks/GPU-h at identical validated tasks. D r1 was an outlier of unknown cause (TTFT p95 62.7 s, prefill 25.7K tok/s against 33.9K); r2 and r3 validate the same 147 task ids as F. CR-13 was not edited. Per-task corpus differences against F (McNemar exact): D 3 vs 5 (p 0.73), A 20 vs 11 (p 0.15), B 29 vs 6 (p 0.0001), C 24 vs 9 (p 0.014). The dense pack costs about 9 % at c1 and 24 % at c6 against R0M-KV on probe throughput, with equal draft acceptance.

## 6. Accuracy

Likelihood (E3, suite estimator vs BF16, assistant rows, 5,120 context; `CROWN_STATUS_20261212.md`, `CR02_PRECISION.md`): R0M-KV KLD 0.0846 (top-1 92.98 %); R0-dense-q8 + NVFP4 KV 0.0793; + INT8 0.0727 (top-1 93.53 %); + K8V5 0.0728. Dense Q8_0 restoration of GDN, QSA and shared-expert projections is the only restoration that helped. Gate v2 (CR11, vs R0 control, FP32 indexer, greedy):

| set | family | KLD | tool raw (R0 vs cand) | coding |
|---|---|---|---|---|
| Gate v2 (181 tool, 340 coding) | B | 0.010798 | 94.48 % vs 91.16 % (-3.31 pp, lower95 -6.35, provisional) | 95.0 % vs 94.4 % |
| Gate v2 | C | 0.010087 | 94.48 % vs 92.82 % (-1.66 pp, pass) | 95.0 % vs 95.0 % |
| held-out (176 tool, 340 coding) | B | 0.02346 | 93.18 % vs 91.48 % | 97.94 % vs 98.53 % |
| held-out | C | 0.02342 | 93.18 % vs 92.61 % | 97.94 % vs 99.41 % |

Raw and permission-filtered views are kept apart: a blocked unauthorized action is still a raw regression. act1-027 `unauthorized_action` reproduces raw at B, C and A (filtered clean). Held-out `fabricated_execution` failures are in both views (B ch-015, ch-016, sc-018; C ch-016, rs-017, sc-006; A sc-006). Full-vocabulary scoring: 1,433 of 1,433 positions, 0 missing; B vs R0 KLD 0.05389, 240 flips; C 0.05150, 228 flips. E4 reasoning retrieval at 32K/128K/256K, reference 708/720: A 700, B 703, C 695. Incumbent F is the reference for the corpus (147/185); its own Gate v1 and v2 status is FAIL.

Retrieval note: criterion 4 is 705 of 720 with McNemar p >= 0.05. No candidate reached it.

## 7. Native and speculative performance (CR-14, `tools/crown/cr14_stream.py`)

Greedy, streamed, accepted output tokens only (draft tokens are not output). Single = 5 prompt kinds x 3 repeats, 384 tokens. Aggregate = 12 mixed requests of 256 tokens at concurrency 2/4/6.

| arm | single tok/s | agg 2 / 4 / 6 tok/s | draft acceptance | prefill tok/s 32K / 100K | TTFT 32K / 100K s |
|---|---:|---|---|---|---|
| F deployed | 720.1 (min 490.8) | 834 / 1169 / 1331 | 74.0 % | 38.8K to 39.6K / 38.2K to 38.4K | 0.84 / 2.70 |
| F tuned | 703.0 | 820 / 1155 / 1342 | 74.0 % | 38.2K to 38.7K / 36.7K to 37.0K | 0.86 / 2.81 |
| F-native | 332.4 (min 322.5) | 474 / 740 / 901 | n/a | 38.4K to 39.9K / 38.3K | 0.84 / 2.67 |
| D | 719.5 | 839 / 1176 / 1330 | 74.0 % | similar | 0.85 / 2.69 |

Corpus draft acceptance 67 % with 3.5 tokens per window. Speculative output equals native output byte for byte on all 5 kinds. mtbench (22 tasks, 97 requests, seed 1212) validates 22/22 on every arm and does not separate candidates (decode F 585 tok/s deployed, 564 to 572 tuned, native 244). Stretch targets: native 332.4 tok/s against 400+, aggregate 1,342 against 2,000+. Both missed.

DFlash2 on the dense pack (CR11): acceptance 78.9 to 79.5 %, 4.62 to 4.65 tokens per window, so acceptance did not degrade on the Q8_0 target. Throughput on the dense pack is lower (section 5).

## 8. Validated tasks per GPU-hour

Incumbent deployed 1,566.7 (mean of three; validated 147/185), tuned 1,590.8, best single run 1,596.1. Gen tokens per validated task 489.1 (71,896 generated tokens over 147 tasks); every non-BASIN arm validates the same 147 ids. Stretch target 2,000+: **missed** (best 1,596.1, -20 %). Tuning (one variable at a time): spec 6 tie, spec 4 -0.5 %, max-running 4 -3.3 %, max-running 8 tie, prefill 16384 tie, prefill 32768 -6.4 %, `--kv-resident 40960` -52 % (gives up expert residency; rejected), prefill 8192 +1.5 % (adopted in the record, not deployed). No draft-vocabulary or host-pool option exists in the c072w binary.

## 9. Capacity, memory and prefix reuse

Live configuration: 6 slots x 149,504 tokens, logical ceiling 897,024 tokens (engine line `kv ... elastic slots=6 ceiling=897024`). All experts VRAM-resident (`placed cuda0 19.1GiB`); no `hit=` or `pcie=` field in any of 1,665 request lines; decode-time PCIe is zero by construction and was not measured separately. GPU peak on the corpus 29.6 to 29.9 GiB deployed, 28.5 GiB tuned; the live GPU holds 21,994 MiB used by the server at idle (nvidia-smi 2026-12-13). Long-context admission: 147,186-token prompts and a 101.7K prefill complete on F and D. Boot 15.1 to 15.6 s.

CROWN elastic engine (not live): 16x256K + 4x1M = 8.39M mixed logical tokens, 20 decoding, all experts resident, K8V5 measured at 8,388,448 held tokens, peak VRAM 31,983 MiB (CR-07B, job `20261212-054246-crown-k8v5-r2-cap-m8m-dflash`). The 32x256K DFlash2 capacity probe stays `infeasible_by_accounting` (surplus -871.1 MiB); #2415 does not close it. This capacity was not benchmarked with the final configuration and is not available on the live endpoint.

Prefix reuse (CR-14 long-context cross-fork workload, history up to 147K tokens, `--prompt-cache 2 --conversation-cache-mib 8192`): 69.24 % of prompt tokens avoided on F deployed, F tuned and D (634,647 reused of 916,619); A2 TTFT 4.2 s cold to 0.2 s warm. CR-08 on the CROWN engine: 69.1 % avoided (668,671 of 967,659). mtbench avoided 44.11 %. Corpus prefix reuse is 0 % (unique prompts).
**Open failure:** the guard `guard_every_divergence_near_tie_or_pre_cr08` fails on F deployed, F tuned and D. Nine of ten steps differ between cache-off and cache-on replies; three are not near-ties (A2 1.97 nats at the first token, B0 0.79, B1 0.68). F and D replies are byte-identical to each other in both modes. CR-08 records the same property (resumed prompt rows go through the decode path, cold read through the prompt path) and accepts it with a pre-CR-08 reference run that does not exist for F. The 1.97-nat gap was not diagnosed.

## 10. Accepted upstream

Integrated in CROWN engines (not live): #2284 DFlash2 proposal ownership (a real defect, fixed), #2385, #2387 (exact, on; bundle B +0.2 to +3.9 %, moderate confidence), #2232, #2230, #2251, #2252, #2253, #2219, #2378 batch identity validation (tools and tests), #2436 prefill cancel stream sync (fixes #2433; rc2 passed 4 of 4 elastic cancel runs, crown-rc failed 1 of 4 once with an illegal memory access in the KV stream reset), #2415 verifier width (changes only the planned width in `--gpu-plan`), #2167 delta (prefix reuse), the 24K draft list as an opt-in flag with `--drafter mtp`. #2434 prefix checkpoint batching is the experimental attr `rc2-pc`: batched DFlash2 TTFT at n=32 -19.4 % (2.430 to 1.959 s, beyond A/A 0.231 s), identity, logprob parity (24/24 within 1e-6), cancel and prefix checks pass; the job's own `decision.json` reads `accept: false` on 0.1 % mtbench noise, and the effect is limited to batched DFlash2 short bursts. The issue's 44 to 48 % was not reproduced (production env: not reproduced).

Not integrated: #2418 (applies, fails its own grammar test, depends on absent aa9651e3f), #2323 (inside noise), #2322 (blocked by a dependency), #2331 and #2380 (the engine never logged the effect lines), #2035 (no patch dir), #2179 butterfly indexer (equivalent but rejected, closed by directive).

## 11. Rejected and closed experiments

- F6 (NVFP4 Four Over Six writer, CR-02B, bounded): closed negative. On the 32-conversation BF16 subset, KLD vs standard NVFP4: F1 keys +0.002000, F2 values +0.001180, F3 both +0.001509 (all intervals contain 0; int8 ceiling -0.010221, so recovery was -19.6 %, -11.5 %, -14.8 % against a 25 % requirement). Targeted tool failures moved between arms (F0 fails act1-027, F2 fails act1-026; F1, F3 clean on 3 tasks). 32K retrieval 353 / 353 / 349 / 350 of 360 (F0/F1/F2/F3). Writer overhead: prefill 0.0 %, plain decode +0.47 %, MTP3 verification -4.07 %, DFlash2 depth-8 verification -11.71 % (acceptance fell from 79 % to 74 % under F3; the two causes were not separated). The BASIN layout and reader were not changed.
- K8V5 (CR-07B): storage correct and integrated; rejected on behavior (family B).
- INT8 and NVFP4 on the dense pack: families A and C.
- Family D: see section 4 and section 5.
- E (partial dense restoration): closed.
- KTOP-NORM normalized expert activation (CR12, `docs/crown/CR12_KTOP_NORM.md` on `overclock`, commits 41c7bdb and 5fdf4f6): closed at gate G2 (coding 31 vs 35, tasks/GPU-h 0.80x K8; K16n not run). Opt-in code only. The directive's name `CR12_EXPERT_TOPK.md` does not exist.
- Compressed and selective indexers (CR-03): no representation qualifies; FP32 stays the default. BF16 HC and PLE, butterfly, RAM PLE: excluded.
- `--kv-resident 40960` streaming on the incumbent (-52 %), prompt-cache flags (no gain).

## 12. Limitations

- Not protocol-qualified (corpus 147 < 157; Gate v1 and v2 FAIL; E4 and tool criteria unmet for every dense-pack candidate).
- Stretch targets missed: 1,591 tasks/GPU-h (2,000), 332 native tok/s (400), 1,342 aggregate tok/s (2,000).
- Prefix reuse changes greedy output against a cold read at 9 of 10 steps, 3 beyond a near-tie (open, undiagnosed).
- `--prefill 8192` is a measured +1.5 % but is neither deployed nor requalified.
- Family D r1 outlier (145, TTFT p95 62.7 s) has no established cause. D was measured on rc-k8v5, not the rc2 engine its protocol names.
- B and C reach the corpus threshold only at 0.61x and 0.73x of F's tasks/GPU-h and still fail retrieval and tool criteria.
- Unmeasured: E3 for B and C, Gate v2 retrieval cells for all candidates, decode-time PCIe, capacity beyond 897,024 logical tokens on the live configuration, the full qualification of rc2 on any pack.
- Streaming, structured output, tool calls, cancellation, concurrency, long-context admission, prefix reuse and a post-deploy workload were not rerun against the live endpoint in the deployment step (nothing changed); the existing incumbent evidence is CR-13 and CR-14.
- Jobs without a read verdict are listed in section 15.

## 13. Deployment verification

Decision (`final_review.md`, APPROVED): deploy nothing. No switch, no gpuq job, no NixOS change, no foxfire.nix edit (it already defaults to `c072w-d8` with the other profiles experimental).

Verified live on esnixi (`ssh root@192.168.133.3`), in the deployment step and re-read for this report on 2026-12-13:
- `/etc/foxfire/profile` = `c072w-d8`; `foxfire-qwen4`, `foxfire-front`, `foxfire-gpuq` active; `inkling2-rtx` inactive.
- Engine and pack sha256 re-computed (section 2); command line matches section 3.
- `curl :18083/health`: `status ok`, `loaded true`, `model qwen4-35b-a3b`, `max_context 149504`. `/v1/models`: id `qwen4-35b-a3b`, loaded, `n_ctx 149504`.
- Front :18081 with model `inkling-2-mini`: reply model `qwen4-35b-a3b` (alias works). OmniRoute (Mac `localhost:20128`) `/v1/chat/completions` with model `qwen4-35b-a3b`: HTTP 200 completion.
- No job queued or running in gpuq at the time of reading; only the serving processes (`serve.server`, `basalt --serve`) are alive.

## 14. Live endpoint identity (recorded 2026-12-13)

| field | value |
|---|---|
| model id | `qwen4-35b-a3b` (front alias `inkling-2-mini` resolves to it) |
| profile | `c072w-d8` |
| engine sha256 | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` (`gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`) |
| pack sha256 | `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| context / KV / drafter | 149,504 / nvfp4 / dflash2 depth 8, max-running 6, greedy |
| health | ok, loaded |

## 15. Rollback

The live profile is the incumbent, so nothing was changed and nothing needs rolling back. To return to this configuration from any experimental profile: set the profile to `c072w-d8` (the `foxfire.nix` default; `engineSha256` there is the engine hash above) through the existing NixOS module and confirm `/etc/foxfire/profile`, health and the two hashes. The previous alternative, `inkling2-rtx`, is inactive and unchanged. The engine and pack store paths are kept in the store and the packs directory on esnixi; reference weights were not modified (pack hashes above were re-verified). No switch script was run in this campaign step, so I did not test a switch.

## 16. Reproduction

All GPU work goes through `gpuq submit NAME SCRIPT [--cap SECONDS]` on esnixi.
- Corpus and CR-14 benchmark: `tools/crown/jobs/job_cr14_*.sh` (wrappers from `tools/crown/cr14_mkjobs.sh`, sourcing `job_cr14_run.sh`, `job_cr14_tune.sh`), rsynced to `/var/lib/foxfire/crown/cr14/jobs/`; report with `python3 tools/crown/cr14_report.py RAW LABEL=DIR ...` (RAW holds `work/cases-qwen4.pkl`). Streams: `tools/crown/cr14_stream.py`. Prefix: `tools/crown/cr14_prefix_bench.py --plain`. mtbench: `tools/crown/mtbench`, seed 1212.
- Corpus regrade: `python3 tools/crown/t2_taskdiff.py /tmp/crown3raw r1 oc-c072w-D8 crown-D crown-A crown-B crown-C --json results/crown/CR13/corpus_r1_taskdiff.json`.
- Qualification (CR11): jobs listed in `docs/crown/CR11_FINALISTS.md`; grading with `gate_report.py`, `grade_toolcall_v3`; protocol sha `168851f9...d51b`.
- Engines: `nix build` flake attrs `basalt-crown-rc`, `basalt-crown-rc2`, `basalt-crown-rc2-pc`, `basalt-crown-rc-k8v5` (the last on branch `crown-packs`, content in `overclock`), built through `tools/infra/sched.py` on the Gremlins; ship only from the canonical build (same store path can produce different bytes across Gremlins, so always re-hash on esnixi). Tier 0: `tools/crown/jobs/job_crown_rc_tier0.sh`, `job_crown_rc2_*.sh`.
- Pytest: `pytest tools/crown` (154 passed, 2 skipped at CR11).
- CR-07/CR-08: `tools/crown/jobs/job_crown_mem_*.sh`; F6: `tools/crown/jobs/job_cr02b_*.sh`.

## 17. Artifact locations

- Repo `/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090`: `docs/crown/` (CR01 to CR14, CROWN_BASE, QUALIFICATION_PROTOCOL, TERMINAL_DIRECTIVE), `results/crown/` (CR11, CR13, CR14, CR02B, CROWN_REPORT), `tools/crown/`, `patches/crown/`, `.agents/tasks/crown-rc/` (plan.md, step and state files, final_review.md).
- esnixi: gpuq jobs `/var/lib/foxfire/gpuq/jobs/<id>/{state,verdict,stdout,stderr}`; `/var/lib/foxfire/crown/{rc,mem,up,up2,up3,cr06,cr11,cr14,k8v5,f6,ktop,idx,...}`; corpus runs `/var/lib/foxfire/overclock/a01/r1..r3/`; packs `/var/lib/foxfire/packs-candidates/{kaushikvira-3d7ac372,crown-acc,crown-final}`; withdrawn jobs `/var/lib/foxfire/crown/rc/withdrawn/`.
- Git: qwen `main` and `overclock` (CR12 and flake attrs), basalt `crown-rc`, `crown-rc2`/`crown-up3`, `crown-packs` branches (basalt worktrees `/tmp/wt-crown-rc`, `/tmp/wt-crown-up3` were not present on this Mac).
- Copies of this report: `docs/crown/CROWN_REPORT.md`, `/Users/celes/Desktop/CROWN_REPORT.md`. Job table: `results/crown/CROWN_REPORT/gpuq_jobs_read.txt`.

## 18. Git, cleanup and closing actions

- Commit: see the git log entry for this report on qwen `main` (its sha is in the final message; a file cannot contain its own commit hash).
- `overclock` (qwen): head `b2536fe`. No `crown-rc` branch or worktree exists in the qwen repo any more (not in `git branch -a`, not in `git worktree list`; reflog shows only `overclock: merge crown-packs: Fast-forward`). The last recorded crown-rc heads (`5ec6f92` and `5998a87`) are already ancestors of `overclock`, so there was nothing to fast-forward and no flake.nix conflict. `overclock` and `main` are diverged (overclock 320 commits ahead, main 249 ahead) and were not merged, since the instruction named only `crown-rc`.
- Cleanup. Removed: one stray background shell loop on the Mac (pid 73249, started 2026-12-11 14:00, polling `gpuq status 20261211-124341-cr03b-s1b`, a job already `succeeded`). Checked and found nothing to remove: Gremlin-1 to -4 (no `/tmp/wt-*`, no builds running), esnixi (no `/tmp/wt-*`; only `serve.server` and `basalt --serve` running, both the live endpoint), Mac (`/tmp/wt-*` absent). Kept deliberately: all other qwen worktrees under `.worktrees/` (belong to other campaigns, branches unmerged), small esnixi scratch `/tmp/crown-t0-j*` (52 KB) and `/tmp/crown_eng.nar.zst` (33 MB), raw run directories, packs, the withdrawn job files and the kept `unsuccessful` and `failed` job records. Nothing needed for reproduction was deleted.

## 19. Optional future research

- Diagnose `act1-027` and the dense-restoration tool regressions (`ch-015`, `ch-016`, `rs-017`, `sc-006`, `sc-018`), the largest block between B/C and qualification.
- Retrieval at 700 to 703 against 705; the E3 and isolation jobs for B and C that were never run.
- Cause of the cold-versus-warm prefix divergence (first-token 1.97 nats).
- Requalify `--prefill 8192`; rerun family D on the rc2 engine with the D3 to D8 checks.
- DFlash2 throughput on the dense pack (0.61x to 0.73x of F).
- Bring the CROWN elastic capacity (8.39M mixed tokens) to a qualified pack.

## 20. gpuq jobs used and their read verdicts

Summary of 219 job records read on esnixi 2026-12-13 (full list in the appendix and in `results/crown/CROWN_REPORT/gpuq_jobs_read.txt`): 162 succeeded (160 with verdict `pass`, 2 with no verdict file), 47 unsuccessful with verdict `fail`, 1 `infeasible`, 1 `measured`, 2 `partial`, 2 `failed` with no verdict, 2 `blocked`, 2 withdrawn ids not found. State and verdict were read from `state` and `verdict` files, never inferred from file names or markers.

A verdict `pass` means the harness completed with intact hashes, rows and command lines. It does not mean the candidate qualified. `unsuccessful/fail` rows include real results (for example the prefix guard failures `20261213-052607-cr14-prefix-D-spec`, `-prefix-F-spec`, `20261213-063713-cr14-prefix-Fpf`, and the capacity probes) and harness defects that the track documents explain and that were fixed and rerun (for example `20261212-132126-crown-rc2-tier0`, `20261212-124626-cr11-t0`, `20261212-012445-crown-rc-tier0`, the first `cr14-stream-*`, `cr02b-overhead`, `cr02b-overhead2`). I did not re-derive the cause of each older failure; the cause is in the track document that names the job.

Jobs lacking a read verdict (reported, not claimed as passed):
- `20261211-061509-cr03-s0`, `20261211-061518-cr03-s1a`: state `blocked` (a prerequisite failed); no verdict.
- `20261211-192839-cr03c-s1`, `20261212-070558-cr06-heldout`: state `failed`, no verdict file. The held-out job was a harness defect and was rerun as `20261212-082828-cr06-heldout2` (succeeded/pass).
- `20261211-172457-crown-up-validate4`, `20261212-193047-crown-ktop-s1`: state `succeeded` with no verdict file.
- `20261212-012557-crown-rc-tier0` (withdrawn duplicate, never ran) and `20261212-032436-crown-rc-pack` (empty-script submit): not in the job directory; files are in `/var/lib/foxfire/crown/rc/withdrawn/`.
- `20261212-032440-crown-rc-pack` (`partial`, pack part pass) and `20261212-192720-crown-rc2-cancel` (`partial` by design) carry partial verdicts.

Key jobs by track (state/verdict as read): rc Tier 0 final `20261212-072613-crown-rc-tier0-final` succeeded/pass; bundles `20261212-053301-crown-rc-bundle-{b,c,mix}` succeeded/pass and `-bundle-e` unsuccessful/fail (effect lines absent, not a harness defect); `20261212-055924-crown-rc-bundle-q`, `20261212-080729-crown-rc-final-mix` succeeded/pass; tuning `20261212-104042-crown-rc-tune-{base,width,draft,conc,prefill,hot}` and `20261212-142856-crown-rc-tune-final` succeeded/pass; rc2 `20261212-171849-crown-rc2-tier0b` succeeded/pass, `-validate2` unsuccessful/fail (grader defect, regraded offline), `20261212-220533-crown-rc2-pc` succeeded/pass; CR11 `20261212-161813-cr11-corpus-{A,B,C,D}`, `20261212-194241-cr11-e4-{A,B,C}`, `20261212-233212-cr11-{fv,gate-*,held-*}` succeeded/pass; CR14 jobs as listed in `docs/crown/CR14_FINAL_BENCHMARK.md`; F6 `20261212-012515-cr02b-tier0`, `cr02b-t1-{f0,f1,f2,f3,int8}`, `cr02b-targeted`, `20261212-081304-cr02b-overhead3` succeeded/pass.

## Appendix: every job record read (id|state|verdict)

```
20261210-014906-lv04-ple|succeeded|pass
20261210-064733-lv05-ctx-think3|succeeded|pass
20261210-172208-lv01d-n12-4x1m|succeeded|pass
20261211-042659-crown-base-tier0|succeeded|pass
20261211-050956-crown-mem-c-dflash-pool0|succeeded|pass
20261211-050956-crown-mem-c-dflash-pool16384|unsuccessful|fail
20261211-050956-crown-mem-c-native-pool0|succeeded|pass
20261211-050956-crown-mem-c-native-pool16384|unsuccessful|fail
20261211-050956-crown-mem-vmm-probe|succeeded|pass
20261211-051122-t1-w1-r0|succeeded|pass
20261211-051123-t1-w1-r0-hc-bf16|succeeded|pass
20261211-051434-t1-w2-r0-dense-q8|succeeded|pass
20261211-052152-t1-w3-r0-ple-bf16|succeeded|pass
20261211-052840-crown-up-validate|unsuccessful|fail
20261211-054217-cr03-eq|unsuccessful|fail
20261211-054217-cr03-tests|unsuccessful|fail
20261211-054626-cr03-boot|unsuccessful|fail
20261211-055120-crown-mem-r2-parity|succeeded|pass
20261211-060812-t1-w4-r0-kv-fp16|succeeded|pass
20261211-060812-t1-w4-r0-kv-int8|succeeded|pass
20261211-061509-cr03-s0|blocked|
20261211-061518-cr03-s1a|blocked|
20261211-070313-t1-w5-r0-q8-gdn|succeeded|pass
20261211-070313-t1-w5-r0-q8-qsa|succeeded|pass
20261211-070418-t2-a01-dq8|succeeded|pass
20261211-070418-t2-a01-kv|succeeded|pass
20261211-070418-t2-a01-r0|succeeded|pass
20261211-072018-crown-up-validate2|unsuccessful|fail
20261211-074908-crown-up-san|succeeded|pass
20261211-080704-cr03b-eq|succeeded|pass
20261211-080704-cr03b-s0|succeeded|pass
20261211-080704-cr03b-s1a|succeeded|pass
20261211-080704-cr03b-tests|succeeded|pass
20261211-080749-cr03b-boot|succeeded|pass
20261211-085807-t1-w6-dq8-kv-int8|succeeded|pass
20261211-091403-crown-mem-r3-parity|succeeded|pass
20261211-091408-crown-mem-r3-boots-dflash|succeeded|pass
20261211-091408-crown-mem-r3-boots-extra|succeeded|pass
20261211-091408-crown-mem-r3-boots-native|succeeded|pass
20261211-102327-t3-gate2-A|succeeded|pass
20261211-102327-t3-gate2-B|succeeded|pass
20261211-102327-t3-gate2-C|succeeded|pass
20261211-122104-crown-up-validate3|succeeded|pass
20261211-124341-cr03b-s1b|succeeded|pass
20261211-144407-t3-e4|unsuccessful|fail
20261211-144407-t3-iso|succeeded|pass
20261211-161330-crown-mem-r4-parity|succeeded|pass
20261211-161905-t2-a01-dq8-int8|succeeded|pass
20261211-172457-crown-up-validate4|succeeded|
20261211-172506-crown-up-validate5|succeeded|pass
20261211-182930-cr03-2179|unsuccessful|fail
20261211-184625-cr03-2179-bench|succeeded|pass
20261211-185541-crown-mem-r7-prefix-bench|unsuccessful|fail
20261211-185541-crown-mem-r7-prefix-native-cases|succeeded|pass
20261211-190549-crown-mem-r7c-prefix-base626|unsuccessful|measured
20261211-190843-crown-mem-r8-c-dflash-pool0|succeeded|pass
20261211-190843-crown-mem-r8-c-dflash-pool16384|succeeded|pass
20261211-190843-crown-mem-r8-c-native-pool0|succeeded|pass
20261211-190843-crown-mem-r8-c-native-pool16384|succeeded|pass
20261211-191103-crown-mem-r9-prefix-bench|succeeded|pass
20261211-192839-cr03c-s0|unsuccessful|fail
20261211-192839-cr03c-s1|failed|
20261211-195932-crown-mem-r10-cap-auto-28x256k|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-auto-4x256k|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-d12x1m|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-d28x256k|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-d32x256k-dflash|unsuccessful|infeasible
20261211-195932-crown-mem-r10-cap-m8m-dflash|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-m8m-native|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-mix-28x256k-1x1m-native|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-mix-8x1m-8x256k-dflash|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-n12x1m|unsuccessful|fail
20261211-195932-crown-mem-r10-cap-n36x256k|unsuccessful|fail
20261211-200030-crown-mem-r10-growth-dflash|unsuccessful|fail
20261211-200030-crown-mem-r10-growth-native|succeeded|pass
20261211-200058-cr03-seldiag|succeeded|pass
20261211-200629-crown-mem-r11-cap-auto-4x256k|succeeded|pass
20261211-200629-crown-mem-r11-cap-m8m-dflash|unsuccessful|fail
20261211-200629-crown-mem-r11-cap-m8m-native|unsuccessful|fail
20261211-200629-crown-mem-r11-cap-mix-28x256k-1x1m-native|succeeded|pass
20261211-200630-crown-mem-r11-cap-auto-28x256k|succeeded|pass
20261211-200630-crown-mem-r11-cap-d12x1m|succeeded|pass
20261211-200630-crown-mem-r11-cap-d28x256k|succeeded|pass
20261211-200630-crown-mem-r11-cap-mix-8x1m-8x256k-dflash|unsuccessful|fail
20261211-200630-crown-mem-r11-cap-n12x1m|succeeded|pass
20261211-200630-crown-mem-r11-cap-n36x256k|succeeded|pass
20261211-201939-crown-mem-r11-growth-dflash|succeeded|pass
20261211-204204-crown-mem-r12-cap-m8m-dflash|succeeded|pass
20261211-210052-crown-mem-r12-cap-m8m-native|succeeded|pass
20261211-210059-cr03d-eq|succeeded|pass
20261211-210059-cr03d-s0|unsuccessful|fail
20261211-210059-cr03d-s1|succeeded|pass
20261211-210059-cr03d-seldiag|succeeded|pass
20261211-210059-cr03d-tests|succeeded|pass
20261211-221101-crown-mem-r12-cap-mix-8x1m-8x256k-dflash|succeeded|pass
20261211-223209-crown-mem-r13-final-c-dflash-pool0|succeeded|pass
20261211-223209-crown-mem-r13-final-c-dflash-pool16384|succeeded|pass
20261211-223209-crown-mem-r13-final-c-native-pool0|succeeded|pass
20261211-223209-crown-mem-r13-final-c-native-pool16384|succeeded|pass
20261211-231435-crown-mem-r13-final-prefix-bench|succeeded|pass
20261211-233041-cr03e-s0|succeeded|pass
20261212-003935-cr06-e4-ref|succeeded|pass
20261212-004740-mtbench-control-r1|succeeded|pass
20261212-004740-mtbench-control-r2|succeeded|pass
20261212-004740-mtbench-crown-r1|succeeded|pass
20261212-004741-mtbench-crown-r2|succeeded|pass
20261212-010946-crown-up2-ownership|succeeded|pass
20261212-010957-crown-k8v5-t0-parity|succeeded|pass
20261212-011010-crown-k8v5-nvfp4-c-dflash-pool16384|succeeded|pass
20261212-011010-crown-k8v5-nvfp4-c-native-pool16384|succeeded|pass
20261212-012445-crown-rc-tier0|unsuccessful|fail
20261212-012515-cr02b-tier0|succeeded|pass
20261212-012556-cr06-fact-ret|succeeded|pass
20261212-012556-cr06-fact-tool|succeeded|pass
20261212-012557-crown-rc-tier0|NOT FOUND|
20261212-020426-crown-up2-items|unsuccessful|fail
20261212-023718-crown-k8v5-r2-c-dflash-pool0|succeeded|pass
20261212-023718-crown-k8v5-r2-c-dflash-pool16384|succeeded|pass
20261212-023718-crown-k8v5-r2-c-native-pool0|succeeded|pass
20261212-023718-crown-k8v5-r2-c-native-pool16384|succeeded|pass
20261212-023718-crown-k8v5-r2-identity-pinned|succeeded|pass
20261212-023718-crown-k8v5-r2-identity-vmm|succeeded|pass
20261212-023718-crown-k8v5-r2-t0-parity|succeeded|pass
20261212-023730-crown-k8v5-r2-probe-16x256k-dflash|unsuccessful|fail
20261212-023730-crown-k8v5-r2-probe-1x1m-dflash|unsuccessful|fail
20261212-023730-crown-k8v5-r2-probe-4x256k-native|unsuccessful|fail
20261212-030854-crown-k8v5-r2-int8-c-native-pool16384|succeeded|pass
20261212-032436-crown-rc-pack|NOT FOUND|
20261212-032440-crown-rc-pack|unsuccessful|partial
20261212-042228-cr02b-t1-f0|succeeded|pass
20261212-042228-cr02b-t1-f1|succeeded|pass
20261212-042228-cr02b-t1-f2|succeeded|pass
20261212-042228-cr02b-t1-f3|succeeded|pass
20261212-042228-cr02b-t1-int8|succeeded|pass
20261212-042426-cr02b-overhead|unsuccessful|fail
20261212-042426-cr02b-targeted|succeeded|pass
20261212-044753-cr06-fact-tool-fp16|succeeded|pass
20261212-052606-crown-up2-items2|unsuccessful|fail
20261212-053301-crown-rc-bundle-b|succeeded|pass
20261212-053301-crown-rc-bundle-c|succeeded|pass
20261212-053301-crown-rc-bundle-e|unsuccessful|fail
20261212-053301-crown-rc-bundle-mix|succeeded|pass
20261212-054246-crown-k8v5-r2-cap-m8m-dflash|succeeded|pass
20261212-055924-crown-rc-bundle-q|succeeded|pass
20261212-061017-cr02b-overhead2|unsuccessful|fail
20261212-065644-crown-up2-items3|unsuccessful|fail
20261212-070558-cr06-heldout|failed|
20261212-070930-cr06-fv|succeeded|pass
20261212-072613-crown-rc-tier0-final|succeeded|pass
20261212-080729-crown-rc-final-mix|succeeded|pass
20261212-081304-cr02b-overhead3|succeeded|pass
20261212-082809-crown-up2-items4|succeeded|pass
20261212-082828-cr06-heldout2|succeeded|pass
20261212-104042-crown-rc-tune-base|succeeded|pass
20261212-104042-crown-rc-tune-conc|succeeded|pass
20261212-104042-crown-rc-tune-draft|succeeded|pass
20261212-104042-crown-rc-tune-hot|succeeded|pass
20261212-104042-crown-rc-tune-prefill|succeeded|pass
20261212-104042-crown-rc-tune-width|succeeded|pass
20261212-124156-crown-ktop-t0|unsuccessful|fail
20261212-124626-cr11-t0|unsuccessful|fail
20261212-132126-crown-rc2-tier0|unsuccessful|fail
20261212-132137-crown-rc2-validate|succeeded|pass
20261212-142856-crown-rc-tune-final|succeeded|pass
20261212-145537-crown-ktop-t0|succeeded|pass
20261212-161801-cr11-t0b|succeeded|pass
20261212-161813-cr11-corpus-A|succeeded|pass
20261212-161813-cr11-corpus-B|succeeded|pass
20261212-161813-cr11-corpus-C|succeeded|pass
20261212-161813-cr11-corpus-D|succeeded|pass
20261212-171849-crown-rc2-tier0b|succeeded|pass
20261212-171849-crown-rc2-validate2|unsuccessful|fail
20261212-180224-crown-ktop-dry|succeeded|pass
20261212-182113-cr11-corpus-A-r2|succeeded|pass
20261212-192720-crown-rc2-cancel|unsuccessful|partial
20261212-193047-crown-ktop-s1|succeeded|
20261212-194125-crown-ktop-s1|succeeded|pass
20261212-194241-cr11-e4-A|succeeded|pass
20261212-194241-cr11-e4-B|succeeded|pass
20261212-194242-cr11-e4-C|succeeded|pass
20261212-194528-crown-rc2-burst-ctl|succeeded|pass
20261212-194731-crown-ktop-s2|succeeded|pass
20261212-195447-cr11-e1-tool|succeeded|pass
20261212-214439-crown-rc2-burst-ctl2|succeeded|pass
20261212-214502-cr11-e2-tool|succeeded|pass
20261212-220533-crown-rc2-pc|succeeded|pass
20261212-220923-cr11-e2-kld-a-ctl|succeeded|pass
20261212-233212-cr11-fv|succeeded|pass
20261212-233212-cr11-gate-B|succeeded|pass
20261212-233212-cr11-gate-C|succeeded|pass
20261212-233212-cr11-gate-ctl|succeeded|pass
20261212-233212-cr11-held-B|succeeded|pass
20261212-233212-cr11-held-C|succeeded|pass
20261212-233212-cr11-held-ctl|succeeded|pass
20261213-041422-cr14-tune-corpus|succeeded|pass
20261213-041422-cr14-tune-mt|succeeded|pass
20261213-041615-cr14-corpus-D-r2|succeeded|pass
20261213-041615-cr14-corpus-D-r3|succeeded|pass
20261213-041615-cr14-corpus-Fnat-r2|succeeded|pass
20261213-041615-cr14-corpus-Fnat-r3|succeeded|pass
20261213-052607-cr14-mt-D-spec|succeeded|pass
20261213-052607-cr14-mt-D-spec2|succeeded|pass
20261213-052607-cr14-mt-Dnat|succeeded|pass
20261213-052607-cr14-mt-Fnat|succeeded|pass
20261213-052607-cr14-prefix-D-spec|unsuccessful|fail
20261213-052607-cr14-prefix-F-spec|unsuccessful|fail
20261213-052607-cr14-stream-D-nat|unsuccessful|fail
20261213-052607-cr14-stream-D-spec|unsuccessful|fail
20261213-052607-cr14-stream-F-nat|unsuccessful|fail
20261213-052607-cr14-stream-F-spec|unsuccessful|fail
20261213-062645-cr14-stream-D-nat-b|succeeded|pass
20261213-062645-cr14-stream-D-spec-b|succeeded|pass
20261213-062645-cr14-stream-F-nat-b|succeeded|pass
20261213-062645-cr14-stream-F-spec-b|succeeded|pass
20261213-063713-cr14-corpus-Fpf-r2|succeeded|pass
20261213-063713-cr14-corpus-Fpf-r3|succeeded|pass
20261213-063713-cr14-mt-Fpf|succeeded|pass
20261213-063713-cr14-prefix-Fpf|unsuccessful|fail
20261213-063713-cr14-stream-Fpf|succeeded|pass
```

## 15. Release closeout (CR-15, 2026-12-13): decision superseding section 14's deployment

Owner directive `RELEASE_CLOSEOUT_DIRECTIVE.md`; protocol `CR15_RC2_PROTOCOL.md` (prospective, frozen before any job); results `CR15_RESULTS.md`; upstream review `CR15_UPSTREAM.md`. Sections 1 to 14 stand unchanged, including the CR-13 family D verdict (REJECTED on rc-k8v5) and every precision-candidate rejection.

**Installed: profile `crown-rc2-pf8192` = `basalt-crown-rc2` (`549178402b35…`) + `--prefill 8192`, R0M-KV pack (`713ac2fb…`), incumbent serving line otherwise.** Qualified as release compatibility configuration (not a CROWN accuracy qualification; Gate v1/v2 FAIL; corpus 147/185). Rollback: profile `c072w-d8` (unchanged in the module; previous generation kept). NixOS commit `41f09c1`, generation `/nix/store/6w0645g2…-nixos-system-esnixi`, verified live: engine hash, banner `prefill=8192 … spec=8`, `/v1/models` loaded, both model ids, OmniRoute `vllm/qwen4-35b-a3b`.

- Corpus, 3 matched rounds each: F 1559.9, R 1560.5 (1.0004), Fp 1579.7 (1.0127), **Rp 1582.8 (1.0147)** median tasks/GPU-h; all 13 runs 147/185 with the same task ids.
- Greedy identity 70/70 on R, Rp, Fp, P1; tool behaviour byte-identical to the incumbent, 0 new critical failures; mtbench 22/22, replies identical on all four arms; Tier 0 isolation/rollback/prefix/serve on this engine identity pass; cancellation 4/4 at default prefill and 4/4 at 8192 (the incumbent cannot run the probe).
- Capacity: release 897,024 logical tokens (6 x 149,504, all experts resident). Tiered at FP32 indexer: 16x256K pass (4.19M held, 31,419 MiB peak); the 8M mixed shape is infeasible at FP32 (−5,909.5 MiB). CR-07's 8.39M needed the FP8 indexer.
- Cold vs warm (open finding, inherited, not waived): identical on F and rc2 at every spec and prefill. Cause located: not speculation (spec 0 = spec 8; unlike upstream #2300) and not the restore (warm = a non-reused read with checkpointing on, bitwise logits); the checkpoint boundary changes the prompt chunk partition, which changes QSA selections and logits of the rows after it. The CR-14 1.97-nat step had different cold and warm prompts.
- D r1 outlier: cause not established; disk contention excluded; kept in the record.
- Upstream: #2361 screened (no gain, not installed); #2545, #2509, #2511, #2553 do not apply to rc2 without porting upstream's restructured kernels/memory code.
