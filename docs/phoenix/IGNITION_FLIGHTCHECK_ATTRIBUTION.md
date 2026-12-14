# FLIGHTCHECK worktree: before/now attribution
Tree: `.agents/scratch/flightcheck-wt`, HEAD c78bfab7 at both reads. Read-only inspection only. Before = `.agents/tasks/phoenix/ignition_flightcheck_before.txt` (18:15:22, 4 paths). Now = `git status --untracked-files=all` (26 paths, identical to `results/phoenix/ignition/flightcheck-status-after.txt` [V]).
Times are file mtimes, local. PHOENIX ignition commits ran 18:33:18 to 20:18; PHOENIX work before them started earlier, so mtimes alone do not separate the two [V]. The attribution below therefore rests on content and on what PHOENIX tools can reach.

## Positive attribution sources
- S1 Content: the file's own header names FLIGHTCHECK or its plans (`a3_geometry.py`: "FOXFIRE FLIGHTCHECK, directive section 4"; `gen_flightcheck_campaign.py`: "FOXFIRE FLIGHTCHECK: the five repaired plans"; `certify.py`: "End-to-end certification of the five FLIGHTCHECK plans") [V, read].
- S2 Generated output of a FLIGHTCHECK generator: `gen_flightcheck_campaign.py` states it writes the `-v2` recipes, `frozen/*-frozen-plans.json` and `identities-v2.json`; each `gen_wildfire2_{a,b,c,d}.py` writes its `plan-*-cells-v2.json` [V, docstrings]. Identical mtimes within a group (18:24:31 for eight files, one run) fit one generator run [C].
- S3 PHOENIX reach: no PHOENIX tool, test, doc or result file contains the names `scratch_probe`, `gen_flightcheck_campaign`, `a3_geometry` as a write target [V, grep of tools/ tests/ docs/ results/]. `tools/phoenix/fixture_refs.py` forbids any path containing `flightcheck-wt` (`FORBIDDEN_PARTS`). The adapter runs `git status/show/rev-parse` with `GIT_OPTIONAL_LOCKS=0`, sets `sys.dont_write_bytecode` before any import, and imported nothing in the last run [V].
- S4 pytest evidence: `tests/wildfire/__pycache__/test_scratch_probe.cpython-313-pytest-9.2.0.pyc` is dated 19:47:37, the same second as `stub_engine.py` (19:47:37). A pytest run with that tree's `tests/wildfire` ran there then. The PHOENIX pytest runs used the phoenix worktree or `/tmp` clones as cwd and `-p no:cacheprovider`, not this tree [V, run records in `results/phoenix/ignition/`; the launch cwd of the 19:47 run itself is not recorded, so its launcher is [H]: FLIGHTCHECK].

## Per path
| path | before | now | mtime | attribution |
|---|---|---|---|---|
| tests/wildfire/test_dflash2_reconcile_requests.py | M | M | 18:13:49 | before the 18:15:22 snapshot; already in the before file [V] |
| tools/wildfire/dflash2_reconcile.py | M | M | 18:15:32 | in the before file; edited again 10 s after the snapshot, FLIGHTCHECK domain (S1 name, S3) [C] |
| tests/wildfire/flightcheck/plan_runner.py | M | M | 20:08:18 | in the before file; FLIGHTCHECK harness (S3) [C] |
| tests/wildfire/test_scratch_probe.py | ?? | gone | n/a | see below |
| tools/wildfire/wildfire2_gates.py | | M | 18:18:03 | WILDFIRE II gates edited with the v2 generators; S3 [C] |
| tools/wildfire/gen_wildfire2_{a,b,c,d}.py | | M x4 | 18:18:10 to 18:22:05 | v2 cell data generators; each paired with its `plan-*-cells-v2.json` (same second) S2 [C] |
| results/wildfire/wildfire2/plan-{a,b,c,d1}-cells-v2.json | | ?? x4 | 18:18:10 to 18:22:05 | output of the paired generator, S2 [C] |
| tools/wildfire/a3_geometry.py | | ?? | 18:19:36 | S1 [V] |
| tests/wildfire/flightcheck/shims/nsys.py | | M | 18:21:30 | FLIGHTCHECK harness shim, S3 [C] |
| recipes/foxfire/wildfire/wildfire2/wf2-{a3,b1,c,d1,e1a}-*-v2.yaml | | ?? x5 | 18:24:31 | output of `gen_flightcheck_campaign.py`, S2 [C] |
| results/wildfire/wildfire2/flightcheck/frozen/{a3,b1,c,d1a,ea}-frozen-plans.json | | ?? x5 | 18:24:31 | same run, S2 [C] |
| results/wildfire/wildfire2/flightcheck/identities-v2.json | | ?? | 18:24:31 | same run, S2 [C] |
| tools/wildfire/gen_flightcheck_campaign.py | | ?? | 18:25:33 | S1 [V] |
| tests/wildfire/flightcheck/stub_engine.py | | M | 19:47:37 | same second as the `test_scratch_probe` pytest `.pyc`, S4; FLIGHTCHECK harness [C] |
| tests/wildfire/flightcheck/certify.py | | ?? | 20:08:25 | S1 [V] |
| tests/wildfire/test_flightcheck_plans.py | | ?? | 20:11:14 | FLIGHTCHECK-named test, S3 [C] |
| tests/wildfire/test_flightcheck_certify.py | | ?? | 20:11:36 | FLIGHTCHECK-named test, S3 [C] |

## test_scratch_probe.py
It was untracked in the before file and no longer exists. Only its `.pyc` (19:47:37, pytest 9.2.0) remains. No PHOENIX file references it [V]. The probe name, the `.pyc` time and the FLIGHTCHECK harness edit in the same second point to FLIGHTCHECK creating and removing its own scratch probe [H]; PHOENIX did not create or delete it as far as the records show, but no log of the deletion exists, so this cannot be shown [U].

## Limit
No positive per-file author record (commit or task log) exists for the 22 new paths, because FLIGHTCHECK has not committed them and its gate logs (`.agents/tasks/foxfire-flightcheck/gates/`) do not name them [V]. "C" rows are attributed by content, generator linkage and PHOENIX's lack of any path to write there, not by an author record. PHOENIX never committed or checked out in this tree (HEAD unchanged) [V].
