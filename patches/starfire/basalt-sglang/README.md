# STARFIRE S1/S2/S3/S4 — real applicable diffs against the Basalt qwen4exp engine

**These four files are APPLICABLE DIFFS, not specifications.** Unlike [`patches/starfire/`](../README.md)'s four
candidates (B01/B07/B10/B11), every hunk here was written against a real engine tree at

```
base  a8c99e072946458da9744423202cb2d3795cefa9      (work/upstream/basalt)
```

and each was checked with `git apply --check` from that base, applied, and compiled per
translation unit. **None has been run on a GPU** — see [What is blocked](#what-is-blocked-and-on-what).

**There is deliberately no `series` file here**, exactly as for the parent directory:
[`flake.nix`](../../../flake.nix) applies patches by reading a `series` file, so adding one would put these into a
build. Nothing in this directory can enter a build without someone adding that file on purpose.

## The four candidates

| id | file | toggle (default off) | file touched | upstream PR | what is carried |
|----|------|----------------------|--------------|-------------|-----------------|
| S1 | `0001-gdn-rec-narrow-verify-window.patch` | `--exp gdn_rec_narrow=1` | `src/kernels/cuda/gdn_window.cu` | [#55370](#55370-narrow-verify-tile--not-applicable-as-upstream-wrote-it) | a narrower MAXT bucket, not upstream's Triton tile |
| S2 | `0003-qsa-verify-deep-stage.patch` | `--exp qsa_verify_deep_stage=1` | `qsa_dec_attn.cu` + `qsa_dec_attn_body.inc` | [#55371](#55371-direct-fp4-kv-pool-qsa--already-present-in-basalt) | a deeper verify staging arm, not upstream's in-place read |
| S3 | `0002-gu-lowm40-nvfp4-rows2-one-token.patch` | `--exp gu_lowm40=1` | `src/kernels/cuda/iq_kernels.cu` | [#55373](#55373-native-lowm-nvfp4-fused-moe--no-kernel-applicable) | a host bound, not upstream's 503-line kernel |
| S4 | `0004-pair-tile-ring-depth.patch` | `--exp pair_ring=3` | `src/models/qwen4exp/kernels/dense_tc.cu` | **none — an audit delta** (see [the six-item audit](#the-six-item-audit-of-strata-8684s-safe-tier-five-already-present)) | a third weight-ring slot, not a port of anything |

Every gate reads `basalt::core::exp_flag("<name>", 0) != 0` — the engine's own convention
([`include/basalt/core/diag.hpp`](../../../work/upstream/basalt/include/basalt/core/diag.hpp), parsed from
`--exp NAME=V` at [`src/models/qwen4exp/flags.cpp`](../../../work/upstream/basalt/src/models/qwen4exp/flags.cpp)).
The in-tree precedents are `gu_rows2`, `qsa_kv_after_q`, `hc_pf_next`, `commit_early`, `gdn_in_place` and
`qsa_select_3x`. S4 is the one exception to the `!= 0` shape: it reads a **number**, `exp_flag("pair_ring", 2)`, and
resolves to the deep depth only when that number is **exactly 3**. With every flag unset the four files behave
byte-identically to the base.

## Applying

```sh
cd work/upstream/basalt          # a tree at a8c99e072946458da9744423202cb2d3795cefa9
git apply --check ../../patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch
git am ../../patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch   # or `patch -p1 <`
```

The four are independent: they touch five different files and no candidate's hunk overlaps another's. They may be
applied in any order, individually or together.

## Toggle table

| flag | default | flag on | flag off |
|------|---------|---------|----------|
| `--exp gdn_rec_narrow=1` | `0` (off) | `by_rows` buckets `<=2 → K<2>`, `<=3 → K<3>`, `<=4 → K<4>`, `<=8 → K<8>`, else `K<16>` | the pristine `<=2 / <=4 / <=8 / else K<16>` chain, **byte for byte** |
| `--exp qsa_verify_deep_stage=1` | `0` (off) | the wide (two-row) verify arm stages `VSTG_ONE = 4` tiles | the wide arm stages `VSTG_WIDE = 1`, as today |
| `--exp gu_lowm40=1` | `0` (off) | the NVFP4 type-40 / `n_embd == 2048` branch also takes `native_gu_rows2_kernel` when the call's whole entry count is `<= 1` | the condition reduces to `rows2 && L.n_ff % 2 == 0`, as today |
| `--exp pair_ring=3` | `2` (off) | the pair tile kernel's weight ring takes **three** slots, so two tile copies are in flight instead of one | the pristine two-slot ring: `i % 2 == i & 1`, `(i / 2) & 1 == (i >> 1) & 1`, `i + 2` — **byte for byte** |

S4's default is a *number*, not `0`, so the table's "default" column reads `2`. The gate is exact: unset, `0`, `1`,
`2`, `4`, `7` and any other value all take the pristine kernel, because only `== 3` selects the deep depth. The
kernel is templated on the depth (`RING`), so **both** depths are instantiated for all six `(XR, DB, LQ)` shapes and
the selection is a runtime branch on `const bool deep` — the depth cannot be a template argument from a flag value,
since a runtime value is not a constant expression. That is the one thing about this patch that is a genuine
compiler constraint rather than a style choice, and it is why the object grows from 6 `dense_tc_pair_kernel`
symbols to 12.

## Applicability — what upstream actually did, and why these are not those

S1, S2 and S3 trace to upstream PRs, read from
[`recon/starfire-s0.2/reviews/`](../../../recon/starfire-s0.2/reviews/), and none of them is carried as written.
Recording that is the deliverable, not a footnote. **S4 has no upstream PR at all**: it came out of auditing the
engine base against Strata #8684's safe-tier list, which is recorded in its own section below.

### #55370 narrow verify tile — NOT APPLICABLE as upstream wrote it

Merge [`1aa4540dc6805eb907f904d16592c15707f98b76`](https://github.com/sgl-project/sglang/commit/1aa4540dc6805eb907f904d16592c15707f98b76),
base `b69214f35e86050e9e7663fefb0836c2b630b323`, head `1674f86f2938441ff857021474d57aca6b8632cb`, **1 file**:
`fused_sigmoid_gating_recurrent.py`. It adds `_is_sm120` and returns `(8, 1)` for
`_is_sm120 and target_verify and not is_kda and n == 1 and k == 128 and v == 128`; its comment claims "BV=8 is 24%
faster than BV=32 and bit-identical; larger batches are unmeasured".

Basalt has **no Triton tile to widen**. `rec_block`'s grid is fixed at four blocks per value head (callers index
`blockIdx.x / 4` and `blockIdx.x % 4`), so the value tile is not a free parameter. What Basalt *does* have is the
same underlying defect in a different kernel: `by_rows` picks the kernel's `MAXT` from a bucket boundary above the
window's width, so a 3-token window in the `<= 4` bucket iterates one dead token in `rec_block`'s per-token loops.
S1 addresses that. It is **not** upstream's change and it does not reproduce upstream's 24%.

### #55371 direct FP4 KV pool QSA — ALREADY PRESENT in Basalt

Merge `87c7111d60cd96885c2df5a4f0b6f7ceefd45c95`, base `1aa4540dc6805eb907f904d16592c15707f98b76`, head
`5c2a0527f6558747afee0a8fa209ea89d0a0ad0b`, **4 files** including a new `qsa_fp4_sparse_decode.py` (270 lines) and
`_sm120_fp4_sparse_decode()`, so an SM120 backend reads the selected KV — FP4 or BF16 pool — **in place** instead of
gathering a copy first.

Basalt already attends in place, so there is no gather copy to remove:

* `kv_mode_of()` at [`qsa_dec_attn_body.inc:1116`](../../../work/upstream/basalt/src/models/qwen4exp/kernels/qsa_dec_attn_body.inc)
  returns `6` (NVFP4) or `5` (Q4_0) when `pools.k_q4`/`pools.v_q4` are set and `pools.kv_fp4` says which;
* `qsa_dec_attn_supported` (line 1175) requires `pools.page_table != nullptr`;
* the FP4 rows are staged straight out of the pool through `cp_async` into the int8 rows (the
  `KV_MODE == 5 || KV_MODE == 6` arms).

S2 is therefore a **different** change to the same kernel: the verify staging depth.

### #55373 native low-M NVFP4 fused MoE — no kernel applicable

Merge `7e58c036172b09e68fabd20b91ba3fed0d5f4fa0`, base `a5587143ac9013a205c6d32f71685780e45ed3f8`, head
`c89b7ef2da1eb21acf23871441589f800c70ea25`, **6 files**: a new `nvfp4_moe_lowm_sm120.cuh` (503 lines,
`mma.m16n8k16` bf16 on Marlin-repacked W4A16 experts, specialized to hidden 2048 / intermediate 512 / top-8,
1..8 tokens), a new `nvfp4_moe_lowm_sm120.py`, a `_use_nvfp4_moe_lowm_sm120` gate taking
`2 <= m <= min(8, sm120_qwen_request_rows())`, and the `_sm120_pdl_gemv_max_rows` → `_sm120_qwen_request_rows`
rename in `unquant.py`.

Basalt has **no Marlin-repacked W4A16 expert layout** and **no fused 1..8-token MoE kernel**, so there is no kernel
to add a gate to. Its routed-expert gate/up is `native_gu_rows2_kernel` in `iq_kernels.cu`, and what a one-token
verify window is missing is the *host* bound. S3 adds that bound. The row bound differs too: #55373 takes 2..8 rows,
S3 takes exactly 1.

## The six-item audit of Strata #8684's safe tier — five already present

The dispatch this directory's S4 came from asked for the **six verified safe-tier concepts of Strata PR #8684** to be
reimplemented against the Basalt engine. The audit was done by reading the engine at
`a8c99e072946458da9744423202cb2d3795cefa9` file by file, not by pattern-matching names. **Five of the six already
exist.** That is the finding, and it is why S4's `provenance.upstream_commit` is `null` rather than a SHA — inventing
a commit for an audit delta would be fabricated provenance.

| # | safe-tier concept | already present? | where, and what the evidence is |
|---|-------------------|------------------|---------------------------------|
| 1 | fused GDN QKV + Z | **yes** | `dense_tc_pair()` in [`dense_tc.cu`](../../../work/upstream/basalt/src/models/qwen4exp/kernels/dense_tc.cu) with its body in `mid_chain.cu`; called from `record_gdn.cpp:43`, `:70`, `:109` and `record_layer.cpp:160-190` |
| 2 | fused QSA Q + K + V | **not a pair call** | `record_qsa.cpp` issues Q, K and V as **three separate `dense_proj` calls on three PDL streams**. There is no `dense_tc_pair` for QSA to deepen, so this item is not S4's subject either |
| 3 | double-buffered INT8 tensor-core GEMV | **yes** | `dense_sk_mma_kernel` in `dense_sk_mma.cu` / `dense_sk.cu`, and `dense_tc_pair_kernel`'s own two-slot ring |
| 4 | PDL weight prefetch | **yes** | [`include/basalt/kernels/pdl.hpp`](../../../work/upstream/basalt/include/basalt/kernels/pdl.hpp), plus `dense_tc_l2_prefetch`, `hc_pf_next` and the `--exp head_pf` gate |
| 5 | shared-memory QSA block scoring | **yes** | [`qsa_select.cu`](../../../work/upstream/basalt/src/kernels/cuda/qsa_select.cu), in warp / register / seg / tc variants |
| 6 | compact GDN scan | **yes** | [`gdn_window.cu`](../../../work/upstream/basalt/src/kernels/cuda/gdn_window.cu): `rec_rows`, `by_rows`, `kDecMaxT = 16`. S1 narrows its bucket |

What did **not** exist is a weight ring **deeper than two** in the pair tile kernel. That is the one delta, and it is
S4. Three things in that table are worth stating precisely, because a reviewer will check them:

* Item 2 is a **negative** finding. It is not "already present" and it is not "missing" — Basalt's QSA does not have
  the shape the concept assumes, so there is nothing there to add a fusion to. Recording it as "already present"
  would be wrong in the other direction.
* Items 3 and 4 live in *different* files than a name-based search would suggest, so they are cited by file rather
  than by symbol alone. `dense_sk_mma_kernel` is in `dense_sk_mma.cu`, and the PDL prefetch surface is split between
  a header and three call sites.
* Item 6 is present but **already narrower than the concept** in one respect: S1 narrows one of its bucket
  boundaries. That is a change to an existing kernel, not a second implementation of it.

The audit is recorded in the manifest too, as `provenance.audit_evidence` on the S4 entry — six file-level claims,
each with the file it was read in — so a reviewer can re-check any one of them without re-reading this section.

## The honest finding on S4, recorded rather than dressed up

**A deeper ring is a larger request, so the deep ring NARROWS the shapes the flag-on path admits.** That is the
opposite of what "add a prefetch depth" sounds like, and it is the first thing a reviewer should be told.

`pair_slot_bytes()` is `max(16 * (n_in / 256) * sb(t0), 16 * (n_in / 256) * sb(t1))` — the **larger** of the two
matrices' tiles, so one slot size serves both — and `pair_smem_bytes()` is
`128 + 8 * 16 * kMaxCols * 4 + 2048 + RING * slot_bytes` against a cap of `kPairSmemCap = 99 * 1024 = 101,376`.
Every number in the table below is `tools/starfire/pair_ring.py`'s output, not a hand calculation:

| shape | slot bytes | depth 2 | depth 3 | at depth 3 |
|-------|-----------|---------|---------|------------|
| kFlash (`n_embd` 2560), Q4_K + Q4_K | 23,040 | 52,352 B (51.1 KiB) | 75,392 B (73.6 KiB) | **fits** |
| kMoe / kA3b (`n_embd` 2048), Q4_K + Q4_K | 18,432 | 43,136 B (42.1 KiB) | 61,568 B (60.1 KiB) | **fits** |
| kFlash, int8-row + int8-row | 40,960 | 88,192 B (86.1 KiB) | 129,152 B (126.1 KiB) | **OVER by 27,776 B** |
| kMoe / kA3b, int8-row + int8-row | 32,768 | 71,808 B (70.1 KiB) | 104,576 B (102.1 KiB) | **OVER by 3,200 B** |

Because `dense_tc_pair_supported` budgets at **the depth the flag asks for**, those two int8-row shapes fall back to
`dense_proj`'s separate projections when `--exp pair_ring=3` is set. They do not fail, and they do not launch a kernel
whose shared-memory request was never granted. But they also lose the pair kernel's fusion at exactly the
configuration the flag turns on. Whether that trade is right is a GPU question and is listed under
[What is blocked](#what-is-blocked-and-on-what).

What the patch does *not* do is widen anything. The pristine bound and the deep bound are on the same quantity and
the deep one is looser, so the flag-on arm is a **strict subset** of the pristine arm's admitted shapes.

## The honest finding on S3, recorded rather than dressed up

`tools/starfire/gu_lowm40.py` and its tests establish that the pristine bound and the candidate's bound are on the
**same quantity** — the call's **total** entry count — and the candidate's is **tighter**:

```
pristine:   gu_rows2_on()          && cap_entries <= 16
candidate:  rows2 || (gu_lowm40_on() && cap_entries <=  1)
```

So the candidate's arm admits a **strict subset** of the pristine arm's calls and **changes no call's outcome**. A
one-token verify window (`cap_entries == 1`) already qualified under `16`. What S3 changes is *which bound decides*
the shape for the one-token case.

A per-group widening — 24 entries over 24 groups, where every group is a single row — would be a different and
larger change, and is **not** what this patch does. The model records that case explicitly as
`counterexample_that_is_NOT_added`. The device side is already shape-safe: `native_gu_rows2_kernel` branches on
`(e1 - e0 == 1)` per group and falls back to its own `row_dot_multi<TG, 1, true, false, KC>` loop, so a loosened
bound can only be slower, never wrong.

## Compile evidence

Each patched translation unit was compiled with the toolchain actually present on this host. `work/upstream/basalt`
was restored to pristine after each round, and its touched files were byte-compared against their pristine blobs (the
tree is gitignored, so `git status` cannot see it).

```sh
INC=/nix/store/427w9izb184j3c5kc2h571i0gg06bi6z-cuda-merged-13.5/include
FLAGS="-std=c++20 -arch=sm_120a --expt-relaxed-constexpr -DBASALT_CUDA_CC=120 -I$INC -Iinclude -Isrc -Isrc/models/qwen4exp/kernels"
cd work/upstream/basalt
nvcc $FLAGS -c src/kernels/cuda/gdn_window.cu                        # exit 0, 9,590,920 B object
nvcc $FLAGS -c src/kernels/cuda/iq_kernels.cu                        # exit 0, 9,799,768 B object
nvcc $FLAGS -c src/models/qwen4exp/kernels/qsa_dec_attn.cu           # exit 0, 1,406,680 B object
nvcc $FLAGS -c src/models/qwen4exp/kernels/dense_tc.cu               # exit 0, 0 warnings
```

### S4's compile evidence, with a control run

S4 was compiled **twice, from the same tree and the same command** — once pristine and once patched — so the object
size growth is attributable to the patch and not to the toolchain. This is the one candidate here where a
before/after pair exists, and it is the reason the symbol count below is worth reading.

```sh
# control: the UNPATCHED tree
nvcc $FLAGS -c src/models/qwen4exp/kernels/dense_tc.cu -o /tmp/pristine.o
# exit 0, 0 log lines, 2,594,592 B object
cuobjdump --dump-elf-symbols /tmp/pristine.o | grep -c dense_tc_pair_kernel    # 6

# patched: git apply --check -p1 (exit 0), then git apply -p1
nvcc $FLAGS -c src/models/qwen4exp/kernels/dense_tc.cu -o /tmp/patched.o
# exit 0, 0 warnings, 3,640,944 B object, sha256 664c602e87370a301a56de2991bba54ff5a3c0617c42ffa95a45050ce158fecf
cuobjdump --dump-elf-symbols /tmp/patched.o | grep -c dense_tc_pair_kernel    # 12
```

**6 symbols become 12.** The pristine object carries the six `(XR, DB, LQ)` shapes at one depth; the patched one
carries the same six at each of the two ring depths, and the mangled names' `Li2E` / `Li3E` suffixes confirm that both
depths were instantiated rather than one being dead-stripped. That is the direct evidence for the "both depths are
compiled, the choice is a runtime branch" claim above, and it is also why the object grows by 1,046,352 B — a 40%
increase in this translation unit, which is a real cost of the flag and is recorded here rather than buried.

The patch's application was verified three ways before the compile: `git apply --check -p1` exits 0, `git apply -p1`
succeeds, and the resulting file `cmp`s byte-identical against the edited scratch tree
(`work/starfire/basalt/src/models/qwen4exp/kernels/dense_tc.cu`, sha256
`5be5b00822b42730d54b5097a2940bd3269bdab5a2e470228ce77994c1e74f01`) — which is also the tree the patch was
extracted from, against the pristine blob
`/nix/store/4qqr30v3ljmydaczhf1yz324l77727qm-source/src/models/qwen4exp/kernels/dense_tc.cu` (sha256
`967007b1…`). The extracted patch is 233 lines / 16,826 B, sha256
`3e79f182e939eaf9417a432ffd685d94f01db362f2d9b670ed99055471efe2bc`.

nvcc is CUDA **13.5.79**; `nvidia-smi` reports an RTX 5090 at compute_cap **12.0**, which is why `-arch=sm_120a` is
the right target. The hardware is present and is **not authorized to run**.

**This is a per-translation-unit compile, not a build.** It proves the patches compile in context; it does not prove
the engine links, boots or serves.

### The 0003 namespace/include root cause, found by compiling

`qsa_dec_attn_body.inc` is `#include`d **twice** — at [`qsa_dec_attn.cu:39`](../../../work/upstream/basalt/src/models/qwen4exp/kernels/qsa_dec_attn.cu)
and `:44` — and **both times inside** `namespace basalt::kernels`. A `#include "basalt/core/diag.hpp"` placed at the
`.inc`'s top therefore reopens `namespace basalt` *nested inside* `namespace basalt::kernels`, producing
`basalt::kernels::basalt`, and every later `basalt::log::error` in that file fails with

```
name followed by "::" must be a class or namespace name
```

The include belongs in the `.cu`, above the includes. The patch's own comment records this so the next reader does
not "tidy" it back into the `.inc`.

## What is blocked, and on what

`[MEASURED-SCOPE: NOT MEASURED — PENDING GPU AUTHORIZATION]`

The machine-checkable spelling of that line, which is what
[`results/starfire/manifests/starfire-patches.sha256.json`](../../../results/starfire/manifests/starfire-patches.sha256.json)
records in each candidate's `measured_scope` and what [`tools/starfire/manifest_check.py`](../../../tools/starfire/manifest_check.py)
looks for in this file — the em dash above is the human-readable form, the hyphen is the field value:

`[MEASURED-SCOPE: NOT MEASURED - PENDING GPU AUTHORIZATION]`

Nothing here has been run. The blocked items, per candidate:

* **S1** — kernel durations for `K<3>` at `max_t == 3` against `K<4>` there; decode throughput at a sample size that
  can resolve a difference (the whole affected domain is **one** window width out of 16); bit-exactness of the two
  bucketings. `rec_rows` is identical under both, so the staged rows do not change — but that is a statement about
  the source's structure, not a measured parity result.
* **S2** — whether `cudaFuncSetAttribute` for the **83.0 KiB** dynamic shared-memory request
  (`sizeof(VSmem<4>) = 84,992 B`) is **granted** on the target device. `VSmem<1>` at 33.5 KiB is below the 48 KiB
  floor of `opt_in_merge`, so it requests nothing at all; only the flag-on arm depends on this. Also: kernel time
  for the wide shape at staging depth 1 against 4, and bit-exactness of the two depths. The QSA path cannot be
  exercised here at all — the local RadixArk checkpoint is absent from this worktree.
* **S3** — kernel time for `native_gu_rows2_kernel` against `native_gu_multi_kernel` at one token on the type-40 /
  `n_embd == 2048` shape (the 64-vs-1024 block ratio is arithmetic on `GU_ROWS`, not a speedup); bit-exactness on
  real expert weights; and the NVFP4 path itself, since Marlin-repacked NVFP4 weights are absent.
* **S4** — kernel time for the depth-3 ring against depth 2 on the shapes the flag-on path actually admits; the
  occupancy cost of the larger request (73.6 KiB on kFlash Q4_K and 60.1 KiB on kMoe/kA3b against 51.1 and 42.1);
  whether `cudaFuncSetAttribute` **grants** the 75,392 B / 61,568 B request on the target device — `opt_in_check`
  only records that the request would be made, and both depths clear the 48 KiB floor, so the deep arm is the one
  whose success is genuinely in question; bit-exactness of depth 3 against depth 2; and whether falling back to
  `dense_proj` for the int8-row shapes at `--exp pair_ring=3` is the right trade. The QSA path cannot exercise this
  candidate at all — `record_qsa.cpp` issues Q, K and V as three separate `dense_proj` calls on three PDL streams, so
  there is no `dense_tc_pair` for QSA to deepen.
* **ALL** — GPU execution of any candidate. And the full engine build and link: only `nvcc -c` was done, on all four
  touched `.cu` files.

The struct sizes in the S2 model are **arithmetic on the engine's own constants**, not a compiled `sizeof` and not a
device property. So are every byte figure in the S4 table above: they come from [`tools/starfire/pair_ring.py`](../../../tools/starfire/pair_ring.py),
which reimplements `pair_slot_bytes` and `pair_smem_bytes` as arithmetic on the engine's own `SB_BYTES` table. The
one figures in this section that are NOT arithmetic are the object size and the symbol count, and those come from
`cuobjdump` on a real object file.

## Revert

Each candidate is reverted by dropping its one file, or by simply leaving its flag unset:

* S1: drop `patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch`, or leave `--exp gdn_rec_narrow` unset
* S2: drop `patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch`, or leave `--exp qsa_verify_deep_stage` unset
* S3: drop `patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch`, or leave `--exp gu_lowm40` unset
* S4: drop `patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch`, or leave `--exp pair_ring` unset

For S4 the second option is **strictly** equivalent to dropping the file, which is not true of the others and is
worth stating: at the default `2` every ring site reduces to its pristine expression, so the patched translation unit
produces the same six `dense_tc_pair_kernel` instantiations the pristine one does. Leaving the flag unset is not
"the flag is off", it is "the kernel is the pristine kernel".

## Running the CPU models

```sh
./result-sf/bin/python -m pytest tests/starfire/ -q \
    --ignore=tests/starfire/test_starfire_adaptive_drafting.py   # 197 passed
./result-sf/bin/python tools/starfire/manifest_check.py          # exit 0 = the manifest agrees with the files on disk
```

The `--ignore` is not a workaround for anything in this directory. `tests/starfire/test_starfire_adaptive_drafting.py`
(37 `def test_` lines) fails at **collection** with `FileNotFoundError`, because it loads the gitignored
`work/starfire/basalt/adaptive_drafting_policy.py`, which this worker's tree does not carry. It dies before any of its
tests run, it predates S1-S4, and it is unrelated to them. The manifest records it under
`blocked_pending_gpu_authorization` / `ALL` rather than quietly dropping it.

No GPU and no numpy in the four S modules. Their evidence class is `model-not-measurement`: each model carries no
durations by construction.

| candidate | model | tests |
|-----------|-------|-------|
| S1 | [`tools/starfire/gdn_rec_narrow.py`](../../../tools/starfire/gdn_rec_narrow.py) | [`tests/starfire/test_starfire_s1_gdn_rec_narrow.py`](../../../tests/starfire/test_starfire_s1_gdn_rec_narrow.py) (12) |
| S2 | [`tools/starfire/qsa_verify_stage.py`](../../../tools/starfire/qsa_verify_stage.py) | [`tests/starfire/test_starfire_s2_qsa_verify_stage.py`](../../../tests/starfire/test_starfire_s2_qsa_verify_stage.py) (7) |
| S3 | [`tools/starfire/gu_lowm40.py`](../../../tools/starfire/gu_lowm40.py) | [`tests/starfire/test_starfire_s3_gu_lowm40.py`](../../../tests/starfire/test_starfire_s3_gu_lowm40.py) (10) |
| S4 | [`tools/starfire/pair_ring.py`](../../../tools/starfire/pair_ring.py) | [`tests/starfire/test_starfire_s4_pair_ring.py`](../../../tests/starfire/test_starfire_s4_pair_ring.py) (19) |

S4's model is the only one of the four that enumerates a **schedule** rather than a count. It checks three properties
of the ring at every depth it is asked about — the issued set equals the consumed set, no slot is re-issued while its
reader is outstanding, and the barrier phase equals the slot use count — over ring in {1, 2, 3, 4, 5, 7, 8} and
`mine` in 0..47, with zero violations. An earlier version of that invariant check treated the prologue's
`min(ring, mine)` tiles as all live simultaneously and reported 152 spurious violations across that same sweep; the
prologue is `i < RING - 1`, so at ring 2 it issues `min(1, mine)` tiles and the steady state's `i + 2` issues the
second. The model was corrected, not relaxed, and the tests were corrected with it.

## The same four lines, in machine-checkable form

[`tools/starfire/manifest_check.py`](../../../tools/starfire/manifest_check.py) reads
[`results/starfire/manifests/starfire-patches.sha256.json`](../../../results/starfire/manifests/starfire-patches.sha256.json)
and re-checks every SHA-256 and byte count, every `def test_` count, the engine base, `compiled`, `measured_on_a_gpu`,
the per-candidate `revert` and `measured_scope` strings against **this file**, and — for each diff — that every removed
pristine line is either carried by an added line or declared in `pristine_lines_deliberately_narrowed`. Run it with:

```sh
./result-sf/bin/python tools/starfire/manifest_check.py     # exit 0 = the manifest agrees with the files on disk
```
