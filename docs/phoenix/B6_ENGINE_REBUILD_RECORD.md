# PHOENIX B6: UP07-R0D engine rebuild record (append-only)

Every earlier record that carries `286945e044724e9868a537b9a112d70055af922d057ca54212086d36ce799236` (FEAT-001, `engine-hash-verification.txt`, `CUDA135_SM120_AUDIT.md`, `LOCAL_PATCH_COMPATIBILITY.md`, `IGNITION_STAGE1_PLAN.md`, `results/phoenix/cuda135-up07/*`) stays unchanged. This file supersedes them for the Stage 1 engine identity only.

## Facts [V]
- The original FEAT-001 output `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` (bin/basalt `286945e0...9236`) was garbage-collected from gremlin-1. Searched read-only: esnixi, gremlin-1 (store, home, /tmp, `*.nar*`, `*.export`) and the Mac (this repository, `.agents`). No copy exists. **The 286945e0 binary no longer exists.**
- B6 rebuilt the same derivation `lbvaxwpghgd212hlfw8pmas4viiy2a4p-basalt-qwen4-up07-r0d-0.7.0.drv` on gremlin-1 (`nix build path:.#basalt-up07-r0d`, exit 0; compile-only, nothing run on a GPU). Output path identical; `nix-store --verify-path` exit 0.
- New bin/basalt SHA-256: `8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297`; size 264,292,488 B, equal to the old size. **The build is not bit-reproducible: same drv, same output path, different binary.**
- Closure: 18 paths, NAR `sha256-BV24EWpBg3V1FymaQ4+gVzlTn2mToN/feWYksx/dhSE=` (274,668,568 B). `nix-store --export` of the closure: SHA-256 `d9e70826a5e49e696a5d69a0fb68c14947ea02d5da9c05953e17a78a5c6c7f66` (1,051,013,072 B), kept on the Mac at `.agents/tasks/foxfire-convergence/phoenix/engine-export/up07-r0d-rebuilt.nix-export` (untracked) so the authorized binary can be restored.

## Static audits re-run on the rebuilt binary (CUDA 13.3 cuobjdump/nvdisasm 13.3.73, same procedure as FEAT-003) [V]
Records: `results/phoenix/cuda135-up07/rebuild-b6/`.
- Raw `cuobjdump -sass` SHA-256 `4efb4d6def37d91f93aedee9b97330cdd9364c2d6251cfc638c253a12d6ffe4f` and `-res-usage` SHA-256 `625613ebeb1ce3595e58e422cac9837816c3baff861dcaa49b11ec5d6ac8830a` equal the FEAT-003 values for the old binary byte for byte. `-lelf` and `-lptx` outputs are byte-identical.
- `sass_compare.py audit` JSON equals the old audit JSON; old-vs-rebuilt comparison: 4421 functions, 0 missing, 0 added, 0 flags, identical totals (116 cubins, 106 PTX, 12 sm_120a OMMA functions, 9,784,728 instructions). The PDL order audit works on that SASS, so it is unchanged. **No audit result changed.**
- Not re-run: the CUDA 13.5 binary (`845175a0...`) was not rebuilt and is not used in Stage 1; the cpu-tests derivation is a separate output not bound to this binary.

## Where the non-determinism is [H]
The device code is identical (same SASS and resource text, same cubin and PTX inventory), so the difference is outside the cubin text: host code or non-code sections (for example a build id or the packing or ordering of the embedded fatbin). The old binary does not exist, so no section-level diff is possible; not pursued further.

## Rebinding
`pins/upstream.lock`, `tools/phoenix/gen_stage1_plan.py`, `stage1-plan.json`, the authorization manifest and `docs/phoenix/IGNITION_STAGE1_AUTHORIZATION_REQUEST.md` now carry `8ca94396...`; the old value is kept in the lock as `phoenix_up07_r0d_basalt_sha256_original_unrecoverable`.
