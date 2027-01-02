# FOXFIRE 49 — skip unused residual widening

December 29, 2026. Keep disabled. Ported only the unused r_widen guard from https://github.com/jesdga95/basalt/pull/5135. The rest of the final layer, KV and warm seed path remain intact. The default preserves callbacks. Only an opt-in single GPU DFlash2 read without MTP, DMTP, a successor stage or a kept last chunk may skip widening. Both B launches logged the skip and neither A launch did.

On the same S0.46-derived executable, concurrent tuning off, ABBA tested two mixes solo 1–256K and four-way 1–64K. Isolated 12 slots, effective 40960 resident, cache disabled, NVFP4, all experts. KV refusal, GPU KV and MoE tests passed. All 176 sequences matched CLOCK. Pooled 12648 timed tokens per arm. Summed prompt ms rose 110741.6 → 111015.3 (+0.247%, both pairs slower). Decode 791.249 → 789.859 tok/s. Total wall 132.008 → 132.325 s. No reliable win and no conclusion about the complete upstream kernel change.

Queue succeeded on first attempt. 325 samples, peak 82.34 C, minimum free 1507 MiB. Verified original argv, engine, 16 × 262144, NVFP4, DFlash2 and streaming HTTP 200 through DONE.
