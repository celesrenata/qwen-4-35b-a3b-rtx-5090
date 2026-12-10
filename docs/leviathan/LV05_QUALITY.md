# LV-05 numerical quality and serving correctness (2026-12-10)
Gate v1 and v2 stay FAIL. The 4-bit indexer is not reopened. The FP8 selection budget keeps its original default (no `BASALT_QSA_FP8_BUDGET_MULT`).
Control engine: arm F `basalt-as06-f`, `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2`, `bin/basalt` sha256
`dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619`. All gpuq jobs ran as root@esnixi; every state below was read from `gpuq status`.
No a06-* job was touched. No NixOS, OmniRoute or `deploy/foxfire/compat_proxy.py` change (file mode 644 unchanged).

## 1. FP8 indexer: root cause
Question: the AS-01 L6 corpus scored FP32 147 vs FP8 145 validated tasks (10 lost, 8 gained). Is that a defect and where does it come from?
Evidence (`tools/leviathan/data/lv05_*.json`; rebuild with `python3 tools/leviathan/lv05_hypotheses.py`):
- Net 147 vs 145 is not significant: 10 lost against 8 gained, sign test p = 0.815. hk-fp8 equals the INTEGRATED FP8 run on 185/185 outputs. FP32 is byte-identical
  across 12 arms and across the r1/r2/r3 reruns, so every divergence is attributable to the indexer.
- Divergence is in generation, not in the prompt: generated token 6 for needle-32-001 (VQ69089 -> TQ68196), toolcall-128-017 (DELETE -> PUT), toolcall-32-098
  (prod -> dev), token 0 for toolcall-32-030.
- Cause: the FP8 indexer stores unscaled E4M3 pooled keys. Rounded values move block scores by a median of 4 to 9 % of the value (p90 20 to 41 %). Over 1,230
  layer-rows of the four named tasks the selected set overlaps FP32's by 0.76 to 0.83 on average and no layer-row is identical; 98 to 99 % of the changed blocks lie
  within 3 sigma of the selection cutoff (13 to 43 % of all blocks do), so rounding flips near-ties at the budget cutoff.
- Six hypotheses: H1 key rounding CONFIRMED. H2 selection change at the cutoff CONFIRMED (the mechanism of H1). H3 score accumulation EXCLUDED. H4 pooled layout
  EXCLUDED. H5 snapshot/lifecycle EXCLUDED. H6 prompt execution path EXCLUDED (`BASALT_QWEN4_PROMPT_WHOLE=1` reproduces the corpus outputs).
- Decisive isolation: an engine that stores FP32 but holds E4M3-rounded values (`lv05dbgrnd`) matches FP8 outputs on 18/18 lost+gained tasks and its scores equal FP8's
  float for float in 10,920/10,920 layer-rows (max diff 0.0); FP32 vs FP8 scores are equal in none.
- BF16 reference (417 short chats) cannot score the L6 prompts. At 34,000 context one conversation (4,034 rows) differs: KLD FP32 0.084427 vs FP8 0.084457 (se 0.0041),
  top-1 3,745 vs 3,739 of 4,034, mean target logprob -0.2084 vs -0.2037. Null both ways. KLD is not compared across estimators.
- A fix would be key scaling (per-row or per-group scale, not unscaled E4M3). Not implemented: out of scope here, and a 4-bit variant is excluded.

## 2. Long-context test that separates FP32 from FP8
`tools/leviathan/lv05_ctxprobe.py` (selftest, run, analyze; jobs `tools/leviathan/jobs/job_lv05_ctx*.sh`). Each prompt has three target projects, each with four
near-name decoys carrying similar codes; exact-string grading per slot; one server per arm, same engine, same prompts, FP8 at the original selection budget. The harness
verdict requires the grader selftest, each arm's own server banner (`indexer-fp8` present only on the FP8 arm, `--indexer-fp8` only in its command line) and every slot graded.
| arm | slots | FP32 ok | FP8 ok | FP32-only | FP8-only | McNemar exact p |
|---|---|---|---|---|---|---|
| no reasoning | 1050 | 851 | 851 | 42 | 42 | null |
| reasoning low (6000-token budget) | 720 | 708 | 693 | 18 | 3 | 0.0015 (prompt level 17 vs 3, p = 0.0026) |
By context with reasoning: 32K 354 vs 349 of 360 (p = 0.125), 128K 267 vs 259 of 270 (p = 0.022), 258K 87 vs 85 of 90 (p = 0.63).
FP32 misses about 19 % of slots without reasoning, so the grader can fail. Use the reasoning arm to tell FP32 from FP8 (about 2 points of slots); without reasoning there is no difference.
Rerun after any indexer change: `lv05_mkjobs.py ctx --reasoning low --max-tokens 6000 --ctxs 32768:80:25500,131072:60:123500,262144:30:250000` plus `lv05_taskdiff.py`.
Jobs: `20261210-043852-lv05-ctxcal` succeeded/pass; `-044923-lv05-trace` succeeded/pass; `-044929-lv05-qref34k` succeeded/pass; `-045636-lv05-ctx` succeeded/pass;
`-045636-lv05-ctx-think` unsuccessful (harness defect: prompt + max_tokens over context; fixed with `--target`); `-051745-lv05-aux` succeeded/pass; `-061831-lv05-ctx2`
unsuccessful (harness defect: one seed over context; per-seed sizing); `-061849-lv05-ctx-think2`, `-063902-lv05-ctx3`, `-064733-lv05-ctx-think3` succeeded/pass.
Debug engines (not in any default attribute): `basalt-lv05-dbg` bin sha256 `322fefb496c73fe88cde1b6a5c84ae8ca8c579624af498517e002f6db97666d9`,
`basalt-lv05-dbgrnd` `da9b93f42bca84c127fea6942d45e80d055f0b6c6c3a4be71d536291c3275ea3`.

## 3. Basalt issue #2155 (sampled multi-slot batch: early EOS / wrong tokens)
Upstream: open, no root cause, no patch; a maintainer replay on official 0.7.2 saw nothing. Reporter: RTX 5060 Ti 16 GB, int8 or nvfp4 KV, 8 slots, 32K prompts, server-default sampling.
Reproducer: `tools/leviathan/lv05_sampled_batch.py` (+ `jobs/job_lv05_sampled.sh`). Eight distinct prompts, each with its own access code and tag, `--max-running 8`, server defaults
temp 1.0, top_p 0.95, top_k 20 (the server's own banner shows them). Phases: solo seeded x2 (reference and its repeatability), solo greedy, 12 rounds each of: 8-way seeded sampled batch,
mixed (even slots seeded sampled, odd slots greedy), 8-way unseeded sampled (the issue's arm D), plus a solo unseeded control. Flags: `mismatch` (batched reply differs from the solo seeded
or greedy reference), `early` (finish stop under 90 % of the reference tokens), `code` (own code not exact), `leak` (another slot's code or tag). The grader selftest flags each deliberately corrupted sample.
The server's own `[server] sN done ... tg= ... end=` lines must account for every request sent and agree with the API's stop count.
Engine `basalt-as06-f` (hash checked), native (spec 0) and DFlash2 depth 8, prompts about 4K (3,657 to 4,025 tokens, ctx 98,304) and about 32K (29,382 to 31,963, ctx 327,680), nvfp4 KV, prompt cache primed first:
| config | seeded batch | mixed | unseeded batch | unseeded early (batch vs solo) |
|---|---|---|---|---|
| dflash8 4K | 0/96 bad | 0/96 | 0/96 | 0/96 vs 0/96 |
| dflash8 32K | 0/96 | 0/96 | 0/96 | 0/96 vs 0/96 |
| spec0 4K | 0/96 | 0/96 | 0/96 | 0/96 vs 0/96 |
| spec0 32K | 0/96 | 0/96 | 0/96 | 0/96 vs 0/96 |
**Verdict: not reproduced on our engine.** 1,152 batched requests, no mismatch, no early stop, no wrong or leaked code; solo seeded replies repeat exactly; batched seeded replies equal
solo token for token, greedy slots beside sampled ones equal their solo greedy twins. Data: `tools/leviathan/data/lv05_sampled_batch.json`. No fix, so no `lv05samp` patch dir.
What differs from the reporter's setup and was not tested: the 16 GB 5060 Ti (VRAM-pressure paths), `--max-context 1048576`, int8 KV, `--vram-reserve-mib 256`, streaming responses (ours are non-streaming),
and the pack version (v2.1). Code path of the sampled batch window: `Verifier::sample_rows` (`src/models/qwen4exp/decode/verify/batch_execution.cpp`) draws Philox(seed, position) per row with its own slot's parameters,
which is why seeded batched output equals solo. A defect that depends on memory pressure or on the streaming path would not show here. Treat #2155 as an open risk for such configurations only.
Jobs: `20261210-075150-lv05-sampled-f` unsuccessful (harness defect: the server-line regex did not match the double space after `done`; fixed); `20261210-080303-lv05-sampled-f2` succeeded, verdict pass (harness ran,
corruption not reproduced).

## 4. Tool-call and allowed-tools fixes and their tests
Acquired in LV-00 (`LV00_UPSTREAM.md`), serve layer only, as basalt branch lv05 commits `d55d27e9` (#2148 head `2e5e25bbc398b0496d3f0e45322cf5c4ff2646e4`, Responses `allowed_tools` honored) and
`2d2ddaad` (#2149 head `3d66c42b023c7a1a4cc41fc8274e4f1ca34545ab`, a cut-off tool call marks the response incomplete). Patch dir `patches/overclock/lv05up`, flake attr `basalt-lv05-up`.
- Basalt tests (`serve/tests/test_responses.py`, 33 passed, 32 subtests): `test_max_output_tokens_ends_incomplete` (cut at max tokens), `test_eos_mid_tool_call_is_an_incomplete_response` (stop mid call, streaming and
  not), `test_bad_arguments_from_a_cut_off_call_do_not_refuse_the_conversation`, plus the allowed_tools cases added by #2148.
- FOXFIRE compat front: `tools/leviathan/test_compat_proxy_permissions.py` (stdlib unittest, 8 passed). `rewrite()` strips tools not in `allow_tools` (or without `x-readonly: true` under `ask_only`) and removes
  `foxfire_permissions` whatever the request's own `tool_choice` / `allowed_tools` says; a live test through `handle()` against a fake upstream shows the engine never receives a withheld tool; without the field
  tools and `tool_choice` pass unchanged; the file mode stays 644. No defect, so `compat_proxy.py` is unchanged: its enforcement is independent of the engine-side allowed-tools handling.
- Final engine `basalt-lv05-up`: `/nix/store/76wwzp89gfjx9j5gdyqwdsh2qnmv33rs-basalt-qwen4-lv05-up-0.7.2`, `bin/basalt` sha256 `0130c123b5270ef3aa5855a628ac54dc71974045339c193f2dda94115b5b17fb`;
  `basalt-lv05-up-tests` ctest 132/132 (`/nix/store/vyll5rziqlb3b4vr6lr04j3fvpl0h6s9-basalt-qwen4-lv05-up-tests-0.7.2`).
  Equivalence jobs vs arm F: `20261210-013851-lv00eq` succeeded/pass (10/10 greedy hashes equal) and `20261210-081848-lv05-final` succeeded/pass (the same 10 hashes
  equal again, plus `state_probe` under DFlash2 depth 8: isolation ok, retrieval ok, cancel ok on both engines; `reuse` is not ok on either engine, as in AS-06 arms A, Fbal and Fmax, and its warm/cold shas are equal between the engines).

## Summary of jobs
| job | state | verdict |
|---|---|---|
| 20261210-043852-lv05-ctxcal, -044923-lv05-trace, -044929-lv05-qref34k, -045636-lv05-ctx, -051745-lv05-aux, -061849-lv05-ctx-think2, -063902-lv05-ctx3, -064733-lv05-ctx-think3 | succeeded | pass |
| 20261210-045636-lv05-ctx-think, -061831-lv05-ctx2 | unsuccessful | harness defects, fixed, resubmitted |
| 20261210-075150-lv05-sampled-f | unsuccessful | harness defect, fixed, resubmitted |
| 20261210-080303-lv05-sampled-f2 | succeeded | pass (not reproduced) |
| 20261210-081848-lv05-final | succeeded | pass |
