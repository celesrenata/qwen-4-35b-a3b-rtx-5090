# WILDFIRE state record
Machine-readable twin: `results/wildfire/state.json` (validated by `tools/wildfire/state.py`, `tests/wildfire/test_state.py`). Later FEATs update both.
Base `0afc51f`, branch `wildfire`. Immutable: R0-Basalt `6dd4272a`, CUDA 13.3 engine `2a4a5a79`, FIRST LIGHT plan `f2e486d8`. Control derivation
`.#basalt` = `/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv` (unchanged by this branch; `patches/basalt/series` is byte-identical to the base).

## Workstreams and dependencies
| Id | FEAT | Workstream | Depends on | Status |
|----|------|-----------|-----------|--------|
| WS-F | FEAT-001 | Authoritative encoder in the server (patch 0002), state record | none | completed |
| WS-A | FEAT-002 | TENSORFIRE native FP4 dispatch | none | completed |
| WS-B | FEAT-003 | OVERDRIVE CUDA 13.5 static audit | none | pending |
| WS-C | FEAT-004 | X-RAY Nsight tooling | none | pending |
| WS-D | FEAT-005 | BASELINE and SPECTRE harness | none | pending |
| WS-E | FEAT-006 | CACHEFIRE KV experiments | none | pending |
| WS-G | FEAT-007 | Rehearsal gate, consolidated campaign | WS-F, A, B, C, D, E | pending |

## Conventions for later FEATs
* One series file per candidate under `patches/basalt/series.<name>`; never edit `series`. New flake outputs only; check
  `nix eval --raw .#packages.x86_64-linux.basalt.drvPath` equals the control drv above.
* Append evidence paths to the workstream's `evidence` list in `state.json` (paths must exist), failed attempts and blockers as objects with a `workstream` key.
* No GPU, no authorization records, sibling repo read-only.

## Completed
* **WS-F (FEAT-001).** `patches/basalt/0002-serve-authoritative-qwen4-encoder.patch` adds `serve/qwen4_authoritative.py` (the FIRST LIGHT adapter,
  vendored) and an opt-in hook: with `BASALT_QWEN4_ENCODER_DIR` set, `Service.prepare` takes prompt ids from the checkpoint's `encoding_qwen4.py`
  (delimiters tokenised with special tokens on, every data segment with them off) instead of the engine's text path. `/apply-template` then answers
  with `"diagnostic": true`; `/tokenize` given `messages` returns the authoritative ids. Without the variable nothing changes.
  Flake output `basalt-server` (series `patches/basalt/series.server` = control series + 0002). Details: `docs/WILDFIRE_SERVER_CANDIDATE.md`.

* **WS-A (FEAT-002).** `docs/TENSORFIRE_DISPATCH_REPORT.md`. The native NVFP4 prompt-expert path (`prefill::fp4`) exists and is linked; it is chosen when the prompt chunk has at least 1024 tokens (`prefill/experts.hpp:100-101`, `layout.hpp:62`). FIRST LIGHT used `--prefill 256`, so it could not reach it. `window_gemm_nvfp4.cu` is a BF16 window GEMM for dense models, not linked into qwen4exp. Opt-in candidate: patch 0003 (`BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS`, series `patches/basalt/series.fp4`, flake `basalt-fp4-candidate`, built on gremlin-1, `bin/basalt` SHA-256 `40f4991c...`); device SASS identical to the control (3752 functions, 10 native E2M1 OMMA). NVFP4 activations cost about 8 to 10 percent relative L2 per GEMM against 0.5 to 1.1 percent for q8_1 (`results/wildfire/fp4_act_error.json`). Spec `recipes/foxfire/wildfire/wf-07-fp4-dispatch-candidate.yaml` is prepared, not run. Later steps need: the candidate store path is `/nix/store/iaj996pabhasjgv6am6zbkph8f0kjm8n-basalt-qwen4-fp4-candidate-0.6.2` on gremlin-1 (stage it with the closure tooling before any GPU window); the kernel microbenchmark harness does not exist (`tools/wildfire/fp4_microbench_spec.json` is a spec only).
## Failed attempts
None.

## Blockers
None.

## Evidence
* `tests/wildfire/test_server_adapter.py`, `tests/wildfire/test_state.py`
* `results/wildfire/server_rehearsal.json` (mock-engine server, plumbing only)
