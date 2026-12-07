# PHOENIX FEAT-003: candidate dependency graph

Purpose: show which PHOENIX candidates depend on which, which exclude each other, which can be tested alone, and in what order a later authorised GPU window should take them. It synthesises FEAT-001 (baseline, patch audit, UP07-R0D build) and FEAT-002 (pull request, prefill, pack, DFlash 2 and ninfer analyses). It adds no new upstream facts except where stated. Nothing here was run on a GPU, and no performance is claimed.

Tags: **[V]** verified in a file, git or build output (cited); **[C]** derived by reasoning from [V] facts; **[H]** hypothesis; **[U]** unknown.

Common reference: baseline `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9` ("B"), selected in `UPSTREAM_CORRECTNESS_AUDIT.md`. Fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`. Rejected: `v0.7.0` `bf55f01d0fcaa512f683524e24eaae744f4209d8` (lacks `97c10413a41a014a9163adab86623cc8c01d2a07`, the #1540 fix, which R0/R0D exercise).

## 1. Nodes

| id | candidate | engine source | patches / change | pack | toolchain | state |
|---|---|---|---|---|---|---|
| CTRL | current production reference | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` | `series.upstream-wildfire2` and earlier | R0 / R0D | CUDA 13.3 | exists; all existing evidence is on it |
| UP | assimilation candidate (0.6.2 line) | `bd2629131020bb88677af5a065a3d0046126d9ba` | `series.upstream-wildfire2` | R0 / R0D | 13.3, or 13.5 as `basalt-upstream-cuda135` | exists; no 0.7.0 fixes |
| **U7** | **UP07-R0D** | B | `series.up07-r0d` = 0004, 0020, 0021, 0022, 0023 | R0 / R0D unchanged | 13.3 | built, `basalt-up07-r0d` `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0`; cpu-tests 117/117 [V, FEAT-001] |
| U7-135 | UP07-R0D on CUDA 13.5 | B | same series | same | 13.5.37 | built, `basalt-up07-r0d-cuda135` `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0`; no cpu-tests variant; static audit in `CUDA135_SM120_AUDIT.md` |
| G1 | U7 + PR #1494 | B + head `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9` | PR code diff (code-only diff; the docs hunk is dropped) | R0 / R0D | 13.3 | not built. Whole-diff `git apply --check` fails only in `docs/precision/qwen4-35b-a3b.md`; code-only diff applies; `git merge` conflicts only in that docs file [V, FEAT-002] |
| G2 | U7 + PR #1445 | B + head `bb0270b3072124695c035294e596919919582046` | PR diff | R0 / R0D | 13.3 | not built. Diff fails `apply --check` at `qsa_dec_fused_body.inc:351` (context drift); `git merge` and `--3way` are clean [V, FEAT-002] |
| G3 | U7 + PR #1554 | B + head `12188917f1fd661dd59e5cf9653580fc773e1998` | PR diff | R0 / R0D | 13.3 | not built. Applies cleanly [V, FEAT-002] |
| G4 | #1554's in-merge inverse Hadamard on top of #1494 | G1 + manual port | new patch we would write | R0 / R0D | 13.3 | does not exist. #1554's own text says that if #1494 or #1445 lands first, what remains is the in-merge tail and `q4_0` [V, FEAT-002]. Pairwise merges conflict (below), so G4 is new engineering [C] |
| D2 | DFlash 2 drafter | any of U7, G1 to G4 | runtime selection (`--drafter dflash2`), no code change; diagnostics need `dflash2_repr_check.py` rule `requested=stored`, and replacements for 0016/0019 | R0D (BF16 drafter, no draft vocabulary, read as stored) | any | selection works by source; never run [V source, FEAT-001/002] |
| X135 | CUDA 13.5 | any | flake `cuda135` toggle | any | 13.5.37 | built for U7 only |
| PK0 | packs R0 / R0D unchanged | n/a | none | R0 `qwen4-radixark-nvfp4-text.basalt`, R0D `...-dflash2.basalt` | n/a | on disk; hashes recorded (`MODEL_PACK_COMPARISON.md`). Load on U7 verified by source only |
| PK1 | R0-I8: a new-form pack derived by our converter from the RadixArk checkpoint | n/a | converter run (`--dense-i8 only --head-i8 --hc-fp8 --drafter ...`) | new file, own identity | n/a | not made. Expert section must hash-equal R0's (`36bf0e63e417e5722e671de32428b630eaaf3f316ece366537900d72594a0827`) before being called the same expert model [V procedure, `MODEL_PACK_COMPARISON.md` section 5] |
| PK2 | community pack (kaushikvira) | n/a | none | experts hash equals R0's; other sections differ | n/a | identity candidate only, never a source for R0D |
| PK3 | official jesdga pack | n/a | none | experts hash `eaab0e0a62f349fff69c8d7d283d9cd6f5ce75240a0b07ada3fc34b3bb9e3130` differs from R0 | n/a | another model for qualification purposes; excluded |
| CH | prefill chunk restored to the engine default (16,384 when all experts resident) | B | command line only (drops patch 0003's reason) | any | any | configuration, not code [H, `PREFILL_ARCHITECTURE_COMPARISON.md` H-A] |
| N1 | ninfer-derived ideas: side-stream chains, selected PDL chain forms | B | new patches we would write | R0 / R0D | any | idea only; ninfer-all is Apache-2.0, master `7f7481b205f280c85d9b6581c968f9132a431811`; PR #656 merge `0a557e24249e7d0fc3141054edcaf1e69eb1bed3` "no GPU ran the final tree" [V, FEAT-002] |

## 2. Graph

```mermaid
graph TD
  CTRL["CTRL 53aa09a656f1d754ac9bdcc9ed01a174c100c1ac (production reference)"]
  UP["UP bd2629131020bb88677af5a065a3d0046126d9ba"]
  B["baseline B a8c99e072946458da9744423202cb2d3795cefa9"]
  U7["U7 UP07-R0D (built, 13.3)"]
  U7135["U7-135 (built, 13.5)"]
  G1["G1 U7 + #1494 5d2eff8b936f4ceb9051a7509d0b22416dcccdc9"]
  G2["G2 U7 + #1445 bb0270b3072124695c035294e596919919582046"]
  G3["G3 U7 + #1554 12188917f1fd661dd59e5cf9653580fc773e1998"]
  G4["G4 #1554 tail on #1494 (new work)"]
  D2["D2 DFlash2 runtime variant"]
  CH["CH prefill chunk default"]
  N1["N1 ninfer ideas"]
  PK0["PK0 R0 / R0D unchanged"]
  PK1["PK1 R0-I8 derived pack"]
  PK2["PK2 community pack"]
  PK3["PK3 official pack (excluded)"]
  X135["X135 CUDA 13.5 toggle"]

  CTRL -. "numerical reference data" .-> U7
  UP -. "superseded; lacks 97c10413a41a014a9163adab86623cc8c01d2a07" .-> B
  B --> U7
  PK0 --> U7
  U7 --> U7135
  X135 --> U7135
  U7 --> G1
  U7 --> G2
  U7 --> G3
  G1 -. "mutually exclusive" .- G2
  G1 -. "mutually exclusive" .- G3
  G2 -. "mutually exclusive" .- G3
  G1 --> G4
  G3 -. "port of tail" .-> G4
  U7 --> D2
  G1 --> D2
  G2 --> D2
  G3 --> D2
  U7 --> CH
  U7 --> N1
  PK0 -. "compare against" .-> PK1
  PK1 -. "pack axis, after engine axis" .-> U7
  PK2 -. "expert hash equal; other sections differ" .-> PK1
  PK3 -. "different experts" .-> PK0
```

Solid arrows are "builds on / needs". Dotted arrows are comparisons or exclusions.

## 3. Dependencies, conflicts, overlaps

| relation | between | basis | tag |
|---|---|---|---|
| needs | U7 on B and on `series.up07-r0d` | built | [V] |
| needs | G1, G2, G3 on U7 | all three merge-bases are older than B (`7e853f4c6dae8096d9bdd88f7826e3b06215c943`, `a4c46abf8a0b1fc7850bba8bcd31e68de764b027`, `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2`) and code applies or merges onto B | [V] |
| needs | patch 0010 (f6 scale search) on a kernel layout compatible with the PR | 0010 fails on B + #1494 (`kv_q4.cu` fwht256 refactor); applies on B + #1445 and B + #1554. 0010 is not in `series.up07-r0d` today (series is 0004, 0020 to 0023), so this matters only if 0010 is re-adopted | [V] |
| needs | D2 on `dflash2_repr_check.py` `requested=stored` rule | open item from FEAT-001: without it the R0D load check cannot pass on U7 | [V] |
| needs | D2 diagnostics on replacements for 0016 and 0019 | the draft-keep rule they log was replaced upstream (`a6052564e7bd0a3009f4dc7c54655f2f619f0959`, `c30aefe1ddb8fddad07b7cdb720722ce20cf4627`, `70a26c2707da2c87fbca5c5f47f8410f71fd6566`); no replacement exists | [V] |
| mutually exclusive | G1, G2, G3 pairwise | pairwise merges conflict in `kv_batch.hpp`, `batch_sessions.cpp`, `record_qsa.cpp` and tests; #1494 against #1554 also in `fwht256.cuh` (add/add) and `qsa_dec_attn*` | [V, FEAT-002] |
| same idea, three implementations | admission of rotated 4-bit slots into batch windows | one claim, counted once; the three speedups are not additive | [V] |
| unique to one | NVFP4 v3 prompt kernel: #1494. In-merge inverse Hadamard: #1554. Separate Q4 segment launcher: #1445 | `NVFP4_BATCHING_PR_COMPARISON.md` section 2 | [V] |
| touches single-agent path | G3 (#1554) changes the solo and MTP merge | the 312.7 / 474.7 tok/s single-agent references need re-checking after adoption | [V source, H effect] |
| no pack dependence | G1, G2, G3 | none reads a pack section, tensor type, converter version, `hc_*`, `dense_i8` or `head_i8` | [V, FEAT-002] |
| engine-vs-kernel confound | U7 against UP | baseline contains `e87ee046973a806e0c6a7c88a729b688a18b5e07` (W4A16 tensor-core expert tiles) that UP lacks; decode differences mix engine and expert-kernel changes | [V] |
| pack vs engine confound | PK1 against PK0 | switching to a new-form pack turns on `dense_i8`, `head_i8`, `hc_fp8` fast paths that R0 lacks; an engine delta cannot be separated from a pack delta unless the pack axis is varied alone | [C] |
| toolchain axis | X135 against any | nvcc, cudart, cuBLAS, nvrtc and CCCL change together; no per-component attribution | [V, `CUDA135_SM120_AUDIT.md`] |
| path change | admission (G1 to G3) switches the NVFP4 slots from `turns` solo windows to shared windows; DFlash 2 slots then use the batch drafter path too | a GRIDLOCK difference may come from the drafter path, not only verify attention | [H, `DFLASH2_UPSTREAM_ANALYSIS.md`] |
| memory | admission activates batch-window rows (336 + 24 MiB) for NVFP4; none of the three PRs adds device allocations | `CONTEXT_MEMORY_MODEL.md` section 3 | [C] |
| ninfer N1 vs batching | N1 touches the graph-captured decode path that G1 to G3 also change | "should not be combined with a KV batching candidate in one cell" | [V, `TENSORFIRE_NINFER_ANALYSIS.md`] |

## 4. Independent testability

| candidate | can be tested alone against | needs which others first | first discriminating question |
|---|---|---|---|
| U7 | CTRL, on R0/R0D, same flags | none | does the 0.7.0 engine load R0/R0D, and are greedy ids and per-token logit agreement within the gate of the existing reference data (`PHOENIX_QUALIFICATION_PLAN.md` stage 0)? |
| U7-135 | U7 | U7 passes stage 0 | same token ids on both toolchains (ABBA); throughput is never a pass criterion |
| G1, G2, G3 | U7, one per run | U7 passes stage 0 and the NVFP4 baseline cells exist | baseline against baseline + admission at the same `--max-context` and KV: separates KV representation from configured context (`GRIDLOCK_SOURCE_ANALYSIS.md` H1 to H3) |
| G4 | G1 | G1 outcome and a port | only if G1 admits and #1554's tail has a separately measurable effect |
| D2 | the MTP variant of the same engine | U7 loads R0D; `requested=stored` rule; accounting by `throughput_accounting.py` with committed tokens per window | tokens per window and committed per verify round next to acceptance, because the draft rule changed |
| CH | U7 with `--prefill 256` against default chunk | U7 stage 0 | one change only: chunk; fp16 against NVFP4 KV at the same chunk |
| N1 | U7 | after a winning batching candidate is chosen | each idea in its own cell |
| PK1 | PK0 on the same engine | engine axis settled; PK1 built and expert hashes equal | per-tensor-class numerical comparison (KLD or logit RMS), not file equality |
| PK2, PK3 | not tested | n/a | PK2 only as a PK1 cross-check of the expert hash; PK3 excluded |

## 5. Ordering

1. **Stage 0, CPU and one short hold:** U7 against the existing numerical reference data on R0/R0D (the identity set of `CHECKPOINT_IDENTITIES.md`). A U7 that fails this blocks everything. Before it: add the `requested=stored` rule (CPU) so the R0D check passes.
2. **Toolchain axis (cheap, orthogonal):** U7-135 against U7 with identical token ids. Add a `-cpu-tests` output for 13.5 first (CPU, builder only).
3. **GRIDLOCK axis:** U7 baseline cells to settle KV against context, then G3, G1, G2 one at a time against the same cells. Order by risk to existing references, lowest first: G1 (decode half is the admission only, code applies, adds an sm_120a library and a docs conflict to resolve), G2 (merges clean, nothing unique beyond G1/G3), G3 (touches solo and MTP merge). If two PRs both pass, choose by evidence; do not combine them, since they cannot be stacked.
4. **Speculation axis:** D2 against MTP on the winning engine.
5. **Prefill axis:** CH on the winning engine (independent of 3 and 4; its cells must not also change KV, toolchain or PR).
6. **Pack axis:** PK1 only after the engine choice. A pack change attributed to engine speed is wrong by construction [C].
7. **N1** last, one idea per cell.

Reason for engine before pack: R0/R0D are the identities our reference data and tokenizer sections belong to; the baseline's 0.7.0 fixes explicitly address their `hc_bf16` shape (`MODEL_PACK_COMPARISON.md` conclusion 1).

## 6. Not carried

Patches 0014, 0016, 0018 and 0019 are INCOMP (FEAT-001): stage-dump, reasons log, dump capture state and proposal identities. D2 diagnostics are reduced until they are redesigned. Decision recorded in `LOCAL_PATCH_COMPATIBILITY.md` section 8: not carried and not ported (no PHOENIX gate consumes them; the buffers and the draft-keep rule they tap no longer exist), with `--reproducible`, 0021 and 0022 as the stage-1 replacements [V]. 0002 is classified SUPER (superseded) and its token identity against `encoding_qwen4.py` is now verified on CPU (gate S0-6: 443 of 443 conversations identical on R0 and R0D, `results/phoenix/s0-6/`); it is not carried and has no dependants in this graph [V]. 0003 and the prefill patches stay as in `LOCAL_PATCH_COMPATIBILITY.md`.

Sibling documents: `UPSTREAM_CORRECTNESS_AUDIT.md`, `LOCAL_PATCH_COMPATIBILITY.md`, `NVFP4_BATCHING_PR_COMPARISON.md`, `GRIDLOCK_SOURCE_ANALYSIS.md`, `PREFILL_ARCHITECTURE_COMPARISON.md`, `MODEL_PACK_COMPARISON.md`, `DFLASH2_UPSTREAM_ANALYSIS.md`, `TENSORFIRE_NINFER_ANALYSIS.md`, `CONTEXT_MEMORY_MODEL.md`, `CUDA135_SM120_AUDIT.md`, `PHOENIX_QUALIFICATION_PLAN.md`.

## 7. PHOENIX upstream delta update (2026-12-07)
Source: `PHOENIX_UPSTREAM_DELTA_REPORT.md`. Baseline B is unchanged (`a8c99e072946458da9744423202cb2d3795cefa9`, fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`); sections 1 to 6 are preserved. Only BA was built (compile-only, CUDA 13.3, CPU host tests); nothing here was run on a GPU.
### New nodes
| id | candidate | engine source | change | pack | state |
|---|---|---|---|---|---|
| **BA** | UP07-BATCH-A (primary batching candidate) | B + `d75951779600c5c5df7e1e6d051084f2b7d69428` + `12188917f1fd661dd59e5cf9653580fc773e1998` (PR #1554), then `series.up07-r0d` | cherry-pick; patch SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac`; series applies [V] | R0 / R0D | BUILT compile-only on gremlin-1, CUDA 13.3: `basalt-up07-batch-a` `/nix/store/0skm5dnqpcx6bgkzbbl6cs5xp64nd9v2-basalt-qwen4-up07-batch-a-0.7.0` (drv `2nwmsssd...`), cuda135 and cpu-tests builds exit 0; ctest 117/117 and pdl_order 335 audited; SASS 106 sm_120 + 10 sm_120a, 704 E2M1 OMMA (equal to UP07-R0D). Patch `0030` + `series.up07-batch-a` as built; **integration amendment (B3): the patch is now `0031` (0030 is G1) and last in the series, and the three flake outputs are in `flake.nix` with new drvPaths, see `B3_INTEGRATION_RECORD.md` and `B2_INTEGRATION_REVIEW.md`; CUDA 13.5 audit differences: `PDL_AUDIT_DISCREPANCY.md`**. No GPU test run [U]. Supersedes G3 as the first batching cell. See "Candidate UP07-BATCH-A" in the delta report |
| **BB** | UP07-BATCH-B (prompt kernel, gated NVFP4 prefill) | BA + #1494 prompt-only diff (SHA-256 `754438a31b557bfe15382b9ee304510a4661846a8eff8751fa7dae5641c2f280`, 11 files) | applies on BA by `git apply` [V]; relevant only with NVFP4 KV | R0 / R0D | not built; expert SASS and INT8/FP16 prompt kernels unchecked [U] |
| **ADP** | future adaptive speculation controller (issue #1680) | any of U7, BA | idea only | R0D | no code. Needs committed tokens per window and per-slot row shares; `draft_cost_on()` for R0D unknown [U] |
G3 corresponds to BA (same PR #1554); G4 is superseded by BB, which takes #1494's unique pieces without a manual port of #1554's tail [C].
### New edges
- U7 -> BA -> BB (BB only after BA passes).
- BA -> D2, BB -> D2 (runtime selection, as for G1 to G3).
- U7 -> ADP and BA -> ADP: ADP is decided after the batching choice and measured against the BA window layout.
- PK0 -> BA (no pack dependence by source review; numerics on `hc_bf16` unmeasured [U]).
### Non-stacking constraints
- BA excludes G1, G2 and whole-PR #1494 and #1445. #1494 and #1554 conflict in `qsa_seg.hpp`, `kv_batch.hpp`, `batch_sessions.cpp`, `record_qsa.cpp`, `qsa_dec_attn.cu`, `qsa_dec_attn_body.inc`, `kv_batch_test.cpp`, `qsa_seg_parity.cpp`, `fwht256.cuh` and docs. #1554 and #1445 conflict in `kv_batch.hpp`, `batch_sessions.cpp`, `kv_batch_test.cpp` [V]. #1494's admission half is a subset of #1554's, so only the prompt-only diff may be added (BB).
- BB must not be built from #1494's individual commits (`99089a752caa9320b6a8fc74719126ae15d724c8` conflicts in `qwen4exp.cmake`) [V].
- Patch 0010 stays out of the first BA cell (changes the NVFP4 writer); it applies on BA and on BA+BB [V].
- N1 stays out of any cell with BA or BB (unchanged from section 3).
- BB is a separate cell from BA; its cells must not also change KV, toolchain or BA's flags. Its first cell is a 16K NVFP4-KV prefill, since the fp16-KV prefill reference does not exercise it.
- BA changes the solo and MTP merge: its first cell includes a 1-session identity and throughput re-check against the 312.7 and 474.7 tok/s references [V source, H effect].
- ed381d20abdf0fc5a2edab29a1495b9e787f38e5 (`ed381d20abdf0fc5a2edab29a1495b9e787f38e5`) is in B, so BA is a performance candidate, not a correctness fix [V].
- v0.7.1 (`7f065b409ba365db6a44ad12d9b7e2fac203439d`) is not a node: no mandatory fix, baseline not advanced [V].
### Ordering change
In section 5 step 3, take BA first among batching candidates (replacing the lowest-risk-first order for G3), then BB as a separate cell only if BA passes. G1 and G2 remain only as fallbacks if BA fails, one at a time.
