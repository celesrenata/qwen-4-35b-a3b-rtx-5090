# WILDFIRE state record
Machine-readable twin: `results/wildfire/state.json` (validated by `tools/wildfire/state.py`, `tests/wildfire/test_state.py`). Later FEATs update both.
Base `0afc51f`, branch `wildfire`. Immutable: R0-Basalt `6dd4272a`, CUDA 13.3 engine `2a4a5a79`, FIRST LIGHT plan `f2e486d8`. Control derivation
`.#basalt` = `/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv` (unchanged by this branch; `patches/basalt/series` is byte-identical to the base).

## Workstreams and dependencies
| Id | FEAT | Workstream | Depends on | Status |
|----|------|-----------|-----------|--------|
| WS-F | FEAT-001 | Authoritative encoder in the server (patch 0002), state record | none | completed |
| WS-A | FEAT-002 | TENSORFIRE native FP4 dispatch | none | completed |
| WS-B | FEAT-003 | OVERDRIVE CUDA 13.5 static audit | none | completed |
| WS-C | FEAT-004 | X-RAY Nsight tooling | none | completed |
| WS-D | FEAT-005 | BASELINE and SPECTRE harness | none | completed |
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
* **WS-B (FEAT-003).** `docs/CUDA135_STATIC_AUDIT.md`, `results/wildfire/cuda135/`. Static comparison of the 13.5 binary `86a4db34` against the 13.3 control, matched by demangled identity (`tools/wildfire/sass_compare.py`): no kernel missing (2 cub `DeviceRadixSortInitKernel` added), 94 cubins and the 10 native E2M1 OMMA functions (576 OMMA) identical, instructions -0.7 %. 379 functions use more registers (`dm_vram_tma_kernel` up to 123 from 92, `dm_gu_kernel` up to 183), 55 gain stack bytes (mostly `mul_mat_q`), `dm_peer_kernel` CAS scope `.SYS` becomes `.GPU`. Toolchain: nvcc 13.3.73 to 13.5.37, cuBLAS 13.6.3.23 to 13.10.0.20, CCCL header 3.3.4 to 3.5.0 (nixpkgs package 13.3.3.4.1 to 13.3.5.0.6), gcc 16.2.0 both. A/B spec `recipes/foxfire/wildfire/wf-06-cuda133-vs-135.yaml` (ABBA, FL-01 flags, `ab_compare.py` id-identity check) is prepared, not run. Later steps need: stage the 13.5 closure (`/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2` on gremlin-1) and export `FOXFIRE_ENGINE_BIN_135`, `FOXFIRE_ENGINE_ROOT_135`, `FOXFIRE_CLOSURE_MANIFEST_135`. FEAT-007's consolidated gate should list wf-06 beside wf-07.
* **WS-C (FEAT-004).** `docs/NSIGHT_STAGING.md`. Flake outputs `nsight-systems`, `nsight-compute`, `nsight-closure` (CUDA 13.3 set, nixpkgs 2786a2a7; control drv unchanged) built on gremlin-1: Nsight Systems 2026.1.3.425, Nsight Compute 2026.2.1.5, closure `/nix/store/nx9v06c5wd0jnr5nrnj2gq221qrwgzdr-nsight-closure` (304 paths), identities in `pins/nsight.lock` and `results/wildfire/nsight/stage-manifest.json`. Parsers and report in `tools/wildfire/nsight/` (busy-union versus summed time, exclusive/inclusive, families, phases, rounds, gaps, control block, `select-for-ncu`), tested on synthetic fixtures. Specs `wf-05-nsys-stage1.yaml` (prepared, not run) and `wf-08-ncu-stage2.yaml` (unfrozen template). Later steps need: `FOXFIRE_NSYS_BIN`/`FOXFIRE_NSYS_ROOT`/`FOXFIRE_NCU_BIN`/`FOXFIRE_NCU_ROOT` set to the staged store paths and the closure staged on esnixi; `RmProfilingAdminOnly=1` there, so ncu runs as root in the window; whether the control binary has NVTX is unknown until the first trace; metric collectability on the 5090 is a GPU-time check. FEAT-007's gate should list wf-05 beside wf-06 and wf-07.
* **WS-D (FEAT-005).** `docs/SPECTRE_COUNTERS.md` maps the 12 requested counters to engine source (file:line) or 'absent'; absent: EOS-truncated windows, lookup proposal timer, a single verify latency per window in generate mode, rollback. `docs/FL_COUNTER_RECONCILIATION.md` resolves the FIRST LIGHT inconsistencies from the raw lines: `of 4` is the verifier width (`--spec 2` plus prompt lookup gives 4), the 27 accepted drafts are 24 of 26 MTP plus 3 of 3 lookup, `1.93` counts 56 committed tokens of which 55 were delivered (one EOS-truncated), delivered rate 1.897; `tools/wildfire/spec_counters.py` derives the counters from stdout, `/metrics` and the server's `--draft-log`. Patch `0004-qwen4exp-spectre-counters.patch` (series `series.spectre`, flake `basalt-spectre-candidate`, built on gremlin-1: `/nix/store/kya1pbbq8vxd2a5g9cpkkh1b29vywdka-basalt-qwen4-spectre-candidate-0.6.2`, `bin/basalt` SHA-256 `5e284d96...`) adds one `spectre counters` line, additions only. Harness: `tools/wildfire/baseline_harness.py` (fl_step plus power, clocks, temperature, host RSS, per-file cold start, allocation precheck), prompts v2 (`results/wildfire/ids/`, coding at 1K to 256K, reasoning, structured, tool-call to 32K), `recipes/foxfire/wildfire/wf-03-baseline-unprofiled.yaml` (prepared, not run; freezes on CPU; fixed-length steps omit `--eos-ids`, natural-EOS steps have it; 128K/256K steps skip themselves when the precheck fails). `docs/SPECTRE_PROMPT_LOOKUP.md` and `tools/wildfire/verify_width_model.py`: generate mode builds the lookup policy untimed (`DraftPolicy(o.spec, 0.03, false)`), so its pick uses a prior cost shape, not a measured one. Later steps need: FEAT-007's gate should list wf-03 beside wf-05, wf-06 and wf-07; wf-03 needs its own authorization and about 4.7 h of worst-case step timeouts (split across windows); stage `basalt-spectre-candidate` only if the extra line is wanted (the control prints everything else).
## Failed attempts
None.

## Blockers
None.

## Evidence
* `tests/wildfire/test_server_adapter.py`, `tests/wildfire/test_state.py`
* `results/wildfire/server_rehearsal.json` (mock-engine server, plumbing only)
* `results/wildfire/nsight/` (`stage-manifest.json`, `environment.json`, `ncu-metrics-gb202.txt`), `tests/wildfire/test_nsight_parsers.py`, `tests/wildfire/test_wf05_08_spec.py`
* `results/wildfire/cuda135/` (`toolchain.json`, `sass-compare.json`, `sass-compare.md`, both audits, cuobjdump arch lists), `tests/wildfire/test_sass_compare.py`, `tests/wildfire/test_wf06_spec.py`
