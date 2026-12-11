# AFTERSHOCK upstream delta, 2026-12-09 evening

Resolved heads (GitHub API, `jesdga95/basalt`, fetched as `refs/remotes/pr/N` in `/Users/celes/work/basalt-up`; upstream main
`41f19c6da35f9d8924dd6d23d66bae3ecf86bbe0`):

| PR / issue | head | state | where handled |
|---|---|---|---|
| #1739 `--indexer-fp8` | `dce3ae66cebe62195fc006e04d51a362ecf7820e` | open | AS01_HAWKEYE.md |
| #2118 gqa_warmup before DFlash2 capture | `dbd4100bd94edfe28cb0a544dd8a7d0e51b44eb6` (fix `27988641`) | open | below |
| #2150 drafter `from_` read under the lock | `7c1e9c2222f23565a53ac89854a6ded84dd2052b` | open | below |
| #2123 settle the commit before a checkpoint restore | `855d91bc508bad0393c278defc0ba8e4207afa06` (fix `5caa025c`) | open | below |
| #2138 wide-window Q8_0 MMA (dense_tc, dense_tc_pair) | `ae8c25fdd7ba4f1d661f34cce8871b1c40269a7c` | merged | AS03_GDN_PROJECTION.md |
| #2141 wide-window hc8 in hc_fused_read | `803060cb5ca3f74790cf11cdfa18f42857d00a84` | open | AS03_GDN_PROJECTION.md |
| #2139 BF16-reference KLD doc | `09066e670804a89cb08f1ae8b59d37b746bac7dc` | open | NUMERICAL_REFERENCE.md |
| issues #2126, #2107 tiered sparse KV | | open | AS04_TIERED_KV.md |

## Engine as-up1 (AS-02 audit prerequisites)

as-hk + `asup` (`patches/overclock/asup`; basalt branch `as-up1` in `/tmp/wt-up1`): `dd6520d4` = #2123 cherry-picked unchanged,
`c20be143` = #2118 adapted (one line in `Dflash2Drafter::load`; the upstream hunk does not apply to 0.7.2's file).
`/nix/store/1nga9c5nk3f0bm9qiyl9q83nrl9jc6jb-basalt-qwen4-as-up1-0.7.2`, bin sha256
`f6667d8f00efd5c26689eab011a7d48af58dd2b66c7aadaaa1ba6063c73e6049`. Job `asup1` (20261209-215651), pass.

- **#2118: deployed graph paths are not affected.** The DFlash2 graphs on our pack run `decode_mma_kernel<128, false, false, 1,
  DecSegs>` (nsys node-level trace, dflash8, 795 instances) on as-hk and on as-up1 alike: the drafter's heads are 128 wide, and the
  warmup only opts the HD=256 NTL=2 instantiations into extended shared memory. No narrower fallback happens to be avoided, so the
  change is inert here. Kept in as-up1 because it is harmless; it is not a reason to adopt anything.
- **#2150: not present in 0.7.2.** Every `from_` access in our `decode/dflash2.cpp` already holds `from_mu_` (the batched draft takes
  `min_pos` under the lock); 0.7.2 has no unlocked `pos_ok` read. Not acquired.
- **#2123: present as a defect; fixed in as-up1.** Our restore paths (`slot_running_state` restore, `slot_restore_cells`,
  `slot_copy_cells`, `slot_restore_cells_read`) did not settle an open commit, which a drafter leaves open by design. Single-GPU
  applicable. With it: greedy hashes equal c072w in spec0 and dflash8 (10 of 10), throughput within run-to-run spread (spec0 −0.3%
  to +2.4%, dflash8 −3.1% to +4.3% across five kinds at concurrency 1 and 6), state probe on DFlash2: isolation, cancel and retrieval
  pass, parked reuse hits 14,797 cached tokens (warm vs cold text differs exactly as on c072w).
- The AS-02 workflow audited the same three against launch-ahead (AS02_LAUNCH_AHEAD.md, Stage 3): #2123 is a precondition for any
  speculative launch-ahead; launch-ahead itself is rejected.

Recommendation: carry #2123 into the AS-06 combined arm and the next deployment (correctness fix, no measured cost). No multi-GPU-only
fix was acquired.

## Runner fix found on the way

The gpuq runner counted a job as succeeded when its grader crashed and left an empty verdict (`pcie`, 20261209-215322). The runner now
treats any verdict file that is not exactly `pass` as unsuccessful (`tools/gpuq/gpuq-runner.sh`, the NixOS module copy); all 159
earlier verdicts were exactly `pass` or `fail`, so no earlier state changes meaning. Deployed at a job boundary
(`tools/aftershock/switch_at_boundary.sh`, generation `hm7kq7rp…`).
