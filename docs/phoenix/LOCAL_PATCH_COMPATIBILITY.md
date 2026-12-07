# PHOENIX FEAT-001: local patch audit, pack loadability and the UP07-R0D candidate

Tags: [V] verified (command output or source read in this step), [M] measured by a named source, [C] calculated here, [H] hypothesis, [U] unknown.
CPU only. Engine binaries were never run. Base: Basalt `a8c99e072946458da9744423202cb2d3795cefa9` (selection and ancestry: UPSTREAM_CORRECTNESS_AUDIT.md).

## 1. Method

1. `git -C work/upstream/basalt worktree add --detach /tmp/ph-base a8c99e07` (throwaway, outside the repo). Each patch in `patches/basalt/` (0001-0008, 0010-0019; there is no 0009) was run through `git apply --check` alone against the clean tree [V].
2. The wildfire2 chain (0004, 0012-0019) was applied in order at its own base `bd262913` as commits in a second throwaway worktree (`/tmp/ph-up`) and rebased onto `a8c99e07` with `git rebase --onto`; conflicts were resolved by reading the touched code. The rebased commits are the new patch files 0020-0023.
3. The four new files plus 0004 were re-applied in order on a clean `a8c99e07` tree with `git apply --check && git apply`: all five apply [V].
4. Existing patch files, series files and `nix/basalt.nix` defaults are unchanged. New files are 0020-0023 and `series.up07-r0d`.

`git apply --check` against the pristine base (each patch alone) [V]:

| Patch | Alone on a8c99e07 | Notes |
|---|---|---|
| 0001 | FAIL | `tools/convert/model_sections.py:712`, `test_convert.py:664` |
| 0002 | FAIL | `serve/handler.py:1468`, `serve/server.py:384`, `serve/service.py:161` |
| 0003 | ok | |
| 0004 | ok | |
| 0005 | ok | |
| 0006 | ok | |
| 0007 | FAIL | `prefill/routing.cpp:36` (1 of 2 hunks) |
| 0008 | ok | |
| 0010 | ok | |
| 0011 | FAIL | `decode/verify/record_layer.cpp:162` (1 of 3 hunks) |
| 0012-0019 | FAIL | chain; they are written against each other (0012 alone fails in `CMakeLists.txt`, `dflash2.hpp`, `dflash2.cpp`, 10 of 14 hunks) |

A clean apply is not a verdict: classification below reads the diff against the new source.

## 2. Classification (one per patch)

Categories: **Already incorporated upstream** (INC), **Still required unchanged** (UNCH), **Requires adaptation** (ADAPT), **Superseded by a better implementation** (SUPER), **Incompatible, requires investigation** (INCOMP).
"Carried" = in `patches/basalt/series.up07-r0d`.

| # | Patch | Class | Carried | Reason (from the diff) |
|---|---|---|---|---|
| 0001 | convert: read an F32 PLE scale (PR #1257) | **INC** | no | Upstream `tools/convert/model_sections.py` at a8c99e07 has `PleFp8` accept "BF16 or F32 `ngram_embedding.weight_scale`" (error text "not one BF16 or F32 value"), introduced by `de4fbc0df1f1a2e36be9c14385870226bad103d3` ("F32 n-gram scales", 2026-12-03), an ancestor of `bd262913` and `v0.7.0` [V]. PR #1257 itself is still **open**, head moved to `f7d1c1af14a4394c23c0685234e369fb80d76144` (updated 2026-12-06T17:00Z) [V]. R0/R0D are not reconverted, so nothing here is needed to load them. |
| 0002 | serve: authoritative Qwen4 encoder (opt-in `BASALT_QWEN4_ENCODER_DIR`) | **SUPER** [V, gate S0-6 closed, section 7] | no | Upstream now renders Qwen4 prompts as data segments with cuts and tokenizes segment by segment (`73a2bde7`, "tokenize Qwen4 prompts segment by segment, as the model's tokenizer does"; `617815d5` reads think/tool tags by token id), the same defect class 0002 closes (user text becoming control tokens). Python-only; touches `serve/handler.py`, `server.py`, `service.py`, all rewritten. The claim "token-identical to the checkpoint's `encoding_qwen4.py`" was not verified in FEAT-001; it is verified in section 7 (443 of 443 conversations identical, R0 and R0D) [V]. 0002 is dropped for the text path. |
| 0003 | opt-in native FP4 prefill threshold (`BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS`) | **UNCH** | no (own candidate) | Adds `fp4_policy.hpp`; its default `kFp4MinTokensDefault = 1024` equals upstream's constant `FP4_MIN_TOKENS = 1024` (`prefill/layout.hpp:62`) [V], so unset env keeps upstream dispatch. Applies cleanly. Not in the R0D series: an experiment knob, kept as a separate candidate as before. |
| 0004 | spectre counters report line | **UNCH** | **yes** | Applies cleanly, hunks in `load/decode.cpp` only [V]. |
| 0005 | GHOSTWIRE: skip the unused prefill D2H copy | **UNCH** | no (own A/B) | Applies cleanly; at a8c99e07 `prefill/routing.cpp:77` still calls `cpu_download()` before `cpu_select()` (line 112), so upstream did not absorb it [V]. Measured earlier: removes 4.8 GiB of D2H, about 2% of prefill (`docs/GHOSTWIRE.md`, `OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 5) [M, our measurement on the previous engine]. It changes execution order without a flag, so it needs its own A/B on the new prefill path. |
| 0006 | KV component report (log only) | **ADAPT** | no | Applies textually, but it itemizes `idx_pooled = pooled_rows * idx_dim * 4` as a separate listed term (`layer.cpp` hunk). `c4beef52` moved pooled indexer keys into the session's K/V range, so the accounting no longer matches the layout. Needs re-derivation, not a rebase [V diff, H consequence]. |
| 0007 | routing occupancy (`BASALT_QWEN4_ROUTE_OCC`) | **ADAPT** | no | One of two hunks fails in `prefill/routing.cpp` (the surrounding code moved). Mechanical. |
| 0008 | expert e2e bench harness | **UNCH** | no | Applies cleanly; links engine kernel translation units, so it must be recompiled against the new kernels before use [U]. GPU harness, never run here. |
| 0010 | Four Over Six KV writer (opt-in `BASALT_QWEN4_KV_F6`) | **UNCH** | no | Applies cleanly to `kv_q4.cu`, `qsa_dec_fused*`. If PR #1494, #1445 or #1554 were adopted, this must be redone (they change the NVFP4 K/V paths): FEAT-002. |
| 0011 | `BASALT_QWEN4_DIAG_DISABLE=hc,mid` | **ADAPT** | no | Hunk in `record_layer.cpp` rejected; `8383c399` rewrote the hc read's tiling and `8d0062af` moved the MoE combine into the hc read, so what "disable hc" disables changed. Needs semantics re-checked, not only a rebase. |
| 0012 | DFlash 2 loaded-representation log + self-check | **ADAPT** (done: **0020**) | yes, as 0020 | `--dflash2-weights` is removed in 0.7.0 ("the pack stores the drafter rounded ... an old BF16 DFlash 2 section is still read as it is stored", `docs/changelog/0.7.0.md`) [V]; the loader now types each tensor from the pack. 0020 keeps the line format and golden test, sets `requested=stored`, counts tensors by their stored type (BF16, Q8_0, NVFP4_PLANES), and refuses a report whose counts or formats disagree. The consumer `tools/wildfire/dflash2_repr_check.py` compares `requested` with the cell's wanted precision and needs a `stored` rule (not changed in this step) [V]. |
| 0013 | proposal log (`BASALT_QWEN4_PROPOSAL_LOG`) | **ADAPT** (done: **0021**) | yes, as 0021 | Same hunks, re-based on 0020; `decode.cpp`, `qfn_run.cpp`, `session_engine.cpp` merged without a content change [V]. |
| 0014 | DFlash 2 feature/stage dump | **INCOMP** | no | The dump taps intermediate buffers of the drafter (`bh_`, separate `dyn_conv2`, `add_scaled`, FP32 `act_` pack). Upstream fused these (`dyn_conv2_bf16`, `dyn_conv2_add`, BF16 `act_`, `swiglu_bf16`, early-commit `df_taps_event`); the stage names no longer exist. Four rebase conflicts in `dflash2.cpp` `draft()`. Re-instrumenting means new stage points in fused kernels, and a dump that perturbs capture; requires design, not merge. |
| 0015 | scheduler events (`BASALT_QWEN4_SCHED_EVENTS`) | **ADAPT** (done: **0022**) | yes, as 0022 | Six files conflicted: `batch_execution.cpp` (graph room is now `room_for()`, `sample_rows` gained a `sync` argument), `execution.cpp`, `capture.cpp`, `serve/batch.cpp`, `qfn_solo.cpp` (solo window now has a taps hook and an early DFlash 2 commit), `batch_round.cpp`. The serial-measured narrowing that `round_scheduled` reported was removed upstream; `round_scheduled` is now never called, so `n_round_sched` equals `n_round_active` in the events [V]. |
| 0016 | DFlash 2 reasons log + batched proposal log | **INCOMP** | no | Logs the inputs of the draft-keep rule (`draft_keep(chance, T, th())`, `limit`, `own_limit`, `bpolicy`). Upstream replaced the rule (`DraftCumAdapt::keep`, `DraftRuleAdapt::window`) and `slot_window_begin`, and `ctx_rows_` by `has_rings`/`rings_for`. The record would describe a rule that no longer exists. |
| 0017 | expert routing counters (category `expert`, PERTURBING) | **ADAPT** (done: **0023**) | yes, as 0023 | Two include/CMake conflicts, resolved; the reasons-test hunk of 0016 dropped [V]. Still one counting kernel per MoE layer; still PERTURBING. |
| 0018 | dump capture state | **INCOMP** | no | Depends on 0014's `dflash2_dump.hpp`. |
| 0019 | proposal identities (`BASALT_QWEN4_PROPOSAL_IDS`) | **INCOMP** | no | Depends on 0016's batched proposal log; `batch_round.cpp` and `decode_loop.hpp` conflict. Re-design after 0016. |

Counts: INC 1 (0001), SUPER 1 (0002), UNCH 5 (0003, 0004, 0005, 0008, 0010), ADAPT 7 (0012, 0013, 0015, 0017 done as 0020-0023; 0006, 0007, 0011 still open), INCOMP 4 (0014, 0016, 0018, 0019). Eighteen patches, one class each: 1 + 1 + 5 + 7 + 4 = 18.

What the UP07-R0D series therefore loses against `series.upstream-wildfire2` (UPGL + 0019): the DFlash 2 stage dump (0014/0018), the reasons log (0016) and proposal identities (0019). Anything that needs them (WILDFIRE II identity-level attribution, FLIGHTCHECK dump cells) cannot run on UP07 until those are re-designed. They are listed as FEAT-003 qualification gaps.

`patches/basalt/series.up07-r0d`:

```
0004-qwen4exp-spectre-counters.patch
0020-qwen4exp-dflash2-loaded-representation-up07.patch
0021-qwen4exp-proposal-log-up07.patch
0022-qwen4exp-scheduler-events-up07.patch
0023-qwen4exp-expert-routing-counters-up07.patch
```

## 3. Can the new engine load R0 and R0D without conversion?

**Source-derived answer: yes, no conversion needed [V for each check below, H that it runs correctly: no GPU run].** What was compared (pack side from the 64 KiB headers and `meta` of both files; engine side from a8c99e07 sources):

| Requirement at a8c99e07 | Source | R0 / R0D |
|---|---|---|
| Container `BASALTMF`, version 2 | `core/model_format.hpp: kModelVersion = 2` | version 2, 14 / 15 sections [V] |
| `experts.layout` v6 (NVFP4 blobs ending in FP32 `{s_gate, s_up, s_down, 0}`) | `docs/basalt-file-changelog.md`, docs | header line `# experts v6 ... an NVFP4 blob ends in FP32 {s_gate, s_up, s_down, 0}`, 18,119,557,120 B [V] |
| `dense.index` v3 | `core/` readers | `# dense index v3`, 901 tensors [V] |
| Geometry in `meta.gguf_kv` is one of the built shapes (`kFlash`, `kMoe`, `kA3b`) | `models/qwen4exp/shape.hpp`, `meta.hpp: geometry_from_meta` | embd 2048, heads 16, GDN value heads 32, indexer 128, ff 512, hc rank 256 = `kA3b {2048,16,32,128,512,256}`; 256 experts, 8 used, 40 layers [V] |
| `hc8` section (required for a pack without `hc_fp8`) | `core/model_format.hpp`, `qfn_run.cpp: if (!hc_fp8) hc8_read` | present, 377,236,736 B [V] |
| Old form runs: each tensor read in the form the pack holds (Q6_K/Q8_0 dense, 8-bit or BF16 hc, GGUF head) | `b6b153f7`, `04da0db0`, `docs/models/qwen4-35b-a3b.md` ("A pack without `hc_fp8`, `head_i8` or `dense_i8` runs too ... chosen once at load"), changelog "The older pack still runs" | R0 has no `dense_i8`/`hc_fp8`/`head_i8`; `meta.tensors` has Q6_K 250, Q8_0 3, BF16 404, F32 244, F16 1 [V] |
| `mtp/dense`, `mtp/dense.index`, `mtp/experts`; `mtp/draft_vocab` optional | `decode/mtp/head.cpp:46`: `if (!draft_vocab_.empty() && draft_vocab_.exists())`; `mtp.hpp: draft_vocab ... (optional)` | all three present, no draft_vocab [V] |
| DFlash 2 section with `meta.dflash2` fields: layers, block, mask_token_id, window, heads, kv_heads, head_dim 128, ff, conv_group, rank, top_k, rope_theta, eps, causal, target_layers, tensor table | `decode/dflash2.cpp: Dflash2Config::from_meta` | all present (5 layers, block 8, mask 248077, target_layers [19,23,27,31,35], window 2048, rank 256, top_k 16); tensors typed by default BF16 ("the record names none") [V] |
| DFlash 2 head without a draft vocabulary | `dflash2.cpp draft()`: `topk_scr_ != nullptr` path (int8 head) else `native_quantize_q8_1 + head_logits + row_logprobs` | R0D has no `head_i8`, so the drafter scores the target head through the full-logits path [V source]. Slower than the int8 top-k path; magnitude [U]. |

Differences that are not load failures but change behavior against the prior engine (all [V] by source or doc unless marked):

1. **DFlash 2 weights are BF16 as stored.** The prior UP engine defaulted `--dflash2-weights` to nvfp4, i.e. rounded at load; the BF16 diagnostic (677-863.5 tok/s) was the explicit `bf16` request. On a8c99e07, R0D's drafter is always BF16 and the flag does not exist. A rounded drafter needs a different pack section (Q8_0 / NVFP4_PLANES), see section 4.
2. **No `dense_i8` / `head_i8` / `hc_fp8`**: prompt and verify paths read native Q6_K/Q8_0 blocks and BF16 hc matrices, so the new fast int8 paths (int8 prompt GEMMs, `dense_sk`, FP8 hc read, int8 head top-k) are off for R0/R0D. The maintainer states the new pack is "closer to BF16 (KLD 0.072 against 0.089)" and "faster" [M, maintainer, changelog and #1646]. Performance on R0D is therefore not predicted by upstream's published numbers [H].
3. **hc_bf16 path = the 97c10413 bug's pack class** (UPSTREAM_CORRECTNESS_AUDIT.md 4.2); fixed in the baseline.
4. **No `tokenizer/chat_template.jinja` section** in R0/R0D and a 530-byte `tokenizer.json`. Closed in section 7: the server picks the `Qwen4` dialect from the pack's pre-tokenizer (`qwen4`), `Qwen4.template()` ignores the Jinja source, and the prompt ids equal the reference's for both packs [V, `results/phoenix/s0-6/`].
5. `vision` is null in both packs (`--no-vision`); the engine start flag `--vision dynamic` is irrelevant [V]. Qwen4 tool calls and long-context retrieval use text only.
6. `--max-running` replaces `--batch/--slots/parallel` (module and wrappers need an audit).

### 3.1 If a conversion is ever required: tensor-level equivalence procedure (preserves R0/R0D)

Not required for loading (above). Needed only for a derived pack (for example, a Q8_0 DFlash 2 section, or `dense_i8`/`hc_fp8`/`head_i8` sections to turn on the new fast paths). Rules: the original packs are never opened for write; a derived pack is a new file; the claim "same model" is made per tensor class, never for the file.

1. Hash the original sections: the header lists a SHA-256 per section (`SectionEntry.sha256`); record them (the table is in the file's first 64 KiB, readable without touching the sections). Section hashes of R0: `experts` 36bf0e63e417..., `gguf` 2dc7b7904463..., `dense` 6210f922c295..., `hc8` 1f8ea29e85ec..., `dflash2` (R0D) 50dd263ecee4... (prefixes, from the headers) [V].
2. Build with `convert.py --splice ORIGINAL --out NEW` so every unchanged section is copied byte for byte (upstream documents splicing for exactly this: "every other section is copied byte for byte"). Check: each unchanged section's SHA-256 in NEW equals ORIGINAL's. Expected unchanged: `experts`, `experts.layout`, `gguf` (including the n-gram table and token embedding), `dense`, `dense.index`, `mtp/*`, `tokenizer/*`.
3. For each section the conversion changes (new sections `dense_i8`, `hc_fp8`, `head_i8`, or a re-typed `dflash2`), prove derivation from the original tensor: recompute the new tensor from the original's stored tensor with an independent reference (NumPy, as `tools/wildfire/dflash2_repr_check.py` and `tools/recon/precision_policy.py` do) and require bit equality of codes and scales; for a requantization record the per-tensor max and RMS error and the exact rounding rule. A tensor that is not bit-derived from the original is a **different model** and needs its own qualification (KLD against the BF16 reference, top-1, needle suite).
4. Preserve provenance: `meta.checkpoint.experts.repack` ("codes and scales unchanged, nibbles moved into 64-value blocks") must stay true for the routed experts; the RadixArk expert codes/scales are not recalibrated (the upstream pack calibrates experts with GPTQ-style statistics and is therefore a different model; see UPSTREAM_DISCOVERY.md, `jesdga/Qwen4-35B-A3B-Basalt`).
5. Gate: only after steps 2 to 4 may a CPU-side loader check (`tools/wildfire/dflash2_repr_check.py`-class tools) call NEW "R0 plus derived sections".

## 4. Candidate UP07-R0D (compile only)

- `flake.nix`: new `upstreamSrc07` = `builtins.fetchTree` github `jesdga95/basalt` rev `a8c99e072946458da9744423202cb2d3795cefa9`, `narHash = sha256-um9H1mL46Pj+pjZUmuxo+wwX+FZ0noPxUZJALoz1Nv4=` (from `nix flake prefetch`) [V]. New outputs `basalt-up07-r0d`, `basalt-up07-r0d-cuda135`, `basalt-up07-r0d-cpu-tests`, all through the existing `mk` helper with `jobs = null` (builder cores).
- `nix/basalt.nix`: one optional argument `version ? "0.6.2"`, `inherit version;`. The UP07 outputs pass `version = "0.7.0"` (the upstream `project(basalt VERSION 0.7.0 ...)` at the pinned rev [V]).
- Unchanged derivations: `nix eval .#packages.x86_64-linux.<o>.drvPath` for `basalt`, `basalt-upstream-assimilation`, `basalt-upstream-cuda135`, `basalt-upstream-wildfire2`, `basalt-upstream-wildfire2-cpu-tests`, `basalt-upstream-gridlock` is identical before and after the edit [V] (recorded in the commit message). `basalt-upstream-assimilation`'s drv equals the one in `pins/upstream.lock` (`yjnji443...`) [V].
- Build results: section 5.

## 5. Compile results on gremlin-1

Built on gremlin-1 (x86_64-linux, 22 cores, `nix build .#<output> --no-link --print-out-paths -L`, source synced to `~/foxfire-phoenix`, the CUDA 13.3 package set for the first two rows and CUDA 13.5 for the third); no engine binary was run, no GPU used. All three outputs exit 0 [V].

| Output | Exit | Store path | `bin/basalt` SHA-256 |
|---|---|---|---|
| `basalt-up07-r0d` | 0 | `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` (drv `lbvaxwpghgd212hlfw8pmas4viiy2a4p`) | `286945e044724e9868a537b9a112d70055af922d057ca54212086d36ce799236` |
| `basalt-up07-r0d-cuda135` | 0 | `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0` (drv `zq6361fp8rb5jgpi16pf6zk39qgy12pd`) | `845175a0dc4127565301f1865fac479dd0a4c9f099f33738ef7e3b7a851b392b` |
| `basalt-up07-r0d-cpu-tests` | 0 (third attempt) | `/nix/store/s8rsp8md5dps99fzbsbgw9snxbgsbb7f-basalt-qwen4-up07-r0d-cpu-tests-0.7.0` (drv `fxxidyi9zcg3dn2d7k95cyfyqz2fiv89`) | `b968f9fa114aadf14b993541565df7dc92d4bb01281acaf48a3a332862044fe9` (test build, not a candidate engine) |

Test-build history, kept because the first two attempts show what the new upstream tree needs [V, build logs on gremlin-1]:

1. Attempt 1 (20:42Z to 20:55Z): exit 1. 113 tests, 112 passed, `pdl_order` "Not Run" (`Unable to find executable: python3`). The upstream `pdl_order` test (new at this baseline: `CMakeLists.txt` line 761, `tools/check_pdl_order.py`) runs `python3` and `${CUDAToolkit_BIN_DIR}/cuobjdump`; the nix sandbox has neither next to nvcc.
2. Attempt 2 (20:57Z to 21:13Z): `nix/basalt.nix` gained optional arguments (`extraNativeBuildInputs`, `ctestExclude`, `pdlOrderCuobjdump`; defaults leave every existing derivation byte-identical) and the output passes python3, `cuda_cuobjdump` and the exclusion. 117/117 ctest passed; the replacement audit step failed: `no function with a load before ACQBULK in 84 file(s): is cuobjdump working?` (cuobjdump -sass needs `nvdisasm` on PATH).
3. Attempt 3 was interrupted by a reboot of gremlin-1 (uptime 8 min at 21:42Z), then re-run (21:46Z to 22:00Z): `nvdisasm` added to the inputs; **117/117 ctest passed** (`ctest -L cpu`, excluding `platform_cpu_test`, `model_layering` as for every other cpu-tests output, and `pdl_order`, which ran as the replacement) and `check_pdl_order: 335 PDL functions with loads before the wait, every one audited`.
   The 117 include `qwen4exp_dflash2_report_test` (patch 0020), `qwen4exp_sched_events_test` (0022) and `qwen4exp_expert_stats_test` (0023). Attempt 1 ran 113 tests; with python3 on PATH five more upstream tests exist (`community_row_fix_test`, `gap_warnings_flag_test`, `platform_exec_interrupt_test`, `protocol_test`, `trace_ring_flag_test`, which CMake adds only when python3 is found) and `pdl_order` is excluded, hence 117 [V, test lists of the two logs diffed].

SASS (static, `cuobjdump -lelf` and `-sass -arch sm_120a`, cuobjdump 13.3.73 with nvdisasm 13.3.73; never executed the binary) [V]:
- Both engines: 116 cubins, 106 `sm_120` and 10 `sm_120a` ELFs (identical for CUDA 13.3 and 13.5 builds).
- Both engines: 704 occurrences of `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` in the `sm_120a` SASS, the block-scaled E2M1 tensor-core instruction the FP4 expert kernels use. OMMA E2M1 is retained.

What this does not show: that anything works at run time. The engines were never started; R0/R0D were never loaded.

## 6. Tooling inputs against the new engine's output

`tools/wildfire/throughput_accounting.py` parses the server's `[server] sN done pp=P/Cc ... tg=N R t/s ... ttft=Ts end=E` and `[server] live | ... | total T t/s` lines (regexes `SERVER_DONE_RE`, `LIVE_RE`). Those lines are written by `serve/service.py` (Python). `git diff bd262913 a8c99e07 -- serve/service.py` contains no change to a `[server]`/`done`/`live`/`ttft=`/`acc=`/`dl=` line, and the test fixtures in `serve/tests/test_server.py` (the format's golden strings) are byte-identical in both [V]. **Format unchanged; no adaptation needed.** The scheduler-event reader (`sched_rate`) reads patch 0015's own JSON lines; 0022 keeps the format, except that `n_round_sched` can no longer be smaller than `n_round_active` [V].
`dflash2_repr_check.py` needs a rule for `requested=stored` (section 2, 0012 row).
## 7. Gate S0-6 closed: patch 0002 token identity (CPU only)
Tags as above. Evidence and the runnable procedure: `results/phoenix/s0-6/README.md`; script `tools/phoenix/qwen4_token_identity.py`.
- Reference: the checkpoint's `encoding_qwen4.py` (sha256 `87779bb0...927fd32`) with the checkpoint's `tiktoken.model`, each segment tokenized on its own as `tokenization_qwen4.py` does (`allowed_special="all"` for protocol text, `disallowed_special=()` for data). Baseline: `serve/` at `a8c99e07` (`openai_to_messages`, `Service.render_text`, `PromptText(...).ids()` with cuts) over the pack's own tokenizer tables.
- 443 conversations (43 upstream golden cases, 400 generated with control-tag text, trailing spaces and newlines, text parts, tool calls and results, effort and thinking switches): **443 of 443 identical, 95,508 tokens**, for R0D and for R0 [V]. Negative control (joined-string tokenization): 37 of 443 differ [V]. This is the 200-conversation bar of `docs/QUALIFICATION_PLAN.md` gate Q1, met twice over.
- The upstream golden file regenerates byte-identically from the local checkpoint's encoder, and upstream's serve tests pass at `a8c99e07` (51 passed, 4 skipped; the 4 skipped pass when `BASALT_QWEN4_TEMPLATE` is the checkpoint's compat template) [V].
- C++ tokenizer against the Python reference over R0D's own tables: 1,113 cases, 0 mismatches (host clang++ build of the same sources) [V].
- Not covered [U]: the engine's `cut=` plumbing end to end, image/video segments, the CUDA-build engine itself. These need no GPU for the first two, but the plumbing is exercised only by a started server (stage 1).
- Decision: **0002 stays out of `series.up07-r0d`**; nothing to port. No source of this classification is still [H].
## 8. The four patches not carried (0014, 0016, 0018, 0019): decision per patch
Evidence: `results/phoenix/patch-carry/evidence.txt` (throwaway worktrees at `a8c99e07` with `series.up07-r0d` applied; `git apply --reject`; identifier counts with `git grep -w`). Nothing was built: no patch was adapted, so there is nothing to compile. A compile-only check applies to a port, and the decision below is not to port.
| Patch | What it records | Evidence at a8c99e07 | Decision |
|---|---|---|---|
| 0014 DFlash 2 feature/stage dump | taps and per-stage drafter intermediates, for an offline replay (`tools/wildfire/dflash2_oracle.py` stage list) | 10 of 14 hunks reject. The buffers it copies are gone: `bh_` 10 to 0 and `add_scaled` 2 to 0 occurrences; the fused forms `dyn_conv2_bf16`/`dyn_conv2_add` (4 each), `swiglu_bf16`, `df_taps_event` (6) replace them [V] | **Do not carry.** A port is a new instrumentation design inside fused kernels (the taps now happen on an early-commit event). The stage list the oracle replays no longer exists, so a mechanical rebase would produce a dump nothing can read [V]. |
| 0018 dump capture state | status per call so the dump can run in a captured serve run | needs `dflash2_dump.hpp`, which only 0014 creates [V] | **Do not carry**, follows 0014. |
| 0016 reasons log + batched proposal log | inputs of the old draft-keep decision (`draft_keep(chance, T, th())`, `limit`, `own_limit`, `bpolicy`) and a proposal line for batch rounds | 8 of 21 hunks reject; `draft_keep` 6 to 2, `DraftRuleAdapt` 0 to 3 [V]. `batch_round.cpp` has 18 commits (+231 -87) since the patch's base. The reasons half logs a rule that was replaced (per-drafter bin tables, `DraftCumAdapt::keep`), so it would describe behaviour that no longer exists [V] | **Do not carry.** The batch-round proposal line is the part worth keeping. It needs a design against the new round structure (all slots draft before they read; two full windows at 64 slots), which is new work without a PHOENIX consumer (below). |
| 0019 proposal identities | request/sequence/pass/iteration identities, kept/emitted/ends/entry/fallback per window | 5 of 16 hunks reject, in files rewritten since (`batch_round.cpp`, `decode_loop.hpp`); it extends 0016's batched line, which is not carried [V] | **Do not carry**, follows 0016. |
Why not port anyway: (1) no PHOENIX gate consumes any of the four (`PHOENIX_QUALIFICATION_PLAN.md` has no step that reads a dump, a reasons log or proposal identities) [V]. (2) A port written now could be checked only by compiling it and by a unit test of the log format. Whether it records the right moment of the new batch round and the early-commit taps needs a GPU run, which is out of scope, so a carried patch would claim more than it can show [H]. (3) The old attribution results (WILDFIRE II) came from the previous engine, and their acceptance figures are not comparable after the draft-keep rule change (`DFLASH2_UPSTREAM_ANALYSIS.md`) [V].
What replaces them for stage 1: patch 0021 (proposal log, carried), patch 0022 (scheduler events), upstream `--reproducible` (`d65488a4`: both draft policies priced by prior costs alone, so two greedy replays take the same windows [V]), and `tools/batch_identity.py` and `tools/greedy_identity.py` for token identity [V, 0.7.1 changelog].
Revisit trigger: an approved experiment that needs per-window identities in batch rounds (for example a re-run of the WILDFIRE II attribution on UP07) or drafter numerical replay. Minimum scope then: a new patch 0024 (batch-round proposal line with identities, written against `batch_round.cpp` as it is then) and a stage tap design for the fused drafter. Compile-only check by the FEAT-001 method, with the extra series in a new output, after approval of any flake change.
The classification counts in section 2 do not change: INCOMP 4 stays INCOMP, now with a stated no-carry decision.

