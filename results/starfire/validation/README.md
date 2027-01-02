# STARFIRE B07 / B10 / B11 — apply, compile and CPU-test validation

Validation run 2026-12-27 in worker worktree
`parallel-tasks/e98de54a-101a-4ca6-aac1-d8717809731a/worker-2`, which carries a real
engine source tree at `work/starfire/basalt` (base commit `53ac6f1`). This addresses
the round-1 audit findings: the engine patches now exist as applicable diffs
(`patches/starfire/engine/`), the CPU references and their tests exist
(`tools/starfire/`, `tests/starfire/`), and both apply-checks and tests were run and
logged.

## Patch set (SHA256 of each patch file)

| id | patch | bytes | sha256 |
|---|---|---:|---|
| B07 (#3093) | `patches/starfire/engine/0001-qwen4exp-STARFIRE-B07-hc-scratch-span-accounting.patch` | 9436 | `a06400223dc51bedd11efa177e941ce5f17e87725fbd801c902880007ff607b5` |
| B10 (#1673) | `patches/starfire/engine/0002-qwen4exp-STARFIRE-B10-duplicate-bf16-hc-row-accounting.patch` | 5393 | `80c91d9d94ad9bbc27d8f5caea6e9a1c2fdfc02614195e008646538e763756d4` |
| B11 (#3054) | `patches/starfire/engine/0003-qwen4exp-STARFIRE-B11-lazy-gdn-commit-ordering-toggle.patch` | **6656** | **`6676e5678fdb7c094ef91e79b0ce42b30a051d67cd0f9ce679db1bbe69488962`** |

### B11 repair evidence (2026-12-28)

B11 was repaired in worktree `2ef66710-…/worker-2`. The repaired engine patch is
`6676e5678fdb7c094ef91e79b0ce42b30a051d67cd0f9ce679db1bbe69488962`, 6656 bytes. It changes two things:

1. the gate reads `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS` (the domain term) instead of `…GND…`;
2. `lz_after_experts` is decided before both commit sites, so the gated path is reachable instead of dead.

The round-2 evidence is recorded in `b11-repair-run.log` (the repair and its evidence-gaps are committed in
this worktree as `6b1a1d6` and `8004ec0`; every figure below was re-run against those committed bytes and
reproduced):

- engine 0003 passed `git apply --check`, `git apply`, and `git apply -R` against a pre-image reconstructed from its own context;
- engine-split 0003 passed `patch -p1 --dry-run` against its reconstructed pre-image;
- `tools/starfire/b11_compile_harness.py` generated both repaired statement TUs and both passed `g++ -std=c++20 -fsyntax-only`;
- `static_findings()` returned PASS with no defects for both 0003 candidates;
- B11 passed 23 tests, B07+B10+B11 passed 45 tests, and the runnable STARFIRE subset passed 193 tests.

The compile evidence is patch-statement syntax evidence only. It is not engine type-checking, nvcc device compilation, linking, or runtime measurement; those remain blocked by the absent engine tree and lack of GPU authorization.

The repaired `0003` has since been committed in this worktree (`6b1a1d6`, evidence follow-up `8004ec0`), and every
figure above was re-run against those committed bytes and reproduced: the three B11 patch SHA-256s, the 23/45/193
pytest counts, the static-findings PASS with empty defect lists, the schedule-change result (gate off selects
pre_expert, gate on selects post_expert, join points unchanged), the harness `g++ -std=c++20 -fsyntax-only`
PASS for both TUs, and `manifest_check.py` mismatches none. The one gap that remains is honest and unchanged:
the repaired bytes have never been compiled by the engine build, because `work/starfire/basalt` is absent from
this worktree.

Manifest: `patches/starfire/engine/manifest.json` (hashes match the files on disk).

## Apply result — see `work/results/starfire/validation/apply-check.log`

All three patches pass the reverse-apply check against the real engine tree. In this
worktree the patches were already applied to `work/starfire/basalt`, so
`git apply --check -R <absolute-patch-path>` succeeds for each, which proves the hunks
match the checked-out context exactly:

- `src/models/qwen4exp/prefill/layout.cpp` + `src/models/qwen4exp/serve/qfn_read.cpp` (B07)
- `src/models/qwen4exp/load/weights.cpp` (B10)
- `src/models/qwen4exp/decode/verify/record_moe.cpp` (B11)

Each candidate is independently revertible: `git apply -R <patch>` reverts exactly one
candidate without touching the others, and with its gate unset the engine behaves as
baseline:

- B07: `BASALT_QWEN4_HC_SCRATCH_AUDIT` unset → no report, allocation order unchanged.
- B10: converter `--one-copy` not passed and the `hc_dup_report` experiment flag unset
  → no duplicate removal and no report. With the converter flag, only exact dense/GGUF
  bit matches are removed; the engine report verifies actual resident pointers before
  reporting `resident_pointer_verification=verified`.
- B11: `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS=0` (or unset) → pre-expert commit order. (The patch validated in
  that run spelled it `GND`; the repaired patch reads `GDN`. The default-off semantics are unchanged either way.)

## Compile result — see `compile-check.log` and the per-TU syntax logs

Host-side syntax check with `g++ (GCC) 13.5.0`, `-std=c++20 -fsyntax-only`, engine
headers from `work/starfire/basalt/{include,src}` plus
`/nix/store/xh9znrn93n93yfz375biwm21a2v6121h-cuda-merged-13.2/include` (no nvcc, no GPU,
no link):

```
PASS syntax-only: src/models/qwen4exp/prefill/layout.cpp
PASS syntax-only: src/models/qwen4exp/serve/qfn_read.cpp
PASS syntax-only: src/models/qwen4exp/load/weights.cpp
PASS syntax-only: src/models/qwen4exp/decode/verify/record_moe.cpp
```

This is a compile check of the touched translation units, not a full build: the full
CMake/nvcc build requires the CUDA toolchain and GPU stack and was not run here.

## CPU test result — see `cpu-test-run.log`

```
cd work/starfire/basalt
PYTHONPATH=<numpy-site-packages>:<repo-root> pytest \
  <repo-root>/tests/starfire/test_starfire_b07_scratch.py \
  <repo-root>/tests/starfire/test_starfire_b10_hc_rows.py \
  <repo-root>/tests/starfire/test_starfire_b11_gdn_commit.py \
  <repo-root>/work/starfire/basalt/tools/convert/test_convert.py::ConvertTest::test_help \
  <repo-root>/work/starfire/basalt/tools/convert/test_convert.py::ConvertTest::test_one_copy_is_default_off_and_gated_by_bit_predicate \
  <repo-root>/work/starfire/basalt/tools/convert/test_convert.py::ConvertTest::test_one_copy_removes_an_identical_copy \
  <repo-root>/work/starfire/basalt/tools/convert/test_convert.py::ConvertTest::test_one_copy_keeps_a_failed_bit_comparison -q
→ 41 passed in 0.28s (10 B07 + 12 B10 + 15 B11 + 4 converter B10 tests)
```

The same three candidate modules were rerun on 2026-12-28 in the repair worktree:

```
pytest tests/starfire/test_starfire_b07_scratch.py \
    tests/starfire/test_starfire_b10_hc_rows.py tests/starfire/test_starfire_b11_gdn_commit.py -q
→ 45 passed (B07 10 + B10 12 + B11 23)

pytest tests/starfire -q \
    --ignore=tests/starfire/test_starfire_adaptive_drafting.py \
    --ignore=tests/starfire/test_starfire_b01_qsa_selector.py \
    --ignore=tests/starfire/test_starfire_b01_i8g8.py
→ 193 passed
```

The first two ignored modules fail collection because engine-tree inputs are absent. The third fails because `ml_dtypes` is unavailable. B11's module has 23 intended-behaviour tests after the repair replaced the defect-pinning tests and added schedule, reachability, hunk and layout coverage.

cd work/starfire/basalt
PYTHONPATH=<numpy-site-packages>:<repo-root> pytest \
  <repo-root>/work/starfire/basalt/tools/convert/test_convert.py::ConvertTest -q
→ 23 passed in 1.47s
```

This rerun used Python 3.14.10, pytest 9.1.1, and numpy 2.5.1 from the explicit Nix path
recorded in `cpu-test-run.log`; the older baseline used `PYTHONPATH=.` without that explicit
numpy path. The full `tests/starfire/` suite additionally collects `test_starfire_b01_i8g8.py`
(B01, a different candidate), which needs `ml_dtypes`; that module is not installed in this
worker's environment and B01 is outside this task's scope.

## `tools/check_stderr_logging.sh` — pre-existing failure, not caused by B07/B10/B11

The script fails with four complaints: `src/models/hy4flash/dfly_real.cpp`,
`src/program/bench_main.cpp`, `src/program/cli/help.cpp`, and `src/platform/system.cpp` are
all reported as "no longer names stderr; remove it from tools/stderr_logging.allow."

Root cause: the script uses `git grep` to find stderr hits, but the engine tree
(`work/starfire/basalt`) is not a git repo (`git ls-files` returns 0 files under it).
`git grep` therefore returns no results, and the script reports every allowlisted file as
empty. Direct `grep` confirms all four files still contain stderr references. This is
pre-existing tree drift unrelated to B07/B10/B11.

B07/B10/B11 add no `stderr`, `std::cerr`, `std::clog`, or `perror` to any file they touch:
`weights.cpp` uses `basalt::log::*` only; `layout.cpp` and `qfn_read.cpp` have pre-existing
`stderr` uses that are outside the scope of these patches. No action was taken on unrelated
files.

## What is still blocked (unchanged, GPU-side)

- B07: real peak/lifetime of each span on an R0/R0D run; `layout_fits` at every served
  chunk size. `[MEASURED-SCOPE: NOT MEASURED — PENDING GPU AUTHORIZATION]`
- B10: whether the engine keeps both copies of the duplicated float tensors resident
  in VRAM (`docs/NATIVE_ARTIFACT_INSPECTION.md` `[U]`). Until answered, byte figures
  are disk figures.
- B11: kernel durations under both orders, decode throughput at resolving sample size,
  bit-exactness of the two orders.

A full `nix build` of the engine was not run in this worker: the validation above is
patch-apply + host syntax check + CPU pytest, which is what this worktree can evidence
without the GPU toolchain.
