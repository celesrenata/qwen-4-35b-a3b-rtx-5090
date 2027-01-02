# FP8 boundary experiment

## What changed

The NVFP4 weights, NVFP4 KV, prompt data, teacher-forced tokens, prompt chunk size 4,096, context 20,480, 10,240 resident experts and unmodified scoring code are common to all arms. The separate shared N64 STQ baseline remains unchanged. This is a numerical investigation on the NVFP4 pack used for the original divergence.

| Keys | K=2,048 | K=4,096 | Physical representation |
|---|---|---|---|
| Original | fp1 | fp2 | FP32 |
| Rounded | round1 | round2 | E4M3 encode then decode, stored as FP32 |
| Migrated | byte1 | byte2 | E4M3 bytes, decoded by FP8 readers |

K applies to decode and verification. Prompt selection always uses 2,048. To separate the two factors, wide.py forces the existing runtime multiplier to two in two standalone FP32 controls. The unused multiplier warning is expected. Never use these controls as service binaries.

The [diagnostic patch](diagnostic.patch) changes nine FP32 pool writes in the ordinary and fused indexers. It rounds completed pooled keys and the physical spare copy with the same E4M3 primitives as the migration. The raw tail and dedicated dead key stay FP32. The original 0040 patch and migrated 0008 both store unscaled E4M3 codes after normalization and rotation. The diagnostic preserves the FP32 layout, stride, read paths and selector dispatch. It serves only as a diagnostic control.

[build.py](build.py) recompiles the two CUDA units with and without the diagnostic using the existing overnight31 Ninja commands and links their objects before the unchanged archives. [wide.py](wide.py) relinks both with the verification budget override. Both take the overnight31 directory followed by a fresh existing output directory. The [lock](lock) identifies the exact tested executables and inputs. Use the pinned [0008 series](../stq4468/recovery-20270101/README.md) for source provenance.

## Workloads and measurements

Each arm scores five windows from prefill.ids at zero-based positions 1024, 2051, 4099, 8193 and 16384. Each of seven Firebreak 32K token streams supplies windows at 2016, 4096 and 16384. They cover debugging, multi-file edits, novel code, reasoning, repository copying, structured JSON and tool selection. Each window scores 64 consecutive next tokens. The 32K label refers to the parent input length. These windows measure likelihood of prompt continuations. They cannot establish end-task correctness, independent coding pass rates or long-context recall.

A separate instrumented run uses four windows starting at 2016, 2047, 4096 and 8192. Watch mode observes block 1 and disables some fast paths. Compare only within a mode. Each score file has a position, target and 248,320 float32 log probabilities per row. [analyze.py](analyze.py) validates the expected positions and targets, checks finiteness and normalization and compares every float bit. KL is in nats from reference to candidate. PPL ratios use the exponential of mean candidate minus reference negative log likelihood. A ratio below one favors the candidate on that fixture. Top-1 agreement measures fidelity, distinct from hits against the supplied continuation.

Use bash verify.sh for offline evidence checks. The full matrices stay under /tmp/opencode/starfire/stq4468/runs in the job.id subdirectory. With the raw files available, python3 regression.py RUN_DIRECTORY also verifies their SHA-256 hashes. To regenerate compact rows, run analyze.py RUN_DIRECTORY FIXTURE_ROOT in a fresh directory with NumPy, then repeat with watch as the last argument. FIXTURE_ROOT contains inputs/ with the files in lock. The GPU queue scripts are historical records and require a separately authorized window for reuse.
