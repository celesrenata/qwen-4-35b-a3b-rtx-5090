# STARFIRE S0.6 corrective pre-flight — candidate-to-binary provenance manifest

Date: 2026-12-28. Documentation/manifest only; no GPU execution, no builds.
Worktree: `parallel-tasks/670508db-9771-4434-bf9f-befc4a98653f/worker-2` (snapshot of parent).
Fail-closed rule applied: every claim is grounded in a file in this worktree or a
recorded hash/receipt; anything else is marked **OPEN** with the exact evidence required.

## 0. Worktree limitation (why parts are OPEN)

The nested engine repo `work/starfire/basalt` (which carries the S-commit chain and
`screening/eval.nix`, `screening/screening.nix`) is **not present in this snapshot
worktree** — `work/` is gitignored and did not survive the snapshot. Consequences:

- `git -C work/starfire/basalt log/show` could not be run here. The commit chain
  `11c6f68 -> 8df17b7 (S1) -> b41c023 (S3) -> 28773ce (S2) -> b25cb2d (S4) -> d0acc85`
  is taken **on record** from [`results/starfire/screening-build.md`](screening-build.md)
  (lines 21–59, 233) and the task brief. Independent git verification is **OPEN**.
- `work/starfire/basalt/screening/*.nix` cannot be read here; the derivation facts are
  taken from screening-build.md (lines 165–188) and the s0.5 receipt in
  [`results/starfire/candidates/receipts.json`](candidates/receipts.json) (`s0_5_worker_artifact_integration.workers.worker-4`, lines ~2110–2124).

What IS readable in this worktree and was verified directly (sha256 recomputed by
`sha256sum` on every patch listed): `patches/starfire/**`, `results/starfire/**`,
`docs/starfire/GPU_QUALIFICATION_LADDER.md`, `flake.nix`.

## 1. Binaries of record (three executables)

| Binary | SHA-256 of `bin/basalt` | Source rev | Evidence |
|---|---|---|---|
| Screening build `basalt-qwen4-starfire-screening-0.7.2` (`/nix/store/g1lgk64kdab0xqaxpnk48bd3y3ra75sl-…`) | `048a54eaa5fb31b65da7995a31fbdbc447dff8eb31437eebad8b21b139dac5d2` | nested repo @ `b25cb2d14a4d7b4f48d4b3746422f7bad2d99e19` | screening-build.md:4–7, :233 |
| B-track candidates `basalt-qwen4-starfire-candidates-0.7.2` (`/nix/store/kf3hgxvg4i2r2187ag0inzqg52fd8zkv-…`) | `18c11647710510bb79c271f5d3bb0e68293f758e26cb2d094980ac109bdeca72` | nested repo @ `dfde339c7103603941b5c10949a04395b684e482` | receipts.json `candidate_build_verification_2026-12-28`; GPU_QUALIFICATION_LADDER.md:47 |
| S-track patched `basalt-qwen4-starfire-candidates-sglang-patched-0.7.2` (`/nix/store/xl0a30jzz6bz8mrw2wf683j84p2kysq0-…`) | `194bdd10ba3f52751076c3e04dd503b3748a30a12a64c18205af6f31a68fb816` | gitignored `work/upstream/basalt` working tree at content base `a8c99e07…` + S1/S2/S3 patches applied, pinned src store path `/nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source` | receipts.json `sglang_stack_patched_build_2026-12-28`; ladder:48 |
| Incumbent production `basalt-qwen4-phx-fp8h-0.7.2` (`/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-…`) | `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b` | flake's own pinned `ocU072Src` (basalt `c696074a…` + crownRc2 + phoenix patches) — **not** the work/starfire tree (receipts step_8_build.note) | ladder:42–45; receipts.json step_8_build |

The incumbent's source rev is a flake attribute (`basalt-phx-fp8h`, `nix/basalt.nix`-built
derivation `…-phx-fp8h-0.7.2`); its exact source inputs are recorded only in
receipts.json step_8_build.note. **CLOSED by that receipt** (read-only observation,
`binary_sha256_status: verified_read_only`).

## 2. Derivation inputs

- **Screening build**: `work/starfire/basalt/screening/eval.nix` (entry) calls
  `screening/screening.nix` with `src = builtins.fetchTree { type="git"; url="file://"+nested repo; rev="b25cb2d…"; }` (drops `.git` only; no `screening/` filter — screening-build.md:185–186), `cuda = cudaPackages_13_5`, `stdenv = cuda.backendStdenv`. Flags: `-GNinja -DBASALT_MODELS=qwen4exp -DCMAKE_CUDA_ARCHITECTURES=120-real -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON`. Ordered patch list applied in the tree before `b25cb2d` (screening-build.md:21–59): S1 `0001-gdn-rec-narrow-verify-window.patch` (`c8385b1b…5941`), S3 `0002-gu-lowm40-nvfp4-rows2-one-token.patch` (`11de8d76…d11e3`), S2 `0003-qsa-verify-deep-stage.patch` (`dd97946b…3616`), S4 `0004-pair-tile-ring-depth.patch` (`3e79f182…e2bc`). All four patch sha256 values re-verified against `patches/starfire/basalt-sglang/` in this worktree.
- **B-track candidates**: flake `starfireSrcRev = "dfde339c7103603941b5c10949a04395b684e482"`, `starfireSrc = builtins.fetchTree { type="git"; url="file:///home/celes/sources/…/work/starfire/basalt"; … }` ([`flake.nix`](../../flake.nix):401–405), `patches = [ ]` — the tree already carries the B-chain by commit (receipts `candidate_build_verification_2026-12-28`: build_config, src `/nix/store/fkpv0cm7dvhjx0sig9b15ii4mapz94xg-source` byte-identical to the tree at dfde339). Ordered patch chain baked into the tree (receipts.json head): `005e4a1` (B01 fp8 QSA selector) → `62f605f` (B01 i8g16 track) → `183b00d` (B07/B10/B11 integration, 4 files +268/−25) → `dfde339` (KvPlan ordering fix, first rev that builds).
- **S-track patched**: flake `starfireCandidatesSglangPatched`; src is the pinned store path `/nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source` (receipts:641 — the gitignored `work/upstream/basalt` tree with S1+S3+S2 patches applied, marker-verified 5/6/4 hits), not a git rev. Ordered patches as in the screening list, minus S4 (S4 was never applied to this tree — receipts `sglang_stack_candidates_2026-12-28.step_2_patch_files` records only 0001/0002/0003).
- **Incumbent**: flake attribute `basalt-phx-fp8h`; src `/nix/store/sg52d2gf6y65jm70ywjp5k4dxaz071ky-source` = ocU072Src (basalt `c696074aa19b348df8efcdf2ce5da31f3a61293e`) + crownRc2 + `patches/phoenix/fp8-budget` + `patches/phoenix/h-own` (receipts step_8_build.source_input). Ordered patch list of that derivation: **OPEN** — the `nix/basalt.nix` patch series was not read in this worktree (see §6).

## 3. Per-candidate mapping

| Candidate | Source files (immutable rev) | Patch (sha256, verified here) | Lands in binary | Status |
|---|---|---|---|---|
| **S1** GDN rec narrow window | `src/kernels/cuda/gdn_window.cu`; nested-repo commit `8df17b7a6cc8e3934cf26ecbee4dc50dc4c11fa6` | `patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch` = `c8385b1b…5941` | **Screening `048a54…`** (marker `gdn_rec_narrow` ×3) **and S-track `194bdd…`** (5 hits, receipts:652). Not in B-track `18c116…` | Source rev CLOSED (receipt); git-chain CLOSED on record; **compiled TU→link closure OPEN** (§5) |
| **S3** GU low-M40 NVFP4 rows-2 one-token | `src/kernels/cuda/iq_kernels.cu`; commit `b41c0230b7599344678c57254769c12d8cfcfaa6` | `…/0002-gu-lowm40-nvfp4-rows2-one-token.patch` = `11de8d76…d1e3` | Screening `048a54…` (marker ×2) and S-track `194bdd…` (6 hits). Not in B-track | same as S1 |
| **S2** QSA verify deep stage | `src/models/qwen4exp/kernels/qsa_dec_attn.cu`, `qsa_dec_attn_body.inc`; commit `28773cec8eea6d0fb306a40d94a4c0f454e1cf7a` | `…/0003-qsa-verify-deep-stage.patch` = `dd97946b…3616` | Screening `048a54…` (marker ×4) and S-track `194bdd…` (4 hits). Not in B-track | same as S1 |
| **S4** pair tile ring depth 3 | `src/models/qwen4exp/kernels/dense_tc.cu`; commit `b25cb2d14a4d7b4f48d4b3746422f7bad2d99e19` (screening HEAD) | `…/0004-pair-tile-ring-depth.patch` = `3e79f182…e2bc` | **Screening `048a54…` only** (marker `pair_ring` ×10, screening-build.md:202). **NOT in S-track `194bdd…`** — receipts `sglang_stack_candidates_2026-12-28` applied only 0001–0003 to `work/upstream/basalt`; S4 was compiled standalone (`nvcc -c`, 3,640,944 B object) never engine-built | same as S1; the "not in S-track" half is CLOSED by receipts |
| **B07** HC scratch span accounting | `src/models/qwen4exp/prefill/layout.cpp`, `src/models/qwen4exp/serve/qfn_read.cpp`; commits `183b00d` → ancestor `62f605f`; baked in tree at `dfde339` | Spec patch `patches/starfire/0002-…` = `69ab7be3…293b`; applied-by-hand source `patches/starfire/engine/0001-…` = `a0640022…b50b` (receipts step_2 B07) | **B-track `18c116…`** (marker `hc_scratch_report`, receipts `candidate_build_verification`: defined layout.cpp:225, called :568/:784) **and Screening `048a54…`** (base-tree inheritance). Not in S-track (different tree) | Source revs CLOSED by receipt; binary presence CLOSED by marker record; git-chain CLOSED on record |
| **B10** duplicate BF16 HC row elimination | `src/models/qwen4exp/load/weights.cpp`; commit `183b00d` | Spec patch `patches/starfire/0003-…` = `c1e87ea9…10db`; applied source `patches/starfire/engine/0002-…` = `80c91d9d…756d` (receipts step_2 B10) | B-track `18c116…` (marker `hc_dup_report`, weights.cpp:137) and Screening `048a54…` | as B07 |
| **B11** lazy GDN commit toggle | `src/models/qwen4exp/decode/verify/record_moe.cpp`; commit `183b00d` | Spec patch `patches/starfire/0004-…` = `fb0feb29…7c26`; applied source `patches/starfire/engine/0003-…` = `6676e567…8962`; split variant `patches/starfire/engine-split/0003-…` = `40b0c7fa…46de` | B-track `18c116…` and Screening `048a54…` — **with the PRE-repair spelling `BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS`** (record_moe.cpp:38; screening-build.md:91–95, :271). The repaired `…_GDN_…` spelling (`6676e567…`) is **not** in either binary: it postdates `dfde339`/`b25cb2d`. B11 also EXCLUDED from round-2 GPU screening by directive | Source revs and spelling CLOSED on record; git-chain CLOSED on record |
| **B01** QSA key format selector | `src/models/qwen4exp/kernels/qsa_dec_q8.cu` (env selector `BASALT_QWEN4_QSA_SELECTOR`); commits `005e4a1`, `62f605f` | i8g8 **spec** patch `patches/starfire/0001-…` = `6bdd155c…c02b` — its targets (`qsa_key_format.hpp/.cuh`, `native_qsa_indexer.cu`, `qsa_dec_fused.cu`) **do not exist in this tree** (grep 0 hits, screening-build.md:74): the spec was never applied. The engine-track env selector is what compiles | B-track `18c116…` and Screening `048a54…` (selector from base tree) | Spec-not-applied CLOSED on record; selector presence in binary via base tree; git-chain CLOSED on record |
| **AD1** adaptive drafting | Engine port targets `include/basalt/core/adaptive_draft.hpp`, `qfn_engine.hpp`, `qfn_serve.cpp`, `qfn_session.{hpp,cpp}`, CMakeLists — all against a8c99e0, engine commit `d9874fb` (scratch clone `.scratch-basalt`, gitignored) | `patches/starfire/adaptive-drafting/0001-*.patch` = `ba40e652…c0854` (verified on disk; note receipts' s0.4 worker-4 record) | **NOT in any binary.** Screening-build.md:106–110: written against base `a8c99e07`, not this tree's `dfde339`; no `adapt_draft` markers in this tree; hypothesis-level exclusion. S-track tree is `work/upstream/basalt` at a8c99e0 content, but receipts record no AD1 application there | Exclusion CLOSED on record. **OPEN**: whether the a8c99e0-content S-track tree could have taken AD1 was never attempted/recorded — evidence required: any build log or marker grep of `194bdd…` for `adapt_draft` |
| **Incumbent baseline** | flake-pinned ocU072Src (basalt `c696074a…` + crownRc2 + phoenix patches) — **not** the starfire tree; none of S1–S4/B01–B11/AD1 sources are in it | none of the above | Incumbent `14b9ff…59f32b` (production, ladder:43) | CLOSED by ladder §1 + receipts step_8_build.note |

## 4. b25cb2d vs later candidate implementation commits (reconciliation)

The screening rev `b25cb2d` is the tip of the S-patch chain applied to the nested tree
whose base is the B-track tree at `dfde339` (screening-build.md:17, :233). Therefore:

- **Screening binary `048a54…`** carries: B01/B07/B10/B11 (from base `183b00d`/`dfde339` lineage) **plus** S1–S4 (commits `8df17b7`, `b41c023`, `28773ce`, `b25cb2d`). Commit `d0acc85` (adds `screening/*.nix`) is *after* b25cb2d and only adds nix files — it is not compiled code and cannot change the binary.
- **S-track binary `194bdd…`** carries S1/S2/S3 only, applied by patch (not commit) to a *different* tree (`work/upstream/basalt`, content base a8c99e0) — it carries **none** of the B-track commits, and **not** S4.
- **B-track binary `18c116…`** carries B01/B07/B10/B11 only (tree at `dfde339`), **none** of S1–S4.
- The B-track tree's working tree later received uncommitted B07/B10 proof work (nested commit `8480894`, parent `dfde339`, receipts s0_4 worker-3) — **not compiled into any recorded binary** (records stop at "uncommitted working-tree changes").

## 5. Python / test artifacts vs compiled production code

The following are Python reference implementations and standalone CPU tests, and are
**NOT** evidence of inclusion in any compiled executable:

- `work/starfire/basalt/qsa_dec_q8_selector.py`, `work/starfire/basalt/adaptive_drafting_policy.py`, `work/starfire/basalt/serve_loop_wiring.py` (Python reference modules in the nested tree; the tree is C++/CUDA — a `.py` file at the repo root is not a build input; the CMake `src` globs recorded in the C++ files' paths are `src/**.cpp/.cu`, not root `.py`).
- `tools/starfire/*.py` (gdn_commit.py, pair_ring.py, gu_lowm40.py, gdn_rec_narrow.py, qsa_verify_stage.py, b01_qsa_evidence.py, indexer_i8g8.py, scratch_accounting.py, hc_rows.py, manifest_check.py, b11_compile_harness.py, qsa_qkv_fusion.py, companion_*.py) and `tests/starfire/test_starfire_*.py` — CPU arithmetic models and pytest modules only.
- `tools/starfire/b11_compile_harness.py` compiles generated translation units with host `g++ -fsyntax-only` — explicit non-evidence of engine build/link (receipts `round2_verdict.compile_scope`).

**OPEN — compiled-inclusion gap (all candidates).** A string-marker hit in `strings` on a binary (the evidence used for S1–S4 and the B toggles in screening-build.md:197–204) proves a literal is present, not that the candidate's translation units were compiled and linked from the claimed revision. To close this gap the following must be inspected, none of which is possible by reading files in this worktree:

1. The store source of each derivation (`/nix/store/qmd4dzkglf9g94rd8l56xsd1y8919l0i-source` for screening; `/nix/store/fkpv0cm7dvhjx0sig9b15ii4mapz94xg-source` for B-track; `/nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source` for S-track) — byte-diff of the touched `.cu`/`.cpp` files against the claimed rev/patch.
2. The build tree's object files (`gdn_window.cu.o`, `iq_kernels.cu.o`, `qsa_dec_attn.cu.o`, `dense_tc.cu.o`, `layout.cpp.o`, `weights.cpp.o`, `record_moe.cpp.o`, `qsa_dec_q8.cu.o`) and `cuobjdump --dump-elf-symbols` for the expected kernel instantiations (S4's evidence method: 6→12 `dense_tc_pair_kernel` symbols, receipts manifest S4.compile_evidence).
3. `readelf`/`nm` on each `bin/basalt` confirming those objects' symbols are linked in.

Until then: marker presence = recorded evidence; **compiled linkage = OPEN** for every
S1–S4 and B01/B07/B10/B11 claim against every binary.

## 6. OPEN register (exact evidence still required)

1. **Git chain verification** — `git -C work/starfire/basalt log --format='%H %P %s'` for `11c6f68 → 8df17b7 → b41c023 → 28773ce → b25cb2d → d0acc85` and `git show` of each S commit's touched files. Required: the nested repo present in a worktree that carries `work/` (parent checkout).
2. **screening/*.nix contents** — `screening/eval.nix:24-30` and `screening/screening.nix` as shipped at commit `d0acc85` of the nested repo. Required: nested repo.
3. **Compiled linkage** (§5 items 1–3) — store paths are on the production host; requires read access to `/nix/store` paths and `cuobjdump`/`nm` runs.
4. **Incumbent derivation patch order** — the `patches/phoenix/fp8-budget` and `patches/phoenix/h-own` series and crownRc2 inputs of the `basalt-phx-fp8h` derivation (flake attribute / `nix/basalt.nix` mkDerivation). Required: read `flake.nix`'s `basalt-phx-fp8h`/ocU072Src definition and the two phoenix patch directories (present in the parent tree; `patches/postint/` here is a different series — the phoenix directories are not in this snapshot).
5. **AD1 in S-track tree** — whether `adapt_draft` markers exist in `194bdd…` (they were never grepped per receipts; screening-build.md:109's "no markers in this tree" refers to the screening/base tree). Required: `strings` grep or store-source diff.
6. **B07/B10 proof-commit build** — commit `8480894` (nested tree) was never built; no binary carries it. If a binary is expected to, one must be built and receipted.

## 7. Verified in this worktree (closed facts)

- All 15 patch file sha256 values under `patches/starfire/` recomputed with `sha256sum` and matching the manifest/receipts records listed above.
- [`flake.nix`](../../flake.nix):401–405 — `starfireSrcRev = "dfde339c7103603941b5c10949a04395b684e482"`, fetchTree of `work/starfire/basalt`; no `starfire-screening` attribute exists (flake exposes `starfire-candidates`, `starfire-candidates-sglang` per receipts; screening-build.md:235 confirms the absence).
- [`docs/starfire/GPU_QUALIFICATION_LADDER.md`](../../docs/starfire/GPU_QUALIFICATION_LADDER.md):47–48 — B-track and S-track identities as tabulated in §1.
- Receipts cross-checks: screening build sha256 `048a54…` (screening-build.md:6); B-track `18c116…` (receipts `candidate_build_verification_2026-12-28.binary_sha256` and ladder:47 — identical); S-track `194bdd…` (receipts `sglang_stack_patched_build_2026-12-28.binary_sha256` and ladder:48 — identical); incumbent `14b9ff…` (ladder:43, receipts `production_provenance_20261228.engine.binary_sha256` — identical).
