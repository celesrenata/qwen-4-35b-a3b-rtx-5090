# FOXFIRE closeout part A: infra defaults on PHOENIX and the gate-timeout fix
Branch `foxfire-closeout-a` (from `phoenix` 0acdd9f). Frozen and bound inputs are untouched (see "Inputs left alone").
## Defaults now on this branch
* Test entry point: `bash tools/wildfire/run_checks.sh` runs the suite through `tools/infra/sched.py test --nodes 1 --workers 8`: one idle gremlin, 8 namespace-isolated shards, foreground (`test_firstlight` needs SIGINT), exit code of every shard kept. `RUN_CHECKS_LOCAL=1` is a serial local run and is refused on macOS (stabulous). No full suite on stabulous or esnixi.
* Independent builds: `sched.py build TREE ATTR [ATTR...]` puts each attr on its own picked gremlin.
* CUDA 13.5: `mkCandidate` (flake.nix, already on phoenix) is the only way to build a new candidate.
* Reuse before rebuild: `source_to_closure.sh` copies an existing output from the host or any pool gremlin or gremlin-1 (narHash preserved) and skips the build (`"reused":1` in its JSON).
* Two nodes: after a build or reuse, `source_to_closure.sh` replicates the output to a second gremlin with a GC root there (`replicate_roots.sh` refuses a differing narHash). `REPLICAS=0` turns it off. Long-lived roots for evidence-bound candidates still use `replicate_roots.sh DEST SRC DAYS NAME=PATH`.
* Minimal staging: flake trees stage only the files the flake reads; test trees stage once from the Mac and then gremlin to gremlin.
* NixOS `ps`: `tools/infra/nixos_ps_plugin.py` (loaded by `run_shards.py` and `run_node.sh`) appends the real `ps` directory to the sandbox PATH at run time. main edited `plan_runner.py` for this; on PHOENIX that file is a bound input, so it stays byte-identical.
## Gate timeout (task 6)
`tools/phoenix/gate_timeouts.py` + `tests/phoenix/test_gate_timeouts.py` (details in `docs/phoenix/CUDA135_COMPARISON.md`). CONVERGENCE (`phoenix-convergence2`, a6089e2) already carries the same values in `breakout_cells.py`; its frozen plans pass the new check, so rebasing needs no edit of that file. Nothing here touches `breakout_cells.py` or `stage1_cells.py` (frozen generator output).
## Evidence processing after the window
`tools/phoenix/post_window_evidence.py RUN_ROOT [-- ANALYSIS CMD]` writes a sha256 manifest of a run root (reusing hashes of files whose size and mtime did not change) and runs offline analysis at nice 19. It refuses while `/run/qwen4-window` exists or `inkling` is not active. In-window guards, gate steps that later cells depend on, memory protection, release and restoration checks are unchanged.
## Inputs left alone
`stage1_certify_adapter.py` SOURCE_FILES (13 files, including `plan_runner.py`, `campaign.py`, `proc_scope.py`, `runtime_context.py`), all `*frozen-plans*.json`, closure manifests, `stage1_cells.py`, `breakout_cells.py`, `tools/wildfire/*` harness files.
## Verification (commit 6b7ce36)
`bash tools/wildfire/run_checks.sh` (default path, foreground): run 1 (e7f0a37) exit 1 (B1 lifecycle failed: the ps plugin patched `plan_runner` but the tests import `flightcheck.plan_runner`; 8 local resource tests failed: a worktree lacks the packs); run 2 exit 1 (8 resource tests: `third_party/basalt` missing); run 3 (6b7ce36) exit 1 with one timing flake, `test_flightcheck_regressions.py::test_wildfire_ii_b1_failure_is_reproduced_by_the_fixture` on gremlin-4 (passes alone twice: exit 0, 5 passed in 83 s); run 4 (6b7ce36) exit 0: gremlin-2, 8 shards, 9 shard rc 0, 157.9 s, local resource tests 10 passed, deploy tests 33 passed, `run_checks: exit=0`.
New tests: `tests/phoenix/test_gate_timeouts.py` (5), `tests/phoenix/test_post_window_evidence.py` (3), both inside that run.
