# STARFIRE S0.6 — per-candidate memory decisions (S1, S2, S3, S4, B07, B10, AD1)

CPU-only. Nothing here ran on a GPU. Every byte figure is integer arithmetic on a
constant the repository already records, or is marked **UNMEASURED**. EVIDENCE CLASS:
**DERIVED / MODEL, NOT MEASUREMENT** — matching
[`tools/starfire/companion_memory_budget.py`](../../tools/starfire/companion_memory_budget.py)'s
`CLASS = "derived-not-measured"`.

## 0. The decision this file records, and the one it cannot

The task asked for per-candidate memory-admission decisions. Two different questions
were conflated, and separating them is the whole content of this file:

**Q1 — does the existing admission gate admit any of these candidates?**
**Answer: NO, and not because of the candidates.** `admit()` refuses on all three of
its structural reasons regardless of which candidate is named, because the gate has
**no candidate dimension at all**:

```
admit() parameters: ['name', 'gpu_authorized', 'measured_peak_vram_mib',
                     'kv_resident', 'kv_ram_pool_mib', 'budget_vram_mib', 'budget_host_mib']
CONFIGS keys:       ['C16x262144', 'C12x1048576']
```

There is no `candidate` parameter. The gate is keyed on *configuration* only. So a
per-candidate admission decision cannot be produced by calling `admit()` — there is
nothing to vary. Both named configurations were called and both refuse:

| Config | `allowed` | `companion_mib` | reasons | `gpu_authorized` | `replaces_existing_storage` |
|---|---|---|---|---|---|
| `C16x262144` | **False** | 1600.049 | 3 | False | False |
| `C12x1048576` | **False** | 4800.037 | 3 | False | False |

The three refusal reasons are configuration-independent and identical for every
candidate: (1) 6 ledger lines UNMEASURED, (2) GPU execution not authorized
(`blocked_pending_gpu_authorization`, id ALL), (3) no measured VRAM peak supplied.

**Consequence, stated plainly: producing a "per-candidate memory admission" record
that says `allowed=true` for any candidate would be a fabrication.** The gate cannot
be satisfied for any candidate, so no candidate-specific record can assert admission.
What follows is therefore a **memory-footprint classification**, not an admission.

**Q2 — what is each candidate's memory effect, and is it in the class the gate governs?**
Answer: **none of the seven is the companion table the gate budgets.** This is the
substantive finding.

## 1. The gate budgets the B01 companion, and only the B01 companion

`companion_memory_budget.py` budgets exactly one object: the 160 B/row INT8-g16
**companion index table** (128 int8 codes + 8 float32 scales, one row per
`IDX_BLOCK = 4` context cells, over `LAYERS = 10` QSA layers), from
[`tools/starfire/indexer_i8g8.py`](../../tools/starfire/indexer_i8g8.py).

- `replaces_existing_storage()` → **False**; `replacement_credit_bytes()` → **0**.
  The companion is additive; the incumbent FP32 (512 B, 1290 B/cell) and the
  production `--indexer-fp8` (E4M3, 128 B, 330 B/cell) both keep their cost.
- The companion belongs to **B01**, which is **excluded** from this screening scope.

**Therefore the gate's subject is out of scope for the first screening operation, and
the six in-scope candidates are not its subject at all.** Any statement of the form
"S1 passes memory admission" would be a category error.

## 2. Per-candidate footprint classification

Each candidate was classified by reading its own tool module and running its model.

| Candidate | Memory class | Derived figure | Source of the figure | In the gate's subject? |
|---|---|---|---|---|
| **S1** GDN rec-narrow window | shared-memory **row count** | `rec_rows` **identical under both** arms; `windows_whose_bucket_changes = [3]`; `dead_tokens_removed_total = 1`; `new_instantiations = [3]` | [`tools/starfire/gdn_rec_narrow.py`](../../tools/starfire/gdn_rec_narrow.py) `report()` | **No.** A bucket/narrowing change at one window size. Adds **one** kernel instantiation (MAXT=3), which is code size and register/shared-memory *instantiation* pressure, not a pooled-allocation increase. |
| **S2** QSA verify deep stage | dynamic **shared memory per block** | `vsmem_bytes`: STG0 `17408`, STG1 `34304`, STG2 `51200`, STG3 `68096`; `per_stage_bytes = 16896`, `shared_tail_bytes = 17408` | [`tools/starfire/qsa_verify_stage.py`](../../tools/starfire/qsa_verify_stage.py) | **No.** Per-block dynamic smem. The recorded gate is that a request `<= 48 * 1024` returns early and never asks for the opt-in — so STG2/STG3 (`51200`, `68096`) **cross** the 49152 threshold and do request the opt-in. That is an occupancy/launch-shape effect, not a VRAM allocation. Whether the larger request is *granted* is **UNMEASURED**. |
| **S3** GU low-M40 NVFP4 rows-2 | **no** new allocation modelled | `gu_rows = 8`, `pristine_bound = 16`, `candidate_bound = 1` | [`tools/starfire/gu_lowm40.py`](../../tools/starfire/gu_lowm40.py) `report()` | **No.** A gate-bound narrowing (16 → 1) that decides *whether* the rows-2 path is taken. It changes which blocks are computed, not how much is allocated. |
| **S4** pair-tile ring depth 3 | dynamic **shared memory** staging width | `sb_bytes(0) = 136`, `pair_sb(False,0) = 136`, `pair_sb(True,0) = 136` | [`tools/starfire/pair_ring.py`](../../tools/starfire/pair_ring.py) | **No.** Ring-depth scheduling plus smem staging. **Caveat from the manifest: S4 is in the screening binary `048a54…` only, NOT in the S-track `194bdd…`, and was never engine-built** (compiled standalone, `nvcc -c`, 3,640,944 B object). Its footprint has never existed inside an engine. |
| **B07** HC scratch span accounting | **zero** new memory — it is an *accounting* candidate | `accounting()` keys: `prompt_read_region_mib`, `verifier_arena_mib`, `sum_of_recorded_spans_mib`, `r1_upper_bound_mib`, `r1_verdict`, `spans`, `class`, `measured` | [`tools/starfire/scratch_accounting.py`](../../tools/starfire/scratch_accounting.py) | **No.** B07 adds span *reporting* and a `layout_fits` check. Its own title says "no reuse, no resize". `r1_reclaimable_bytes(1e9, 3e8) = 3.0e8` is the *upper bound of what could be reclaimed* — a hypothetical, not an allocation. B07 changes no byte count. |
| **B10** duplicate BF16 HC row elimination | **host/arena** duplication, not VRAM | `duplicate_bytes()` keys include `dense_plus_hc8_mib`, `hc8_mib`, `hc8_entries`, `hc8_bytes_per_entry`; `HC_BF16_ROW_BYTES = 8192` | [`tools/starfire/hc_rows.py`](../../tools/starfire/hc_rows.py) | **No.** B10's *report* arm allocates nothing. Its *drop* arm (`hc_dup_drop`, default off) compacts inject rows out of the arena — that is a **host RAM / weight-arena** effect, and it is **off**. The recorded duplication is that both forms of the same matrix are live for the whole run. |
| **AD1** adaptive drafting | **bounded, CPU-side** policy state | `SlotStats` is bounded by construction: fixed-size EMWA per source, fixed-size rings that never grow (`DEFAULT_STATS_WINDOW`); `test_per_slot_statistics_are_bounded_and_the_rings_never_grow` passes | [`work/starfire/basalt/adaptive_drafting_policy.py`](../../work/starfire/basalt/adaptive_drafting_policy.py) | **No — and AD1 is not in any binary.** AD1's memory is Python policy state on the **host**, per slot. It allocates no KV, no VRAM, no companion table. Its draft tokens do, however, imply speculative verify work whose scratch is **UNMEASURED** for this candidate. |

## 3. The decisions

For each in-scope candidate the decision is the same shape, and it is the same for all
seven. It is recorded per candidate below because the *reason* differs, and because a
single blanket "refused" would hide which gap is which candidate's.

| Candidate | Memory decision | Reason |
|---|---|---|
| **S1** | **NOT ADMISSION-BEARING.** Proceed to CPU/screening scope; no memory admission required or available. | Changes shared-memory bucketing only; no pooled allocation. Gate has no candidate dimension and its subject (B01's companion) is out of scope. |
| **S2** | **NOT ADMISSION-BEARING, with one measured-unknown.** The STG2/STG3 dynamic-smem request crosses the 48 KiB opt-in threshold; whether it is granted is UNMEASURED. | Per-block smem, not VRAM. This is a *launch-shape* risk for the 25–45 minute leg, not a memory-admission question. |
| **S3** | **NOT ADMISSION-BEARING.** | Gate-bound narrowing; no allocation modelled. |
| **S4** | **NOT ADMISSION-BEARING, and UNBUILT.** Its footprint has never existed inside an engine. | Screening binary only; standalone `nvcc -c` object; never engine-built. |
| **B07** | **NOT ADMISSION-BEARING. Zero memory delta by construction.** | Accounting-only candidate; reports spans, reuses nothing. |
| **B10** | **NOT ADMISSION-BEARING while `hc_dup_drop` is off.** The report arm allocates nothing. | The drop arm is a host/arena effect and is default-off. If the window ever turns `hc_dup_drop` on, that is a **new** memory decision requiring its own evidence — it has none. |
| **AD1** | **NOT ADMISSION-BEARING. Host-side, bounded by construction. Not in any binary.** | Policy state is fixed-size EMWA + non-growing rings. The speculative-verify scratch it would need is UNMEASURED. |

**No candidate is refused *because of its memory*.** All seven are refused *admission*
in the sense that the gate cannot admit anything, and none of them is the gate's
subject. Neither fact licenses a GPU run: the authorization boundary is separate and
is recorded below.

## 4. What this does NOT change

The companion verdict in
[`results/starfire/companion/admission.json`](companion/admission.json) is **unchanged**:

```
allowed            = false
all_probes_hold    = true
probes_held/total  = 12 / 12
refusals           = 3
gpu_authorized     = false
class              = derived-not-measured
```

`re-running` this analysis did not recompute, override, or relax that verdict. It is
about the **B01 companion**, which is excluded from this screening scope. The
`blocked_pending_gpu_authorization` entry (ids B01, ALL) stands, and its fifth blocked
item is explicit: *"GPU execution of ANY candidate… it is NOT AUTHORIZED TO RUN. This
is an authorization boundary, not a capability gap."*

## 5. The six UNMEASURED ledger lines (why no candidate can close the ledger)

`UNMEASURED_KEYS`: `allocator_alignment_granularity`, `cuda_graph_allocations`,
`scratch_buffers`, `concurrent_slots`, `cow_and_checkpoint_state`,
`speculative_rollback`.

Four of these six are **directly** the memory questions the in-scope candidates raise,
and none has a recorded figure:

- `scratch_buffers` — exactly B07's subject and S2/S4's smem question. B07 *measures*
  spans at runtime, but no pre-window figure exists, and B07 is not built into a
  screened binary with the measurement enabled.
- `cuda_graph_allocations` — S4's ring depth and S2's launch shape both move graph
  capture; the recorded figure is 244 MiB at 48 row counts
  ([`scratch_accounting.SPANS`](../../tools/starfire/scratch_accounting.py) →
  `batch_window_graphs = 255852544`), which is the *incumbent's*, not a candidate's.
- `speculative_rollback` — AD1's question. `rollback_gdn_snapshot` is charged for GDN
  state only; AD1's rollback span is unrecorded.
- `concurrent_slots` — any multi-slot candidate.

**This is the honest reason the ledger does not close, and it is a reason that survives
every per-candidate analysis in §2.** A per-candidate memory table cannot close a
ledger whose six unmeasured lines are cross-cutting.

## 6. Reproduction

```sh
./result-sf/bin/python - <<'PY'
import sys, inspect
sys.path[:0] = ['tools/starfire', 'tools', 'tools/quantize']
import companion_memory_budget as cmb
print(inspect.signature(cmb.admit))          # no candidate parameter
print(list(cmb.CONFIGS))                     # configuration keys only
for n in cmb.CONFIGS:
    r = cmb.admit(n); print(n, r['allowed'], r['companion_mib'], len(r['reasons']))
print(cmb.UNMEASURED_KEYS)
PY
```
