# S0.41 live canary · 2026-12-29

Queue 20261229-170807-sf41-reuse-canary succeeded once, 17:08:16–17:09:13 Pacific. Full build and CPU refusal checks passed. Nine GPU KV sections passed, including NVFP4 streamed, segmented and union. No current-boot Xids at post-restore check. The submission journal option was malformed. The separate kernel journal check showed zero before the worker began and the per-second monitor used the correct options throughout. Fixed the submit script for future use.

The one-stream 1K, 16K and 64K probes matched all 576 emitted token IDs against S0.39-40 m4clock. Each had 191 timed tokens after admission. Observed decode rates were 712.92, 467.70 and 536.81 tokens/s respectively. No paired live control, no speed claim. Minimum sampled free memory was 2656 MiB. Maximum sampled temperature was 56.67 °C.

This experimental 12-slot build with 40960 resident KV cells remains unqualified. The installed PHX FP8H wrapper and engine command hashes matched pre-run values after automatic recovery. Production has 16 slots at 262144, NVFP4 and 35260 resident cells. The restored front streamed OK through normal stop and DONE. No production changes. This canary did not exercise the earlier four-stream 128K failure case.
