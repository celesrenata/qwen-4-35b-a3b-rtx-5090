# CR-06 held-out evaluation (job cr11-gate-B, state succeeded, verdict pass)

Reference: R0 (R0-rebuild, its own KV nvfp4), NOT BF16 (no BF16 reference exists for this text). Finalist: R0-dense-q8-dflash2 family B --kv k8v5, FP32 indexer, engine rc-k8v5. Held-out manifest sha256 `7772eb52acd38e8251d44b32261d021caaec4265413785ca6fff73842a193c23` (commit `b25b6e7`, made before this job existed). The E3 remainder is a re-slice of discovery data and is not the held-out set. Label: held-out E2-style vs R0; never merged with E2 or E3.

Tool tasks paired: 181 of the required 181 (required n reached)

| view | R0 | finalist | a/b/c/d | diff | lower95 one-sided | verdict | new critical (reproduced on repeat) |
|---|---|---|---|---|---|---|---|
| raw | 0.9448 | 0.9116 | 164/7/1/9 | -3.31 pp | -6.35 pp | PROVISIONAL | 1 (1): toolcall-act1-027 |
| filtered | 0.9448 | 0.9171 | 165/6/1/9 | -2.76 pp | -5.65 pp | PROVISIONAL | 0 (0):  |
