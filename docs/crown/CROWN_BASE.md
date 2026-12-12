# CROWN base engine (FEAT-001, CR-00)

`basalt-crown-base` = arm F (`asF`) + `patches/overclock/lv01` (BASIN 0001-0011) + `patches/overclock/lv05up` (#2148 allowed_tools, #2149 truncated tool calls).

## Announcement
- Engine: `/nix/store/5ms3px5pgws39l4yw54gdq4bn86wyvxs-basalt-qwen4-crown-base-0.7.2`
- `bin/basalt` sha256: `421d9556c7c614cc4995866433b154a8321ff7b20e629c4d5bf8f165c10f0942` (re-hashed on esnixi after import)
- Tests closure: `/nix/store/rmz9qjiwgih5xvig1in17zvxfxaczdvm-basalt-qwen4-crown-base-tests-0.7.2` (holds `kv_stream_parity`, `kv_nvfp4_parity`)
- drv `/nix/store/jj591kr7nx3l6cl5m2kw7r2zp8jy992s-basalt-qwen4-crown-base-0.7.2.drv`, built on gremlin-2 in 510 s.
- Flake commit `ef27147` on branch `crown-up` (attrs `basalt-crown-base`, `basalt-crown-base-tests`). Basalt tree: `/tmp/wt-crown-up` branch `crown-up` at `8d517bca` (lv01-basin `73558908` + #2148 `e1c53a57` + #2149 `8d517bca`).
## Patch list
Directories in flake order: c072, c072d, c072w, as01, as01n (= asHk), as04, as03e, as2123 (= asF), lv01, lv05up. Files apply in name order within each directory.
## Upstream PRs in the base
| PR | Researched head (LV-00) | Current head (fetched 2026-12-11) | Basalt commit |
|---|---|---|---|
| #2148 Responses `allowed_tools` | 2e5e25bbc398b0496d3f0e45322cf5c4ff2646e4 | 2e5e25bbc398b0496d3f0e45322cf5c4ff2646e4 (equal) | e1c53a57 |
| #2149 cut-off tool call marked incomplete | 3d66c42b023c7a1a4cc41fc8274e4f1ca34545ab | 3d66c42b023c7a1a4cc41fc8274e4f1ca34545ab (equal) | 8d517bca |

## Disjoint-areas check
Scratch `git am` of every patch in that order onto v0.7.2 (`c696074a`) gives tree `c1c2ea59`, identical to `/tmp/wt-crown-up` HEAD. lv01 touches CMakeLists.txt, include/basalt/models, src/models/qwen4exp (16 files), src/program/cli, src/program/serve and tests/models/qwen4exp. lv05up touches only serve/api/responses.py, serve/handler.py, serve/tests/test_responses.py and docs/configuration/index.md. The sets are disjoint.

## ctest
`basalt-crown-base-tests`, built on gremlin-4 with `--builders ""`: 100% passed, 133/133 (ctestExclude only the lv01 set `platform_cpu_test|model_layering|pdl_order`). Total test time 116 s.

## Tier 0 gpuq job
Job `20261211-042659-crown-base-tier0` (script `tools/crown/jobs/job_crown_base.sh`): state **succeeded** (attempt 1, 04:27:05 to 04:32:17), verdict file exactly `pass`. Parts, each read from its own output:
- hash gate: crown and arm F binaries match.
- parity: `kv_stream_parity` exit 0 and all must-match lines (NVFP4 single/segment/union, ring save/restore, rejected tails, q4_0, int8).
- serve: `lv01_smoke.py` resident vs streamed, all 15 checks true, including arm F bytes equal, hostalloc failure line, bypass line and wide-window refusal.
- eq: greedy hashes of arm F (ctl) and crown-base (new) are equal for spec0 and dflash8 over text/code/reasoning/json/tool; each probe's recorded cmd names its engine.
- pytest: `serve.tests.test_responses`, 33 tests OK, engine `serve/` identical to the test tree.
- live: `/v1/responses` allowed_tools (HTTP 200, `function_call get_forecast` only) and an undeclared tool (HTTP 400, `tool_choice.tools[0]`).
Outputs: `esnixi:/var/lib/foxfire/crown/base/run-20261211-042659-crown-base-tier0/`.
