# STARFIRE S0.33 • warmed DFlash2 verification

Run on esnixi, RTX 5090, December 29 2026. Work stays in the experimental results tree. No changes to the installed engine, pack, unit files or release profile.

## Binaries and switches

Use binaries.txt for the exact tested builds. The cumulative foxfire-s033.patch applies with patch -p1 on ../S0.14/base. The S0.34 and S0.35 patches apply in that order on S0.33. Built with the local Basalt Nix derivation's environment and Ninja, with separate snapshots so each matrix arm remains frozen. SHA checks cover the files on the test host. The /tmp paths are scratch builds, not release locations.

Stock uses installed PHX FP8H. S0.32 uses its original binary with adaptive mode 1, warm list heat4.txt, ranking and reclamation. S0.33 adds SF33_DIRECT and SF33_SLIM. A resident NVFP4 group for K=8 and 256 experts fits one tile at the native group limit of eight. Route the tile directly and try a two-producer-warp gate/up configuration. The grouped 16-entry variant is a separate experiment. The plan has no effect on the path that handles expert misses. S0.32 adaptive shape selection also requires zero-doorbell verification.

## Procedure

The transient systemd test unit runs as celes with the model open read-only on file descriptor 8 inside the exclusive GPU service window. Use fresh result names for every new configuration. The driver resumes any completed names. The primary command is bash campaign.sh matrix slim with MIN_FREE=1120 LANE=0 and ALT=/tmp/sf33-celes/frozen/basalt. PF defaults to 4096. Every .args file contains the resolved command line. The .env files record engine switches. The 263168-token benchmark cap leaves room for generation after 262144 input tokens. Each process uses greedy DFlash2 spec 8, NVFP4 KV, FP8 indexing, 48 GiB host pool, prompt cache disabled. The runtime rounds the requested resident cells up to 40960.

Use one process per build and concurrency with three 1K warmups then two consecutive measured waves at each length, always ascending. Vary build order across concurrencies. Cold admission on every wave means the prefix is read again. Warm refers to the process, kernels and retained graphs. A new shape can still trigger capture. Compare both waves separately in matrix.csv. This is a short paired performance study, not evidence of task accuracy or statistical significance. No timing from --profile contributes to throughput.

The primary run uses sixteen slots of 263168 tokens and all 10240 experts on the GPU at every concurrency. Require at least 1120 MiB free after loading. The optional MATCHED=1 fallback was used only in the archived memory-constrained 16-stream experiment. In fallback/ the stock and S0.32 builds ran with 9728 resident experts. S0.33 was stopped between waves when competing VRAM use fell by roughly 2 GiB. The fallback path bypasses both optimizations, so these rates must stay out of matrix.csv. No desktop processes were changed. Earlier diagnostic screens used sixteen full resident slots, dynamic lane mapping and the same synthetic workload family. Fixed lane allocation replaced dynamic mapping for the matrix following a memory fault. Incomplete attempts are excluded. GPU telemetry in gpu.csv is sampled approximately once per second and includes process transitions. It cannot bound instantaneous peaks.

## Accounting

Use python3 -B analyze.py and python3 -B audit.py. The harness checks full prompt reads, zero reused tokens, overlapping requests, termination status and ID counts. Decode counts exclude tokens emitted during admission. The measured interval begins at final admission and ends with the last emitted batch token. Natural EOS may shorten a request. Aggregate by dividing summed tokens by summed decode seconds. Wall time also includes prompt reads. Check exact token lists including admission tokens and compare prompt payload digests. Timing and profile data refer to slot zero's view of a shared batch window. The GPU breakdown is from a separate instrumented run that changes overlap.
