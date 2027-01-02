# STARFIRE S0.6 — production-equivalent all-off configuration comparison

Audit-only. CPU/source only. No engine was built, no GPU was touched, no production
configuration was changed. Every figure below is a `git diff` / `grep` of the nested
engine tree at the commit named, or a source read of the shipped toggle.

## 0. What "production-equivalent all-off" means here, and what it does not

The claim under test is the one recorded in
[`results/starfire/candidates/receipts.json`](candidates/receipts.json):

> "All three candidate behaviors are gated behind default-off toggles; the
> integration changes no default-path behavior."

Three readings were possible. They are NOT equivalent, and only one is testable on
this host:

| Reading | Testable here? | Verdict |
|---|---|---|
| (i) **Source-level**: with every toggle off, the compiled default path executes the same instructions as before the candidate | yes, by diff inspection | **PARTIAL** — see §3 |
| (ii) **Binary-level**: the candidate binary run all-off produces identical output/telemetry to the incumbent | no — requires building and running both engines on a device | NOT TESTED, and not attempted (no GPU authorization, and the incumbent binary is not in this tree) |
| (iii) **Config-level**: the launch configuration is byte-identical to production | partly — the configuration is recorded, not re-derived | **PARTIAL** — see §4 |

The report below answers (i) and (iii) and states plainly that (ii) is **not**
established. Reading (ii) is the one the receipts sentence most naturally implies, and
it is the one this comparison cannot support.

## 1. The tree compared

Nested engine tree: `work/starfire/basalt`.

- HEAD: `dfde339` "qwen4exp: layer.cpp define kv_idx_q8_on after KvPlan and kv_elastic_state"
- Ancestry verified: `git merge-base --is-ancestor 183b00d HEAD` → **yes**. `183b00d`
  ("0003-qwen4exp-STARFIRE-B07-B10-B11-integration") is an ancestor of HEAD, so the
  B07/B10/B11 integration is in the compared range.
- Baseline for comparison: `62f605f` ("qwen4exp: STARFIRE-B01 i8g16 accuracy-experiment
  track (NOT lossless)"), i.e. the tree immediately **before** the B07/B10/B11
  integration.
- Diff range: `git diff 62f605f HEAD -- <the 4 integration files>` →
  `4 files changed, 410 insertions(+), 25 deletions(-)`.

**Working tree is NOT clean.** `git status --porcelain` reports modified:
`CMakeLists.txt`, `src/models/qwen4exp/load/layer_plan.cpp`,
`src/models/qwen4exp/load/weights.cpp`, `src/models/qwen4exp/prefill/layout.cpp`,
`src/models/qwen4exp/serve/qfn_read.cpp`; and untracked: `ADAPTIVE_DRAFTING_RECORD.md`,
`adaptive_drafting_policy.py`, `include/basalt/models/qwen4exp/prefill/hc_ledger.hpp`,
`qsa_dec_q8_selector.py`, `screening/`, `serve_loop_wiring.py`,
`tests/models/qwen4exp/load/hc8_name_selection_test.cpp`,
`tests/models/qwen4exp/prefill/hc_span_ledger_test.cpp`.

This matters for the comparison: the diffs below are `62f605f..HEAD` (**committed**
state). The uncommitted working-tree edits are additional and are NOT covered by the
all-off equivalence argument in §3 unless separately gated. `CMakeLists.txt` (+11)
adds two host-only test targets (`hc_span_ledger_test`, `hc8_name_selection_test`)
and is test-only. `layer_plan.cpp` (+15) adds the `hc_dup_drop` branch — gated, see §3.

## 2. The toggles and their defaults (all read from source, not from prose)

| Candidate | Gate | Site | Default | Off-means |
|---|---|---|---|---|
| B07 | `getenv("BASALT_QWEN4_HC_SCRATCH_AUDIT")` | [`layout.cpp:197`](../../work/starfire/basalt/src/models/qwen4exp/prefill/layout.cpp:197), [`qfn_read.cpp:24`](../../work/starfire/basalt/src/models/qwen4exp/serve/qfn_read.cpp:24) | **off** (`value != nullptr && atoi(value) != 0`; unset → false) | both report fns return immediately |
| B10 (report) | `exp_flag("hc_dup_report", 0.0) != 0.0` | [`weights.cpp:137`](../../work/starfire/basalt/src/models/qwen4exp/load/weights.cpp:137) | **off** (default `0.0`) | no log line |
| B10 (drop) | `exp_flag("hc_dup_drop", 0.0) != 0.0` | [`weights.cpp:199`](../../work/starfire/basalt/src/models/qwen4exp/load/weights.cpp:199), [`layer_plan.cpp:114`](../../work/starfire/basalt/src/models/qwen4exp/load/layer_plan.cpp:114) | **off** | `dropped` is always false; the `layer_plan` inject-skip branches are unreachable |
| B11 | `getenv("BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS")` | [`record_moe.cpp:36`](../../work/starfire/basalt/src/models/qwen4exp/decode/verify/record_moe.cpp:36) | **off** (unset → false) | the moved fork/commit/join block does not run |
| B01 | `kv_idx_q8_on(...)` selector, `kOff` | [`layer.cpp:540`](../../work/starfire/basalt/src/models/qwen4exp/decode/layer.cpp:540) | **off** | selector returns `kOff`; both call sites (`:654`, `:936`) take the base path |
| AD1 | `ControllerConfig.enabled` | [`adaptive_drafting_policy.py:137`](../../work/starfire/basalt/adaptive_drafting_policy.py:137) | **off** (`enabled: bool = False`) | controller inert; no drafting |

Each gate is a `static const bool` initialised once from the environment, so the
decision is made before any per-token work and cannot vary within a run.

### 2.1 B11's env var carries a spelling defect — recorded, not fixed

The variable is spelled **`BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS`** — `GND`, not `GDN`.
Verified in three places: [`record_moe.cpp:33`](../../work/starfire/basalt/src/models/qwen4exp/decode/verify/record_moe.cpp:33)
(comment), `:38` (`getenv`), and in `git show HEAD:...record_moe.cpp` — so the typo is
**committed**, not a working-tree artifact.

Two consequences, both fail-safe rather than fail-open:

1. The typo does not create a hazard. An unset or misspelled variable both read as
   `false`, so the default is off either way and no candidate can turn on accidentally.
2. The typo is a **tripping hazard for the operator**, not for the code: whoever sets
   `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS=1` (the spelling their own intuition and the
   [`screening-provenance-manifest.md`](screening-provenance-manifest.md) B11 row
   anticipate) will get **silently zero effect**. The candidate will look like it did
   nothing.

The manifest already records that the repaired `…_GDN_…` spelling exists in patch
`6676e567…` and is **not** in either recorded binary. That is consistent with what is
here: HEAD carries the pre-repair `GND` spelling. **Not corrected here** — renaming the
variable changes engine source, which is outside this audit's scope, and B11 is one of
the three excluded candidates anyway (see §5).

## 3. Reading (i): does the all-off default path match? — PARTIAL

The comparison was made per file by inspecting the **deletions** in
`git diff 62f605f HEAD`, because a deletion is the only way an existing default-path
instruction can be changed. Pure additions are harmless to the all-off path only if
they are gated or side-effect-free.

| File | Deletions vs `62f605f` | All-off equivalence |
|---|---|---|
| `decode/verify/record_moe.cpp` (B11) | the 8-line `cudaEventRecord`/`cudaStreamWaitEvent`/`gdn_commit_lazy`/`lz_open = true` block | **EQUIVALENT.** The deleted lines reappear verbatim inside `if (!gdn_lazy_after_experts())` at `:240-249`, and the new `if (lz_after_experts)` block at `:184` is unreachable when the gate is off (`lz_after_experts` is only set true by `… && gdn_lazy_after_experts()` at `:251`). Off ⇒ the original statements run in the original order. |
| `serve/qfn_read.cpp` (B07) | the single line `if (!p.sp->relayout(want, p.cache->device_slot(first), span, e)) return false;` | **EQUIVALENT.** Replaced by `const uint64_t lent_bytes = span; if (!p.sp->relayout(want, …, lent_bytes, e)) return false;` — `lent_bytes` is initialised to `span` and never reassigned before the call, so the argument is bit-identical. The added `hc_scratch_read_report(...)` returns immediately when the gate is off. |
| `prefill/layout.cpp` (B07) | the 14-line `Alloc h; … m.emb = e.take<float>(T * N, ok);` block | **EQUIVALENT IN INTENT, UNVERIFIED IN DETAIL.** The deleted block was hoisted (receipts record: "A scoping bug (`h` out of scope at the call site) was fixed by hoisting the `Alloc h` block"). A hoist changes *where* the allocator is constructed, not what it takes, but that is an argument about C++ semantics I did **not** verify by compiling. Downgraded to UNVERIFIED — see §6. |
| `load/weights.cpp` (B10) | **none.** `git diff … \| grep '^-'` returns nothing: 48 added lines, 0 removed. | **NOT ESTABLISHED.** The diff is pure addition, which is *not* the same as "no default-path change": B10 adds an **unconditional** accounting pass over `wt.all()` (the `inject_rows` / `inject_resident_bytes` loop at `:199-215`) that did not exist at `62f605f` (`git show 62f605f:…weights.cpp \| grep inject_rows` → no match). It runs on every load regardless of any toggle, and it walks the whole weight table twice. It cannot change a tensor or a decision — it only accumulates counters and logs under `dup_report` — but it is new unconditional work on the default path, and the receipts sentence says "changes no default-path behavior". |

**Verdict on reading (i): PARTIAL, not closed.** Three of four files are equivalent by
diff inspection; `weights.cpp` adds unconditional default-path work, and `layout.cpp`'s
hoist is unverified without a compile.

What the receipts sentence *should* have said, and what this comparison supports:

> With every toggle off, no candidate changes a tensor, an allocation decision, a
> kernel choice or a commit ordering. B07's serving-side change is a value-preserving
> rename; B11's moved block is unreachable when off; B10 adds an unconditional
> read-only accounting pass that walks the weight table and logs nothing when off;
> B07's layout hoist is unverified without a build.

## 4. Reading (iii): the production configuration — PARTIAL

The production-equivalent configuration is recorded, not re-derived, in
[`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md)
and mirrored in
[`tools/starfire/companion_memory_budget.py`](../../tools/starfire/companion_memory_budget.py):

| Field | Live value | Source |
|---|---|---|
| `--kv-resident` | `35260` | `LIVE_KV_RESIDENT = 35260` |
| `--kv-ram-pool-mib` | `49152` | `LIVE_KV_RAM_POOL_MIB = 49152` |
| `--slot-contexts` | `262144x16` | `LIVE_MAX_CONTEXT`, `LIVE_MAX_RUNNING` |
| `--prefill` | `8192` | `LIVE_PREFILL` |
| `--indexer-fp8` | on (the production flag) | `INCUMBENT_FP8_ROW_BYTES = 128` |
| VRAM reserve | `128` MiB | `LIVE_VRAM_RESERVE_MIB` |

**The recorded mismatch is real and is not resolved by this comparison.** The
documented resident cap is `40960`; the live production value is `35260`; the
difference is `-5700` (`LIVE_KV_RESIDENT_DIFFERENCE`). `companion_memory_budget.py`
refuses `40960` **by name** for exactly this reason, so a caller cannot silently pass
the documented figure. What unit `--kv-resident` is charged in is not recorded anywhere
in this repository, so `resident_reading_hypotheses()` reports both readings and
asserts neither.

Consequence for the ladder: the 15–25 minute "candidate all-off equivalence" leg must
run at `--kv-resident 35260 --kv-ram-pool-mib 49152` — the **live** figures — on both
arms. Using the documented `40960` would compare neither arm to production.

## 5. Exclusions honoured

B01, B11 and S5 are excluded from the first GPU screening scope. B11 is therefore
outside the all-off comparison's *purpose* even though its gate is enumerated above:
the comparison's value is that B07/B10/AD1's defaults are safe, and B11's `GND`
spelling defect (§2.1) is reported as a finding rather than repaired.

## 6. OPEN — what would close this

1. **The `layout.cpp` hoist.** Close by compiling. `nix build .#basalt-phx-fp8h` was
   recorded as succeeding for the B-track, but that build predates the uncommitted
   working-tree edits. A rebuild of the current tree is required.
2. **Reading (ii), the binary-level equivalence.** Requires building both the
   incumbent and the candidate and running both all-off. That is GPU work and is
   **not authorized**. It cannot be closed in this pre-flight and must not be
   reported as closed.
3. **The uncommitted working-tree edits.** Five modified tracked files and nine
   untracked paths sit on top of HEAD. Either commit them with their own gates
   documented, or record that they are out of the compared range. The
   `CMakeLists.txt` and `layer_plan.cpp` deltas were checked here; the `layout.cpp`,
   `qfn_read.cpp` and `weights.cpp` working-tree deltas beyond `HEAD` were not.

## 7. Reproduction

```sh
cd work/starfire/basalt
git log --oneline -3
git merge-base --is-ancestor 183b00d HEAD && echo "183b00d is an ancestor of HEAD"
git diff --stat 62f605f HEAD -- src/models/qwen4exp/prefill/layout.cpp \
  src/models/qwen4exp/serve/qfn_read.cpp src/models/qwen4exp/load/weights.cpp \
  src/models/qwen4exp/decode/verify/record_moe.cpp
git diff 62f605f HEAD -- <file> | grep '^-'      # the deletions: the only way an
                                                 # existing default-path line changes
git show 62f605f:src/models/qwen4exp/load/weights.cpp | grep inject_rows   # empty
git status --porcelain                            # the dirty-tree finding
grep -rn 'exp_flag("hc_dup_\|BASALT_QWEN4_HC_SCRATCH_AUDIT\|BASALT_QWEN4_GN.D_LAZY' src/
```
