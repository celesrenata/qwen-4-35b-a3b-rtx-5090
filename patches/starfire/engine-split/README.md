# STARFIRE round-2 split: B07 / B10 / B11 as three independently testable candidates

Round 1 landed all three candidates as **one** engine commit, `183b00dba648f1ebd86de04759042b6ef787d513`
("0003-qwen4exp-STARFIRE-B07-B10-B11-integration", parent `62f605f`), in the engine tree
`work/starfire/basalt` (branch `master`). Round 2 splits that commit into three candidates that can be
applied, compiled, tested and reverted **separately**, without rewriting any existing history.

These three files are `git diff` output against the engine's own `62f605f`, so unlike
[`patches/starfire/`](../README.md) (candidate *specifications*, not applicable diffs) they are
applicable: `patch -p1` against a `62f605f` export, or `git apply` inside the engine repo.

| file | id | files touched | toggle (default off) |
|---|---|---|---|
| `0001-…-B07-hc-scratch-span-accounting.patch` | B07 | `prefill/layout.cpp`, `serve/qfn_read.cpp` | `BASALT_QWEN4_HC_SCRATCH_AUDIT=1` |
| `0002-…-B10-duplicate-bf16-hc-row-accounting.patch` | B10 | `load/weights.cpp` | `--exp hc_dup_report=1` |
| `0003-…-B11-lazy-gdn-commit-ordering-toggle.patch` | B11 | `decode/verify/record_moe.cpp` | `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS=1` |

The B11 row is the **repaired** `0003`. The first split's B11 leg read `BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS`
(`GND`) and its gate was dead code; both are fixed in the file on disk now, and that repair is what breaks the
byte-for-byte claim further down. See [Two defects in B11 — both now REPAIRED here](#two-defects-in-b11--both-now-repaired-here).

No file is touched by two candidates, so each is independently revertible by dropping its own file, and
the three stack in any order.

## Proof the split is lossless — and where it no longer holds

**Retired for the B11 leg.** The byte-for-byte claim below was measured against the *first* split's `0003`,
sha256 `4dd8088877d1127406554a4508e515c6bd462d7c83995a76089cdb6927725893` (6275 bytes). The `0003` on disk
now is `40b0c7fa436bc7249a4f1356fbf637b43ea9b92f0b19dc99de5cdacaee4e46de` (6908 bytes) and it **cannot**
reproduce `183b00d:src/models/qwen4exp/decode/verify/record_moe.cpp` byte for byte, by design: it renames
the environment variable and reorders the gate decision. It applies at the same `62f605f` context because
its pre-image lines are verbatim from the first split. So:

- B07 and B10 (`0001`, `0002`) are unchanged from the measured run and the claim still holds for their files.
- Stacked `0001 + 0002 + 0003` reproduces `183b00d` for `prefill/layout.cpp`, `serve/qfn_read.cpp` and
  `load/weights.cpp`, and **differs** for `decode/verify/record_moe.cpp` in exactly the two repaired hunks.
- Anyone re-running the check below must expect `diff` to report differences on `record_moe.cpp` only.

    engine = work/starfire/basalt
    # 1. each candidate applies to 62f605f with zero rejects
    for p in 0001 0002 0003; do patch -p1 --dry-run < ${p}-*.patch; done          # 0 rejects, all three
    # 2. the three stacked reproduce 183b00d byte for byte ... for B07 and B10 only
    git -C $engine diff 62f605f 183b00d -- <B07 files> > B07.diff                # and likewise B10
    # after applying all three to a 62f605f export:
    diff <(git -C $engine show 183b00d:src/models/qwen4exp/prefill/layout.cpp) layout.cpp            # identical
    diff <(git -C $engine show 183b00d:src/models/qwen4exp/serve/qfn_read.cpp)  qfn_read.cpp         # identical
    diff <(git -C $engine show 183b00d:src/models/qwen4exp/load/weights.cpp)    weights.cpp          # identical
    diff <(git -C $engine show 183b00d:src/models/qwen4exp/decode/verify/record_moe.cpp) record_moe.cpp  # NO: repaired B11

Per-candidate isolation was checked in the other direction too: each candidate tree still equals `62f605f`
for the three files it does not own (`b07` leaves `weights.cpp`/`record_moe.cpp` pristine, and so on). That
check is unaffected by the B11 repair.

## Compile evidence (nix, `cudaPackages_13_5`, `-DBASALT_MODELS=qwen4exp`, sm_120, `BUILD_TESTING=OFF`)

> **This section describes the PRE-REPAIR `0003`; the repaired `0003` has no ENGINE-level compile evidence.**
> `work/starfire/basalt` is absent from this worktree, so the repaired patch was never compiled by the engine
> build. The B11 PASS row below is about the bytes whose sha256 is `4dd80888…`. What the repair changed is
> static and reviewable by eye: a string literal (`GND` → `GDN`, two sites) and the movement of three
> assignments plus one `if` body between two blocks in one function. The strongest compile evidence the
> repaired bytes have here is `tools/starfire/b11_compile_harness.py`: it extracts the repaired statements
> from each repaired patch and `g++ -std=c++20 -fsyntax-only` passes for both generated TUs
> (`results/starfire/validation/b11-repair-run.log`). That is statement-level syntax evidence only — not
> engine type-checking, nvcc device compilation, linking or runtime behaviour. Record it as "compile
> evidence missing for the repaired bytes at engine level" until the engine tree can build it.

Target `model_qwen4exp`, one derivation per candidate, each `62f605f` + that candidate only:

| candidate | result | warnings attributable to the candidate |
|---|---|---|
| B07 | PASS | 1 — `prefill/layout.cpp:233` `-Wformat=`: the `hc_bytes=%llu` field is fed `(unsigned long long) hc_set_bytes(T, true, 0)`, whose value is `uint64_t` = `long long unsigned int` on this ABI, so the format and the argument agree; the diagnostic is a false positive from the cast, not a mismatch. Harmless, but it is the only new warning B07 introduces. |
| B10 | PASS | 0 |
| B11 | PASS | 0 |

Both other warnings seen in the logs (`serve/qfn_read.cpp` `n_lent set but not used`) are present in
`62f605f` itself and in all three builds, so they are base-tree, not candidate.

**Base precondition, not a candidate change.** Compiling any candidate off `62f605f` fails first in
`src/models/qwen4exp/decode/layer.cpp:452`, where `kv_idx_q8_on` names `KvPlan` and `kv_elastic_state`
before either is declared (`error: 'KvPlan' does not name a type`). That is fixed by the *next* engine
commit, `dfde339` ("layer.cpp define kv_idx_q8_on after KvPlan and kv_elastic_state"), which moves the
function below its dependencies. The compile runs therefore applied that unrelated reordering as a base
precondition (`0000-base-ordering-fix.patch` in the scratch flake) before applying the candidate. A
candidate build against bare `62f605f` cannot succeed for anyone; it is not a property of B07/B10/B11.

## Test evidence

    ./result-sf/bin/python -m pytest tests/starfire/test_starfire_b07_scratch.py \
        tests/starfire/test_starfire_b10_hc_rows.py tests/starfire/test_starfire_b11_gdn_commit.py -q
    # 45 passed      (B07 10 + B10 12 + B11 23)

    ./result-sf/bin/python -m pytest tests/starfire/ -q \
        --ignore=tests/starfire/test_starfire_adaptive_drafting.py \
        --ignore=tests/starfire/test_starfire_b01_qsa_selector.py
    # 205 passed, 57 of them the four candidate specifications

    ./result-sf/bin/python tools/starfire/manifest_check.py
    # mismatches: none | candidates: 4 specification + 4 applicable | tests: 105

    ./result-sf/bin/python tools/starfire/gdn_commit.py 40
    # engine 0003   -> verdict PASS, defects []
    # split    0003 -> verdict PASS, defects []

These are CPU-side model/reference tests. They exercise the *scheduling model*, the *span arithmetic* and
the *byte accounting*, not the engine binary: none of them loads the engine, launches a kernel or reads a
device. The round-2 audit noted that no test covered the C++ toggle's spelling or dispatch wiring; that
gap is now closed at the level the engine tree allows — the checks read the **patch text** of `0003-…`, not a
built binary (`tools/starfire/gdn_commit.py` gained `toggle_spelling`, `dispatch_wiring` and
`static_findings`). What those checks used to pin (the two defects) they now pin as **absent**, and prove the
repaired gate changes the real statement schedule rather than only its spelling:

- `toggle_spelling` (B11-2): the patch's gate reads exactly one environment variable and it is
  `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS`. The test asserts `consistent is True`, that `GND` appears zero
  times, and — in the REJECT half — rebuilds a defective candidate and asserts the checker still reports
  `GND`, so the check is known to be able to fail.
- `dispatch_wiring` (B11-1): `dead` now means *declared, has reads, and no write inside the payload region*.
  On the repaired patch the decision `lz_after_experts = lz_next && gdn_lazy_after_experts();` sits above
  both the payload capture and the `if (!lz_after_experts)` branch, so `dead is False`.
- `event_schedule` / `schedule_change` (new): the gate is proved to move work, not just to be spelled
  differently. With the gate off the schedule is the baseline's (join points unchanged, same statement
  sequence); with the gate on the fork/commit/join sequence lands after the expert phase.
- `static_findings` aggregates both into `defects` and a `verdict`. `PASS` on both repaired `0003`
  candidates; `REJECT` with 8 defects on both pre-repair copies.
- One caveat recorded in `gdn_commit.py`'s docstrings and asserted in the test: the split patch's post-expert
  guard (hunk 3) appears **before** its decision (hunk 4) in diff text, which is legitimate because
  `git diff` emits hunks in file order, not control-flow order. Reachability is judged by
  `_site_bodies`/`site_reachability`, never by textual order.

## Two defects in B11 — both now REPAIRED here

Both were present in `183b00d` as committed, and both were reproduced verbatim by the first split's
`0003`. They are recorded here, then fixed in this worktree's `0003` (not in the engine tree, which this
worktree does not contain). The pre-repair record is kept in full below because it is the evidence that the
static checker can actually see the defects: the same checker returns REJECT on the pre-repair bytes.

### 1. The gated path was dead code (repaired)

`lz_after_experts` is initialised `false` at `record_moe.cpp:67` and is first *assigned* at line 251 —
inside `if (dm)`, which begins at line 194. The block that reads it,

    if (lz_after_experts) {                       # line 184
        cudaEventRecord(v_.lz_fork_, cs);
        ...
        lz_open = true;
    }

sits at line 184, **earlier in the same invocation**. Within one call to
`Verifier::WindowRecorder::post`, line 184 therefore always observes `false`, and the post-expert
commit can never be launched. `lz_pf` has the same shape: declared at line 65, assigned at line 238,
read at line 190.

So B11 as committed is a **no-op under its own toggle**: with
`BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS=1` the engine takes the `if (!gdn_lazy_after_experts())` branch at
line 240 and runs exactly the pre-patch order. The default path is unchanged either way, which is why
this is a *missing feature* rather than a regression.

The two `gdn_commit_lazy` call sites were otherwise the same eight statements — verified by normalising
`&pf`/`&lz_pf` to one payload variable and `v_.fin_blocks_`/`lz_blocks` to one block-count expression,
after which the base fork tail and the gated tail differed only in those two names. Moving the gated block
below the `if (dm)` payload construction (or hoisting the assignment above line 184) was therefore enough to
make the toggle mean something: same statements, different order, no new kernel. That is exactly what the
repair does.

The finding was machine-checked, not only argued: `tools/starfire/gdn_commit.py::dispatch_wiring`
reproduced it from the patch's own line positions (`dead is True` for `lz_after_experts` and `lz_pf`).

**What the repair does.** The decision is hoisted above both the payload capture and the branch on it:

    lz_after_experts = lz_next && gdn_lazy_after_experts();
    lz_pf = pf;
    lz_payload_ready = true;
    if (!lz_after_experts) {
        ...  cudaEventRecord / gdn_commit_lazy / cudaEventRecord / lz_open = true
    }

with the post-expert site guarded by `if (lz_after_experts && lz_payload_ready)`. The `lz_payload_ready`
conjunct is not decoration: it keeps the post-expert site inert when `lz_next` was false and no payload was
ever captured, so the gate cannot fire on a layer that had nothing to commit. With the gate off the
statement sequence is the baseline's, unchanged.

### 2. The environment variable was spelled `GND`, not `GDN` (repaired)

    record_moe.cpp:33   // ... setting BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS=1
    record_moe.cpp:38   std::getenv("BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS");

`GND` occurred twice in the whole engine tree and nowhere else; `GDN` occurred zero times. The comment and
the `getenv` agreed with each other, so the toggle was at least self-consistent — but the name contradicted
the domain term used everywhere around it (`lz_*`, `gdn_commit_lazy`, `lazy_layer`, `gdn_idx`), and the
candidate specification in [`patches/starfire/`](../README.md) previously documented
`--exp gdn_lazy_fork_after_experts=0`, a third spelling that no engine byte read. That specification
spelling is now retired in favour of the single environment variable above.

The spelling was machine-checked too: `tools/starfire/gdn_commit.py::toggle_spelling` reads the
`getenv`/comment names out of the patch's added lines and reported `consistent is False` against the domain
term `GDN`.

**What the repair does.** `GND` → `GDN` in both sites: the comment at `record_moe.cpp:33` and the
`std::getenv` at `record_moe.cpp:38`. `GDN` now appears where the surrounding domain vocabulary
(`lz_*`, `gdn_commit_lazy`, `lazy_layer`, `gdn_idx`) expects it. This is an environment-variable interface
change: anything that was exporting the old name stops working, which is the intended effect — the old name
was a misspelling of the domain term and the candidate specification never used it.

### What remains for the parent (engine tree, out of this worktree's scope)

The patch-side repair is done. Landing it in the engine tree is not, because `record_moe.cpp` lives in
`work/starfire/basalt`, which is outside this worktree. When the parent lands the split:

1. Apply the repaired `0003` in place of the first one. Do not amend `183b00d`; land the repair as its own
   commit on the `starfire/b11-lazy-gdn-ordering` branch.
2. Re-check the two names in the engine tree: after the patch, `grep -rn GND src/` must be empty and
   `GDN_LAZY_AFTER_EXPERTS` must appear twice in `decode/verify/record_moe.cpp`.
3. **Compile the repaired bytes.** This worktree cannot: `work/starfire/basalt` is absent. Build
   `model_qwen4exp` off `62f605f` + the base ordering fix + the repaired `0003` and record the result; the
   compile-evidence table above covers the pre-repair bytes only.
4. Re-run `tools/starfire/gdn_commit.py::static_findings` against the regenerated engine-side patch and
   confirm `verdict: PASS`, `defects: []`, `spelling.consistent is True`,
   `wiring.lz_after_experts.dead is False`. Both engine candidates in this repo already report PASS.
5. The three defect-pinning tests that asserted the defective state are gone. They were replaced by
   intended-behaviour tests plus a REJECT half that rebuilds a defective candidate in a temp file and
   asserts the checker still catches it. Do not restore the old pins.

## What is still blocked on a GPU

Nothing here was measured on a device. Carried forward from
[`results/starfire/manifests/starfire-patches.sha256.json`](../../results/starfire/manifests/starfire-patches.sha256.json),
`blocked_pending_gpu_authorization`:

- **B07** — real peak and real lifetime of each span on an R0/R0D run; whether `layout_fits` passes on
  the carve's own spans at every served chunk size. There is no reclaim claim: B07 accounts, it does not
  reuse. Searched `prefill/` for `reuse`/`recycle`/`pool` and found no scratch pooling to account for.
  Also **undemonstrated, not verified**: no speculative-rollback path touching prefill scratch was found
  (cancellation exists — `prefill/run.cpp:61,99` `should_stop`, `staging.hpp` atomic abort — and the only
  `cudaFree` calls are `serve/qfn_read.cpp:134-143` `free_own`, which device-synchronises first, and
  `layout.cpp` `relayout`, which synchronises `cs` and copies). Lifetime safety is argued from those
  facts, not measured.
- **B10** — whether the engine keeps both copies of the duplicated float tensors resident in VRAM. The
  byte figures are **disk** figures and must not be quoted as VRAM savings. Note also that on the
  single-GPU path the BF16 arena copies are already never staged: `load/layer_plan.cpp:103-123` builds
  `hc8_names` only when `hc8_only() && !hc_fp8_loaded() && !multi_gpu && !*context.split_same` and puts
  those names in `skip`. B10 therefore *audits* resident pointers; the elimination happens upstream.
  BF16 cannot be dropped unconditionally: FP8/8-bit consumers span `decode/verify/hc8.cpp`,
  `kernels/hc_fused.cu`, `kernels/hc8_gr.cu`, `prefill/gemm.cu`, `decode/mtp/load.cpp`,
  `load/prompt_split.cpp` (`hc8_widen_into`) and `decode/verify/record_moe.cpp:230`, while
  `prefill/layer.cpp:60-130`, `decode/layer.cpp:1711,1844-1846` and inject/norm still require BF16/F32.
- **B11** — kernel durations under both orders, decode throughput at a sample size that can resolve it,
  and bit-exactness of the two orders. This was moot while defect 1 stood, because the "after experts"
  order was unreachable; the repair makes the gate reachable, so the measurement is now meaningful and
  still needs a GPU. **Additionally blocked on the compile**: the repaired bytes have never been built
  (no engine tree in this worktree), so B11 is not ready for a GPU run yet either.

## Integration contract

The split lives in this worktree because this worktree is the menagerie repo and does not contain the
engine tree or commit `183b00d`. To land the three as separate engine commits, in the engine tree
`work/starfire/basalt` (read-only from here):

    cd work/starfire/basalt
    git switch -c starfire/b07-hc-scratch-accounting   62f605f
    patch -p1 < <path-to>/0001-…patch && git commit -am "qwen4exp prefill/serve: B07 HC scratch-span accounting"
    git switch -c starfire/b10-duplicate-bf16-accounting starfire/b07-hc-scratch-accounting
    patch -p1 < <path-to>/0002-…patch && git commit -am "qwen4exp load: B10 duplicate BF16 HC row accounting"
    git switch -c starfire/b11-lazy-gdn-ordering       starfire/b10-duplicate-bf16-accounting
    patch -p1 < <path-to>/0003-…patch && git commit -am "qwen4exp verify: B11 lazy GDN commit ordering toggle"

Stacked, the three tips reproduce `183b00d`'s four files byte for byte for **three of them** — see
[Proof the split is lossless — and where it no longer holds](#proof-the-split-is-lossless--and-where-it-no-longer-holds);
the repaired B11 differs from `183b00d` on `record_moe.cpp` in exactly the two repaired hunks. The existing
`master` history — including `183b00d` and `dfde339` — is left untouched. No branch was created or
deleted here: the engine tree was read for content only.
