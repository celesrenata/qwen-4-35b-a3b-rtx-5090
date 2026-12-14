# PHOENIX IGNITION FEAT-004: GRIDLOCK U7 preparation (mechanism, matrix, primary PR recommendation, compile-only candidate)
Tags: [V] verified by command output or source read in this step; [M] measured earlier (source named); [C] calculated; [H] hypothesis; [U] unknown.
CPU only. No engine was run, no GPU was used, nothing was pushed. Source facts are from `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9` read with `git show` / `git grep` in `work/upstream/basalt` (no checkout changed). Paths are relative to that tree; `Q4` = `src/models/qwen4exp`.
**This document describes a mechanism read from source. It is not proof of why 312 tok/s became 81 tok/s.** Every causal statement about that collapse stays [H] or [U] (see `GRIDLOCK_SOURCE_ANALYSIS.md` section 4).

## 1. `kv_has_batch_kernels`: where it is set, what is eligible, what happens when it is false [V]
`kv_has_batch_kernels` is defined once and called twice in production code.

| Item | Location | Fact |
|---|---|---|
| Definition | `Q4/cli/kv_batch.hpp:10-12` | `return kv == "int8" \|\| kv == "k8v5" \|\| (kv == "fp16" && kv_resident == 0);` A pure function of the `--kv` string and `--kv-resident`. |
| Eligible (true) | same line | `int8` at any `kv_resident`; `k8v5` at any `kv_resident`; `fp16` only when `kv_resident == 0` (whole cache resident). |
| Not eligible (false) | same line; `tests/models/qwen4exp/cli/kv_batch_test.cpp:17,20` | `nvfp4`, `q4_0`, `k8v4` at any `kv_resident`; streamed `fp16` (`kv_resident != 0`). The test file asserts both. |
| Call 1: sets `turns` | `Q4/serve/verify.cpp:181` | `turns = o.batch > 0 && !cli::kv_has_batch_kernels(o.kv, (int) o.kv_resident);` The only place `turns` is assigned (member declared `Q4/serve/qfn_engine.hpp:504`). |
| `o.batch` is always at least 1 when serving | `Q4/flags.cpp:163` (`if (o.serve) o.batch = std::max(o.batch, 1);`); `Q4/load/sessions.cpp:299-306,376-385` (`o.batch` becomes 0 only if serving is off or no slot session fits; otherwise it becomes the fitted slot count) | So `turns` is true for every served `--kv nvfp4` start, including `--max-running 1` [V source]. With one running slot the solo window is the same path a lone slot always takes; what differs at one slot is only the absence of other slots to switch to [H]. |
| Call 2: elastic-KV tail | `Q4/load/cache_size.cpp:329-332` | `windows = !bslot_ss.empty() && kv_has_batch_kernels(...)`; `kv_tail_bytes(..., windows ? kGraphHeadroom : 0, ...)`. A false predicate reserves no window-graph headroom in the elastic KV tail. |
| Comment that states the intent | `Q4/cli/kv_batch.hpp:7-9`; `Q4/flags.cpp:161-163`; `Q4/serve/verify.cpp:180` | "The other formats (rotated 4-bit, K8V4) have no segment attention kernels: their slots take turns on the verifier's solo windows." |

### Fallback path when the predicate is false (`turns == true`) [V]
| Step | Location | Effect |
|---|---|---|
| Admission: no batch slot sessions | `Q4/serve/verify.cpp:182-193` | `init_slots` runs only `if (o.batch > 0 && !turns)`. The verifier never receives batch slot sessions. |
| Row cap | `Q4/serve/qfn_session.cpp:61-63` | `batch_rows()` returns 0 when `turns`: no window carries more than one slot's rows. |
| Solo entry always allowed | `Q4/serve/qfn_solo.cpp:17` | `solo_enter` refuses when `(slots_running_ > 1 \|\| read_others_) && !turns`; with `turns` that clause is false, so it enters for every slot. |
| Every window is a solo window | `Q4/serve/qfn_session.cpp:100-102` | `solo_win_ = e_.solo() \|\| e_.solo_enter(b_, r.pos)`; if it cannot start and `turns`, the window returns the error "the slot's solo windows could not start (no room for their graphs?)". There is no batch-window branch for that slot. |
| Per-window slot switch | `Q4/serve/qfn_solo.cpp:19-48` | `commit_settle` and `wait_commit`, `solo_leave`, `make_view`, `bind_session`, and with MTP `mtp.use_store(b)` (`:45`). A slot without a solo graph set creates one: `kSoloSets = 4`, `kSoloGraphBytes = 48 MiB` (`:30-31`), by `graph_room` (`Q4/serve/kv.cpp:439`). With elastic KV (`kv_floor > 0`) `graph_room` can shrink the expert cache; failure logs `slot %d's solo windows: %s` (`:41`). |
| Per-slot logit bias rebinding | `Q4/serve/qfn_session.hpp:42`, `qfn_session.cpp:328`, `qfn_solo.cpp:113` | `slot_logit_bias()` is `e_.turns`; the bias is rebound when the window's slot changes. |
| Warm-up skipped | `Q4/serve/qfn_serve.cpp:77,99,135` | batch-graph and warmed-prompt-path warm-up return at once when `turns`. |
| No headroom | `Q4/serve/qfn_engine.hpp:503` | `pool_headroom()` is 0 when `turns`. |
Reading: under `turns` each slot's decode window runs alone, in turn. Whether this serialization is what cost 312 -> 81 tok/s at two sessions on `--kv nvfp4 --max-context 16384` is [H]: the contributor's own turns cost on another card was 39-43% at 2 to 4 slots, smaller than our 74% [C, `NVFP4_BATCHING_PR_COMPARISON.md` section 5]. The baseline prints no line when `turns` is true, so a past NVFP4 run's path is inferred, not logged [V source, H for the past run]. The U7 matrix (`tools/phoenix/gen_gridlock_u7_cells.py`) is the discriminating experiment: it varies KV at fixed context, context at fixed KV, and 1 vs 2 sessions.

## 2. The U7 matrix (CPU generated, nothing run)
`tools/phoenix/gen_gridlock_u7_cells.py` writes `results/phoenix/ignition/gridlock-u7-cells.json` (deterministic, carries `plan_sha256`). Tests: `tests/phoenix/test_gen_gridlock_u7_cells.py`.
- 12 cells: KV {fp16, int8, nvfp4} x `--max-context` {8192, 16384} x sessions {1, 2} (3 x 2 x 2) [C]; speculation off (`--spec 0`, no drafter), `--prefill 256`, `--vram-reserve-mib 1024`, engine U7 (`FOXFIRE_ENGINE_BIN`).
- Workload: the `agent_load.py` `conc` pattern of `gen_gridlock_cells_h.py` (sequence i sends decode prompt i, 512-token budget at every level, seed 20260101). `--max-running 6` and the repeat count are constant, so a 1-session and a 2-session cell differ only in `--levels`.
- 24 single-factor pairs (12 differ in KV, 6 in context, 6 in sessions), listed in the file; every comparison in the analysis should be one of those pairs.
- Accounting: `throughput_accounting.py` basis `server_decode_interval`, analyzed with `gridlock_accounting.py`; decode-overlap gate 0.80 for 2-session bursts.
- Each cell records configured context (the `--max-context` flag) and requires occupied context (`prompt_tokens + completion_tokens` per request), reported as a ratio, never one in place of the other.
- Engine facts per cell (observe-only, from `server.stdout`): the `turns` fact (derived from the selector, no baseline log line), `slot N's solo windows` warnings, expert-cache shrink lines, residency lines, pool lines. The patch 0022 scheduler events (`BASALT_QWEN4_SCHED_EVENTS`) are a separate, labelled follow-up cell, only if a 2-session cell collapses (`PHOENIX_QUALIFICATION_PLAN.md` section 6 step 2); they are not enabled in throughput cells.
- FLIGHTCHECK A3: `read_a3_results()` reads the directory in env `FLIGHTCHECK_A3_RESULTS` read-only (file hashes and parsed JSON). Unset, missing or empty reports `not yet available`. It never writes there (tested).

## 3. Pull request heads re-fetched, applicability to `a8c99e07` plus `series.up07-r0d` [V]
Fetched `refs/pull/N/head` into `work/upstream/basalt` as `refs/remotes/pr/N` and `gh api repos/jesdga95/basalt/pulls/N` (read-only). Heads are unchanged since FEAT-002; all three are open and unmerged. `origin/main` is now `f60662b97e9365a857f99f57305cd41f6d209505` (not adopted; the baseline is unchanged).

| PR | head SHA | state / `mergeable_state` (gh, now) | merge over baseline | code-only net patch |
|---|---|---|---|---|
| #1494 | `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9` | open / unknown (was dirty) | one conflict, `docs/precision/qwen4-35b-a3b.md`; code merges | 23 files, 1,965 lines; applies |
| #1445 | `bb0270b3072124695c035294e596919919582046` | open / unknown (was clean) | clean | 11 files, 441 lines (one new test file); applies |
| #1554 | `12188917f1fd661dd59e5cf9653580fc773e1998` | open / unknown (was unstable) | clean | 12 files, 710 lines (one new file); applies |
Method: throwaway worktree `/tmp/ph-f4` (detached at `a8c99e07`, removed afterwards); `git merge --no-commit` of the head, net diff of the merge result excluding `docs/`. For each PR, `0004`, `0020`, `0021`, `0022`, `0023` apply on top of the PR patch **and** the PR patch applies on top of those five, in both orders. Whole-diff `git apply` against the baseline fails for #1494 (docs hunk) and #1445 (context drift in `qsa_dec_fused_body.inc`), as in FEAT-002; the merge result is the reliable indicator. Patch 0010 is not in `series.up07-r0d`; FEAT-002 found it fails on #1494.

## 4. Primary implementation: recommendation (OPEN OWNER DECISION)
**Recommendation: #1445 as the single primary implementation.** This is a recommendation. The owner has not decided; the field is open.

Why, on the three criteria [source-derived unless marked]:
1. Correctness scope. #1445 changes only the batch-window path. It does not touch the solo or MTP decode path that produced our 312.7 and 474.7 tok/s single-agent references, so a 1-session cell stays a control for the baseline and a change in it would signal a defect. #1554 rewrites the solo and MTP merge (`qsa_dec_attn` rotate-out and gate), which changes those references and would confound attribution. #1494 adds a new NVFP4 prompt-attention library and an exact-format admission rule; its prefill change is a second independent claim.
2. Maintainability. Smallest diff of the three (+276/-16 lines in the PR text; 441-line patch with context). It reuses the loaders the solo path uses (`attn_chunk_kernel<4,true>` and `<2,true>`) in a new launcher instead of a new kernel mode. The upstream reviewer (giveen) wrote the kernel side is right and asked for an end-to-end profile, which was supplied (FEAT-002) [contributor / maintainer text, not reproduced by us].
3. Compatibility with our series. Patches `0004`, `0020`-`0023` apply in both orders (section 3). It adds no pack, `hc_*` or tensor-type dependence (FEAT-002 section 4), so R0 and R0D are unaffected by the source.
Costs and open items [U]: it admits resident NVFP4 and Q4_0 only (not streamed NVFP4); mixed-format window refusal is not present (that is #1494); its throughput evidence comes from a laptop 5070 Ti with streamed experts, not from our card. Its conflicts with #1494 and #1554 mean at most one can be used. Alternative if the owner prefers fewer moving parts in the merge: #1554 (applies as-is, fuses the inverse Hadamard) at the price of a changed solo path; #1494 is the choice only if NVFP4 prefill is wanted in the same variant, which would break one-change-per-variant. No overlapping implementations are merged here.

## 5. Compile-only candidate G1
Dependencies of #1445 apply cleanly (section 3), so the candidate was built, not skipped.
- `patches/basalt/0030-qwen4exp-nvfp4-batch-windows-pr1445.patch`: net code diff of the clean merge of #1445 head `bb0270b3...` over `a8c99e07` (docs excluded).
- `patches/basalt/series.up07-r0d-g1`: `series.up07-r0d` plus `0030`. `series.up07-r0d` is unchanged.
- `flake.nix`: new outputs `basalt-up07-r0d-g1` and `basalt-up07-r0d-g1-cpu-tests` only (CUDA 13.3, same extra inputs and `ctestExclude` as `basalt-up07-r0d-cpu-tests`). Existing outputs, `mk` defaults and `upstreamSrc07` are unchanged.
- Existing drvPaths before and after (`nix eval --raw .#packages.x86_64-linux.<o>.drvPath`) are identical for six outputs: `results/phoenix/ignition/drv-unchanged.txt`.
- Build result: see `results/phoenix/ignition/gridlock-g1-build.txt` (builder gremlin-1; the binary was never run).
- The candidate is an engine variant for a later, separate, independently attributable GPU stage after the baseline passes Stage 1. Building it adopts nothing.
