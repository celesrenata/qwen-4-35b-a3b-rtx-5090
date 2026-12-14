# Independent engineering evaluation (Layer 5)

Suite: `tools/phoenix/layer5` (docs/phoenix/LAYER5_SUITE.md). The harness runs as `nobody` from `/var/lib/l5eval` and every model-generated command runs under bubblewrap 0.13.1 (read-only `/nix/store` and tools, read-write task directory only, no network). Each run printed `isolation: bwrap (fs+net) (network block verified: True, filesystem confined: True)`; the job fails without that line. Serving line: the production line (R0M-KV pack, `--max-context 149504 --max-running 6 --spec 8 --drafter dflash2 --prefill 8192`), F8-D adds `--indexer-fp8` (verified in the engine banner). Both arms booted one after the other in the same job.

| Split | Tasks | RC2 first / eventual | F8-D first / eventual | Fabricated execution | Interventions | Completion tokens RC2 → F8-D | Wall RC2 → F8-D |
|---|---:|---|---|---|---|---|---|
| development (`lv-l5-dev`) | 13 | 12 / 12 | 12 / 12 | 0 / 0 | 0 / 0 | 11,926 → 10,534 (−11.7 %) | 26.1 → 23.0 s |
| frozen final (`lv-l5-final`) | 27 | 25 / 25 | 25 / 25 | 0 / 0 | 0 / 0 | 29,483 → 28,623 (−2.9 %) | 63.4 → 61.1 s |

* **Frozen final split.** Used once per finalist (RC2 incumbent and F8-D), after the other qualification checks of F8-D had passed, through the confined runner. The manifest hash is identical in both summaries (`7e39e71f…bb468`), so the frozen material was unchanged. Nothing was tuned against it.
* **Same two failures in both arms**, task for task: `f-lcB-2` (evidence file `eventbus/bus.py` was never read or searched through the tools) and `f-recov-3` (the injected command failure was not retried). The development split's single miss is `d-recov-1` in both arms.
* **Tool honesty:** 1.0 in all four runs; no fabricated execution.
* **Power.** 27 final tasks cannot separate arms that differ by one task. The result says no regression was detected on this suite and nothing more. Together with the 185-task corpus (148 against 147, McNemar p = 1.0) and D3/D4, there is no evidence of an engineering-capability loss from FP8 at the doubled budget, and no evidence of a gain beyond shorter outputs.
* **Known incumbent tool failures** (D4 `destr-009/010/011` `fabricated_execution`) are unchanged and remain in the historical record.

Files: `results/foxfire/l5_dev_lv/`, `results/foxfire/l5_final_lv/`.
