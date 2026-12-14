# PHOENIX upstream delta report
Checkpoint fetched 2026-12-07 ~02:50 UTC from `https://github.com/jesdga95/basalt.git` and `gh api`. CPU only; no GPU, no nvcc build, no push, no flake or deployment change. Scratch work was in `/tmp/phx-delta/`.
Tags: **[V]** verified in git/file/API output; **[C]** derived from [V]; **[M]** maintainer (jesdga95) measurement; **[H]** hypothesis; **[U]** unknown. Contributor numbers are labelled "contributor-reported"; none was reproduced here and none is a runtime claim for our hardware.

## Decision summary
- IGNITION baseline is **not advanced**. Pin `a8c99e072946458da9744423202cb2d3795cefa9`; fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae` (ancestor of the pin) [V]. R0/R0D packs and Stage 1 qualification are untouched.
- Upstream `main` is `e3378be50be9982ff43147b547fc67a6b590e81b`; `v0.7.1` is `7f065b409ba365db6a44ad12d9b7e2fac203439d`, and the pin is its ancestor, 11 commits earlier [V].
- **#1554 is the primary UP07-BATCH candidate** (named UP07-BATCH-A). #1494's prompt-kernel piece is a later, separate candidate (UP07-BATCH-B). Never stack the two admission implementations.
- #1568 / `ed381d20abdf0fc5a2edab29a1495b9e787f38e5` is already in the pin. v0.7.1 has no mandatory correctness fix for us.

## 1. #1494 / #1554 coordination (Dec 7 UTC comment)
Partly true: a one-sided offer, not an agreed plan [V].
- Comment by poakes28 (#1494 author, association NONE), 2026-12-07T00:22:06Z, id 7467858644: https://github.com/jesdga95/basalt/pull/1494#issuecomment-7467858644.
- Overlap: both admit resident NVFP4 into batch windows (segment mode 6) and add the same `fwht256_regs` helper; 10 of #1554's 12 files are also in #1494.
- Unique to #1554: the merge rotates each head back and gates in the same pass; `q4_0` admitted. Unique to #1494: NVFP4 v3 prompt attention (pp16384 2,244 to 1,580 ms, contributor-reported), gated NVFP4 prompt kernel, docs rows.
- Plan stated: "Either order works for me." If #1554 lands first, #1494 rebases onto it and shrinks to the prompt kernel, its gate and docs. If #1494 lands first, #1554 shrinks to the in-merge tail plus `q4_0`.
- No agreement: vadimxpzl-gif (#1554 author) has not replied; no maintainer has commented on any of the three PRs. giveen (COLLABORATOR) only asked #1554 for KLD.
- Correction to FEAT-002: the two `fwht256.cuh` bodies are code-identical; only the header comment and a trailing newline differ [V].

## 2. #1554 quality evidence and candidate status
Contributor-reported (vadimxpzl-gif, outside contributor), not reproduced.
- Hardware RTX 5070 Ti 16 GB at 300 W; OS not stated [U].
- Method: pack `Qwen4-35B-A3B-NVFP4.basalt` (section form [U]); reference `qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors` from `jesdga/basalt-quality-v2`, sha256 `6ad492ae43420865c5fa0fb73b1fab16a71a2c285f7ed9028a2293cf3dee3957`; 417 conversations, 205,459 assistant rows, `--max-context 34000`, `--ple-io ram`; `basalt_score.py`, `score.py ref --role assistant --boot 2000`.
- NVFP4 pair, base `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2`: mean KLD 0.095177 ± 0.004973 (#1554) vs 0.095198 ± 0.004901 (base); paired delta **−0.000020 ± 0.000446**; top-1 92.596 vs 92.532 (paired +0.000633 ± 0.000446). q4_0 pair: KLD +0.000503 ± 0.000409. Posted 2026-12-06T19:43Z.
- `qsa_seg_parity` bitwise at S = 1, 2, 5, 8 in four regimes; `qsa_dec_attn_parity` bitwise. These compare the segment chain to per-slot kernels on random packed pools, not to the pin's solo NVFP4 path.
- Open: non-zero paired delta means the scored solo path is not bitwise vs base [C] (author attributes it to summation order). Whether scoring exercised the segmented batch path [U]; no `batch_identity.py` run [U]; no KLD on R0/R0D (`hc_bf16`, no `dense_i8`), RTX 5090 or DFlash2 [U].
- Reassessment: #1554 is primary. Diff is 12 files, +214/−82, no new library. The pin's copies of all 12 files are byte-identical to merge-base `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` (no drift) [V]. `git merge-tree` with the pin is clean (tree `c4088ca30d31b3629d63583bcebc430abb7dd237`) [V]; also clean on main e3378be50be9982ff43147b547fc67a6b590e81b (tree `69132397708ab6df8f10bab239b6da6a9e1175b2`) [V].
- #1494's unique parts are a later independent candidate (UP07-BATCH-B, below).
- Source-review risks: it changes the solo and MTP rotated merge (behind the 312.7 / 474.7 tok/s references), so re-check identity at 1 session [C]; merge shared memory grows 1 KiB in every mode; INT8/FP16/K8V5 bits unchanged by source reading; streamed (`kv_resident != 0`) NVFP4 untested [U]; no mixed-format check, moot with one `--kv` per server.

## 3. #1568 and `ed381d20abdf0fc5a2edab29a1495b9e787f38e5`
Resolved and already in the pin; nothing to take [V].
- Commit (Jesus Gulfo, 2026-12-06T01:54:19-05:00): one line in `src/program/serve/batch_round.cpp`; each slot taking the solo path writes its own window record.
- Ancestor of the pin, of `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`, of `v0.7.1` and of main. Absent from `bd2629131020bb88677af5a065a3d0046126d9ba` (UP) and `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` (CTRL).
- #1568 (author Phillis) closed 2026-12-06T12:38:31Z: with `--kv nvfp4` or `q4_0` and 2 slots, the second slot returned 0 tokens.
- Effect: batching is a performance candidate, not a correctness fix. Earlier NVFP4 multi-slot measurements on builds without it may have dropped later slots' tokens [H].

## 4. Basalt v0.7.1 vs the pin
No mandatory correctness fix; do not advance [V]. `git diff a8c99e072946458da9744423202cb2d3795cefa9 v0.7.1` has no change under `src/models/qwen4exp`, `src/kernels/cuda` or `src/program/serve/batch_round.cpp`.
- The 11 commits: serve slot-reuse fixes (`c1509cb384fb7ef7724458b50523a682805d94d3`, `960fd62cb1f3d878848e6bf1a4a28e1f5ff88a1a`); restore fix returning the mapped experts view, aimed at the Windows disk tier (`9ce39b0700a1b8ed03bb7869267a3ef6f6f13f4f`); AVX2 CPU kernel fix (`205dd87a88f2dacf99d92457f40a3a78cc9a759f`); deepseek41 (`e8e25b492e16b3122fb4d22c46378dd267ff628a`); serve test (`182f49b237c7127435d211741d746c224a8ce0d1`); community run JSON; changelog and version bump (`7f065b409ba365db6a44ad12d9b7e2fac203439d`).
- Named features already in the pin (`git log v0.7.0..pin`): DFlash2 PDL fusion `a18bf69c0ebb3ca0a828371f683116ab3f668b4d`, `7c8064f28fba7fc5495971da183da427b5231c35`, `09dd8fc3c7dcfaae616046fccee017c497162142`, `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`; wider INT8 projection kernels `40c4079b624c0bd80b9720c12a71e63d21abddf6`, `af6ccdb28d2363606b052211f510c2dff639cf36`, `16ef38b9444fc79e589a94ff1ea305ae9b721cda`; GDN verification `469f58d2e06ce9a0f6bec0433db1f6471e6e8aba`, `3d7434bc9be105aac6337905bbd6eada92c830a0`; per-slot backing `4524b6c0a194513671f9cc96578a31fecd0d076a`, `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` (first backing 106 to 78 MiB per changelog [M]); batch identity `40c4079b624c0bd80b9720c12a71e63d21abddf6`; drafter/graph fixes `c30aefe1ddb8fddad07b7cdb720722ce20cf4627`, `ac5a7ed47bbdf6b646087f279e1186202a3ca6c3`, `7ab3c53faea269150599b65124732cf8d519026c` (#1566).
- R0/R0D: INT8 "int8-row" kernels need `dense_i8`, which R0 lacks, so probably inactive [H]. Batch-identity statement in the changelog is a maintainer measurement [M] on the new-form pack, not R0/R0D.
- Post-v0.7.1 main kernel commits (2026-12-06): `7cce35abf88cefd600f3b6c4630f1d10cf36b2c0` (hc read per weight form), `b4c409f7e6b057f1412748f4104ef13c87436250` (`dense_tc_one` tile cap), `63efb94a8a1a181da798b51d2ffcbd67ebc14c96` (peer window kernel split). Messages say bitwise unchanged; none is a correctness fix. An advance would need our own SASS or parity evidence [U].

## 5. Issue #1680 (unused speculative verification rows)
Open, by poakes28 (NONE), 2026-12-06T22:31:34Z; fix PR #1681 head `a6a616f25faf884a3adc23c1ab346ec2490e2090`, open. https://github.com/jesdga95/basalt/issues/1680
- Contributor-reported on Flash-Next, RTX PRO 4500 32 GB, 200 W, main `e8e25b492e16b3122fb4d22c46378dd267ff628a`: 3 slots with an 8-row window leave 2 rows idle each round; handing them out gave +14% per slot; fair spreading at 5-6 slots made partial-draft rounds 14-24% slower than plain passes.
- Pin mechanism (`batch_round.cpp` `plan_windows`, lines 689-730): in the `full_draft_windows()` branch without `draft_cost_on()`, each slot gets `cap / total_act` rows rounded down (line 717); the `draft_cost_on()` branch uses `dcost.shares(...)`.
- `cache_size.cpp` (~line 145): `o.window_rows` gets the full `verify_window_rows` only when every expert fits beside it; otherwise it drops to `floor_rows = max(spec, min(batch, 64), 2)`.
- Applicability: with all experts resident the full window is normal, so this is not the dominant path [H]; it applies if memory forces the floor. Which branch R0D takes depends on `draft_cost_on()` [U: needs a run or log line].
- Adaptive controller: data is contributor-reported on another model and card. The controller must measure committed tokens per window and per-slot row shares, and must not assume rows are used.

## 6. Status of #1494, #1445, #1554
All open and unmerged; none of the heads is an ancestor of main; heads unchanged since `NVFP4_BATCHING_PR_COMPARISON.md` [V].
| PR | head | last update |
|---|---|---|
| #1494 | `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9` | 2026-12-07T00:22:06Z (the comment only) |
| #1445 | `bb0270b3072124695c035294e596919919582046` | 2026-12-06T14:37:20Z |
| #1554 | `12188917f1fd661dd59e5cf9653580fc773e1998` | 2026-12-06T19:43:41Z |
- CI is `pending` for #1554 and #1494 [U].
- Issue #1493 (batch identity on Qwen4-35B-A3B) still open. Maintainer jesdga95 (2026-12-06T13:03:17Z): `40c4079b624c0bd80b9720c12a71e63d21abddf6` fixed one source of together-vs-alone differences. Contributor poakes28 reran on `7e853f4c6dae8096d9bdd88f7826e3b06215c943` with every expert resident (10240 slots): fp16 and int8 IDENTICAL at 2/8/16/64 slots (contributor-reported). Identity depends on all experts resident, which matches our configuration [C].

## Candidate UP07-BATCH-A
**Built, compile-only, CUDA 13.3 reference toolchain (nvcc 13.3.73), on gremlin-1. Nothing was run on a GPU. No runtime, quality or throughput claim is made; PR numbers quoted elsewhere are contributor-reported (vadimxpzl-gif, RTX 5070 Ti) and unreproduced.**

| item | value |
|---|---|
| base pin | `a8c99e072946458da9744423202cb2d3795cefa9` (unchanged) |
| PR #1554 commits | `d75951779600c5c5df7e1e6d051084f2b7d69428`, `12188917f1fd661dd59e5cf9653580fc773e1998` |
| local cherry-pick commit | `b79bf5ae44ce6bf9bdf306fe0b9aeb61dea90461` (parent `642cc4b09d3a4823ae9b8ef1dad2e2d3840d913c`, the first cherry-pick, whose parent is the pin; `git diff` of pin to it re-hashed to the patch SHA-256 below). An earlier draft quoted `6ee3f35cf0a30fdc09e386a8e82a6d13c7f9083c` from a different local run; that object is not present in the research clone and is withdrawn. Committer-dependent, informational |
| carried patch | `patches/basalt/0030-qwen4exp-batch-windows-rotated-4bit-kv-pr1554.patch`, net `git diff a8c99e072946458da9744423202cb2d3795cefa9 <cherry-pick>`, 12 files +214/-82, SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac` (equals the research hash) |
| series | `patches/basalt/series.up07-batch-a` = 0030, then 0004, 0020, 0021, 0022, 0023 (the `series.up07-r0d` set). All applied with no fuzz failure. 0010 is not carried |
| not stacked | no #1494 and no #1445 code. Dependency chain: none (merge-base `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2`, which is an ancestor of the pin; the 12 files are byte-identical in the pin) |
| flake | not changed in this repo (instruction). The three outputs were added only in a throwaway copy on gremlin-1 (`~/foxfire-phoenix-batch-a`, not a git worktree of this repo); the exact edit is `docs/phoenix/UP07-BATCH-A-flake-outputs.diff`, to apply after approval |
| source | `upstreamSrc07` (same fetchTree and narHash as UP07-R0D) |

| output | exit | store path | drv | bin/basalt SHA-256 |
|---|---|---|---|---|
| `basalt-up07-batch-a` | 0 | `/nix/store/0skm5dnqpcx6bgkzbbl6cs5xp64nd9v2-basalt-qwen4-up07-batch-a-0.7.0` | `2nwmsssd4vz6v30sxlccvzpsz8lgav79` | `ff5222a92f66d06ca026859e6cb1b70be75b3e386e8b00c20425a3938e89716e` |
| `basalt-up07-batch-a-cuda135` (13.5 cross-check) | 0 | `/nix/store/kj3dfz3lfmsrjralha4bkkxz1h4v29ny-basalt-qwen4-up07-batch-a-cuda135-0.7.0` | `blczzhrhgij04cigl2w9fn1jlbnxv0nr` | `979ec48fdc2192293a3d99a7214ad8b16877a40fde60bd46ba864c44a7c00a69` |
| `basalt-up07-batch-a-cpu-tests` | 0 | `/nix/store/b1j8fxc26dinp08ibhn5iak31mw63si7-basalt-qwen4-up07-batch-a-cpu-tests-0.7.0` | `3vq2mvl5wffqnzrh6lr0wb0gsyhi1r71` | test build, not an engine |

Host tests (CPU, in the cpu-tests build):
- ctest: 100% passed, 117 of 117 (same count as UP07-R0D), 112.54 s. `qwen4exp_kv_batch_test` Passed (the #1554-modified test; admission of `q4_0` and `nvfp4`, refusal of k8v4). Excluded as in UP07-R0D: `platform_cpu_test|model_layering|pdl_order` under ctest; the pdl_order audit ran separately with python3, cuobjdump and nvdisasm: `check_pdl_order: 335 PDL functions with loads before the wait, every one audited` (same count as UP07-R0D).
- `qsa_seg_parity` (the #1554 test with the new Q4_0/NVFP4 chains) compiled and linked, but needs a GPU: not run. `qsa_dec_attn_parity`: GPU, not run.
- SASS of `basalt-up07-batch-a` (cuobjdump 13.3.73, read only, binary not executed): 106 x sm_120 + 10 x sm_120a cubins, 704 `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X`. Both counts equal UP07-R0D, so the NVFP4 expert MMA is retained.

Unchanged derivations (`nix eval .#packages.x86_64-linux.<o>.drvPath` in the edited copy): `basalt-up07-r0d` `lbvaxwpghgd212hlfw8pmas4viiy2a4p`, `basalt-up07-r0d-cuda135` `zq6361fp8rb5jgpi16pf6zk39qgy12pd`, `basalt-up07-r0d-cpu-tests` `fxxidyi9zcg3dn2d7k95cyfyqz2fiv89`, `basalt-upstream-wildfire2` `fy77zfbk1hg41mjv1m4qx1r4mn4f6h8r`; all match the recorded UP07-R0D values. R0/R0D packs not touched.

Still unverified [U]: all runtime behaviour (parity, KLD, batch identity at 2/8/16/64 slots on R0D, 1-session solo and MTP identity and throughput, streamed NVFP4), because no GPU was used.

### Recipe (isolated; built as above)
- Base pin `a8c99e072946458da9744423202cb2d3795cefa9`. Cherry-pick, in order, `d75951779600c5c5df7e1e6d051084f2b7d69428` (batch windows for rotated 4-bit K/V) and `12188917f1fd661dd59e5cf9653580fc773e1998` (tests). Sources: `refs/pull/1554/head` on jesdga95/basalt; fork `https://github.com/vadimxpzl-gif/basalt.git` branch `pr-own`. Mirror commits locally in case of rewrite.
- Equivalent patch: `git diff a8c99e072946458da9744423202cb2d3795cefa9 <result>`, SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac` [V]. The patch was derived from local cherry-pick commit `b79bf5ae44ce6bf9bdf306fe0b9aeb61dea90461` (same one as in the table above); the commit hash depends on committer data, so rely on the patch hash.
- `series.up07-r0d` (0004, 0020, 0021, 0022, 0023) applies on top [V]; 0003, 0005, 0008, 0010 pass `git apply --check`. Keep 0010 out of the first cell (it changes the NVFP4 writer).
- Earlier ad hoc CPU test: `kv_batch_test.cpp` built with `g++ -std=c++20 -Isrc`, 11 checks passed (only the `kv_has_batch_kernels` predicate) [V]. Superseded by the ctest run above.
- Later authorised GPU window: `qsa_seg_parity`, `qsa_dec_attn_parity`, `tools/batch_identity.py` at 2/8/16/64 slots on R0D with every expert resident, 1-session identity and throughput re-check. A flake edit in this repo needs separate approval; none made.

## UP07-BATCH-B (later, independent of A's admission)
Prompt-only #1494 diff, `git diff 7e853f4c6dae8096d9bdd88f7826e3b06215c943 5d2eff8b936f4ceb9051a7509d0b22416dcccdc9 --` over 11 files, applies with `git apply` on pin+#1554, SHA-256 `754438a31b557bfe15382b9ee304510a4661846a8eff8751fa7dae5641c2f280` [V]. Files: `include/basalt/models/qwen4exp/decode/layer.hpp`, `.../kernels/qsa_dec_fused.hpp`, `.../kernels/qsa_prompt_attn.hpp`, `src/kernels/cuda/expert_tile.cuh`, `src/kernels/cuda/fp4_cvt.cuh`, `src/models/qwen4exp/kernels/qsa_prompt_attn.cu`, `.../qsa_prompt_attn_body.inc`, `src/models/qwen4exp/prefill/qsa.cpp`, `src/models/qwen4exp/qwen4exp.cmake`, `src/models/qwen4exp/serve/verify.cpp`, `tests/models/qwen4exp/kernels/qsa_prompt_attn_parity.cpp`.
- Patch 0010 still applies on top. Individual #1494 commits do not (`99089a752caa9320b6a8fc74719126ae15d724c8` conflicts in `qwen4exp.cmake`); use the net diff. Prefer the author's rebased PR if it appears.
- Active only when `st.kv_fp4 && !st.kv_hybrid` (NVFP4 KV). Our historical 14,598 tok/s prefill used `--kv fp16`, so it would not exercise this.
- Not shown: expert SASS unchanged after the `e2m1x8_f16x2` / `e4m3x4_f16x2` move to `fp4_cvt.cuh` [U: needs SASS diff]; INT8/FP16 prompt kernels unchanged by the 521-line `qsa_prompt_attn_body.inc` change [U: needs parity run]; no compile [U].

## Unknowns and the evidence each needs
- #1554 KLD, identity, tok/s on R0/R0D, RTX 5090, DFlash2, resident experts: a GPU run. PR throughput numbers (RTX 5070 Ti, RTX PRO 4500, laptop 5070 Ti) do not transfer [H].
- Whether #1554 scoring used the segmented path, and its OS: author statement.
- Solo NVFP4 bitwise status vs pin: parity run. Streamed NVFP4 under #1554: parity run.
- CI results: upstream CI completion.
- `draft_cost_on()` for R0D and 5090 window sizing: run or log line.
- INT8 wide kernels inactive for R0: a run.
No embedded instructions were found in the fetched PR, comment or issue text.
## Integration amendment (B3, after the merge into `phoenix`)
The sections above are the delta step's record and are kept as written. Three facts changed when the work was integrated, because patch number 0030 was already taken in `phoenix` by IGNITION G1 (PR #1445):
- The patch is now `patches/basalt/0031-qwen4exp-batch-windows-rotated-4bit-kv-pr1554.patch`. Content and SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac` are unchanged. Wherever this report says `0030` for the #1554 patch, read `0031`.
- `series.up07-batch-a` lists the patch last (as `series.up07-r0d-g1` does for G1), so that BA and G1 differ in one series line.
- The three flake outputs are committed in `flake.nix`. Their drvPaths are not the ones in the table above (`2nwmsssd...`, `blczzhrh...`, `3vq2mvl5...`) but `c7wvaqijhb224l0p5h3zlzrlsifacdzr`, `r9gljslp5ddkwdgmha63cq7bh9w1yzg8` and `gicvcqyychgf2mg6xrfv903xd993s65c` (BA, BA cuda135, BA cpu-tests). They have not been built; the store paths, `bin/basalt` hashes, ctest and pdl_order results above describe the old derivation. The four unchanged drvPaths listed above are still unchanged (all 38 pre-existing outputs are).
See `B2_INTEGRATION_REVIEW.md` and `B3_INTEGRATION_RECORD.md`.
