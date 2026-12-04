# WILDFIRE state record
Machine-readable twin: `results/wildfire/state.json` (validated by `tools/wildfire/state.py`, `tests/wildfire/test_state.py`). Later FEATs update both.
Base `0afc51f`, branch `wildfire`. Immutable: R0-Basalt `6dd4272a`, CUDA 13.3 engine `2a4a5a79`, FIRST LIGHT plan `f2e486d8`. Control derivation
`.#basalt` = `/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv` (unchanged by this branch; `patches/basalt/series` is byte-identical to the base).

## Workstreams and dependencies
| Id | FEAT | Workstream | Depends on | Status |
|----|------|-----------|-----------|--------|
| WS-F | FEAT-001 | Authoritative encoder in the server (patch 0002), state record | none | completed |
| WS-A | FEAT-002 | TENSORFIRE native FP4 dispatch | none | pending |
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

## Failed attempts
None.

## Blockers
None.

## Evidence
* `tests/wildfire/test_server_adapter.py`, `tests/wildfire/test_state.py`
* `results/wildfire/server_rehearsal.json` (mock-engine server, plumbing only)
