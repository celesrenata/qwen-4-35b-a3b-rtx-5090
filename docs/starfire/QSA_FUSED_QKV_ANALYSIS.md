# STARFIRE S5: is the missing fused QSA Q/K/V projection worth building?

Tags: **[S]** source-derived from this repository's own records; **[A]** arithmetic on those records; **[U]** unknown,
needs a GPU; **[H]** hypothesis, explicitly not claimed. CPU only. Nothing here was run on a GPU and no kernel was
written.

The dispatch asked for the **missing fused QSA Q + K + V projection** to be investigated, and for that investigation
to measure the reduction in launch overhead, weight traffic and temporary memory **against** the additional register
pressure and reduced occupancy. It did not ask for the kernel, and this analysis does not produce one.

Every byte figure below is the output of
[`tools/starfire/qsa_qkv_fusion.py`](../../tools/starfire/qsa_qkv_fusion.py), pinned by
[`tests/starfire/test_starfire_s5_qsa_qkv_fusion.py`](../../tests/starfire/test_starfire_s5_qsa_qkv_fusion.py) (8
`def test_` lines). Reproduce with:

```sh
./result-sf/bin/python tools/starfire/qsa_qkv_fusion.py                       # the full verdict, as JSON
./result-sf/bin/python -m pytest tests/starfire/test_starfire_s5_qsa_qkv_fusion.py -q   # 8 passed
```

The model's evidence class is `model-not-measurement`, like the four S models: it carries no durations by
construction, and its `timing` field is `null`.

## 1. The gap is real, and it is exactly one of six audit items

[`patches/starfire/basalt-sglang/README.md`](../../patches/starfire/basalt-sglang/README.md) section "The six-item
audit of Strata #8684's safe tier — five already present" records that five of the six concepts already exist in
Basalt at engine base `a8c99e072946458da9744423202cb2d3795cefa9`. Item 2 — fused QSA Q + K + V — is recorded as a
**negative** finding:

> Item 2 is a **negative** finding. It is not "already present" and it is not "missing" — Basalt's QSA does not have
> the shape the concept assumes, so there is nothing there to add a fusion to.

`record_qsa.cpp` issues Q, K and V as three separate `dense_proj` calls on three PDL streams. There is therefore no
`dense_tc_pair` on the QSA path to deepen, and S4's ring-depth candidate cannot reach this path at all (section 6).

What Strata PR #8684 actually adds, read from
[`recon/starfire-s0.2/reviews/Niko1221__Strata-PR8684.json`](../../recon/starfire-s0.2/reviews/Niko1221__Strata-PR8684.json)
(the PR is closed and unmerged, head `29a5b4ab`, 24 files):

* a new kernel entry point `dense_i8_tc_q8_multi_mmvq(x_q8_1, n_in, T, outs, n_outs, stream)` in
  `engine/include/strata/kernels/dense_i8_tc.hpp`, taking 2 or 3 Q8_0 INT8 tensor-core projections that share **one**
  quantized activation;
* gates `T <= 8`, `n_in % 512 == 0`, every weight `native_type == 8`, and `nv8211_current()`;
* fallback guards that reject `n_outs > 3`, misaligned weight pointers, and an `n_out` that is not a multiple of 16,
  falling back to the separate `native_mmvq` / `mm` calls;
* its own test (`engine/tests/cuda/dense_i8_tc_test.cpp`) asserts **0-ULP bitwise parity** against the separate calls
  plus 7 fallback-guard checks.

Strata's headline throughput (30.1K prefill @ 32K, 1,163 tok/s) is a measurement of **Strata's engine**. It is not a
prediction for Basalt and is not used anywhere in this analysis.

### No Strata optimization is reimplemented here

Items 1, 3, 4, 5 and 6 (fused GDN QKV+Z, double-buffered INT8 TC GEMV, PDL weight prefetch, shared-memory QSA block
scoring, compact GDN scan) already exist in Basalt. This analysis proposes **none** of them, adds no patch, and adds no
flag. Its only subject is the one item that is not already there.

## 2. Geometry and weight traffic **[S]** + **[A]**

Per QSA layer, from [`docs/phoenix/QSA_RESTORE.md`](../phoenix/QSA_RESTORE.md) and
[`docs/ARCHITECTURE.md`](../ARCHITECTURE.md): `attn_q` 8192×2048, `attn_k` 512×2048, `attn_v` 512×2048; 10 QSA layers
of 40. Geometry `kA3b`: n_embd 2048, 16 Q heads, 2 KV heads, head_dim 256.

The production pack R0M-KV stores all 270 dense projections as **INT8 rows** (`meta.dense_i8`, one FP32 scale per
output row, codes `[out][in]`); int8-row weight bytes per matrix are `n_out * (n_in + 4)`.

| matrix | shape | int8-row bytes per layer |
|---|---|---:|
| `attn_q` | 8192 × 2048 | 16,809,984 |
| `attn_k` | 512 × 2048 | 1,050,624 |
| `attn_v` | 512 × 2048 | 1,050,624 |
| **one QSA layer** | | **18,911,232 B = 18,468.0 KiB** |
| **10 QSA layers** | | 189,112,320 B = **180.4 MiB** |

### Fusion saves zero weight bytes

Each of the three matrices is read **once per layer per window** whether the three projections are issued as one launch
or as three. Fusion cannot reduce that. The only traffic it can remove is the **second and third launch's re-read of
the shared quantized activation `x_q8_1`**:

| rows in the window | removable re-read bound, per layer per window | as a share of the 18,911,232 B of weights |
|---:|---:|---:|
| 1 (solo window) | 4,160 B | 0.022 % |
| 8 (`kVerifySegMaxT`) | 33,280 B | 0.176 % |
| 18 (6 sessions × MTP2 × 3) | 74,880 B | 0.396 % |

The bound is deliberately generous — it is 2 re-reads of one row set, at `n_in + n_in // 64` bytes per row, not a
measured row stride. **Under 0.5 % of the weight bytes in every case**, and whether those reads hit L2 on the device is
a GPU quantity **[U]**, not a claim in this file.

This is the load-bearing result: **the workload is weight-bound, and fusion does not change the weight bytes.**

## 3. Launch overhead: 30 → 10 launches per window, with the caveat that decides it **[A]** + **[U]**

| | per QSA layer | all 10 QSA layers per window |
|---|---:|---:|
| today (Q, K, V separately) | 3 | 30 |
| fused triple | 1 | 10 |
| **removed** | 2 | **20** |

Twenty launches per window is a real count. It is **not** a claim of twenty launch costs saved, because the three calls
already run on **three PDL streams** (audit item 2, and the PDL weight-prefetch surface of item 4). Under programmatic
dependent launch the second launch's prologue overlaps the first's tail, so the removable cost is the **non-overlapped
part** of two launch gaps — and inside a captured graph, that share is exactly what a CPU model cannot say.
`docs/FOXFIRE_DISPATCH_PATH_AUDIT.md` classifies the launch geometry of exactly these kernels as `needs graph-node
trace` and names the resolution: `--cuda-graph-trace=node` on one short run.

## 4. Temporary memory: this gets **worse**, not better **[A]**

The dispatch asked for temporary-memory reduction to be measured against occupancy cost. At the production format there
is no temporary-memory reduction to have. A hypothetical triple kernel would hold three weight tiles per block against
the pair kernel's two, using `dense_tc_pair_kernel`'s own shared-memory constants (imported from
[`tools/starfire/pair_ring.py`](../../tools/starfire/pair_ring.py), not re-derived):

```
base = 128 + 4096 + 2048 = 6,272 B
slot = 16 * (n_in / 256) * SB_BYTES[format]
cap  = kPairSmemCap = 99 * 1024 = 101,376 B
```

At the kA3b width, `n_in` 2048, against the same 99 KiB cap the pair kernel uses:

| request | slot bytes | total | total | against the 99 KiB cap |
|---|---:|---:|---:|---|
| **triple**, int8-row (`kNativeI8Row` 1001) ×3 | 32,768 | 104,576 B | 102.1 KiB | **OVER by 3,200 B** |
| **triple**, Q4_K (12) ×3 | 18,432 | 61,568 B | 60.1 KiB | fits |
| **triple**, mixed (Q int8-row, K/V Q4_K) | 32,768 | 104,576 B | 102.1 KiB | **OVER by 3,200 B** |
| pair, depth 2, int8-row (reference) | 32,768 | 71,808 B | 70.1 KiB | fits |
| pair, depth 3, int8-row (S4's flag-on arm) | 32,768 | 104,576 B | 102.1 KiB | **OVER by 3,200 B** |

The pair's depth-3 row is the honest finding S4 already records. A **triple** at the same width is over by the same
3,200 B, and the mixed case is over too, because the slot size is the **largest** of the tiles.

Consequence, stated plainly: **a Q+K+V fusion cannot reuse `dense_tc_pair_kernel`'s shape at the production int8-row
format.** It would need a new kernel with a different staging layout, which is a larger change than "add a fusion"
sounds like, and it is the reason the recommendation below is not "write the kernel".

## 5. Register pressure and occupancy **[S]** for the evidence, **[U]** for the numbers

The only evidence about occupancy that exists in the record is the pair kernel's own condition: its double-buffer
upgrade is gated on `occ == 1`, i.e. `cudaOccupancyMaxActiveBlocksPerMultiprocessor` already returns **one block per
SM**. A triple kernel is wider than the pair, so it cannot occupy more than the pair does.

No register count is claimed anywhere in this file, because none can be computed from source: it is a `ptxas` result
and would come from `cuobjdump`/`nvcc --ptxas-options=-v` on a real translation unit. The pair kernel's own compile
evidence (README "S4's compile evidence") is the template for how that would be obtained — and it is the one number
here that no arithmetic can produce.

## 6. S4 (pair-ring depth) is an independent experiment and is untouched

S4 (`0004-pair-tile-ring-depth.patch`, `--exp pair_ring`) deepens `dense_tc_pair_kernel`'s weight ring. **The QSA path
is not a pair call**, so S4's kernel is not on the QSA projection path and S5 cannot affect it. This analysis adds no
flag, no patch, no gate and no line to any S4 file. S4 stays an independent experiment with its own blocked list in
[`results/starfire/manifests/starfire-patches.sha256.json`](../../results/starfire/manifests/starfire-patches.sha256.json)
and its own entry in the README's "What is blocked" section.

## 7. Verdict

`[MEASURED-SCOPE: NOT MEASURED - PENDING GPU AUTHORIZATION]`

**Do not write the kernel on the strength of this analysis.** The four sides, in order:

1. **Weight traffic — no win.** Fusion saves zero weight bytes; the removable activation re-read is bounded under 0.5 %
   of the weight bytes (§2).
2. **Launch overhead — 20 launches per window removed, value unknown.** The three calls already overlap under PDL, so
   the removable share of two launch gaps is **[U]** (§3).
3. **Temporary memory — worse, not better.** The fused request is larger than the pair's, and at the production
   int8-row format it does not fit the cap at all (§4).
4. **Register pressure / occupancy — cannot improve.** The pair kernel already runs at one block per SM (§5).

The cheap first experiment, if a GPU window is ever authorized, is **not the kernel**. It is an
`nsys --cuda-graph-trace=node` trace of one short solo decode window that sums the three QSA projection launches'
gaps and durations — the exact open question `docs/FOXFIRE_DISPATCH_PATH_AUDIT.md` already names. Only a measured
launch-gap sum above the noise floor would justify writing a kernel, and even then §4's shared-memory wall has to be
solved first.

## 8. What is blocked, and on what

`[MEASURED-SCOPE: NOT MEASURED - PENDING GPU AUTHORIZATION]`

Nothing in this file has been run on a GPU. Four items are blocked:

1. **Per-launch gap and duration** of the three QSA `dense_proj` launches inside a captured graph — `nsys
   --cuda-graph-trace=node` on one short solo run, per `docs/FOXFIRE_DISPATCH_PATH_AUDIT.md` "What is not known".
2. **Whether the 2nd and 3rd launch's `x_q8_1` reads hit L2.** The §2 bound is a bound, not a measurement.
3. **Register count and occupancy** of any triple-shaped kernel, and whether a 3-slot int8-row request at `n_in` 2048
   could be granted at all — §4's request exceeds the 99 KiB cap the pair kernel uses, so it would need
   `cudaFuncSetAttribute` and a device that grants it.
4. **Bit-exactness of a fused triple against Basalt's three separate calls.** Strata's own test proves 0-ULP parity for
   *its* kernel against *its* separate calls. Basalt's three calls are different kernels on different streams; a
   Basalt kernel would need the same proof against Basalt, and no such proof exists.

Also out of scope, and recorded as such: the Q6_K / GGUF weight arm of other packs is **not** modelled byte-exactly
(only the int8-row arm of the R0M-KV production pack is quantified); and the reading of `attn_q`'s 8192 output width as
query plus an output gate is **[H]** — `docs/ARCHITECTURE.md` says "the extra half is plausibly a sigmoid output gate",
which is a hypothesis in the source record, not a verified fact. The §2 byte counts do not depend on it: they use the
recorded 8192 × 2048 shape as written.

## 9. Running it

```sh
./result-sf/bin/python -m pytest tests/starfire/ -q \
    --ignore=tests/starfire/test_starfire_adaptive_drafting.py \
    --ignore=tests/starfire/test_starfire_b01_qsa_selector.py    # 208 passed
./result-sf/bin/python tools/starfire/qsa_qkv_fusion.py           # exit 0, the verdict as JSON
```

Both `--ignore` targets fail at **collection** with `FileNotFoundError` because they load gitignored modules under
`work/starfire/basalt/` that this worktree does not carry. Both failures predate S5 and are unrelated to it:
`test_starfire_adaptive_drafting.py` is recorded in the S README, and `test_starfire_b01_qsa_selector.py` (30
`def test_` lines) loads `work/starfire/basalt/qsa_dec_q8_selector.py`. Neither file is modified by this change
(`git diff HEAD -- tests/` is empty), and neither is named in
`results/starfire/manifests/starfire-patches.sha256.json`, which is why the manifest is untouched: S5 adds **no
candidate and no patch**, so there is nothing for the manifest's SHA / byte-count / `def test_` / `revert` /
`measured_scope` checks to verify. `tools/starfire/manifest_check.py` still exits 0 after this change.
