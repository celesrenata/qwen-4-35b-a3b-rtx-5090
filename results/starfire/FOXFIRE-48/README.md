# FOXFIRE 48 — four-stream repeat

December 29, 2026. Retain baseline. Four pairs ABBA BAAB, two mixes, reversed 1/16/64K order in pairs three and four. Same isolated S0.46 build, 12 slots, all experts, NVFP4, 40960 effective resident, prefill 4096, cache disabled. No 128K four-way test. B only enables concurrent gate/up for 9–31 rows. Audit found 16 optimized captures per B and zero in A. All 256 sequences including warmups matched CLOCK. 18,036 timed post-admission tokens per arm. GPU KV and MoE checks passed.

Pooled 884.757 → 876.640 tok/s (-0.917%), paired -4.556%, +0.526%, +0.057%, +0.304%. Another CPU build began during B1 and continued to the end. Treat the outlying first pair as potentially confounded. No robust evidence of a gain. Whole wall +0.434%. See summary.txt.

320 samples, peak 80.56 C and minimum 1444 MiB free. Queue succeeded on first attempt. The front initially returned 503 while loading. Verified original argv, 16 × 262144, production model, HTTP 200 stream through DONE after reload.
