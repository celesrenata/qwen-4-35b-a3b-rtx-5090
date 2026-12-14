# IGNITION pytest failure ledger (FEAT-001)

Evidence tags: [V] verified in this step, [M] earlier measurement, [C] calculated, [H] hypothesis, [U] unknown. CPU only; no engine, no GPU.

## Runs

All runs: `python -m pytest tests -q -rfE --tb=line --continue-on-collection-errors -p no:cacheprovider -m "not gpu and not realweights"`, run one after another (never concurrently) [V].

| Run | Tree | Fixtures | Result | File |
|---|---|---|---|---|
| clean | detached checkout of `484c1a0` at `/tmp/ph-clean-484c1a0` (removed afterwards) | none | 38 failed, 3 collection errors, 1571 passed, 59 skipped, 56 deselected | `results/phoenix/ignition/pytest-clean.txt` |
| phoenix | worktree `.worktrees/phoenix`, branch `phoenix`, base `2a73808` | none | 37 failed, 3 collection errors, 1585 passed, 52 skipped, 56 deselected | `results/phoenix/ignition/pytest-phoenix.txt` |
| phoenix + fixtures | throwaway clone of the phoenix worktree at `/tmp/ph-fixtures/overlay` with hash-pinned symlinks (`tools/phoenix/fixture_refs.py`) | 44 entries, `results/phoenix/ignition/fixture_refs.json` | 1 failed, 0 errors, 1723 passed, 5 skipped, 56 deselected | `results/phoenix/ignition/pytest-phoenix-fixtures.txt` |

Totals reproduce the counts the plan expected (37 failures + 3 collection errors on phoenix, 38 on clean) [V]. Ids were compared one by one, not by count.
A first attempt ran the clean and phoenix suites at the same time. It reported 39 failed on both sides and put `test_fl02_04_rehearsal.py` (2 ids) and `test_server_regress.py::test_server_child_mode_starts_runs_and_stops` into the failure sets. Those tests start local servers on fixed ports (e.g. 127.0.0.1:18417), so two concurrent suites collide [H]. That attempt was discarded; those three tests pass in both sequential runs and in isolation (47 passed, 7 skipped on phoenix) [V].

## Ledger

Every id that failed or errored in the clean run or the phoenix run. "fixtures" is the third run.

| test id | in phoenix | in clean | still fails with fixtures | cause | missing path / detail | evidence |
|---|---|---|---|---|---|---|
| `tests/quantize/test_policies.py` (error) | yes | yes | no | missing gitignored data | recon/raw/hdr_radix.json (tools/quantize/policies.py:43) | [V] |
| `tests/wildfire/test_dflash2_vram_budget.py` (error) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_runtime_gates.py` (error) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/quantize/test_f6_contract.py::test_native_and_ratfire_readers_are_the_same_source_file` (failed) | yes | yes | no | missing gitignored data | third_party/basalt/include/basalt/kernels/kv_fp4.cuh (reader_identity() returns exists=false) | [V] |
| `tests/quantize/test_modelopt_adapter.py::test_r0_plan_changes_nothing` (failed) | yes | yes | no | missing gitignored data | recon/raw/hdr_radix.json (tools/quantize/policies.py:43) | [V] |
| `tests/quantize/test_modelopt_adapter.py::test_r4_plan_quantizes_only_non_expert_bf16_weights_and_leaves_every_routed_expert` (failed) | yes | yes | no | missing gitignored data | recon/raw/hdr_radix.json (tools/quantize/policies.py:43) | [V] |
| `tests/quantize/test_quantizer_compat.py::test_checkpoint_has_expected_layout` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_committed_document_is_current` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_document_labels_and_pin_recommendation` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_gptqmodel_module_tree_covers_checkpoint` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_gptqmodel_tree_declares_per_expert_leaves` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_llmcompressor_discovery_hazards` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_llmcompressor_recipe_parsed` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_fused_experts_detected[0.48.0]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_fused_experts_detected[0.49.0rc1]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_has_no_qwen4_spec_in_0_48_0` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_gdn[0.48.0]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_gdn[0.49.0rc1]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_hyper_connection[0.48.0]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_hyper_connection[0.49.0rc1]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_qsa[0.48.0]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_qsa[0.49.0rc1]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_router_and_heads[0.48.0]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_modelopt_module_discovery_router_and_heads[0.49.0rc1]` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/quantize/test_quantizer_compat.py::test_nvfp4_group_size_divisibility` (failed) | yes | yes | no | missing gitignored data | recon/raw/Qwen_Qwen4-35B-A3B/{config.json,model.safetensors.index.json}, recon/raw/quantizer_src/*, recon/raw/Qwen_Qwen4-35B-A3B.api.json | [V] |
| `tests/test_regen_docs.py::test_regeneration_is_idempotent` (failed) | yes | yes | no | missing gitignored data | recon/raw/* via tools/checkpoint-inspect/gen_comparison_md.py (FileNotFoundError in jload) | [V] |
| `tests/wildfire/test_campaign_g.py::test_committed_outputs_equal_the_generator` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |
| `tests/wildfire/test_campaign_g.py::test_every_plan_passes_the_conformance_and_preflight_gates_and_gpu_only_contracts_are_listed` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |
| `tests/wildfire/test_campaign_g.py::test_preflight_rejects_a_defective_variant_of_a_frozen_cell` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |
| `tests/wildfire/test_campaign_h.py::test_committed_outputs_equal_the_generator` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |
| `tests/wildfire/test_campaign_h.py::test_every_cell_certifies_and_the_gpu_only_contracts_are_listed` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |
| `tests/wildfire/test_dflash2_reconcile.py::test_a_forced_source_in_the_proposal_log_fails` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_reconcile.py::test_a_prompt_lookup_window_fails_the_reconciliation` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_reconcile.py::test_cli_exit_codes` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_reconcile.py::test_delivered_tokens_more_than_committed_or_a_mismatch_with_the_server_fail` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_reconcile.py::test_g01_reconciles_as_in_the_plans_audit` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_zero_proposals.py::test_g01_has_no_natural_window_and_is_not_credited_from_the_draft_log` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_dflash2_zero_proposals.py::test_g01_numbers_are_the_real_files` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_gridlock_critical_path.py::test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched` (failed) | no | yes | yes | environment: checkout under /tmp | none; gridlock_trace.index_copy accepts any path under /tmp, the test expects ROOT/results/not-allowed to raise ValueError, and ROOT is under /tmp (clean checkout, fixture overlay) | [V] |
| `tests/wildfire/test_vram_measure.py::test_g01_measured_memory` (failed) | yes | yes | no | missing gitignored data | results/campaign-g-cg-w1-r1/raw/... (draft.log, stdout.gpu.jsonl, engine.log) | [V] |
| `tests/wildfire/test_wildfire2_freeze.py::test_committed_outputs_match_the_generator` (failed) | yes | yes | no | missing gitignored data | work/packs/qwen4-radixark-nvfp4-text.basalt (preflight: authoritative encoder input absent) | [V] |

Rows: 41 ids = 40 phoenix (37 failed + 3 errors) and 41 clean (38 failed + 3 errors) with 40 in both [C].

## Set differences

- phoenix-only (fails on phoenix, not on clean): none [V]. Every phoenix failure also fails on clean with the same missing-data cause, so no failure is introduced by the phoenix commits [V].
- clean-only: `tests/wildfire/test_gridlock_critical_path.py::test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched` [V]. It passes on phoenix at `.worktrees/phoenix` and fails in any tree below `/tmp` (it also fails in the fixture overlay), so the difference is the location of the clean checkout, not the code [V].
- The 3 collection errors are the same 3 modules on both sides.

## Reconciliation with results/phoenix/pytest-data.txt (commit 0a0e8f3)
That file's run D records 1782 passed, 3 skipped, 0 failed, 0 errors (1785 tests); the overlay run above records 1723 passed, 1 failed, 5 skipped, 56 deselected (also 1785 tests) [V, both files]. The totals match, so the two runs cover the same tests. The differences are the run setup [C]: run D used no marker filter, so the 56 `gpu`/`realweights` tests that the overlay run deselects were executed in D; and run D linked the data inside the worktree itself, while the overlay run works from a clone under `/tmp/ph-fixtures/overlay`. The one overlay failure, `test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched`, checks that the source is not under `/tmp`, which only the `/tmp` clone violates; it passes with in-worktree links [C, matches run D]. Run D's links write into the worktree (gitignored) and were not used for the ledger, which needs the immutable `/tmp` materialization.

## After fixtures

Pass-count differences between clean and phoenix (1571 vs 1585) come from tests added after `484c1a0`; they are not an inference about regressions, which rest on the id comparison above.
The fixtures remove 40 of 41 ids. Residual: `tests/wildfire/test_gridlock_critical_path.py::test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched`, the `/tmp` location artefact described above, not a defect [V]. The test is not edited.
Not covered by the overlay: `test_native_and_ratfire_readers_are_the_same_source_file` now skips its RATFIRE comparison because the sibling `inkling-2-mini-rtx-5090/.agents/tasks/*/basalt-up/` tree is not reachable from `/tmp/ph-fixtures` [V]; it passes on its pinned engine file part.
`tools/wildfire/run_checks.sh` was not run: it also runs `tests/deploy/test_campaign.sh` and writes under the repo root, and the pytest command it wraps is the one recorded here [V].

## Fixture references

`python3 tools/phoenix/fixture_refs.py manifest|verify|materialize`. Discovered patterns: `recon/raw/*`, `results/*/raw`, `work/packs/*.basalt`, `work/models/*`, `work/upstream/*`, `third_party/*`, present in the main checkout and absent in the worktree. Each entry is pinned by SHA-256 (directories by a tree hash) in `results/phoenix/ignition/fixture_refs.json`. `materialize` re-verifies every hash, then writes only under `/tmp/ph-fixtures` (`links/` chmod a-w, `overlay/`). The R0 and R0D packs are only read, never modified. Nothing was written to the FLIGHTCHECK worktree.
