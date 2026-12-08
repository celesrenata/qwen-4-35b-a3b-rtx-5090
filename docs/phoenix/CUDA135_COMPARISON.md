# FOXFIRE CUDA 13.3 vs 13.5: matched comparison and toolchain decision

Window `foxfire-cuda135-w1-v1` on esnixi (RTX 5090, driver 620.85.02), plan sha256 `d3a7c061...9083`, authorization `eaf0148e` (cites `directive.md`, sha256 `29127671...b8ba`). Raw data: `results/phoenix/cuda135-comparison/` (start with `RESULTS.md`). All rates are diagnostic. Order was ABBA (13.3, 13.5, 13.5, 13.3).

## Decision

**CUDA 13.5 with sm_120/sm_120a specialization is the exclusive default for new FOXFIRE candidates.** Numerics are bitwise identical, decode and MTP are within 0.3 % of 13.3, and 32K prefill is 10.5 % faster.

- `flake.nix` gains `mkCandidate`: CUDA 13.5, its `backendStdenv`, `cudaArchitectures = "120-real"`, `jobs = fastJobs`. New candidates use it. `nix/basalt.nix` and `flake.nix` document this.
- `mk` and every existing output are unchanged. `nix eval` of `packages.x86_64-linux` drvPath for all 42 outputs matches `results/phoenix/cuda135/drv-identities-after.json` (0 changed).
- No new candidate gets a 13.3 twin. 13.3 is revisited only to investigate a demonstrated compiler-specific regression (pass `cuda = cuda;` explicitly).
- The 13.3 artifacts (U7) are immutable rollback references. BREAKOUT engines were not touched.

Caveat: the window stopped at gate-E (see Run status), so the memory line is "not evaluated" and the formal pass rule has no recorded result. The decision rests on the lines that did run, which meet the plans' thresholds, plus matching allocations at 8K and 32K. 128K allocation is unmeasured. The first candidate built with 13.5 should record its 128K allocation in its normal memory cell.

## Run status

- Cap 2,900 s, actual 330 s. Inkling was stopped and restored, **VERIFIED** (13/13 checks).
- 17 experiment cells ran, all exit 0. gate-E hit its frozen 10 s timeout (rc -9) parsing the nsys sqlite traces, the same defect as BREAKOUT W1 gate-B. The controller stopped, so CX-MEM-33/35, gate-D, CX-compare and gate-final did not run.
- **Generator defect (fixed for new plans):** gate-E was killed by the same frozen 10 s gate-timeout defect that stopped BREAKOUT W1's gate-B. `tools/phoenix/gate_timeouts.py` now holds the canonical policy (180 s for a gate that follows nsys evidence, 45 s otherwise, 30 s for gate-final; the values of CONVERGENCE's `breakout_cells.GATE_NSYS_S, GATE_S, SMALL_S` from `phoenix-w2-hawkeye2`), and `tests/phoenix/test_gate_timeouts.py` fails on any non-historical frozen plan with an under-sized gate. The 10 s plans already frozen and executed stay as they are (`HISTORICAL_FROZEN`).
- gate-E and CX-compare were re-run offline on esnixi (CPU only, scratch copy, same validator, about 16 s). Results are in `results/phoenix/cuda135-comparison/offline/`. The run root is unchanged.

## Measurements (13.3 → 13.5)

| Measure | 13.3 | 13.5 | 13.5 / 13.3 |
|---|---:|---:|---:|
| Native decode, tok/s (median of 4) | 316.07 | 315.21 | 0.997 |
| MTP decode, tok/s (median of 4) | 407.98 | 407.36 | 0.998 |
| 32K prefill, chunk 8192, tok/s (median of 4) | 13,251 | 14,642 | 1.105 |
| Peak VRAM used, MiB | 22,377 | 22,365 | |
| Minimum free VRAM, MiB | 10,230 | 10,242 | |

Chunk 8192 was the fastest of BREAKOUT's measured chunks. Large chunks differ in ids from BREAKOUT's chunk-256 control (the known S1-09 drift), which is recorded.

### Numerical agreement
Greedy ids identical in every paired run (decode, MTP, 32K prefill; 4 runs per side). Teacher-forced scores, 64 positions, width 1 and 3: bitwise identical, max dNLL 0.0, 0 top-1 flips. The 13.3 repeat is also bitwise identical, so the noise floor is zero. This is inside the plans' thresholds (max |dNLL| <= 0.05, mean <= 0.005).

### Memory
Allocation reports are byte-identical at 8,192 cells (main KV 133,393,408 B, draft 5,770,720 B) and 32,768 cells (312,798,208 B, 23,072,224 B). Weights 21,130,665,472 B, expert cache 10,240 slots in both. Not measured: 128K allocation and per-position slopes.

### Targeted kernel timing (nsys, same launch counts)
Decode trace (8K, MTP, 128 tokens), busy union 1,023.9 ms vs 987.4 ms:

| Family | Launches | Mean us 13.3 / 13.5 | Ratio |
|---|---:|---|---:|
| hc_fused | 5,427 | 13.72 / 14.11 | 1.028 |
| gr_down_staged | 16 | 14.72 / 14.52 | 0.986 |
| q80p_rows | 133 | 173.5 / 178.9 | 1.031 |
| mul_mat_q | 2,258 | 17.50 / 17.41 | 0.995 |
| prefill::fp4 | 19,870 | 10.37 / 10.37 | 1.000 |

PDL families together (gr_down_staged + hc_fused): 74.71 ms vs 76.78 ms, 1.028x (limit 1.05x). 32K prefill trace: busy union 2,069.1 vs 1,914.4 ms (0.925), identical kernel inventory (95,612 and 16,775 launches), `prefill::fp4` 1.015, hc_fused 0.991, mul_mat_q 0.990. The prefill gain lies outside the tracked families and was not attributed further.

## SASS-level findings (static scan plus the targeted timings)

- **PDL.** Functions with a load before `ACQBULK`: 345 (13.3) vs 341 (13.5). Ten leave (`gr_down_staged_kernel<6,8>`, `gr_down_staged_deep_kernel<6,2>/<8,2>` in q4_moe, q4_a3b, q4_flash): 13.5 puts `ACQBULK` first, so the 4 x 16 B per-thread `w_down` prefetch is lost. Measured cost: none (0.986, 16 launches). Six join (`hc_fused_kernel` and `hc_fused_a3b` entries), gaining pre-wait loads. Measured: 2.8 % slower per launch. Both builds capture 337 programmatic dependent launches per verify window.
- **Registers and spills.** Static increases (for example `q80p_rows` 87 → 172 registers, `hc_fused_kernel` up to +29, `dm_gu_kernel` up to +31, one new `hc_fused` spill instance). Only `q80p_rows` launches on this configuration: 3.1 % slower, about 1.0 ms of a 1,000 ms decode trace. `native_down_sub8`, `native_down_multi`, `dm_gu`, `dm_glue_gu` and `dm_peer` did not launch in the R0 traces, so their changes have no measured effect and are unevaluated for other configurations.
- **Atomic scope.** The only scope change in the binary is `ATOM.CAS.STRONG.SYS` → `.GPU`: 314 in four `dm_peer_kernel` instances plus 2 in `kv_stream` `resolve_kernel`/`resolve_seg_kernel` (source is a plain device-scope `atomicCAS`). `dm_peer` did not launch, so no timing effect was observable. The change is correct for single-GPU use.
- **Architectures.** Both builds contain 116 cubins (106 sm_120, 10 sm_120a) and 106 `compute_120` PTX. No legacy architecture was ever compiled. `120-real` drops only the PTX: 207.4 MB vs 261.2 MB (-20.6 %), 4,423 functions identical in instructions, registers, stack and size.

## Driver compatibility

esnixi runs NVIDIA open kernel module 620.85.02. Its libcuda reports `cuDriverGetVersion` = 13050 (CUDA 13.5), so 13.5 is natively supported, with no forward-compat package and no driver change. The engine links `libcudart.so.13` and `libcublas*.so.13` via RUNPATH into its own closure and takes libcuda from `/run/opengl-driver`. The 13.5 engine loaded and ran all 17 cells on this driver, including sm_120a cubins. No PTX JIT is involved. Nothing on the host or driver was changed.

## Toolchain identities and GC roots

| | CUDA 13.3 (U7, rollback) | CUDA 13.5 (C5) |
|---|---|---|
| store path | `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` | `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0` |
| drv | `lbvaxwpghgd212hlfw8pmas4viiy2a4p` | `zq6361fp8rb5jgpi16pf6zk39qgy12pd` |
| `bin/basalt` sha256 | `8ca94396...1297` | `efc2e9a2...ccd0` |
| nvcc / cudart / cuBLAS | 13.3.73 / 13.3.29 / 13.6.3.23 | 13.5.37 / 13.5.37 / 13.10.0.20 (CCCL 3.5.0) |

- esnixi roots: `/var/lib/foxfire/phoenix/cuda135-v1/roots/{c5,u7}`.
- gremlin-1 roots: `~/foxfire-cuda135-roots` (`up07-r0d-cuda133`, `up07-r0d-cuda135`, `up07-r0d-cuda135-real`, nvcc, cuobjdump and nvdisasm for both toolchains).
- The 13.5 build is not bit-reproducible for the host part (same as B6 found for 13.3); the device code is. Identity is the drv path plus the recorded `bin/basalt` hash.
- Not distributed: one derivation builds on one machine (about 466 s on gremlin-1). Parallelism across the Gremlins applies to independent derivations only.
- Nothing was pushed, promoted or garbage-collected.

## Open items

- gate-E's frozen 10 s timeout is historical; any future plan that parses nsys sqlite gets 180 s from `gate_timeouts.py` (also BREAKOUT W1 gate-B).
- Optional: a short second window for the 128K memory cells. Not needed for the default switch unless 13.5 shows a 128K regression in a later candidate's normal memory cell.
