# FLIGHTCHECK results (A4 evidence package)

Authorization text: `.agents/tasks/foxfire-convergence/directive.md` Part A (sha256 `60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab`).
Repository integration head at authorization: `5926c37`. Archive sha256 `1454483b4747e5d4b1c7295a4d8213610f5fe8dd6767e8b9124f08856a23f2bc`. Installed tree digest `179b46370163f89f21d184d6f313a92e0a7cc690b09aa16952a974f9f97c960c`.
Offline analysis commit: `316acc4` (evidence manifests pulled in `0c56fa2`). No file under `tools/` changed since `5926c37`, so `run_checks.sh` was not rerun for this document (last certified run: `9472820`, 1932 passed, 3 skipped, deploy 33 passed; see `docs/FLIGHTCHECK_FINAL_REPORT.md`).
Raw evidence stays gitignored under `results/flightcheck-*/raw/`. Manifests passed `shasum -c` with 0 failures before and after analysis.

## 1. Window outcomes

| Plan | Plan sha256 | Controller result | Outage s (outage-record note) | Outage s (epoch derived) | Ceiling s | Restoration verdict | Verdict file sha256 |
|---|---|---|---|---|---|---|---|
| A3 `wf2-a3-repro-config-v2` | `7ecba9f352014f4dee99c13c4d461ddddf09008467c14f7ed1344f93eafa217a` | ok, `evidence_complete` (rc 0) | 217 | 221 | 1200 | VERIFIED 13/13 | `aa8acdcc859078df3620f2742c9bb2077a92d1b6b4140e7aa4c864c1ffd0e2f4` |
| C `wf2-c-proposal-reconcile-v2` | `ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e` | ok, `evidence_complete` (rc 0); Plan C verdict `proceed` | 114 | 118 | 1400 | VERIFIED 13/13 | `66c7688f057f940d8bf3185cbe9f065e53f57353405202982e31357af7cd5ac2` |
| E-A `wf2-e1a-prefill-32k-v2` | `c6f5cfafb10776185dc902bd56c494963db330d190e08b470efb5fe0cf6393f2` | ok, `evidence_complete` (rc 0) | 353 | 354 | 5100 | VERIFIED 13/13 | `4235534a092c642f92b9a0c9d1596bf64a64889ed129d0c53d55d2ec2bccb497` |
| B1 `wf2-b1-gridlock-traces-h-config-v2` | `fee5145d6bb8c2119a5a662c883824967682034ae6e0c649b52dfebf0e363ef2` | experimental failure, rc 1, command `wf2b-b1-node-s0-l1-upgl` | 271 | 275 | 3900 | VERIFIED 13/13 | `ff79892eca90f23d5ffa93a4f971642f67acb242c523ce97bbc0566cadb0bdfa` |
| D1-A | `9d3ebbc02c3b813c16ce1ba7d22cf1d447a141751098878c7420558bb3d5051d` | skipped, condition gate failed | 0 | 0 | 5700 | none (no window, no authorization recorded) | n/a |

The "epoch derived" column runs from the outage record's start epoch to the armed-file removal epoch. The two columns differ by 1 to 4 s; both are far under every ceiling. Spare time against ceiling: A3 979 s, C 1282 s, E-A 4746 s, B1 3625 s. Peak GPU used: 21915, 22799, 22787 and 21919 MiB respectively. No RESTORE_FAILED occurred, so no part of the sequence was stopped by restoration.

Final state (host report): `flightcheck-complete.json` status `complete`; last verdict `/var/lib/foxfire/stage/fc-b1-verdict-w1.json` (sha256 above); `inkling2-rtx.service` active, MainPID 3909065, NRestarts 0, ExecStart identity `d1d79869788401f4`, `/health` 200 on port 18081; finished 2026-12-07T14:28:18Z. The host did not re-run the verifier's `verify` mode (it only waits for a window to end) and checked the final state directly.

## 2. Ledger identities

- Authoritative host-ledger starting identity: `63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a`.
- Final host-ledger sha256: `16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74` (equals the pulled copy under each `raw/ledger/`, listed in each raw manifest).
- Per-window chain from window notes (abbreviated in the notes, full values not recorded there): start A3 `63487a7c…`, after A3 `b76649ea…`, after C `b5b14048…`, after E-A `c08a9625…`, after B1 `16c2802f…`.
- Host ledger ownership `vllm:vllm`, mode 0640, unchanged (host check; not re-verifiable from the pulled copy).
- This repo's local ledger (`docs/QUANTIZATION_EXECUTION_LEDGER.md`) is separate. It was not merged with or rewritten from the host ledger. New local entries are append-only.

## 3. Evidence hashes

Raw manifests (`shasum -c`, 0 failures):

| Plan | Raw manifest | Lines | sha256 |
|---|---|---|---|
| A3 | `results/flightcheck-a3-r1/MANIFEST.sha256` | 56 | `f50e0656d9e88588dd2861c1cc2d8030ec265dc77cefbe507ecdc0bad36624e7` |
| C | `results/flightcheck-c-r1/MANIFEST.sha256` | 115 | `e61cc538ef6afe9604ce3f7afaaf48a2bbcdc5742f860bed81fbdf591edd0186` |
| E-A | `results/flightcheck-ea-r1/MANIFEST.sha256` | 233 | `b0cbb66bd7c93555a7a0fab4700c7e2af6178537cc994656a883c1907a4a1993` |
| B1 | `results/flightcheck-b1-r1/MANIFEST.sha256` | 97 | `6897eeb16ebee9b245dbd87e70e8a35c4a8dd781d043760e1a8f5f23508a0b61` |

Analysis manifests: A3 `331b1001…`, C `796f22ed…`, E-A `d1e89613…`, B1 `257f740e…` (full values in `results/flightcheck-<plan>-r1/analysis/MANIFEST.sha256`; package manifest `da815389432cf25203b910b063c18b8a64498cede4375bb1ea6e235db17b840d`).

Per-item analysis files (paths under `results/`):

| File | sha256 |
|---|---|
| `flightcheck-a3-r1/analysis/a3_verdict.json` | `007e65fc0ea861f407d42dc9eaa948457f820e956651237e4fdf72ef15f5030c` |
| `flightcheck-c-r1/analysis/plan_c_formal_verdict.json` | `b0fd56c678fa098c577551e8e4f75da7e8a91f353662e72f369d359c752d349e` |
| `flightcheck-ea-r1/analysis/prefill_32k_comparison.json` | `6967756c19e38c393cba4782ee829f21e78819506c81aab4e3b09e304877dcfd` |
| `flightcheck-b1-r1/analysis/b1_kernel_attribution.json` | `d4e4cbb4e780d7edd1d814eddfcf3aedb01401f7008b302100e1e19688b2eb54` |
| `flightcheck-c-r1/analysis/d1a_not_executed.json` | `d511e4c048493bf241892c4b0cd543ecabd0698695eeac2777076078385e1d34` |
| `flightcheck-a3-r1/analysis/corrected_throughput_accounting.json` | `546246a70dc49c64b5c9ee42abfee3e29159e1401463a71f69212f1a20794344` |
| `flightcheck-a4-package-r1/A4_PACKAGE.md` | `58aa35d965630838144ef2968d1e25a62f56d85853bd02dd9e17bc001dd8b0f5` |
| `flightcheck-a4-package-r1/fc_analyze.py` | `28e4310c8cec4a6b4f0458d6451c1c05a0dc4c7acc164b02ce89a47d04eb2d00` |

Authorization records (single-use, one per plan; `authorization_record.json`):

| Plan | auth_id | record sha256 | arm record sha256 | launch manifest sha256 | snapshot sha256 |
|---|---|---|---|---|---|
| A3 | `2221305d31c2401895a9c0427137e6f0` | `65bbcd00888f7e77ed5bda40641a8ccaa85469771f959d7aaba6d0a122bf69ff` | `73879ec6b10729f1e411921023b236364f4c312b3cf75145477df72a954dcfe9` | `7b45c5cc4fa15bd0bed9c6561379eeece469d4ccc94c33d4621e48d5a9f24a76` | `bca6e7c6af11a4b8dd42244de64d23b122abcb0b2a6c18cefa813d5642c9223b` |
| C | `612380056e564f4c931ba3dc2ce4bfc1` | `00cfe6dcc671b0d3d09806a87cd414ffd689c517c2dc52bfdce0c03a67585776` | `4227a4132889a1bff59e4509921c927fc3252b78ab91c53bcdcd2879ac29336a` | `398c5da73fb98e3907f84040eb4d315b57ffccb3405674751b2e73be6b07ba5f` | `8692830c0fcd38009a1b67545d5491d1eae9d11f8afe37427377222d9f089cb6` |
| E-A | `3fc0aae3bca34a10b0f0d1da7428c086` | `28512b130517e673ab3cecb23f767f3e1bde57b2c4c8aae710fd8786a6e41723` | `07040015d13991b063168d673461d054e5d7a42d3ecf4d9f865fce7b641a50f0` | `940393a4caee5663858651b72b03642352bb9ef6bac837794dd5d3a2589525fa` | `d8a7acbf370d13f26d6b0ace378e0d9516efe6269d70059b93e2e26d6c70af07` |
| B1 | `cd601146e615412a97babe017d299760` | `65dfb32b4f74946198fe07d7acdc1b4955e21a41a115e6574c077c03fccdb45f` | `3531755047ee52e80a52d02b19b0da715141179341b8605dd101261fa0cf1f1c` | `f20227a15cc4ca2e262d798f87c83ef9f0531b66c4914aff6d5032f664f7cfde` | `e873f5283b276f92c2679f30ee6641596c6ec8db9d1c8f57957d529c0c7ebe7f` |

All four cite `.agents/tasks/foxfire-convergence/directive.md Part A` as authorization text, and the verifier was armed before launch in each window.

Outage/restoration summaries (`outage_restoration.json`): A3 `3b97f066c30d5cbbd7b4d6f51ece8d71b452aab1d81b99c73c60e1275bfd7c4f`, C `3c769e83e5e01b8c2fffc9050d4f0319711bfad6d1005a9867dbe4966c12159d`, E-A `317f186619d2124138dc8010b4b27adf6f507483f96dceff5f1b63de8608011c`, B1 `bc558151c42713adeecaf3b2d35d13b42d7305e69392e53b8d5968a05a797a6e`.
VRAM/residency (`vram_residency.json`): A3 `fc6ff3f89b0ca36ac66fe77540a8925433b30fd001733a95e122259a0c379af3`, C `465dc7c5387e05d705b6e8428411078815616c1abab895724b538e210256b47d`, E-A `9e7a7b80c8dffdd4c74a3472463012866bed4d84ab31f8bad97bcb3bbe841e10`, B1 `31416c81b52cffd9c0c0d49a43a65ef8e72193c58e934219376679b4971afc33`.

## 4. A4 items

### A3 configuration verdict
Verdict `nvfp4_kv_at_this_geometry`. R21 is 0.258 for NVFP4 at 8K (collapses), 1.546 for FP16 at 16K (scales) and 0.263 for NVFP4 at 16K (collapses). The KV pool differs (0.4 GiB NVFP4, 0.5 GiB FP16), which is a confound. The B2 trace is justified but `authorized:false`. A local replay of `a3_geometry.py` equals the host `geometry.json`.

### Fresh NVFP4/16K reproduction
Reproduced. R21 is 0.263 against Campaign G's 0.26. Throughput is 312.4 tok/s at one session and 82.2 at two.

### Corrected Plan C formal verdict: `proceed`
This is an actual engine run of reconciler v3 inside plan `wf2-c-proposal-reconcile-v2`. `plan_c_formal_verdict.json` sha256 is `b0fd56c6…349e`; the host verdict.json sha256 `abaa626b…c518c2f626` is identical to the staged copy (full value in the analysis JSON). The 191 windows are identical with identities on and off. Totals match the offline replay: 645/719 accepted, 844 delivered, 16 injected. Grades are 3/3 for both arms.

### Complete 32K prefill chunk comparison (E-A)

| Chunk | TTFT (s) | Prefill (tok/s) | Min free VRAM (MiB) |
|---|---|---|---|
| 256 | 9.3 | 3,466 | 11,092 |
| 1024 | 3.4 | 9,373 | 11,078 |
| 2048 | 3.3 | 9,864 | 11,120 |
| 4096 | 2.6 | 12,631 | 11,120 |
| 8192 | 2.4 | 13,555 | 11,118 |

With the frozen plan's arguments the selector returns `none` (rc 5) because the gates were unmeasured. With gates filled in afterwards it selects chunk 4096 for the 32K context only. That selection rests on TTFT, VRAM and short-task quality. It does not cover other contexts (such as 128K), which the selector rule wants before naming one chunk. Quality grades are 12/14 for every chunk; the only failures are the two 32K retrieval tasks (see defect below).

### B1 one-to-two-session kernel attribution: PARTIAL
B1 stopped at its first failure (`wf2b-b1-node-s0-l1-upgl`, rc 1). 5 of 22 commands ran. No level-2 or mtp2 trace and no families.json comparison exist, so the 1 to 2 session change was not measured. One-session data: node trace 1,154,861 launches, 727,381 (63%) unmapped by `dispatch_families` rules, 427,480 mapped. Graph-trace profiled-to-control ratio 0.963 (quantitative-eligible). The expert path runs integer-dot kernels only (`native_gu_multi` IDP=72, IMMA/HMMA=0 in the Campaign H SASS tables, so dp4a; `native_down_sub8` the same). Sync share is 93% of the analyzed interval on the node trace, labelled `diagnostic_only`, verdict `no_removal_recommended`. SASS correlation used the existing Campaign H cuobjdump tables; cuobjdump was not rerun on gremlin-1.

### BF16 DFlash2 matched performance: not executed
D1-A preconditions failed: the BF16 numerical qualification and the staged bound verdict (`/var/lib/foxfire/stage/wf2c-v2-verdict.json`) were missing on the host. The Plan C `proceed` dependency was satisfied. No authorization was recorded, no window opened, outage 0 s, and no performance figures exist. Window note sha256 `9a85573b75d89d4145ccea26fad30c8a1b5b102475b02762295f1cdcb73f469a`.

### Corrected throughput accounting
Accounting v3 is applied to every cell. NVFP4 16K at one session reads 312.4 tok/s corrected, against 624.8 under the old rate definition. The B1 node cell gives null rates because its done lines are unmatched.

### Numerical and task-quality results
Plan C 3/3 for both arms. E-A 12/14 for every chunk. A3 and B1 had no task grading.

### VRAM and residency
All cells peak at about 21.9 to 22.8 GiB used. E-A minimum free VRAM is 11.08 to 11.12 GiB. Every cell's engine banner reports all experts resident.

## 5. Findings that change how to read the results

- **E-A quality and latency cells have a design defect.** Every 32K retrieval prompt in the `q` and `lat` cells was about 64.8K tokens against a 40,960-token context. The engine returned HTTP 400. There is no 32K retrieval grade for any chunk and no streams, so no P99 inter-token gap exists.
- **B1 node cell failed on an interleaved log line.** The last done line (`s6 done`) and `[server] stopped` are spliced into nsys export progress text. A tolerant recount finds 12/12 done lines; that is diagnostic only and the failed verdict stands.
- **Host-path replays.** Some tools check host-absolute paths. E-A VRAM checks and the Plan C `serve-check` were replayed on path-rewritten copies of the cell files. Results equal the host's apart from paths.
- 32K retrieval quality, the P99 gap, the BF16 comparison and the B1 1 to 2 session comparison were never measured. Nothing here infers them.

## 6. Preserved failed verdicts and append-only corrections

Nothing below was edited. Each is superseded only by the new, separately identified file.

| Record | Path | sha256 | Status |
|---|---|---|---|
| Plan C original failed gate, reconciler v2 | `results/wildfire2-c-r1/analysis/c_reconcile.json` | `21c9f25e09e999ecb66c8dd0d04d8deeb8c92328d812ea53fae2cffb34a767f9` | preserved unchanged |
| Offline replay `OFFLINE_RECONCILED_NOT_PROCEED` (v3) | `results/wildfire/wildfire2/flightcheck/c-replay-v3.json` | `13d8ab9c437555d06af1b821eb2372da110fffec18f05908734564a3a35a59f0` | preserved unchanged; not a satisfying D1-A dependency |
| Offline replay note | `results/wildfire/wildfire2/flightcheck/c-replay-v3.md` | `7cddd3336017d08308b6ea3bb8f8ff9b49de9b0f75ac68d49a6d85a0144cde70` | preserved unchanged |
| B1 node cell failed verdict (`wf2b-b1-node-s0-l1-upgl`) | `results/flightcheck-b1-r1/raw/` | see B1 raw manifest | failed, preserved |

Correction record: the Plan C `proceed` verdict is the first actual-engine verdict. It corrects the earlier `not proceed` outcomes by a new file, not an edit.

## 7. Analysis cost

Total offline wall time 41.6 s, peak process-tree RSS 1,855 MB (cap 80 GB). Parallel trace analyzer output equals the serial run on all four sqlite index copies (node trace 4.0 s against 19.0 s). Raw sqlite files were never opened.

## 8. Stopped or skipped

- D1-A skipped (missing BF16 qualification and staged bound verdict). Not retried: no automatic retries by the directive.
- B1 stopped at its first failure; remaining 17 commands not run.
- No RESTORE_FAILED, no ceiling breach.
## 9. Appended correction (ASCENSION Part E, CPU only; nothing above was edited)
Branch `ascension-c-fc`. Report: `.agents/tasks/foxfire-ascension/flightcheck-corpus/part-e-report.md`.
### E3: B1 node cell done-line attribution, replayed
- Cause: `throughput_accounting.SERVER_DONE_RE` matched only at the start of a line. In `wf2b-b1-node-s0-l1-upgl/server.stdout` (sha256 `a416d7cfcf16369711557e9c1a92c0498849634162e06657d6d55a10088094ee`) the 12th done line (`s6 done ... tg=512 291.8t/s`) follows nsys export progress text on the same line, and `[server] stopped` follows sqlite export progress. The parser read 11 lines for 12 requests with equal counts, so the one-to-one match attributed none (the gate's "12 of 12 requests have no done line").
- Repair: the done line is read wherever `[server] sN done` begins; `tools/wildfire/log_attribution.py` adds the identities (cell, server instance, ordinal in the instance, line and column, request key) and fails closed on a restarted server or concatenated logs (more than one instance), a cut done line, a repeated request key, a missing or extra line, and a tie across overlapping cohorts.
- Replay of the existing evidence (`results/flightcheck-b1-r1/analysis/e3-log-attribution/`, manifest `MANIFEST-e3.sha256`): node cell `attributed`, 12 done lines for 12 requests (old reading 11); off, ctl and graph cells unchanged at 12/12. Corrected one-session node-trace rates (`throughput.node.corrected.json`, accounting v3): per-request server rate median 294.6 tok/s, 12 of 12 bursts valid (was null). The node cell is a profiled, diagnostic-only trace; the graph cell reads 303.7 tok/s.
- A scan of all 113 server stdout files under `results/` (16 processes, `scan-all-raw-server-stdout.json`) found one file whose count changes (this one), four Campaign Q2 files with two server instances (not re-attributed by this correction) and no cut done line.
- The B1 failed verdict stands: the plan stopped at this cell and its remaining 17 commands, including the one-to-two-session traces, never ran. Nothing here measures the 1 to 2 session change.
### E2: E-A 32K retrieval prompts and the preflight gate
- Actual Qwen4 encoder counts (R0 pack tokenizer, checkpoint `encoding_qwen4.py` sha256 `87779bb0...fd32`): v1 `rt-32k-d25` 64,781 and `rt-32k-d75` 64,815 tokens (v1 `rt-8k-*` 15,733 and 15,702); the fitted v2 tasks 32,679 and 32,684; new v3 128K tasks 130,732 and 130,720.
- Gate defect: preflight resolved requests only from `workload.tasks`; the q and lat cells carried theirs in the `task_eval.py run` argv (and a top-level `tasks`), so no request was checked. Preflight now reads the task_eval argv, refuses a request client whose requests cannot be resolved, and checks the declared `context_headroom` (thinking budget 240 + wrap-up 16 + EOS 1 beyond prompt + max_new + CTX_SLACK). Rebuilding the FLIGHTCHECK v2 plans now stops at `wf2e-lat-c256-upgl: rt-32k-d25: over context: 64781 prompt tokens ...`.
- The stub engine now applies the server's admission check (HTTP 400 over context), so the v2 E-A graph fails at `wf2e-q-c256-upgl` under certification, as it did on the GPU. `task_eval.py run` exits 1 when a request is not answered with 200 and refuses an unknown task id.
### E1, E4
- The genuine Plan C v2 verdict (sha256 `abaa626b192236d5d25826e86774639099d318519ee87f725e8d7dc518c2f626`) and `numerical-bf16.json` are staged CPU-side with provenance under `results/wildfire/wildfire2/flightcheck/ascension/d1a-stage/`; D1-A itself is recommended redundant with PHOENIX Stage 1 and not prepared. B2 is recommended dropped (PHOENIX GRIDLOCK U7 matrix and the batching candidates cover the mechanism). Both decisions: `results/wildfire/wildfire2/flightcheck/ascension/identities-v3.json` `decisions`.
