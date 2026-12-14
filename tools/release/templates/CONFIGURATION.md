# Release configuration: `f8h-hc16x256k`

Verified against the installed NixOS profile, the live service process and the engine artifact on 2026-12-14. Machine-readable: `results/release/configuration.json`. Source of truth: `deploy/foxfire/nixos/foxfire.nix` (repository copy) and `esnixi/foxfire.nix` in the host flake repo (commit `9eed0db`).

| Component | Specified | Installed and verified |
|---|---|---|
| Model | Qwen4-35B-A3B | pack `Qwen4-35B-A3B-NVFP4.basalt` |
| Engine variant | `basalt-phx-fp8h` | `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2` |
| Engine SHA-256 | `14b9ff52…159f32b` | the launcher checks it before start; the running process's executable hashes to the same value |
| Pack SHA-256 | `713ac2fb…8cd646c` | hash-gated in every benchmark job |
| Routed experts | NVFP4, 10,240 resident | engine line: `expert cache auto … -> 10240 slots`; capacity run minimum 10,240 |
| Main attention KV | NVFP4 | `--kv nvfp4`, server banner `kv=nvfp4` |
| Pooled indexer | E4M3 FP8, prefill budget 2,048, decode/verify 4,096 | `--indexer-fp8`; engine line `indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048` |
| Memory architecture | BASIN heterogeneous KV | hot 40,960 cells per layer (3,600 MiB) + 49,152 MiB host pool; ledger lines in the engine log |
| Drafter / window | DFlash2, 8 | `--drafter dflash2 --spec 8`; banner `drafter=dflash2 … spec=8` |
| Prefill chunk | 8,192 | `--prefill 8192` |
| Prompt execution | PROMPT_WHOLE | `BASALT_QWEN4_PROMPT_WHOLE=1` |
| Prompt-path buffer ring depth | 33 | `BASALT_QWEN4_OWN_MIN_RING=1` present in the service and engine process environments |
| Sessions / context | 16 × 262,144 | `--max-running 16 --slot-contexts 262144x16 --max-context 262144`; banner `slots 16 × up to 262144 ctx` |
| Aggregate logical context | 4,194,304 | engine ledger `logical 4194304 tokens` |
| Streamed KV residency floor | 40,960 | `--kv-resident 40960` |
| Host KV pool | 49,152 MiB | `--kv-ram-pool-mib 49152` |
| GPU reserve | 128 MiB | `--vram-reserve-mib 128` |
| Other | `--greedy --gpu 0` | present |
| Image input | not in the specification | added later at the owner's request: `--vision dynamic`; banner `images=on`; verified in `results/release/vision.json` |

## Environment (exactly the specified seven, in the service and engine processes)

```
BASALT_QWEN4_PROMPT_WHOLE=1            BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
BASALT_QWEN4_AS04_LANE1_WS=1           BASALT_QWEN4_AS04_LANE1_VMM=1
BASALT_QWEN4_AS04_SPEC_ROWS=1          BASALT_QWEN4_AS04_GRAPH_MIB=0
BASALT_QWEN4_OWN_MIN_RING=1
```

## Reconciliation with the qualification record

* `--vision dynamic` was added after the release benchmark (NixOS generation 495, flake commit `ccbe496`). The benchmark servers ran without it; the corpus rerun with it (148 / 185, 0 loans) and the vision probe are in `results/release/vision.json`.

* The installed profile adds `--health-loading 503` (readiness for the compatibility front, as in every earlier FOXFIRE profile), `--host`, `--port`, `--alias qwen4-35b-a3b` and `--python`. The qualified benchmark servers did not carry `--health-loading`; it changes only how the server answers while loading.
* The F8-D and rc2 profiles also set `BASALT_QSA_FP8_BUDGET_MULT=1`. The three high-capacity FP8 profiles initially inherited it; it was removed from them, because the qualified F8-H runs never set it. It is a no-op at the value 1: the engine reports the same 4,096 / 2,048 budgets with and without it.
* The expert profile (`qwen4exp-40x256.prof`, from `basalt-qwen4-upstream-ref-0.6.2`) is the one used by every qualified F8-H run.
* The profile was not reconstructed from memory: it was derived from the qualified job wrappers (`ring-c1`, `lv-cap-h-fp8`) and compared flag by flag with the live process.

Launcher as installed (`results/release/local/f8h_launcher.txt`) and live verification (`results/release/local/f8h_live_verification.txt`) are kept as local evidence.
