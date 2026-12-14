# IGNITION FEAT-002: DFlash 2 representation gate `requested=stored`
Tags: [V] verified by source or test in this step; [M] prior measurement; [C] calculated; [H] hypothesis; [U] unknown. CPU only; nothing was run on a GPU.

## 1. The gate
`tools/wildfire/dflash2_repr_check.py` accepts `want=stored` for the U7 engine (`a8c99e07`, patch `0020-qwen4exp-dflash2-loaded-representation-up07`). Basalt 0.7.0 removed `--dflash2-weights`; the pack's tensor types decide, and patch 0020's loader prints `requested=stored` [V `docs/changelog/0.7.0.md` as quoted in `LOCAL_PATCH_COMPATIBILITY.md`; patch text].
Lines the loader prints (golden text in the patch's `dflash2_report_test.cpp`; `dflash2_weights_line`, `dflash2_dispatch_line`) [V patch text]:
```
dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=N device_weight_bytes=N
dflash2: dispatch big=bf16 small=bf16 selector=bf16
```
The load line is emitted only after the loader's own `dflash2_report_problem` self-check passes; the dispatch line is emitted once, at the first draft (`log_dispatch_once`, from `draft` and `draft_batch`) [V patch text].
No U7 engine log exists yet. The test fixtures are these golden lines, not a captured log [H until the first window].

`check(log, "stored")` passes only when all hold:
- `requested=stored`, `loaded=bf16`, `big=bf16 small=bf16`;
- exactly 81 tensors, all BF16 (6 + 15 x 5 layers, patch 0020's `total`), `q8=0 nvfp4=0`;
- `device_weight_bytes >= section_bytes`;
- dispatch `big=bf16 small=bf16 selector=bf16` present;
- the legacy NVFP4 rounding line is absent.
Unknown `requested`, `loaded`, `big` or `small` strings are a mismatch (exit 5). An unknown `--want` is a `ValueError` in the library and exit 2 on the CLI. `bf16` and `nvfp4` behave as before and do not accept a U7 line (`requested=stored`).

Tensor provenance. The loader prints counts, not tensor names [V patch text], so name-level provenance cannot be checked from the log. The gate therefore checks that the count is exactly the R0D drafter's 81 (an extra tensor changes the count) and rejects the one log line that exists only for packs with a draft vocabulary, `basalt dflash2: draft head over N listed tokens ...` (`src/models/qwen4exp/decode/dflash2.cpp:420` at `a8c99e07`, printed on the `Listed` head mode) [V source]. Nothing belonging only to the new upstream pack (the `mtp/draft_vocab` section, `head_i8`, Q8 projections) is required. A pack that has them is a different target-weight identity and fails this gate on purpose. Name-level provenance would need section hashes (`SectionEntry.sha256`, `LOCAL_PATCH_COMPATIBILITY.md`), which belong to the pack-integrity step, not to this log check [H].

Other changes: `with_precision(argv, "stored")` strips every `--dflash2-weights` and adds none (the flag no longer exists). `check_cells(doc, want="stored")` and `argv --cells F --want stored` reject any cell that still passes the flag. `cell_assertions("stored")` names the U7 lines. `serve-check --want stored` uses the same `check`.

## 2. The changed upstream draft-keep rule
Our patches 0016 and 0019 logged the keep rule of `bd262913`, `draft_keep(chance, T, th())`. Upstream replaced it between `bd262913` and `a8c99e07` [V `DFLASH2_UPSTREAM_ANALYSIS.md` section 2, from `git log` in `work/upstream/basalt`]:
- `a6052564e7bd0a3009f4dc7c54655f2f619f0959`: draft-cumulative bins recalibrated on 76,100 verified DFlash 2 windows (0.32/0.50/0.64/0.75/0.85/0.93/0.99). The maintainer reports tokens per window +7% prose, +7% code, +15% agent-style, "draft acceptance unchanged (~60%)", under a 175 W cap [M, maintainer].
- `c30aefe1ddb8fddad07b7cdb720722ce20cf4627`: each drafter reads its own bin table. DFlash 2 keeps the measured bins, MTP keeps its older ones.
- `70a26c2707da2c87fbca5c5f47f8410f71fd6566`, `d65488a40baa2e745bded4dc72d1581d86b24674`: Qwen4 prices draft windows by a fixed model; `--reproducible` makes two greedy replays take the same windows.
The rule is now `DraftCumAdapt::keep` and `DraftRuleAdapt::window`. Window width no longer varies with host timing, and patches 0016 and 0019 (not carried) can no longer log the rule.

## 3. Why the new acceptance statistic is not comparable with 89-90%
The historical figure is 839 / 940 = 89.3% (90.3% uncut), Campaign H H-02: four requests, BF16 drafter on R0D, no draft vocabulary, engine UP (`bd262913`), numerator = drafts accepted and kept, denominator = drafts offered and kept in the engine's window log [M, ours; `WILDFIRE2_PROPOSAL_ACCOUNTING.md` section 1].
Reasons it cannot be set against a U7 figure:
1. The keep rule decides how many drafts a window offers, so "accepted over offered" changes with the rule even if the drafter does not [V mechanism; magnitude H].
2. The old denominator counted drafts kept by the old rule and excluded pass-boundary cuts through patch 0019's identities. U7 carries neither 0016 nor 0019, so the U7 log has no per-request, per-pass identity to reproduce that exclusion [V `LOCAL_PATCH_COMPATIBILITY.md`].
3. Upstream's own figure (~60%) and the community pack's (67 / 94 / 60%) use other workloads, drafters and packs [C].
4. The sample is small (940 drafts, four requests).
Reconcile first, before any comparison: (a) the numerator, drafts accepted with or without those cut by a pass or request end; (b) the denominator, drafts offered by the window or kept by the rule, and whether prompt-lookup windows are included; (c) the unit, window log or server `acc=`/`dl=` counters (`throughput_accounting.py`); (d) passes versus requests. Until then report committed tokens per verify round and tokens per window beside acceptance.

## 4. Status of the earlier BF16 replay
The independent numerical replay of the BF16 drafter (`tools/wildfire/dflash2_oracle.py` and the WILDFIRE II attribution) is historical evidence about engine UP at `bd262913`. It replays a stage list that no longer exists (patch 0014 is INCOMP: the stages were fused) [V]. It does not qualify the U7 drafter implementation, whose kernels were rewritten (`9f690f3e`, `4780b043`, `a18bf69c`, `7c8064f2`, `3518ca6b`) [V commit list; kernel applicability to BF16 weights is H]. U7 DFlash 2 output correctness is a Stage 1 gate of its own.
