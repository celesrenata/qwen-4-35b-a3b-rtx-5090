# Reproducing the gather comparison

Run `bash verify.sh` in this directory with Python 3.11 or newer and GNU coreutils. The audit checks archived hashes, replays both finalist selections from compressed traces, checks the kernel and model comparisons, recalculates throughput from individual benchmark results and regenerates `profiles.json`. It requires no GPU. Pass a local Basalt checkout as an absolute path to verify the source patches too. That checkout must contain commit `b10bb5c4e559155273970451ce51dd3029fcb9c5`. Verification reconstructs the affected files in a temporary directory.

## Sources

Use [the full patch](clean-port/tile4Limit.patch) on the pinned revision or [the incremental patch](patches/tile4Limit.patch) on pairsmall. Each candidate patch in `patches/` applies independently to tile4Limit. The scripts and engine manifests record the original experiment layout under `/tmp/opencode/starfire/stq4468`. Rebuilding there depends on the earlier campaign's compiled objects, port, toolchain and model packs. The archive omits binaries and model weights.

## Measurements

Each GPU job checked its engine hashes. Kernel screening compared captured bytes against a fresh pairsmall run, checked exact FP16 gather and two-expert boundaries, and ran both 52-case invariance suites. The first job included tile4Limit in its arm list. The second profiled it separately. The selector minimizes input, gate/up, intermediate and down kernel time combined, with prompt time breaking ties. These measurements sum device durations and can overlap. They do not measure wall-clock savings.

For each finalist, four builds ran in forward then reverse order. Each process ran six prompt lengths four times. The warm mean drops the first observation per length in each process, leaving six readings per build per length. The two process means are in each report's `halves` field. Only finalists received this full sweep. The model check compared greedy tokens and top-64 rows with pairsmall, without testing broader model quality.

The RTX 5090 ran at 575 W with driver 620.85.02. The engine used a 33,536 prefill cap, 73,728 context, seed 4468, NVFP4 KV, 10,240 expert slots and no speculation, prompt cache or adaptation. STQ used the 4.000 bpw pack. Stock NVFP4 used its own weights and engine, so the gap reflects both. These are offline prefill measurements.
