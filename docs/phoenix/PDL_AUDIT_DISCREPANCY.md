# PHOENIX B3: the four-function PDL audit discrepancy, CUDA 13.3 against CUDA 13.5

Tags: **[V]** reproduced from saved SASS text in this task; **[C]** derived from [V]; **[H]** hypothesis; **[U]** unknown. CPU only. Nothing was run on a GPU. No build was started; the saved SASS dumps of the FEAT-003 audit (`results/phoenix/cuda135-up07/README.md`, still on gremlin-1 at `~/ph-feat3/out`) were read.

## What was reported
`check_pdl_order.py` (upstream `tools/check_pdl_order.py` at the pin, with `tools/pdl_order.allow`) printed `335 PDL functions with loads before the wait, every one audited` on the CUDA 13.3 cpu-tests build (`basalt-up07-r0d-cpu-tests`, also `basalt-up07-batch-a-cpu-tests`) and `331` on the CUDA 13.5 build (`basalt-up07-r0d-cuda135-cpu-tests`). IGNITION recorded the difference as "not investigated [U]". The count is the number of distinct mangled function names, each with at least one `LDG*.CONSTANT` load reachable from the kernel entry before its first `ACQBULK` (the SASS of `griddepcontrol.wait`).

## Method
The audit's own per-function scan (`scan_function`, imported unchanged from the pin's `check_pdl_order.py`) was replayed over the saved `cuobjdump -sass` text of the two full engine binaries `basalt-up07-r0d` (13.3.73) and `basalt-up07-r0d-cuda135` (13.5.37): `sass-up07-cuda133.txt` SHA-256 `4efb4d6def37d91f93aedee9b97330cdd9364c2d6251cfc638c253a12d6ffe4f` and `sass-up07-cuda135.txt` SHA-256 `219ad2e27622b392b19491c112cb1c9cec6fb17278e2c9813f4ae0d6ecc103cc` (hashes from the FEAT-003 README; the text was streamed from gremlin-1 read-only, and not re-hashed here). The script is `results/phoenix/pdl-discrepancy/pdl_scan_text.py`; the full per-function result is `results/phoenix/pdl-discrepancy/pdl-prewait-scan.json.gz`. The scan used 8 worker processes.

## Result [V]
| | 13.3.73 | 13.5.37 |
|---|---:|---:|
| functions in the SASS dump | 4,421 | 4,423 |
| functions containing `ACQBULK` | 1,271 | 1,276 |
| functions with a load before the wait (the audited set) | **345** | **341** |
| of those, loads whose roots are not allowed by `pdl_order.allow` | 0 | 0 |

The engine binary has 345 and 341 where the cpu-tests build has 335 and 331: the two runs scan different object sets. The difference is 4 in both, in the same direction. That the same 4 functions are involved in the cpu-tests build is [C], not re-run, because the cpu-tests objects are not saved.

Difference of the audited sets [V]:
- **Ten functions leave the set in 13.5** (the function still has `ACQBULK`; the load before it is gone): the grouped-expert down kernels `gr_down_staged_kernel<6>`, `<8>`, `gr_down_staged_deep_kernel<6,2>`, `<8,2>` in `q4_moe` and `q4_a3b`, and `gr_down_staged_kernel<6>`, `<8>` in `q4_flash` (no deep variants there). In 13.3 each has a load before the wait from root `p+48`, the `m.a[0].w_down` weight pointer; in 13.5 none has one. `pdl_order.allow` line 14 lists `p+48` for this family.
- **Six function entries join the set in 13.5**: `hc_fused_kernel<1,false>`, `<1,true>`, `<4,false>`, `<4,true>`, and a second `<4,false>`, `<4,true>` pair (a second mangled name, from a different translation unit). In 13.3 all six have `ACQBULK` and no load before it. In 13.5 each has loads before the wait from roots `p+352`, `p+360`, `p+368`, plus, at family level, `p+24` and `p+64`. `pdl_order.allow` line 50 lists all of these.
- Ten out, six in is net -4.
- Five further `ACQBULK` functions exist only in 13.5. They are CUB radix-sort kernels (`DeviceRadixSortInit`, `Histogram`, `ExclusiveSum`, `Onesweep`, namespace `_V_300500_SM_1200`): CCCL 3.5 launches them with programmatic dependent launch. None has a load before the wait, so none is counted. Basalt source is not involved.
- Family-level root unions also shifted in 13.5 for `dm_glue_gu_kernel` (+`p+24`,`p+72`,`p+80`), `native_down_sub8_kernel` (+`p+56`,`p+80`), `q80p_rows_kernel` (+`p+28`,`p+32`), and shrank for `native_down_multi_kernel`, `dense_tc_pair_kernel`, `dense_sk_kernel`, `dm_peer_kernel`, `head_topk::topk_sliced_kernel`, `native_small_q80_seg_kernel`. Every root in both sets is allowed, so no new audit finding results, but the lists are not equal.

## Explanation [C]
The discrepancy is code generation, not a source change and not a missing kernel: both builds compile the same sources (same pin, same patches, same flake), the function populations match apart from two CUB sort instantiations, and the allow-list check passes with zero unaudited loads on both. ptxas 13.5 schedules the weight pointer load of the staged grouped down kernels after the grid dependency wait, and schedules some `hc_fused_kernel` loads before it.

Consequences, in order of weight:
1. **Correctness of the audit holds on both.** Every pre-wait load in both builds is on an audited root. The audit does not need relaxing for 13.5 [V].
2. **A performance difference is possible, not shown [H].** A load issued after the wait no longer overlaps with the previous kernel's tail. For the ten `gr_down_staged*` kernels that overlap was the weight prefetch that the allow-list comment describes. Whether it costs any measurable time on the decode graph is unmeasured; the FEAT-003 audit already says the 13.5 build needs a measured A/B before any speed claim.
3. **The `hc_fused_kernel` hoists need an owner check [U].** The allow entry for `hc_fused_kernel` was written by upstream (commit `d6cd8429`, row scales of the int8-row weights) and `p+24` and `p+64` do not appear in the 13.3 build's own pre-wait loads of this family. The 13.5 compiler now places loads from those roots before the wait in six entries. The allow list says they are constant (weights, row scales). That claim was made for roots, not per template instance, so a 13.5 qualification must check these six instances' roots against the source, not rely on the family line.
4. **Not a blocker for the CUDA 13.3 baseline.** The 13.3 build is the baseline; its 335 is unchanged and was repeated for BATCH-A (335).

## What CUDA 13.5 qualification must do
1. Run `check_pdl_order.py` on the 13.5 build of the exact candidate being qualified, and require the printed count to equal the audited 13.5 reference (`331` for UP07-R0D; for the batch candidates the 13.3 count equals R0D's (335 for BATCH-A), so 331 is expected [H], and any other count is a new finding to explain), not equal the 13.3 count.
2. Run `check_pdl_order.py --list` on both toolchains for that candidate and diff the family-root lists against the table above. A new family, a new root or a vanished `ACQBULK` is a finding.
3. Check the six `hc_fused_kernel` entries' `p+24` and `p+64` loads against `HcFusedArgs` in `src/models/qwen4exp/kernels/hc_fused.cu` and record the answer next to the allow line.
4. When a GPU window exists, include the staged grouped down kernels in the 13.5 against 13.3 decode timing, so that the lost pre-wait prefetch is measured, not inferred.
5. The 13.5 `-cpu-tests` output is `basalt-up07-r0d-cuda135-cpu-tests` (drv `6vs9la6y5lcyxhq3zqaz18sdpf7k46gg`). A 13.5 cpu-tests output for the batch candidates is not in the flake; add it only when 13.5 qualification of a batch candidate is planned.

References: `CUDA135_SM120_AUDIT.md` (points here from section 3), `LOCAL_PATCH_COMPATIBILITY.md` (the 335 audit), the IGNITION FEAT-001 record (the 331 audit, `.agents/tasks/phoenix/ignition/features/FEAT-001.json`), `B3_INTEGRATION_RECORD.md`.
