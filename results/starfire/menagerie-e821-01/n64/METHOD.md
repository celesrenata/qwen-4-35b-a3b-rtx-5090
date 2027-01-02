# STARFIRE E821 paired screen · 2027-01-02 UTC

## Protocol

The [input lock](inputs.lock) fixes the harness and the [engine lock](engines.lock) identifies the two validated shared N64 binaries and expert profile. Both use the STQ pack from 58b1cbd6, 10,240 expert slots, full NVFP4 KV allocation at 262,144 tokens, prefill chunks of 4,096, prompt cache disabled and 512-block selection. The packed binary is the fixed fused-writer build. The production engine is excluded from the comparison.

[Configuration](inputs/config.json) preserves the current E821 worker instructions and four Menagerie tool schemas. The checkout advanced to 243b67f69 before launch. Its rebuilt parser failed the frozen digest, so the campaign used the saved parser bundle with the original e7aea3b6 digest. The other imported Menagerie prompt, schema, compaction and gate sources were unchanged between revisions. No changes were made to the sibling project.

Four fresh server sessions ran serially, short FP32, short packed, long packed, long FP32. Each used a private loopback port, one warmup, one client and the same 17 fixtures. Prompt IDs and Git bases match across precisions within each context. Long adds a [synthetic telemetry prefix](inputs/prefix.txt) and changes the run ID. Each call is greedy with seed 4468, reasoning disabled and a 1,536-token cap. The worker can spend ten turns, extended to fourteen on one focused objection. No live DeepSeek parent or production IDE integration was exercised.

A verified repair needs a structured submission, in-scope patch, successful worker test after editing, parent-visible completed status, evidence and no blockers, clean parent application, public check and independent behavior check. The Menagerie gate uses test evidence from the harness. Behavioral checks include synthetic state replay and CPU-only renderer calls. Diagnostic tasks never earn repair credit. For comparability the original strict control metric requires a direct file miss on missing manifest. A correct directory-based blocker is recorded separately. Plain assistant text never substitutes for an actual tool invocation. The evidence audit checks structured claims against the observed call history. Inspect free-text output separately.

## Measurements

Process MiB is sampled through NVIDIA after each trial outside trial timing, with the GPU process executable verified. This is resident process memory, not board peak. Engine rates divide total fresh prompt or generated tokens by corresponding summed engine times. Paired timings stop at the first different turn of each case. Wall times include requests, tool operations, tests, grading, failures and rework. They exclude server startup, warmup, worktree provisioning, memory sampling and offline replay. Rates for these small fixtures do not predict production capacity. One session per cell cannot distinguish sub-percent timing effects from run variation.

## Reproduction

The initial startup used the wrong readiness path and timed out before any trial. The scored job checked /health and loaded. See [original launch](startup.py.orig) and [corrected runner](campaign.py). Recreate native.cjs with bundle.sh against the frozen Menagerie parser sources, check both lock files and run preflight.py. The host-specific job.sh requires the GPU queue and interrupts the resident service. For saved results, run compare.py and paired.py with the job directory as argument, then outcomes.py in this directory. Use python3 -B, the matching Menagerie dependencies and bubblewrap. Replay uses disposable Git parents, isolated CPU checks and the recorded base IDs.
