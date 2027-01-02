# STARFIRE S0.17 | Menagerie engineering notes

Use the production-patched source in ../S0.14/base as the starting point. The new work is in S0.17 only. The standalone patch and the ordered diagnostic patch series are alternatives. Keep the deployed flake and model unchanged. Patches in patches/ were replayed at zero fuzz. Apply in order with patch -p1.

1. diagnostic.diff fixes the diagnostic planner when sf_stream=4096 is selected.
2. ports.diff includes HC map keying, route skip and DFlash2 fusion. Route skip stays off throughout. Both controls have the same HC change.
3. bounded.diff restricts opt-in fusion to rows 8, 32 or 128 with N=2048 and group=16.
4. widen.diff further requires B=8 and chooses segment counts 1, 2, 3, 4, 8, 12 and 16. The 40-segment case remains on the original path. No interpolation. The opt-in key is sf_fuse=1 and the default is off.

Rebuild clean sources with compile.sh in a new scratch directory containing engine/. The engine/ directory is mutable build scratch. The standalone build restores the baseline files and applies only dflash-only.patch. Use plain.cpp and widened.cpp as reference snapshots of the two clean DFlash2 translation units. The *.sha256 files identify the actual binaries. The service assets point to the original Nix package. Never rerun the historical arm, verify or job scripts as a deployment.

## Checks

segments.cpp uses the existing wgemm::norm_pack comparator with the same PDL scope settings as decode. Tests compare residuals, normalized floats and packed BF16 outputs bitwise. For timing, segments are eight rows each, T=8 through 320 at eight discrete points. Each ABBA leg has five warmups and 200 timed iterations. The residual starts from the same input per leg and evolves within the loop. Reported savings use median paired ratios across five blocks. Hardware times apply only to this operation.

Trace builds count host calls after the branch. The first trace samples at one call and 256-call intervals, so counts are lower bounds unless final counters were flushed. The second records each fifth call, matching the five-layer pack. Counts include four warmups. No GPU graph execution counts are inferred. The clean ABBA arms contain no tracing. First and last clean arms are controls.

Run python3 -B assess.py s017/data and the same for s017w/data. The reference is the previous 4096 plan retained in ../S0.14/s014/data. Each measured arm has twelve synthetic prompts, C4 × 32768, greedy, 256 tokens with top-two probabilities. The engine was launched with cap 35260 and pool 49152 MiB. The small context does not exercise host-backed production capacity.

Check absolute drift of the median per-request server rate against 1.5 tok/s before any comparison. This small replay establishes neither aggregate throughput nor steady-state mixed workload latency. Preserve frozen accuracy, full concurrency, context and rollback requirements before considering release.

## Isolated integration

For the drafting change alone, use patches/dflash-only.patch against ../S0.14/base with patch -p1 --fuzz=0. This replaces the four-step sequence above for integration. The isolated patch omits HC, QSA, route and planner changes. It leaves the original path active unless --exp sf_fuse=1 is supplied. Keep the MIT notice in patches/LICENSE and the upstream attribution already in source. Reference jesdga95/basalt pull 4057, revision 0a7208ec73e4994b2969d374b1c68491b083d111.

Jobs 20261228-210456-starfire-s017 and 20261228-210845-starfire-s017w used the combined experimental build. A separate CPU compile overlapped part of the expanded microbenchmark and initial trace. It was suspended before the clean timing arms. Both window supervisors and job scripts are historical evidence. Do not run the recorded job files again. Use a fresh lease and a current preflight for future GPU checks.
