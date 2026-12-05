# OVERDRIVE status (CPU side; no GPU used, no authorization recorded, nothing pushed)

Branch `overdrive` of worktree `.worktrees/overdrive`, base `174cb7e`. Evidence classes: source-derived, compiled, engine log claim, runtime dispatch, measured numerical correctness, qualified performance. Nothing below is runtime-measured unless it says so; Campaign R numbers are the only measured ones.

## Evidence-integrity runner
`bash tools/wildfire/run_checks.sh` runs pytest and `tests/deploy/test_campaign.sh`, keeps each exit code (no pipe to `tail`) and exits with the first nonzero one. `tests/wildfire/test_run_checks.py` proves a failing stub gives a nonzero exit.

## The 12 required returns
1. **HC dispatch and math:** `docs/HC_FIRE_ANALYSIS.md`. 243 = 3 x (40 x 2 + 1) per verify graph; `hc_fused` is gated off by `shape_is_flash()` (Flash-Next constants); `tools/wildfire/hc_reconcile.py`, `hc_reference.py` (bit-exact against the stored hc8 copies on real pack tensors, 20 matrices).
2. **HC-FIRE candidates:** HC-1 not built (upstream a3b fused read covers verify windows; hc8 remains in MTP draft graphs, about 1% of a round). HC-2 custom port dropped; upstream `hc_fused_a3b.cu` is the candidate inside `basalt-upstream-assimilation`. HC-3/HC-4 subsumed by it. HC-5 (FP8) and HC-6 (CompileIQ) not justified.
3. **GHOSTWIRE:** `docs/GHOSTWIRE.md`. Unconditional prefill `cpu_download()` of the T x 2048 fp32 hidden state; consumer runs only when CPU rows exist (0 in Campaign R). Candidate patch 0005 (`basalt-ghostwire-candidate`). Runtime effect unmeasured.
4. **CUDA 13.5 ABBA:** plan `o-01-cuda133-vs-135-abba` (8K decode, 32K prefill at c4096 with 32K decode; ABBA, identical flags) and dispatch traces in `o-05`. The longer (64K) prefill is not reached.
5. **Speculation controls and counters:** `docs/SPECTRE_ROUND_BOUNDARY.md`, `spectre_reconcile.py`, `spectre_matrix.py` (13 cells), EOS tests. Campaign O schedules 4 of them (`o-02`: serve --spec 0 and 2, generate default and lookup-off). Depths 3/4/6/8 and `--mtp-max-t 1` not scheduled. Device-resident accepted-count handling: documented options only.
6. **Targeted Nsight Compute plans:** `o-03-ncu-hc8` (probe first, 24 launches) and `o-04-ncu-decode-kernels` (30 launches, coverage of every kernel not guaranteed). Running as root is requested of the owner, not yet approved. The per-launch cost model is unmeasured.
7. **NVFP4 allocation plans:** `results/wildfire/overdrive/nvfp4-allocation-plan.json` (modelled bytes, source-derived); steps in `o-05` (8K, 32K) and `o-08` (64K, last). Indexer/main split unmeasured.
8. **FP4 expert benchmark progress:** design only (`docs/TENSORFIRE_E2E_PLAN.md`). No O-06 plan, no routing-occupancy patch 0007.
9. **Prefill qualification harness:** `tools/wildfire/prefill_matrix.py`, `results/wildfire/overdrive/prefill-matrix.json` (30 cells; `auto` chunk unscheduled), `o-08` subset.
10. **CPU tests and rehearsal:** see the commit message for the exact runs. `tests/wildfire/test_campaign_o.py` rehearses all seven plans through the real controller with stub engines, plus a deferral rehearsal.
11. **Staged artifact identities:** nothing was staged on esnixi. Built on gremlin-1 (not executed): upstream assimilation `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2`, `bin/basalt` `91d60ed1...`; ghostwire `/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2`, `717facad...`. Reference binaries `2a4a5a79` (13.3), `86a4db34` (13.5) and pack `6dd4272a` unchanged.
12. **Host-frozen Campaign O hashes and request:** **not reached.** Hashes in `results/wildfire/campaign-o/frozen-plans.json` are precomputed (drift check only). The single request is `docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md` (includes the `FL_USER=root` request, not yet approved). Stage scripts `co-authorize.sh` and `co-window.sh` carry three unbound placeholders until the host freeze.

## Amendment 01 reporting items
- **Upstream delta and patch reconciliation:** `docs/UPSTREAM_ASSIMILATION.md` (178 commits in `53aa09a6..bd262913`, 87 in qwen4exp/spec/serve). 0001 superseded, 0002 conflicts (upstream renders the Qwen4 encoder), 0003 and 0004 apply cleanly.
- **Fixing commits located; no defect reproduced on the old pin:** D1 and D2 (API differs on the old pin, no behavioural failure shown). D4, D6, D7 are GPU cells; D5 not reproducible on CPU. Cells in `results/wildfire/upstream/gate-cells.json`, not run.
- **Superseded implementations:** 0001 (F32 PLE scale), 0002 in intent, the custom HC-2 port.
- **Remaining optimizations:** ghostwire (patch 0005), spectre counters (0004), native FP4 prefill threshold (0003), chunk size choice, round-boundary idle, TENSORFIRE decode experts.
- **Build identity:** see return 11.
- **DFlash2:** registered (`pins/dflash2.lock`, 81 tensors, 395,158,784 BF16 parameters verified from the safetensors header). Attaching it needs a new pack artifact on a copy; not built, not scheduled. MTP stays default.
- **Revised priorities:** O-01 ABBA, O-02 controls, O-03 hc8 ncu (now also tells whether upstream's fused read is worth a dispatch trace), O-04, then O-07 candidate smoke (ghostwire, upstream) ahead of the FP4 benchmark.

## Not reached
Host freeze and host hashes; staging of any artifact on esnixi; 64K longer-prefill A/B; O-06; patch 0007; HC-1/HC-5/HC-6; DFlash2 plan; upstream concurrency cells; spectre depth cells beyond four; GPU confirmation of every claim above (ncu metrics, 0 D2H copies, dispatch of `hc_fused_a3b`, CUDA 13.5 result).
