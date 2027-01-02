# FOXFIRE 66 candidate

This is an isolated build for the 16-worker DFlash2 decoder. The engine symlink still points to the FOXFIRE 64 reference. Only candidate/bin/basalt contains the new policy after a successful build. No production configuration or model weights are part of the patch.

## Motivation

FOXFIRE-64-C16-HEADLESS/runs measured 2,380.1 raw and 2,362.4 assisted aggregate tokens/s in the spec suite, versus 1,925.4 assisted native. The difference between raw and assisted is small on that workload. Acceptance varied by workload, making verification row selection worth investigating. The reported upstream 4,315 figure is not a matched comparison.

## Changes

* For Qwen4 resident DFlash2 with 16 configured slots, spec 8, greedy sampling and a non-solo session, use 0.7 times the existing adaptive threshold. The discount follows Basalt bfaaa75abfc799cfb14060f20594a42783511bbd in src/models/qwen4exp/serve/session.cpp. Accumulate the probability product once as the window grows. The discount can affect partial batches within a C16 server.
* When a full group of 16 greedy neural windows must fit a smaller captured graph, drop the tail with the smallest estimated joint acceptance probability first. Always preserve the anchor. The graph target is unchanged for a given proposed total. Mixed or unsupported groups retain the old graph trimming rule. This fallback applies to trimming only.
* No change to the target verifier, graph capture settings, or acceptance tests. Longer proposals can raise verification cost or change graph selection. The cumulative estimates are approximate. Throughput, output parity, fairness, latency, and real GPU path coverage remain unverified.

## Offline checks

From this directory source path.sh. The patch is relative to the reconstructed FOXFIRE 64 tree in base64. The candidate derivation asserts the original Nix output path. Run bash check.sh for reference and allocation checks, then "$py" -B scheduling_test.py for the extracted production trim block with synthetic state. Source compile.sh in a subshell after sourcing path.sh to regenerate performance.patch and build the isolated candidate. Check candidate.log and candidate.sha256 for completion. The standalone upstream build, measure.py and copied worker files are outside the candidate build and are not launch instructions.

## Paired screening

Run `bash worker.sh` here to verify binary hashes and print the plan offline. After sourcing path.sh, `"$py" -B test_controller.py` exercises the crossover with a temporary loopback HTTP fixture and checks the busy GPU refusal.

Only use `bash worker.sh --run` in a separately managed idle GPU window with model read access. This worker has no service stop or restoration logic. It checks free GPU memory, model and profile access, and port availability before each arm. The memory floor comes from observed incumbent usage and cannot guarantee a successful load.

Each arm starts a fresh server and warms it with 16 requests. Two pairs reverse the execution order. Mixed requests at concurrency 1 and 8 precede the six C16 workloads. Each pair file in runs/paired-* always lists reference first, then candidate. Inspect output mismatches, cache matches, expert slots, and missing counters before interpreting rates. A valid cell indicates completed overlapping streams and nondecreasing observed counters. It does not establish correctness or prove the ranked branch ran. These short, repeated prompts measure a different workload from the release benchmark.
