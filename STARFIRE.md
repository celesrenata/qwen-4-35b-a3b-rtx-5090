# STARFIRE research snapshot · 2027-01-02 UTC

This branch collects the experimental engine patches, qualification tools, tests, supporting service experiments and benchmark evidence on top of FOXFIRE 64 at 016c1c6. The default STARFIRE comparison is shared N64 with fixed FP32. No deployment is implied by this snapshot.

## Reading guide

| Question | Evidence |
|---|---|
| Which SM120 kernels and tuning candidates were tested? | [Shared N64](results/starfire/stq4468/shared120/README.md), [CompileIQ](results/starfire/stq4468/ciq120/README.md) |
| Why did FP8 diverge around 2,048 cells? | [Boundary investigation](results/starfire/fp8-boundary/README.md), [precision review](docs/starfire/INDEXER_PRECISION_REVIEW.md) |
| How did the compression candidates behave? | [Physical packed index](results/starfire/packed-index/README.md), [24-bit simulation](results/starfire/split24/README.md), [selection traces](results/starfire/trace24/README.md) |
| What happened at long context? | [1,024-token continuations](results/starfire/continuations1024/README.md), [step 132](results/starfire/history132/README.md), [fixed 28-bit validation](results/starfire/fixed28-validation/README.md) |
| Did the worker complete verified tasks? | [E821 protocol](docs/starfire/MENAGERIE_WORKER_EVAL.md), [shared N64 comparison](results/starfire/menagerie-e821-01/n64/README.md) |
| Where was the final LF lost? | [Token and parser traces](results/starfire/menagerie-e821-01/lf/README.md), [experimental patch](patches/starfire/e821/qwen4-file-ending.patch) |

The file-ending experiment verified 21/26 repairs per precision, up from 13/26. Three long-context coding cases regressed and fewer diagnostics passed. Keep this change under evaluation. The worker instruction screens and the guided DeepSeek handoff are separate experiments.

## Source and evidence boundaries

The original workspace uses separate Git repositories for its engine checkouts. [Source deltas](patches/starfire/source-deltas/) preserve their committed changes and working copies as ordered diffs. Each first patch was checked against its base and reproduced the recorded commit tree. Each second patch was checked against the corresponding working tree.

| Base in the experimental checkout | First patch | Resulting commit | Local changes |
|---|---|---|---|
| b79da0ea9988a4cc3cd40c627b8a25781bf0bfdc | basalt-committed.patch | dfde339c7103603941b5c10949a04395b684e482 | basalt-working.patch |
| d479139629f2276b79750110a2597d1a61880432 | stq-4468.patch | b10bb5c4e559155273970451ce51dd3029fcb9c5 | stq-local.patch |

These are local engine base identifiers. The snapshot does not vendor those repositories. Host-specific paths in the flake, harnesses and job records still require the matching original inputs. Historical checksum manifests describe the experiments as run. Some include local-only artifacts. Compiled products, Nix output links, model packs, dependency bundles, scratch source trees, environment captures, bulky profiling archives and raw service workloads are excluded. Follow the individual reports for the exact tested settings and limitations.
