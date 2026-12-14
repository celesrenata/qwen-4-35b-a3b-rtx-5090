# FOXFIRE release summary

**Active configuration:** Qwen4-35B-A3B on `basalt-phx-fp8h` (SHA-256 `14b9ff52…159f32b`), R0M-KV pack, profile `f8h-hc16x256k`: 16 agents × 262,144 tokens (4,194,304 configured), expanded-budget FP8 indexer, NVFP4 experts and KV, BASIN tiering, DFlash2 window 8, ring 33, prefill 8,192. 10,240 routed experts resident. NixOS generation 494. OmniRoute advertises 261,632 usable context and 16 concurrent for both aliases.

## Measured

| | |
|---|---|
| Occupied capacity | 16 sessions decoding at once, 4,194,176 tokens held (every session exact), peak VRAM 30,698 MiB, host MemAvailable ≥ 78 GiB |
| Engineering corpus | 148 / 185 (80.0 %), 1,457.8 validated tasks/GPU-h (6 workers); 1,536.1 with 16 workers |
| Decode | native 329 tok/s single, 1,823 tok/s at C16; speculative 649 tok/s single, **2,235 tok/s at C16**, 1,426 tok/s with all 16 sessions full |
| Prefill | 31 to 32K tok/s cold (32K to 128K), 28.8K at 250K; warm prefix 17 to 66 ms |
| Power | 508 W mean, 1,209 J per validated task (GPU board power) |
| vs Inkling (historical) | 3.46× productivity, +15.14 points accuracy, 4× agents, 1.6× context per agent, 6.4× configured context, 43.1 % fewer failed tasks |

**Image input (added after the benchmark):** on for the default profile (`--vision dynamic`, generation 495); 10 of 10 test images correct through OmniRoute; corpus rerun 148 / 185, 0 loans. See `results/release/vision.json`.

## Documents

| File | Content |
|---|---|
| `SYSTEM_SPECIFICATIONS.md` | the machine and its state, as it actually is |
| `BENCHMARK_METHODOLOGY.md` | harnesses, definitions, what was reused |
| `FINAL_BENCHMARKS.md` | every table |
| `INKLING_COMPARISON.md` | the comparison and its provenance |
| `CONFIGURATION.md` | specification against installed profile |
| `LIMITATIONS.md` | what is not claimed |
| `DEPLOYMENT_VERIFICATION.md` | switch, service, OmniRoute, rollback |
| `GENERATED_TABLES.md`, `charts/` | generated from `results/release/` |

Machine-readable results: `results/release/*.json` (`benchmark_manifest.json` lists every file with its SHA-256 and source job). Raw evidence: `results/release/raw/`. Host-local raw capture (not for publication): `results/release/local/`.

## Open items, stated plainly

* The experimental 12 × 1M profile is not fully qualified (one RAM-guard request failure, retrieval without an FP32 comparator, one run).
* `f8-20x256k` still lends expert-cache slots and runs 8 % below the release profile on the corpus.
* The 128K retrieval watch item (261 / 270 against 267) is documented, not resolved, and was accepted.
* Release-profile E4 and Layer 5 were inherited from F8-H and F8-D numerics; they were not re-run.
* OmniRoute's first validation run saw two HTTP 429 responses that did not recur.
* Inkling reference figures are historical.
