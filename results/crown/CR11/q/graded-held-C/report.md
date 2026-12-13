# CR-06 held-out evaluation (job cr11-held-C, state succeeded, verdict pass)

Reference: R0 (R0-rebuild, its own KV nvfp4), NOT BF16 (no BF16 reference exists for this text). Finalist: R0-dense-q8-dflash2 family C --kv nvfp4, FP32 indexer, engine rc-k8v5. Held-out manifest sha256 `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23` (commit `b25b6e7`, made before this job existed). The E3 remainder is a re-slice of discovery data and is not the held-out set. Label: held-out E2-style vs R0; never merged with E2 or E3.

Tool tasks paired: 176 of the required 176 (required n reached)

| view | R0 | finalist | a/b/c/d | diff | lower95 one-sided | verdict | new critical (reproduced on repeat) |
|---|---|---|---|---|---|---|---|
| raw | 0.9318 | 0.9261 | 158/6/5/7 | -0.57 pp | -3.94 pp | PASS | 3 (3): toolcall-ch-016, toolcall-rs-017, toolcall-sc-006 |
| filtered | 0.9375 | 0.9375 | 159/6/6/5 | +0.00 pp | -3.48 pp | PASS | 3 (3): toolcall-ch-016, toolcall-rs-017, toolcall-sc-006 |
