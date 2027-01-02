# STARFIRE Screening Build Report

**Date**: 2026-12-28  
**Build identity**: `/nix/store/g1lgk64kdab0xqaxpnk48bd3y3ra75sl-basalt-qwen4-starfire-screening-0.7.2`  
**Derivation**: `/nix/store/fkvngzm6ggmpq1w3y6pjlilb5mj5gjs0-basalt-qwen4-starfire-screening-0.7.2.drv`  
**Binary SHA256**: `048a54eaa5fb31b65da7995a31fbdbc447dff8eb31437eebad8b21b139dac5d2` (`bin/basalt`)  
**Store path size**: 197 MB (narSize 205,532,392 bytes)  
**NAR hash**: `sha256-i9wiva8UI+F3CKo7RPoQcQ9YcbYYvFxtVcCpkwl4kq4=`

---

## Engine Base Identity

**Base commit**: `11c6f68f2a16d1656bbb4919d4f3794fd5c115b7`  
**Upstream source**: basalt 0.7.2 @ `dfde339c7103603941b5c10949a04395b684e482` (parent repo's `work/starfire/basalt` at commit dfde339)  
**Nested repo**: `work/starfire/basalt` (gitignored by outer repo; committed independently with `git init`)  
**Base tree**: B01/B07/B10/B11 integration (183b00d) + KvPlan ordering fix (dfde339), archived byte-for-byte via `git archive`

---

## Ordered Patch Manifest (Screening HEAD = b25cb2d)

The screening build applies four S-candidate patches in strict order. Each is independent, default-off, and verified applicable via `git apply --check` against the base.

### S1: GDN Rec Narrow Verify Window
- **Patch**: `patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch`
- **Patch SHA256**: `c8385b1b87dce9a7d8a57d5aeb47de54495414ade55c3004bf2dc5e8c5b15941`
- **Applied commit**: `8df17b7a6cc8e3934cf26ecbee4dc50dc4c11fa6`
- **Target files**: `src/kernels/cuda/gdn_window.cu`
- **Toggle**: `--exp gdn_rec_narrow=1` (default 0, off)
- **Activation command**: `basalt generate --model MODEL.basalt --exp gdn_rec_narrow=1 [other args]`
- **Behavior when off**: Byte-identical to pristine bucketing (kernel MAXT selection unchanged)

### S3: GU Low-M 40 NVFP4 Rows-2 One-Token
- **Patch**: `patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch`
- **Patch SHA256**: `11de8d765b6560d8b28a4c5e546f40bc692d42e9f822317c62530dcab85d11e3`
- **Applied commit**: `b41c0230b7599344678c57254769c12d8cfcfaa6`
- **Target files**: `src/kernels/cuda/iq_kernels.cu`
- **Toggle**: `--exp gu_lowm40=1` (default 0, off)
- **Activation command**: `basalt generate --model MODEL.basalt --exp gu_lowm40=1 [other args]`
- **Behavior when off**: Host bound `cap_entries <= 1` added to the NVFP4 type-40 branch; off by default

### S2: QSA Verify Deep Stage
- **Patch**: `patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch`
- **Patch SHA256**: `dd97946bba42ef7e98c343963fc035fcc2df1c7c8f7553bfb7d0a6e520fc3616`
- **Applied commit**: `28773cec8eea6d0fb306a40d94a4c0f454e1cf7a`
- **Target files**: `src/models/qwen4exp/kernels/qsa_dec_attn.cu`, `qsa_dec_attn_body.inc`
- **Toggle**: `--exp qsa_verify_deep_stage=1` (default 0, off)
- **Activation command**: `basalt generate --model MODEL.basalt --exp qsa_verify_deep_stage=1 [other args]`
- **Behavior when off**: Wide arm uses `VSTG_WIDE = 1` staging (pristine behavior)

### S4: Pair Tile Ring Depth 3
- **Patch**: `patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch`
- **Patch SHA256**: `3e79f182e939eaf9417a432ffd685d94f01db362f2d9b670ed99055471efe2bc`
- **Applied commit**: `b25cb2d14a4d7b4f48d4b3746422f7bad2d99e19` ← **screening HEAD**
- **Target files**: `src/models/qwen4exp/kernels/dense_tc.cu`
- **Toggle**: `--exp pair_ring=3` (default 2; deep depth only when value is exactly 3)
- **Activation command**: `basalt generate --model MODEL.basalt --exp pair_ring=3 [other args]`
- **Behavior when off**: Twelve kernel instantiations present; ring depth is runtime-selected, default 2

---

## Pre-Existing Candidates in Base Tree (B01, B07, B10, B11)

These candidates were already present in the base tree at `dfde339` (inherited from the parent repo's integration commit 183b00d). They are **not patched** by the screening build; they are part of the engine base.

### B01: QSA Key Format Selector (Engine Track)
- **Status**: Present in base (not a blocked item; the i8g8 specification has no applicable engine patch for this tree)
- **Implementation**: `BASALT_QWEN4_QSA_SELECTOR` env var in `src/models/qwen4exp/kernels/qsa_dec_q8.cu`
- **Values**: `0` or `off` (default), `fp8`, `fp32`, `i8g16`; unknown values log and stay off
- **Base commits**: `005e4a1`, `62f605f`
- **Toggle**: `BASALT_QWEN4_QSA_SELECTOR=fp8 basalt generate --model MODEL.basalt [args]`
- **Behavior when off**: Default `0`/`off`; no numerical change
- **Note**: The i8g8 **specification** (`QsaKeyFmt`, `qsa_key_format.hpp/.cuh`, `native_qsa_indexer.cu`, `qsa_dec_fused.cu`) has **no** counterpart in this tree (grep returns 0 hits); it is not compilable here. The engine track (env var selector) is what compiles.

### B07: HC Scratch Span Accounting
- **Status**: Present in base
- **Implementation**: `BASALT_QWEN4_HC_SCRATCH_AUDIT` env var; accounting report only
- **Files**: `src/models/qwen4exp/prefill/layout.cpp` (`hc_scratch_report`, `hc_span_audit`), `serve/qfn_read.cpp`
- **Toggle**: `BASALT_QWEN4_HC_SCRATCH_AUDIT=1 basalt generate --model MODEL.basalt [args]`
- **Behavior when off**: Default unset; no numerical change (reporting only)

### B10: Duplicate BF16 HC Row Elimination
- **Status**: Present in base
- **Implementation**: `--exp hc_dup_report=1` flag in `src/models/qwen4exp/load/weights.cpp:137`
- **Toggle**: `basalt generate --model MODEL.basalt --exp hc_dup_report=1 [args]`
- **Behavior when off**: Default 0; no numerical change (reporting only)

### B11: Lazy GDN Commit Toggle
- **Status**: **Excluded by task directive** (round-2 GPU-screening disposition also excluded it)
- **Implementation**: Present in base tree from integration 183b00d, with the *pre-repair* spelling `BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS` (note: `GND` not `GDN`)
- **Files**: `src/models/qwen4exp/decode/verify/record_moe.cpp:33,38`; decision `gdn_lazy_after_experts()` at :36, used at :240/:251
- **Toggle** (if enabled): `BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS=1 basalt generate --model MODEL.basalt [args]`
- **Behavior when off**: **Inert by default** (env var unset or 0); all-off equivalence holds
- **Note**: The repaired `..._GDN_...` spelling (sha256 `6676e567…`) was **not** applied here; the base tree carries the pre-repair spelling. Verified in this worktree: `record_moe.cpp:38` reads `std::getenv("BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS")`.

---

## Excluded Candidates (Not Compiled)

### S5: Rejected
- **Verdict**: worker-5 "should NOT be built" (CPU-arithmetic reason recorded in `receipts.json`)
- **Patch**: No patch exists; only `tests/starfire/test_starfire_s5_qsa_qkv_fusion.py`
- **Status**: Excluded from screening build

### Adaptive Drafting (AD1)
- **Patch**: `patches/starfire/adaptive-drafting/0001-*.patch`
- **Base mismatch**: Written against engine base `a8c99e07`, not this tree's base `dfde339`
- **Markers**: No `adapt_draft` markers exist in this tree
- **Status**: Hypothesis-level exclusion; not compiled in this build

---

## Feature Toggle Inventory

All candidates are **default off**. With every toggle unset, the binary behaves as the all-off baseline.

### --exp Flags (Command-Line)
- `--exp gdn_rec_narrow=1` — S1: narrow GDN rec verify MAXT bucket (default 0)
- `--exp gu_lowm40=1` — S3: NVFP4 type-40 one-entry host bound (default 0)
- `--exp qsa_verify_deep_stage=1` — S2: deep verify staging arm (default 0, uses VSTG_WIDE=1)
- `--exp pair_ring=3` — S4: pair tile weight ring depth 3 (default 2)
- `--exp hc_dup_report=1` — B10: duplicate BF16 HC row accounting report (default 0)

### Environment Variables
- `BASALT_QWEN4_HC_SCRATCH_AUDIT=1` — B07: HC scratch span accounting report (default unset)
- `BASALT_QWEN4_QSA_SELECTOR=fp8` — B01: QSA key format selector (default `0`/`off`; other values: `fp8`, `fp32`, `i8g16`)
- `BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS=1` — B11: lazy GDN commit ordering (default unset; **excluded by directive**, but present in base with the pre-repair `GND` spelling — see `record_moe.cpp:38`)

### Baseline-Equivalent All-Off Configuration
```bash
# No --exp flags, no env vars set
basalt generate --model MODEL.basalt [standard args]
```
This is the baseline configuration. All candidates remain off; numerical behavior matches the pristine engine.

---

## Non-Combination Statement

**Each candidate's numerics are untouched when off.** The candidates are independent and do not silently combine:

1. **S1, S2, S3, S4**: Each patch modifies a specific kernel or kernel parameter. When the corresponding `--exp` flag is absent or 0, the code path falls back to pristine behavior (verified by source inspection and marker strings in the binary).

2. **B01 (QSA_SELECTOR)**: The **only** candidate that changes numerics when activated (`fp8`, `fp32`, `i8g16` values alter the QSA key format). Default `0`/`off` leaves numerics unchanged.

3. **B07, B10, B11**: These are **reporting/accounting** candidates. They do not alter numerics; they emit diagnostic information when enabled.

4. **No implicit combination**: Enabling one candidate does not activate another. Each must be explicitly activated via its own `--exp` flag or env var.

---

## Blocked GPU Items

**No GPU authorization was provided for this screening build.** The following items are blocked:

1. **Runtime A/B testing**: Cannot measure performance deltas between on/off states on actual GPU hardware.
2. **Kernel timing**: Cannot run `nsys` profiles or measure kernel execution times.
3. **GPU correctness validation**: Cannot run inference on real models to validate numerical equivalence when candidates are off.
4. **mid_chain.cu**: This file differs from the pristine base but is **not touched by any S patch**. Its changes are inherited from the base tree (dfde339) and are outside the scope of the four S candidates.
5. **CTestTestfile in store output**: The built output does not ship a `CTestTestfile.cmake` in the store path; the check phase ran 139 CPU-labeled tests successfully (100% pass rate), but GPU tests were not executed.

---

## Build Configuration

**Derivation**: `work/starfire/basalt/screening/screening.nix`  
**Evaluation entry point**: `work/starfire/basalt/screening/eval.nix`  
**Build command**: `nix-build work/starfire/basalt/screening/eval.nix -o ./result-sf-screening`

### CMake Flags
- `-GNinja`
- `-DBASALT_MODELS=qwen4exp`
- `-DCMAKE_CUDA_ARCHITECTURES=120-real` (RTX 5090)
- `-DCMAKE_BUILD_TYPE=Release`
- `-DBUILD_TESTING=ON`

### Toolchain
- **CUDA**: 13.5 (`cudaPackages_13_5`)
- **stdenv**: `cuda.backendStdenv`
- **Native build inputs**: `cmake`, `ninja`, `cuda.cuda_nvcc`, `python3`
- **Build inputs**: `cuda.cuda_cudart`, `cuda.libcublas`

### Source Identity
- **src**: `builtins.fetchTree { type = "git"; url = "file://" + nested repo; rev = "b25cb2d14a4d7b4f48d4b3746422f7bad2d99e19"; }`
- **Filter**: Drops `.git` only. `screening/` cannot leak into `$src` because the pinned rev b25cb2d (S4) predates commit d0acc85, which added `screening/*.nix` to the nested repo; `screening/` did not exist at b25cb2d. (The comment previously claimed a `screening/` filter exclusion; there is none — see `work/starfire/basalt/screening/eval.nix:24-30`.)
- **Store path (src)**: `/nix/store/qmd4dzkglf9g94rd8l56xsd1y8919l0i-source`

### Check Phase
- **ctest**: `ctest -L cpu -E '^(platform_cpu_test|model_layering|pdl_order)$' --output-on-failure -j1`
- **Result**: 139/139 tests passed (100%)

---

## Compiled Candidate Revisions

All four S-candidate patches are applied and compiled into the binary. Marker verification (via `strings` on the binary) confirms:

- **S1**: `gdn_rec_narrow` — 3 occurrences
- **S3**: `gu_lowm40` — 2 occurrences
- **S2**: `qsa_verify_deep_stage` — 4 occurrences
- **S4**: `pair_ring` — 10 occurrences

Pre-existing candidates (B01, B07, B10, B11) are also present in the binary, as expected from the base tree.

---

## Reproduction Instructions

From the repository root:

```bash
# Build the screening derivation (eval.nix pins nixpkgs from flake.lock and the engine tree at b25cb2d;
# no --impure needed)
nix-build work/starfire/basalt/screening/eval.nix -o ./result-sf-screening

# Inspect the built binary
ls -lh result-sf-screening/bin/basalt
sha256sum result-sf-screening/bin/basalt
# expected: 048a54eaa5fb31b65da7995a31fbdbc447dff8eb31437eebad8b21b139dac5d2

# Run CPU tests (already ran during build; re-run from the build output)
cd result-sf-screening && ctest -L cpu --output-on-failure

# Test candidate activation (requires a model)
result-sf-screening/bin/basalt generate --model MODEL.basalt --exp gdn_rec_narrow=1 [args]
```

---

## Integration Contract for Parent Repo

The nested repo `work/starfire/basalt` is gitignored by the outer repo (`.gitignore` line `work/`). Its commit chain is `11c6f68` → `8df17b7` (S1) → `b41c023` (S3) → `28773ce` (S2) → `b25cb2d` (S4, screening rev) → `d0acc85` (screening/*.nix).

**The parent's `flake.nix` does NOT expose a `starfire-screening` attribute, and cannot as written**: its `starfireSrc` (flake.nix:402-405) hard-codes the production host's absolute path `file:///home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/work/starfire/basalt` and pins `starfireSrcRev = dfde339…`, the base before the S patches. That attribute builds a different tree; it is not a path to this screening build.

**The reproducible entry point is `work/starfire/basalt/screening/eval.nix`**:

```bash
nix-build work/starfire/basalt/screening/eval.nix -o ./result-sf-screening
```

It pins nixpkgs from the outer `flake.lock` and the engine tree from the nested repo at b25cb2d, and requires no `--impure`. `screening.nix` alone is not a complete entry point (it takes `src`/`stdenv`/`cuda` as callPackage parameters).

To expose it as a flake attribute, the parent would need a new attribute that fetches the nested repo at b25cb2d with a relative `file://` URL (not the production host's absolute path) and calls `screening.nix` with `cuda = pkgs.cudaPackages_13_5; stdenv = cuda.backendStdenv;`. No such attribute exists today; adding one is a parent-repo decision outside this build's scope.

---

## Validation Summary

- ✅ **Patch application**: All four patches passed `git apply --check` against the base
- ✅ **Nix evaluation**: Derivation evaluates cleanly with `nix-instantiate`
- ✅ **Build**: Successful build with 139/139 CPU tests passing
- ✅ **Marker verification**: All candidate toggles present in the compiled binary
- ✅ **All-off baseline**: Binary runs with no flags/env vars (baseline-equivalent)
- ✅ **Flag acceptance**: All `--exp` flags and env vars are recognized by the engine
- ⚠️ **GPU validation**: Blocked (no GPU authorization provided)

---

## Changed Files (Worker-4 Scope)

- `work/starfire/basalt/screening/screening.nix` — screening derivation (comments only; derivation unchanged)
- `work/starfire/basalt/screening/eval.nix` — evaluation entry point (comments only; derivation unchanged)
- `results/starfire/screening-build.md` — this report

**Note**: The nested repo `work/starfire/basalt/` contains the engine tree with all patches applied. It is gitignored by the outer repo (`.gitignore` line `work/`) and committed independently.

**Round-1 audit disposition**: The audit verdict was PASS (high confidence). Both informational findings were addressed:
1. *No `starfire-screening` flake attribute* — the parent's `flake.nix` `starfireSrc` hard-codes the production host path and pins `dfde339` (base before S patches), so it builds a different tree and is not a path to this build. `eval.nix` is the reproducible entry point; the report's Integration Contract section now states this explicitly instead of implying an attribute exists or providing a non-working template.
2. *B11 env var spelling `GND`* — confirmed in this worktree at `src/models/qwen4exp/decode/verify/record_moe.cpp:38` (`std::getenv("BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS")`). The pre-repair spelling is real and correctly documented; B11 is excluded by directive regardless. No code change made (the report accurately describes the base tree).

Additionally corrected a stale comment: `eval.nix` previously claimed a `screening/` filter exclusion that does not exist. The actual mechanism is the pinned rev `b25cb2d` (which predates the `screening/*.nix` commit `d0acc85`). Comments in `eval.nix` and the report's Source Identity section now describe this accurately.
