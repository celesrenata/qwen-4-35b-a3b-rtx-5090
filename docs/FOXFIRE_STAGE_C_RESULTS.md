# FOXFIRE Stage C results: engine instrumentation, source audits, DFlash 2 and the G-02 budget

Directive sections 4, 5, 6 and 8 of `.agents/tasks/foxfire-breakthrough/directive.md`. Base `96f6176` (Stage B). CPU only: the engine was compiled and its host tests ran on gremlin-1 (compile host), and **no engine binary was executed anywhere**. No production traffic, no push, no change to `tools/wildfire/campaign.py` (sha `d37f3add...`), `tools/deploy/qwen4-campaign.sh` (`df6313e7...`), the R0 and R0D packs or Campaign G's raw and analysis files.

## What was built

| Item | Where | Result |
|---|---|---|
| Scheduler events (section 4) | patch `0015` (`sched_events.hpp`, hooks in `batch_round.cpp`, `batch.cpp`, `qfn_solo.cpp`, `verify/*.cpp`, `session_engine.cpp`) | iteration, active/scheduled/serviced ids, rows per sequence, packed rows, target calls, graph key and replay/capture mode, state ops, prefill tokens, sync reasons with host time, per-capture kernel-path records; env-gated, ring plus writer thread, no device work. `docs/FOXFIRE_SCHEDULER_INSTRUMENTATION.md` |
| DFlash 2 reasons and batch-round proposal log (section 8) | patch `0016` | closes G-01's logging gap and records eligibility, feature history, suppression, early termination, confidence rejection, submission. `docs/FOXFIRE_DFLASH2_ZERO_PROPOSAL_INVESTIGATION.md` |
| Expert routing counters (section 6) | patch `0017` (`expert_counters.cu`, `expert_stats.hpp`) | per-window unique experts, overlap, tokens per expert, occupancy, padding, bytes; **perturbing** (one counting kernel per MoE layer), its own control arm |
| Dump status without `--no-capture` (section 8) | patch `0018` | `dump-status.jsonl`; the capture state is judged per call |
| Dispatch path audit (section 5) | `docs/FOXFIRE_DISPATCH_PATH_AUDIT.md` | per component and level; 1 to 2 sessions changes the graph, the GDN middle, the QSA prelude (FP16 KV) and head exactness; the expert kernels do not change |
| TENSORFIRE expert audit (section 6) | `docs/FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md` | the device-planned MoE tail is off in a fully resident run; NVFP4 experts at 2048 x 512 run integer-dot kernels, not Tensor Cores; a row for every directive quantity |
| Zero-proposal investigation | `tools/wildfire/dflash2_zero_proposals.py` | G-01 verdict **REPAIR** (log coverage gap); natural-window gate (3 required), decision logic PROCEED/REPAIR/INCONCLUSIVE, workload `results/wildfire/gridlock/workloads/dflash2-natural.json` |
| G-02 VRAM budget | `tools/wildfire/dflash2_vram_budget.py`, `docs/FOXFIRE_G02_VRAM_BUDGET.md` | `--expert-cache auto` does not fail on VRAM: margin +8,632 MiB; the failing test is a null residency table caused by `--no-capture --no-pool` |
| Gates | `tools/wildfire/runtime_gates.py` (`check_diagnostic_flags`, `gate_expert_residency_lines`) | the flag relationship is checked statically; residency is proved from three engine lines |
| Parsers | `tools/wildfire/sched_events.py` | summary, round folding, gridlock event log, off/on control verdict, TENSORFIRE quantities |

Patch set decision: one series, four patches, one engine (`series.upstream-gridlock`, engine key `UPGL`). The off control is the same binary with the variables unset. Patches 0015, 0016 and 0018 add no device work; 0017 is separated as perturbing.

## Engine identity (built on gremlin-1, never run)

| | |
|---|---|
| Flake outputs | `basalt-upstream-gridlock`, `basalt-upstream-gridlock-cpu-tests` (`flake.nix`) |
| Store path | `/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2` |
| `bin/basalt` SHA-256 | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` (`basalt-bench` `022521ff...0a15`) |
| drv | `/nix/store/zvxvv402dbm0h7dycldgdpgdsc9alf9a-basalt-qwen4-upstream-gridlock-0.6.2.drv` |
| NAR | `sha256-e3bUBkUOdA1VX8Zr8RbEMJTL+bi0HarerO1/YCWcYiw=`, 247,637,864 bytes; closure 18 paths, 1,023,976,480 bytes; manifest sha256 `7562400871f8d5ea87e4b1cc358b0ec1707c6a3fd968499a07b440a91afc77bc` |
| CPU tests | `nix build .#basalt-upstream-gridlock-cpu-tests` exit 0, `ctest -L cpu`: **100% tests passed out of 106** (103 + `qwen4exp_sched_events_test`, `qwen4exp_dflash2_reasons_test`, `qwen4exp_expert_stats_test`); store `/nix/store/yj95ddrma2wp831cm6lwj9nij3asrr91-basalt-qwen4-upstream-gridlock-cpu-tests-0.6.2`; log `results/wildfire/gridlock/upgl-cpu-tests.txt` |
| sm_120 | `cuobjdump -lelf`: 105 cubins (4 `sm_120a`), 101 PTX. **All 104 UPDF cubins are byte-identical**; the one new cubin (`basalt.21.sm_120.cubin`, `196e385f...`) is `expert_count_kernel` of patch 0017 |
| Existing identities | A `2a4a5a79`, UP `91d60ed1`, UPDF `1aa0d213`, UPDIAG `3c730a72` unchanged; the 28 earlier package derivations keep their drvPath (`results/wildfire/gridlock/drv-identities.json`, `unchanged: true`) |

`results/wildfire/gridlock/engine-upgl-identity.json` carries the same record. The first test build was cut short by a reboot of gremlin-1 (21:14); both builds were rerun from scratch and finished with exit 0.

## Checks

| Command | Exit | Result |
|---|---|---|
| `ssh gremlin-1 'nix build .#basalt-upstream-gridlock-cpu-tests --no-link --print-out-paths -L'` | 0 | 106/106 ctest, compile of every touched translation unit including `expert_counters.cu` (the first compile of CUDA code written here) |
| `ssh gremlin-1 'nix build .#basalt-upstream-gridlock --no-link --print-out-paths -L'` | 0 | store path above |
| `c++ -std=c++20 -Wall -Wextra -Werror` on the three host tests (macOS) | 0 | all `ok` |
| `bash tools/wildfire/run_checks.sh` | see the commit message | pytest and `tests/deploy/test_campaign.sh` |

## Not established

* Nothing about runtime behaviour: events, counters, the reasons log and the dump were compiled and format-tested, not run. Whether instrumentation leaves tokens and execution unchanged is a protocol (`sched_events.py control`, plan H-01), not a result.
* Which kernels each captured graph contains, whether the solo graph used the mid chain, and the actual launch geometry per level: `needs graph-node trace`.
* Expert overlap, reuse and bandwidth values, and whether expert execution is the plateau's cause.
* G-01 is `REPAIR`, not `PROCEED`: no natural window has been recorded yet.
* The flake checkout on the production host (`celes@192.168.133.3:sources/celesrenata/nix-flakes-refactored`) holds the Inkling production unit, no qwen4 engine, and a working tree with 25 uncommitted entries that are not ours; it was read, not edited, and no commit was made there. The patches and the flake outputs are committed in this repository, which is where the qwen4 engine is built from.
