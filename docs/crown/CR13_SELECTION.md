# CR-13 selection (CROWN terminal directive section 12)
Date 2026-12-13. Protocol: `QUALIFICATION_PROTOCOL.md` (CROWN protocol v1, frozen, not edited). Family D protocol: `CR13_D_PROTOCOL.md`, committed at `81177b9` before any D grade was read or any D job was submitted by this step.
## Decision
**No precision candidate qualifies. The selected default stays the incumbent `c072w-d8` (family F), unchanged. The ranked fallback list has one qualified entry.** A deploy step has nothing to switch to: it deploys nothing and verifies the incumbent endpoint. No criterion was weakened and no stretch miss was treated as a failure.
| rank | configuration | status | role |
|---|---|---|---|
| 1 | F incumbent `c072w-d8`: engine `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, bin/basalt sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5`; pack R0M-KV `Qwen4-35B-A3B-NVFP4.basalt` sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c`; flags `--max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2 --health-loading 503`, env `BASALT_QWEN4_PROMPT_WHOLE=1` | known-good production endpoint, the reference of this selection. It does not meet the CROWN accuracy objectives (corpus 147/185 against 157, Gate v1 and v2 FAIL) | default coding, automatic routing |
| none | no second qualified configuration exists | | |
The next entries in the directive's chain are closed: "next precision candidate" (A, B, C all fail mandatory criteria), "compatibility configuration D" (fails its protocol, below), then the incumbent.
## Candidate table (families A to F)
All families on the 185-task corpus, `--spec 8 --drafter dflash2`, greedy, FP32 indexer, `--max-context 149504 --max-running 6`, same harness and grader (`analyze.grade_one`, task validates at score 1.0), regraded here by `tools/crown/t2_taskdiff.py` (`results/crown/CR13/corpus_r1_taskdiff.json`). Engine for A to D: `basalt-crown-rc-k8v5` (sha256 `7ff2705f...c62c4`). F runs on c072w. tasks/GPU-h = validated / (L6-full wall_s / 3600).
| family | KV | corpus | wall s | tasks/GPU-h | E4 (needs 705) | new critical tool failures | held-out | verdict |
|---|---|---|---|---|---|---|---|---|
| A INT8 | int8 | 156 (repeat 154) | 516.6 | 1087.1 | 700, p 0.0669 | act1-027 raw, sc-006 raw+filtered | fail | REJECTED: criteria 1, 4, 5, 9 |
| B K8V5 | k8v5 | 170 | 635.9 | 962.4 | 703, p 0.1917 | act1-027 raw; ch-015, ch-016, sc-018 raw+filtered | fail | REJECTED: criteria 4, 5, 9 (2 unmeasured: E3, one isolation job) |
| C NVFP4 | nvfp4 | 162 | 508.2 | 1147.6 | 695, p 0.0073 | act1-027 raw; ch-016, rs-017, sc-006 raw+filtered | fail | REJECTED: criteria 4, 5, 9 (2 unmeasured) |
| D R0M-KV on the integrated engine | nvfp4 | 145 | 389.8 | 1339.1 | not run | not run | not run | REJECTED by its own protocol (D1, D2); no accuracy claim |
| E partial dense restoration | int8 | not run | | | E2 screen 120/120 vs 117/120 | E1 act1-027 raw fails, act1-026 regresses | | CLOSED in screen: E1 stage 1, E2 KLD rule missed by 0.000024 (subset +0.004281 vs half-width 0.004257) |
| F incumbent | nvfp4 | 147, 147, 147 (r1, r2, r3) | 338.5, 337.2, 337.6 | 1563.4, 1569.4, 1567.5 | reference | reference | reference | selected default |
Per-task corpus differences against F (McNemar exact, two-sided): D 3 vs 5 (p 0.73); A 20 vs 11 (p 0.15); B 29 vs 6 (p 0.0001); C 24 vs 9 (p 0.014). B and C raise the validated count above 157, but at 0.61x and 0.73x of F's tasks/GPU-h, and neither is FP32-level on retrieval.
Section 12 applied in order. Step 1, reject unresolved mandatory failures, correctness regressions and unsafe tool execution: A, B and C each have reproduced new critical tool failures (criterion 5), retrieval below 705 (criterion 4) and a held-out failure (criterion 9). Those are CROWN protocol section 8 mandatory items and stay unresolved after the bounded repairs. D fails its frozen compatibility rule. E is closed. Steps 2 to 5 (accuracy objectives, tasks/GPU-h, multi-turn latency, capacity, simplicity) therefore rank only F. For the record, if step 1 were waived (it is not), accuracy would order B, C, A, and tasks/GPU-h would order F, D, C, A, B.
The corpus corroborates and does not contradict the CR06 attribution: the dense restoration reproduces `act1-027` raw at every KV (CR06 factorial, CR11 gate). Multi-turn latency (`MULTITURN_BENCH.md`) is saturated at 22/22 on both engines and does not separate candidates.
## Family D protocol result (`CR13_D_PROTOCOL.md`)
| check | result |
|---|---|
| D1 corpus validated >= lowest incumbent count (147) | **fail**: 145/185. Tasks F validated in run r1 that D did not (compared with r1 only; r2 and r3 also give 147): `needle-128-002`, `toolcall-32-029`, `toolcall-32-051`, `toolcall-32-100`, `toolcall-32-123`. Cause not investigated (not needed for the decision). D validated 3 that F did not (`codeedit-32-014`, `toolcall-32-005`, `toolcall-32-093`). |
| D2 tasks/GPU-h >= 0.98 x incumbent median (1567.5) | **fail**: 1339.1, 0.854x. Wall 389.8 s against 337.6 s (+15.5 %). No net benefit |
| D3 to D8 | not run. D1 and D2 already decide the verdict under the frozen rule, so no GPU time was spent. Existing evidence, recorded and not used to override: Tier 0 of `basalt-crown-rc` and `basalt-crown-rc2` on the R0M-KV pack (greedy identity against crown-up, resident vs tiered, prefix reuse identity, serve checks all pass), CR11 `inert` (rc vs rc-k8v5 on R0M-KV, 70/70 items equal), DFlash2 acceptance 79.2 % and 4.65 tokens per window |
Verdict: D is REJECTED for the fallback chain. `job_cr13_d.sh` (D3, D4 tool and greedy comparison) is committed and was never submitted. Unmeasured D rows are not claimed as passes.
## Profiles
| profile | configuration | status |
|---|---|---|
| default coding | F incumbent `c072w-d8` | **qualified in the operating sense: known-good, selected, the only entry for automatic routing.** Not CROWN-protocol qualified (corpus 147 < 157, Gate v1 and v2 FAIL) |
| high-capacity long context | the CROWN elastic engine (BASIN, 8.39M mixed logical tokens, 20 decoding, all experts resident, CR-07) | **no qualified profile.** The only qualified-looking pack for it, D (R0M-KV), fails its protocol. Elastic capacity with C or B packs is experimental |
| optional higher-fidelity | dense Q8_0 pack at int8, k8v5 or nvfp4 | **no qualified profile**, all fail criteria 4, 5, 9 |
| experimental, never in automatic routing | in order of fewest reproduced critical failures: A (int8: act1-027 raw, sc-006), C (nvfp4, capacity-preserving: act1-027, ch-016, rs-017, sc-006), B (k8v5, best accuracy: corpus 170, E4 703, but act1-027, ch-015, ch-016, sc-018). Also opt-in code: rc2-pc (#2434), KTOP-NORM (closed), 24K draft list | experimental |
Failed items, listed so the evidence stays visible: criterion 4 (retrieval) for A, B and C; criterion 5 (critical tools) for A, B and C; criterion 9 (held-out); criterion 2 (E3) not run for B and C; Gate v2 retrieval cells not run for any candidate.
## Engine and pack identities
| item | identity |
|---|---|
| engine (deploy family) | `basalt-crown-rc2`: `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`, bin/basalt sha256 `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec`. It landed (crown-rc + #2378 + #2436/#2433 + #2415) and passed Tier 0: gpuq `20261212-171849-crown-rc2-tier0b` succeeded, verdict pass (the first Tier 0 `20261212-132126-crown-rc2-tier0` was unsuccessful for a c08 grader defect, kept). Not used by any candidate in the table: A to D were measured on `basalt-crown-rc-k8v5` (rc plus K8V5, sha256 `7ff2705f...c62c4`). No selected configuration uses it, since the selected default is the incumbent c072w engine. |
| fallback engine of the CROWN line | `basalt-crown-rc`: `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2`, sha256 `11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc` |
| optional experimental attr | `basalt-crown-rc2-pc` (#2434): `/nix/store/vrw2g8b3vj3p0qp5cj2hyc3nsyngx7bq-basalt-qwen4-crown-rc2-pc-0.7.2`, sha256 `01ba0b4a56d8d134b5f6bebbae195e2a3c0f3e5e7391ea74f9f15d603b2350cb`; job `20261212-220533-crown-rc2-pc` succeeded, pass. Not deployed |
| selected default pack (R0M-KV) | sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| DFlash2 dense pack (A, B, C) | `crown-final/R0-dense-q8-dflash2.basalt` sha256 `28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a`; base `R0-dense-q8.basalt` sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8` |
## Upstream and bounded experiments
- CR04C: #2378, #2433 (as #2436) and #2415 are in rc2. #2418 was not ported (its test depends on an absent upstream commit). #2434 is the experimental `rc2-pc` (TTFT n=32 -19.4 % beyond A/A, identity, logprob, cancel and prefix pass). #2415 does not close the 32x256K DFlash2 deficit (-871.1 MiB).
- CR12 KTOP-NORM: closed at gate G2 (coding 31 vs 35, tasks/GPU-h 0.80x K8; K16n not run). Opt-in code only, no default changed. Source: commit `41c7bdb` (`docs/crown/CR12_KTOP_NORM.md`, on the branches `overclock` and `crown-packs`, not yet on main when this was written).
- F6 closed negative (CR02B). K8V5 is integrated and correct (CR-07B) and is rejected here on behavior, not on storage.
## Consequences for later steps
1. Deploy: no switch. Verify the live incumbent identity (engine sha256 above, pack sha256 above, `foxfire-qwen4-run` hash gate), health, OmniRoute routing, and record the rollback (unchanged). Do not route to A, B, C or D.
2. The final report states the verdict honestly: CROWN delivered integrated engines (`crown-rc`, `crown-rc2`, `rc2-pc`), elastic memory, prefix reuse and a measured accuracy map, and no configuration that improves on the incumbent under protocol v1. Open items for future work: the dense-restoration tool regression (`act1-027`), retrieval at 700 to 703 against 705, and the DFlash2 dense pack's throughput cost (0.61x to 0.73x of F).
3. If an owner later accepts a different tradeoff, B and C are the first candidates to re-run with the missing E3 and isolation jobs. That decision is not made here.
## Evidence
- `docs/crown/CR13_D_PROTOCOL.md`, `results/crown/CR13/corpus_r1_taskdiff.json`
- `docs/crown/CR11_FINALISTS.md`, `results/crown/CR11/` (including `job_reads.txt`), `docs/crown/CR04C_UPSTREAM.md`, `docs/crown/CR06_QUALIFICATION.md`, `docs/crown/CR07B_K8V5.md`, CR12 as above
- Corpus runs read on esnixi: `/var/lib/foxfire/overclock/a01/r1/{crown-A,crown-B,crown-C,crown-D,oc-c072w-D8}`, `r2/oc-c072w-D8`, `r3/oc-c072w-D8` (fetched to `/tmp/crown3raw/a01`, not committed). gpuq states read: `20261212-161813-cr11-corpus-{A,B,C,D}`, `20261212-182113-cr11-corpus-A-r2` succeeded; `20261212-171849-crown-rc2-tier0b` succeeded. The candidate's `E4`, tool and held-out numbers are CR11's, from jobs listed in `CR11_FINALISTS.md`; this step did not rerun them.
