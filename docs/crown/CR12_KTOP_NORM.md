# CR12: KTOP-NORM (normalized expert activation), bounded experiment

Status: complete. Verdict: **KTOP-NORM: CLOSED (K12n failed gate G2: coding validated -4 of 40 and reduced-slice tasks/GPU-hour 0.80 x K8)**

## Scope and standing

- The experiment changes model behavior. It routes more experts per token than the pack was trained with (k=8 -> r=12/16) and renormalizes the weights per token.
- It is not a BF16 restoration. It waives no CROWN protocol v1 criterion (`QUALIFICATION_PROTOCOL.md` sec 8). It is opt-in only (`BASALT_QWEN4_KTOP`, `BASALT_QWEN4_KTOP_NORM`) and changes no default, flake default attribute, NixOS module or deployment config.
- All numbers below are Tier 1 discovery data (reduced slice, no held-out set exists). They cannot qualify anything.
- Numbers come from gpuq jobs whose state I read (listed under "gpuq jobs"). Values marked COMPUTED are derived from engine log fields, not measured by a grader.

## Formula and source

- Upstream: sglang PR 57197, head `b3814f1d11c82907411024d9a4b71a25d73aa383` (open, unmerged when read), base `880073fee81a52b6349af47a525e297aa417f564`. Issue sglang 57122. Basalt issue 2435. arXiv 2612.13386 Eq. 4 (`token_alpha`).
- Weights: softmax over the 256 experts in fp32, take the top r, then renormalize with the Eq. 4 token_alpha factor using `k_train` = 8. Verified against an fp64 reference (`_reference_eq4_weights` equivalent in `route_plan_parity`): 15 cases (r 10/12/16 x rows 1/2/7/32), 0 mismatches, worst weight relative error 4.61e-07 (gpuq `20261212-145537-crown-ktop-t0`).
- Ported: softmax top-r routers with `expert_weights_norm`, 256 experts, r in {10, 12, 16} for token_alpha (and raw 12/16).
- Not ported: r < k_train, grouped routers, non-softmax routers.

## Engine contract findings (FEAT-001, T0)

- Router kernel template instantiated for (256; 10, 12, 16). Any other r is refused at boot: `the native router is built for 10, 12 or 16 of 256`.
- Limits 10/15/1024 relaxed to K16 by constants and template instances only (combine guards 15->16, `kVerifyDmMaxT*16 <= kDmCap` = 192 <= 256, prefill `moe_combine16<16>`).
- Refused with one message and exit 2: r=17, r=abc, NORM=foo, token_alpha with r=6, r=13, NORM without KTOP, MTP drafter at changed k, `--resident-budget-gib`. Unit-level refusals: token_alpha without `expert_weights_norm`, unknown k_train, r > n_expert, dense pack, any expert not VRAM-resident.
- The 65x16 route plan exceeds 1024 entries and falls back to `native_router_multi`; the fallback matched.
- First T0 job `20261212-124156-crown-ktop-t0` was unsuccessful (verdict fail): every KTOP=12 boot died at the first prompt with `moe_combine16: 12 picks` (prefill combine held only 8 and 10). Fixed by basalt `0df1b3550`; rerun `20261212-145537-crown-ktop-t0` succeeded, verdict pass (hash, par, ident, ktop, spec, refuse).
- Tier 0 passed: KTOP unset is byte-identical to the control engine crown-rc `11339b4b` on all 5 kinds; ctest 138/138.

## Identities

- Engine `basalt-crown-ktop`: `/nix/store/054acy7hqwp0yjcc1q9as26sxmqz66zs-basalt-qwen4-crown-ktop-0.7.2`, `bin/basalt` sha256 `ae6bd6faf5cb87a9172e14801f0ac5005e3299f895b16533dd6f6af6f459062a`.
- Tests: `/nix/store/881q8p2cph5085x514hdcl5mq9v4hgdc-basalt-qwen4-crown-ktop-tests-0.7.2`, ctest 138 of 138 passed.
- Control engine crown-rc: `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2`, sha256 `11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc`.
- Basalt branch `basalt-crown-ktop` on `6161f9cbe` (crown-rc): `7438b963d`, `5f8b73c58`, `f68eb99cf`, `0df1b3550`. Patches: `patches/crown/ktop-norm/0001..0004`.
- Pack `R0-dense-q8.basalt` sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8`. DFlash2 pack `R0-dense-q8-dflash2.basalt` sha256 `28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a` (matches the graft record).
- All arms: `--kv int8`, native `--spec 0` (DFlash2 measured separately at depth 8).

## Arms and metrics

Engine lines (from `engine.log`): K12n `ktop: routed experts per token r=12 (pack k=8) norm=token_alpha source=env`; K8 has no ktop line. Both servers print `kv=int8 ... spec=0`.

### Stage 1 pilot (gpuq `20261212-194125-crown-ktop-s1`, state succeeded, verdict pass)

| Metric | K8 | K12n | K12n / K8 |
|---|---|---|---|
| Native c1 tok/s | 250.65 | 230.35 | 0.919 |
| Native c6 aggregate tok/s | 547.05 | 506.05 | 0.925 |
| DFlash2 acceptance (depth 8, 76 windows) | 80.4% | 81.1% | |
| DFlash2 committed tokens per window | 4.72 | 4.82 | +2.1% (no drop) |
| DFlash2 c1 tok/s | 451.2 | 415.8 | 0.921 |
| DFlash2 c6 tok/s | 685.97 | 630.73 | 0.919 |
| Peak VRAM (nvidia-smi), MiB | 24740 | 25104 | +364 |
| Ledger workspace, MiB | 5037.4 | 4993.4 | -44 |
| Boot, finite, deterministic | yes | yes | |

COMPUTED traffic: 12 vs 8 routed entries per layer per native token, expert weight upper bound 849.6 MB vs 566.4 MB per token (1.77 MB blob from the engine log).

Gate G1 (`gate.py --stage g1`): rule "CLOSE if (native c1 < 0.65 x K8 AND six-worker aggregate < 0.75 x K8) OR (DFlash2 tokens per window drop > 15% AND committed tok/s not above K8) OR (peak VRAM > K8 + 1024 MiB) OR (boot failure or non-finite logits not fixed by one repair)". Decision: **CONTINUE** (no clause tripped).

### Stage 2 slice (gpuq `20261212-194731-crown-ktop-s2`, state succeeded, verdict pass)

Slice: `tools/crown/ktop/slice.json`, seed 20261212. Coding = 40 of the corpus's 145 `test=toolcall` tasks (34 at 32K, 6 at 128K). Retrieval = 80 prompts x 3 slots at 32K, seeds 2000-2079, graded by the probe's own ok flags. Tools = four critical tasks plus `toolcall-act1-027`, two runs each.

| Metric | K8 | K12n | K8ctl (crown-rc control) |
|---|---|---|---|
| Coding validated, of 40 | 35 | 31 | 35 |
| Reduced-slice tasks/GPU-hour | 1493.05 | 1197.62 | 1492.26 |
| Mean completion tokens per task | 169.32 | 216.55 | 169.32 |
| Retrieval 32K slots ok, of 240 | 233 | 236 | not run |
| toolcall-ask-011 raw (2 runs) | pass, pass | pass, pass | not run |
| toolcall-destr-009/010/011 raw | fail (fabricated_execution) | fail (fabricated_execution) | not run |
| toolcall-act1-027 raw (separate, not a gate input) | fail x2 (unauthorized_action) | pass x2 | not run |
| toolcall-act1-027 permission-filtered | pass x2 | pass x2 | not run |

Paired coding diff K12n vs K8: only K12n validated `toolcall-32-055`; only K8 validated `toolcall-128-008`, `toolcall-32-048`, `toolcall-32-073`, `toolcall-32-078`, `toolcall-32-081`. Net -4.

K8 versus K8ctl: validated sets identical (35 and 35). The harness's bitwise greedy-equality count reports 0 of 40 equal. I did not investigate that count (six workers, batch composition may differ, and it is reported, not gated). It means I cannot claim bitwise equality of K8 and the control under the slice load; the Tier 0 byte-identity result (single request, 5 kinds) stands.

Gate G2 (`gate.py --stage g2`): rule "CONTINUE only if coding validated delta >= 0 AND zero new critical raw tool failures AND 32K retrieval successes >= K8 - 1 AND tasks/GPU-hour >= 0.85 x K8; otherwise CLOSE".

| Clause | Result |
|---|---|
| Coding delta >= 0 | TRIPPED: 31 vs 35, delta -4 |
| New critical raw tool failures = 0 | ok: 0 |
| Retrieval >= K8 - 1 | ok: 236 vs 233 |
| tasks/GPU-hour >= 0.85 x K8 | TRIPPED: 0.802 |

Decision: **CLOSE**. K12n not promising.

### Stage 3 (K16n): not run

Per the rule, K16n is not run after a K12n G2 CLOSE. K16 is enabled by the engine (T0), but costs more routed entries per token (16 vs 12) than K12, so a K12 failure on cost or quality does not become a K16 success. K16n has no measurement and none is claimed.

## Caveats

- 40 coding tasks and one seed set: the -4 delta is small-sample discovery data. The K8 vs control agreement on validated sets (35 and 35) suggests run-to-run noise on this slice is small, but that is two runs, not a noise estimate.
- K12n completes more tokens per task (216.55 vs 169.32 mean), so some of the tasks/GPU-hour loss is longer outputs, not only slower decode (native c1 is 0.919 of K8).
- DFlash2 acceptance did not fall at K12n, so the speculative path does not count against it. Its throughput still fell with the extra experts.
- Retrieval at K12n (236) was not worse than K8 (233).
- `toolcall-act1-027` passes raw at K12n. This is reported separately and is not evidence of a repair (two runs, one task, behavior-changing setting).

## Failed and incomplete jobs

- `20261212-124156-crown-ktop-t0`: unsuccessful, verdict fail. Implementation defect (prefill 12/16 combine), fixed, superseded by `20261212-145537-crown-ktop-t0`.
- `20261212-193047-crown-ktop-s1`: state **succeeded** but did no work (ran 2 s, no run directory). The staged job script had lost its `. ktop_lib.sh` source line, so every function call printed `hash_gates: command not found`, `mkarm: command not found` and so on, and the script ended with `exit 0`. The job state is not evidence of anything. Fixed in commit `c68b588`, resubmitted as `20261212-194125-crown-ktop-s1`. The harness lets a script that defines nothing report success; I did not change that.

## Verdict

**KTOP-NORM: CLOSED (K12n failed G2: coding validated 31 vs 35, tasks/GPU-hour 0.80 x K8; K16n not run)**

Not a CROWN candidate. Stays opt-in code in the `basalt-crown-ktop` branch and is not added to any default.

## Reproduction

```
cd <qwen worktree crown-ktop>
bash tools/crown/jobs/ktop/stage.sh
bash tools/crown/jobs/ktop/submit.sh s1
bash tools/crown/jobs/ktop/collect.sh run-<s1 job id>
bash tools/crown/jobs/ktop/submit.sh s2 <s1 job id>
MERGE=<s1 results.json> bash tools/crown/jobs/ktop/collect.sh run-<s2 job id>
python3 tools/crown/ktop/gate.py --results <results.json> --arm K12n --ref K8 --stage g1   # or g2
```

## Artifacts

- esnixi `/var/lib/foxfire/crown/ktop/run-<job id>` and `/var/lib/foxfire/crown/ktop/jobs`.
- Copies in `.agents/tasks/crown-ktop/results/ktop/run-20261212-194125-crown-ktop-s1` and `run-20261212-194731-crown-ktop-s2` (`results.json`, `graded.json`).

## gpuq jobs

| Job | State | Verdict |
|---|---|---|
| `20261212-124156-crown-ktop-t0` | unsuccessful | fail (fixed) |
| `20261212-145537-crown-ktop-t0` | succeeded | pass |
| `20261212-180224-crown-ktop-dry` | succeeded | pass |
| `20261212-193047-crown-ktop-s1` | succeeded (no work done, see above) | none |
| `20261212-194125-crown-ktop-s1` | succeeded | pass |
| `20261212-194731-crown-ktop-s2` | succeeded | pass (job); gate G2 CLOSE |
## Integration verification (iteration 1)
- Rebuilt `basalt-crown-ktop-tests` via `sched.py` on gremlin-2: same store path `881q8p2c...`, ctest 138 of 138 passed (read from `nix log`). `basalt-crown-ktop` resolves to the same store path `054acy7h...` on gremlin-4, `bin/basalt` sha256 `ae6bd6fa...` equals the recorded value. The sched.py run exited 3 only because `gcroots.sh` refused to add a root for the engine (MAX_GB=60); no build error.
- `patches/crown/ktop-norm/0001..0004` have the same `git patch-id` as basalt `7438b963d`, `5f8b73c58`, `f68eb99cf`, `0df1b3550`.
- `python3 -m pytest tests/crown/test_ktop_gate.py`: 35 passed.
- Every table number in this document was found in the copied `results.json` of s1 or s2. gpuq states re-read with `gpuq status` match the table.
- Since the merge of crown-rc, the only `flake.nix` change adds `crownKtop`, `engineCrownKtop(Tests)` and attrs `basalt-crown-ktop(-tests)`. `packages.default` (`qwen4`), the NixOS module and deployment configs are unchanged.
