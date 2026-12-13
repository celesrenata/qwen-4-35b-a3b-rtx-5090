# OPERATION PHOENIX: final report (tranche 1)

Date 2026-12-13. Directives: `DIRECTIVE.md` (governing "PRESERVE THE MONSTER" over the PHOENIX specification). GPU time used: **3.94 GPU-hours over 37 gpuq jobs** (budget 12). Everything is committed locally (qwen repo `main`, flake branch `phoenix2`, NixOS repo on esnixi); nothing is pushed.

## Outcome
- **Default unchanged: `crown-rc2-pf8192`** (rc2 `54917840…`, R0M-KV `713ac2fb…`, 6 x 149,504, NVFP4 KV, FP32 indexer, DFlash2 8, `--prefill 8192`). No candidate improved intelligence without breaking the governing directive's performance constraints. Rollback targets unchanged (`c072w-d8`, previous generations).
- **New qualified profile H, installed as selectable (not default, not auto-routed): `crown-rc2-hc16x256k`** = rc2 with BASIN tiering at the FP32 indexer, 16 x 262,144 = **4,194,304 logical tokens** (4.7x the default), all 10,240 experts resident. Corpus 147/185 with the same task ids as the default, E4 706/720 (FP32-level), greedy identity 70/70, mtbench 22/22, single-stream 1.002x, aggregate 0.96 to 1.01x; validated productivity on the prompt-heavy corpus 0.834x, which is why it is not the default. Its system build is `/nix/store/fgx54i8s…-nixos-system-esnixi` (rooted); NixOS commit `f819100`. `CAPACITY_PROFILE.md`.
- Capacity categories: deployed 897,024; **qualified 4,194,304 (FP32)**; experimental 8.39M to 12.58M (FP8 indexer, CR-07), still not qualified.

## Findings by workstream

| workstream | question | result | status |
|---|---|---|---|
| A1 patch inventory | what of rc2's 58 patches is upstream now? | 10 identical or merged upstream, 32 apply to main, 16 conflict; BASIN, CROWN elastic memory and prefix reuse are non-redundant; the Basalt branch named `crown-rc2` is not the deployed engine | done, `LOCAL_PATCH_INVENTORY.md` |
| A2 upstream baseline | is modern upstream faster? | v0.7.3 still latest; main `cd902c8`. Main's kernels are faster (+7.1 % single-stream, +3 to +8 % aggregate, +3 to +5 % prefill) but its serving lacks the one-part prompt read: corpus 0.858x, 143 to 144 validated; numerics changed (49 of 70 greedy hashes) | done, `UPSTREAM_BASELINE.md` |
| A3 step 1 | main + one-part read (U+W) | **1.022x productivity, but 144/185 in every run (−3)**: below the pre-registered 146, so the full subsystem port was not started | closed for this tranche |
| A4 PR queue | merged upstream? | #2361, #2545, #2509, #2511, #2553, #2434, #2418 all still open | recorded |
| B1 accuracy factorial | does K8V5 on the fast weights help? | matched (no PROMPT_WHOLE): P00 145, **P01 152 (+7)**, P02 162, P03 170, near-additive; with the production env P01 151 vs 147 (+4). Cost: 0.758x productivity, **single-stream 0.917x**, prefill 0.70x | **closed** (single-stream below 95 %) |
| B (selective dense) | can one cheap tensor class recover R0's +10? | evidence collected: R0M-KV keeps dense/head/HC in INT8/FP8 sections, R0 (Q6_K dense) 157 at 0.75x; QSA projections give the largest per-class BF16 gain. Not built: a mixed pack needs engine support for Q8_0 QSA projections beside `dense_i8` | **open**, the one remaining accuracy hypothesis |
| C QSA partition | why do cold and warm reads differ? | not speculation, not restore, not boundary alignment (rejected), not the two-pass scorer, not top-k tie-breaking (rejected: scores already differ at position 3 in the first QSA layer). The prompt path is **not row-count (batch) invariant**; projection GEMMs are the prime suspect | open finding, mechanism narrowed; `QSA_PARTITION_ANALYSIS.md` |
| D FP8 indexer | why does FP8 look viable elsewhere? | vLLM stores the same unit-scale E4M3 normalised pooled key and validates against a BF16 path on task benchmarks. FP32 noise floor: a partition change moves E4 by 2 slots (706), while FP8 loses 15 and CROWN's scaled/FP16 variants 5 to 9 | **closed** (no concrete hypothesis left); `INDEXER_NOISE_FLOOR.md` |
| E profile | where is the time? | PROMPT_WHOLE is worth +19 % on the corpus; K8V5's cost is prefill (older gather kernel) and 8 % decode; tiered H costs 14 % prefill | `PERFORMANCE_PROFILE.md` |

## Corrections to the CROWN record (CROWN documents not edited)
- The CR-13 family D "r1 outlier" (145, 389.8 s) was a configuration difference: that run, and every CR-11 corpus arm (B 170, C 162, D 145), ran without `BASALT_QWEN4_PROMPT_WHOLE=1`; the incumbent runs had it. Reproduced by B1 P00 n1/n2 (145, 143; 398, 402 s). The CR-11 throughputs are therefore not comparable with the incumbent's without this correction.
- CR-07's 8.39M and LEVIATHAN's 9.4M/12.6M capacities were all measured with `--indexer fp8` (capacity tool default), not at the release indexer.

## Harness and infrastructure fixes made
- Telemetry once per second for every decisive job (SM/memory clock, temperature, power, throttle reasons, utilisation, VRAM, host memory): `tools/phoenix/telemetry.sh`. No run met the disturbance rule.
- The greedy-identity job now fails when a probe mode did not load (job `20261213-113938` had passed with neither mode loaded).
- Upstream main needs three packaging changes to run under Nix (no uv sync, RUNPATH for NVML/driver/cuBLAS 13, `BASALT_PYTHON_VERSIONS=any`); `UPSTREAM_BASELINE.md`.
- gpuq orders same-second ids by name: jobs are now submitted one per second.

## What would move the frontier next (not started; each needs its own pre-registration)
1. **Selective dense restoration on the fast pack** (hypothesis B): engine support for Q8_0 QSA projections beside `dense_i8`, then a corpus/stream screen. The only remaining accuracy candidate with a plausible cost inside 5 %.
2. **Upstream port with numerics matched**: U+W already shows +2.2 % productivity; the −3 tasks come from changed numerics (49/70 greedy hashes). Finding which upstream kernel change moves the corpus (bisecting main against rc2 on the 12 lost tasks) would decide whether the port pays.
3. **QSA/prompt batch invariance**: instrument the projection GEMMs per row count; the grid-aligned-checkpoint mitigation is a bounded engine change if reproducibility of warm reads becomes a requirement.
4. **Profile H prefill**: H loses 14 % prefill in the tiered path; that is the cost that keeps 4.19M tokens out of the default.

## Not done
Layer 5 of the evaluation protocol (engineering-capability suite) is specified, not built (`EVALUATION_PROTOCOL.md`); no claim is made on it. OmniRoute still advertises 128,000 context and caps the connection at 4 concurrent requests for this endpoint (the engine serves 149,504 and 6); changing that awaits the owner's go-ahead.
