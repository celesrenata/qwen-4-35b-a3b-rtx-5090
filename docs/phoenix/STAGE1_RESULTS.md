# PHOENIX Stage 1 results (RTX 5090, esnixi)

Scope: measured values from the executed Stage 1 windows. Every number below was read from run evidence on esnixi (`/var/lib/foxfire/runs/phoenix-s1-w*`, pulled read-only to the Mac); nothing is predicted. Cells that did not run, were blocked or failed are marked as such. No qualified performance result exists: every performance cell below ran either before its correctness gates passed or under the owner exception (see "Reading the performance numbers").

Authority: `execute-directive.md`, `directive.md`, `reforge-directive.md`. Host: one RTX 5090, 32,607 MiB reported. Engine: UP07-R0D 0.7.0, upstream baseline `a8c99e072946458da9744423202cb2d3795cefa9`. Analysis ran on the Mac with a 16-process pool over the pulled evidence (verdicts, run records, engine logs).

## 1. Windows and restoration

Six launches across the three windows (W1 launched four times). Outage is the outage record, not the executor duration. Restoration verdicts come from `foxfire-restoration-verify.sh` (all checks pass, exit 0) and Inkling `inkling2-rtx.service` active afterwards.

| Launch | Plan id | Plan sha256 | Executor outcome | Executor s | Outage s | Peak GPU MiB | Peak host RSS MiB | Restoration |
|---|---|---|---|---:|---:|---:|---:|---|
| W1 attempt 1 | `phoenix-stage1-w1-v2` | `3fea3538551c4e787bd4dc4d194e3e638ff790730c0f5020f4bcb716c9ac1698` | refused (ledger binding), no cell ran | 55.35 | 63 | 993 | 60 | VERIFIED |
| W1 attempt 2 | `phoenix-stage1-w1-v2` | same | failed at `S1-02-repr` | 100.64 | 108 | 25,283 | 3,020 | VERIFIED |
| W1 v3 | `phoenix-stage1-w1-v3` | `a075d8591f7f47f0a36d19aee506feb604034c4137144be5194795f5cff2c510` | failed at `gate-L1` (S1-04) | 115.00 | 123 | 21,733 | 2,964 | VERIFIED |
| W1 v4 | `phoenix-stage1-w1-v4` | `642120c7c6dd429dab9c111bd5990588e9996b652c32921c0cf245e4d7deb035` | failed at `gate-L3` (S1-06, S1-09) | 304.28 | 313 | 24,273 | 3,355 | VERIFIED |
| W2 v5 | `phoenix-stage1-w2-v5` | `ae30a5c2f4feec452f43b9e432d09dda7060f9494a68d8630201f7a79a9ce16a` | all 22 steps ran, `gate-final` rc 1 (S1-11) | 359.45 | 368 | 26,033 | 3,150 | VERIFIED |
| W3 v6 | `phoenix-stage1-w3-v6` | `c9a67ac36592f55771ba5190c56b884c81b8eb8fe8c1f9a3cbb1b56883696263` | `evidence_complete`, 13 of 13 steps rc 0 | 190.99 | 199 | 24,809 | 365 | VERIFIED |

Outage used: 63 + 108 + 123 + 313 + 368 + 199 = 1,174 s (the execute directive's ceiling is 17,100 s). The memory limits held in every launch: GPU peak 26,033 MiB against the 31,583 MiB limit, host RSS peak 3,355 MiB against 49,152 MiB, minimum whole-device free VRAM 6,574 MiB (S1-18) against the 1,024 MiB floor.

Authorizations consumed: `2b63e11df5634e12833e4d12f2cf1798` (not consumed by attempt 1, consumed by attempt 2), `05e79134b0f24af890efd4362eb88b02` (v3), `b94f8ed7886348c685d496274ff2cf3e` (v4), `7ab7bb04a52e413a9f8874b709778fd4` (v5), `581f78adf50d4c90a7c8f5abf91594ac` (v6).

## 2. Per-cell outcomes

Verdict vocabulary: `pass` and `fail` are gate verdicts; `recorded` means a gate-less or observe-only record (or a gate that was blocked, named in the note); `not run` means no evidence exists.

| Cell | Window | Outcome | Note |
|---|---|---|---|
| S1-01 load, provenance (R0) | W1 v4 | pass | 33 prompt / 55 completion tokens, output ids sha256 `d70ab4f3cc5a23122e7276f4e81ed6eb7a3c958e23a8af544d57b5e96255451f`, engine sha256 `8ca94396...1297` |
| S1-02 load, stored BF16 drafter (R0D) | W2 v5 | pass (representation only) | loaded=bf16, big/small/selector bf16, 81 BF16 tensors; proposal-log half blocked (defect D5) |
| S1-03 full expert residency | W1 v4 | pass | 10,240 of 10,240 expert slots resident |
| S1-04 prompt token identity, `cut=` | W1 v4 | recorded | prompt ids match for 7 of 7 prompts; `cut=` half blocked (defect D4) |
| S1-05 deterministic generation | W1 v4 | pass | 7 prompts, two runs each, 7 of 7 identical |
| S1-06 forced-score vs control | W1 v4 | fail | no `--diag-logits` file produced (defect D1) |
| S1-07 single session vs batched | W1 v4 | pass | six sessions, 0 mismatches of 6 (text, count, finish reason; server returns no token ids) |
| S1-08 width-dependent agreement | none | not run | depends on S1-06 |
| S1-09 GDN state / prefill chunk | W1 v4 | fail | chunk 1,024 vs 256 differ at generated token 32 of 64 (defect D2) |
| S1-10 slot reuse, sequence isolation | W2 v5 | pass | 3 requests, 0 mismatches |
| S1-11 prefix-cache restoration | W2 v5 | fail | outputs match (0 mismatches), 4 failed cache assertions (defect D3) |
| S1-12 trailing-instruction retrieval | W1 v4 | pass | 2 of 2 (8K, depth 25 and 75) |
| S1-13 tool definitions near the end | W1 v4 | pass | 3 of 3 |
| S1-14 multi-pass reasoning | W1 v4 | pass | 3 of 3 |
| S1-15 MTP verification and rollback | none | blocked | corpus of 100 prompts has no recoverable documented source |
| S1-16 DFlash2 output correctness | W2 v5 | recorded | `mtp_exact` gate blocked (defect D5); on and off outputs identical, 512 of 512 completion tokens |
| S1-17-8K scratch overlap | W1 v4 | recorded | `diverged`, first divergence at generated index 17 of 32 (chunk 256 vs 128) |
| S1-17-16K | W2 v5 | recorded | identical, 32 of 32 tokens |
| S1-17-32K | W2 v5 | recorded | identical, 32 of 32 tokens |
| S1-17-64K | W2 v5 | recorded | identical, but only 1 completion token per run |
| S1-17-128K, S1-17-256K | none | not run | depend on S1-06 and S1-09 |
| S1-18 retrieval, synthetic needles | W2 v5 | pass | 4 of 4 (8K and 32K, depth 25 and 75) |
| S1-19 coding-agent tasks (firebreak) | W2 v5 | pass | 4 of 4 |
| S1-20 RATFIRE/FOXFIRE corpus | none | blocked | Qwen4 rendering and qualification inputs not ready |
| M-01..M-05, M-08, M-10, M-11 | W1 v4 | recorded | observe-only; values in section 6 |
| M-06, M-07, M-09 | W2 v5 | recorded | observe-only; M-06 and M-07 ran at fp16 KV |
| P-01..P-06 | W3 v6 | recorded, UNQUALIFIED | owner exception; values in sections 3, 4 and 6 |
| P-07 minimum free VRAM | W3 v6 | recorded | 7,904 MiB over P-01, P-02, P-04, P-05, P-06 |
| P-08 upstream 16,384 chunk | none | not run | excluded: depends on S1-06, and its `only_if` needs S1-09 to pass |
| S1-09-DX-c1024, S1-09-DX-c256 | W2 v5 | recorded (diagnostic) | teacher-forced scores, section 5 |

Counts over the S1 and P cells: pass 11 (S1-01, 02, 03, 05, 07, 10, 12, 13, 14, 18, 19), fail 3 (S1-06, S1-09, S1-11), blocked 2 (S1-15, S1-20), not run 4 (S1-08, S1-17-128K, S1-17-256K, P-08).

## 3. Decode throughput

Source: the server `done` line (`tg=` rate, engine-reported, excludes prefill) and the engine log `serve: prompt` line for the same request. One request per cell (n = 1), prompt `novel_code-8K-0` (7,668 prompt tokens, 512 completion tokens), greedy. The bench client also reports a `decode_tok_s` of 674.0 to 943.1; its basis is `client_event_span_usage_tokens_uncorrected`, about twice the engine value, and is not used.

| Cell | Mode | Pack | KV | Spec / drafter | Decode tok/s | Accept / tokens per window | Correctness status |
|---|---|---|---|---|---:|---|---|
| P-01 | native | R0 | nvfp4 | `--spec 0` | 336.6 | n/a | UNQUALIFIED (S1-06, S1-09, S1-11 failed) |
| S1-16 off arm | native | R0D | fp16 | `--spec 0`, no drafter | 317.4 | n/a | recorded, same prompt as S1-16 on arm |
| P-02 | MTP | R0 | nvfp4 | `--spec 2` | 428.0 | 83% / 1.9 | UNQUALIFIED |
| P-04 | MTP | R0 | fp16 | `--spec 2` | 425.0 | 82% / 2.0 | UNQUALIFIED |
| P-05 | MTP, warmed | R0 | fp16 | `--spec 2` | 426.2 | 82% / 2.0 | UNQUALIFIED |
| P-06 | MTP, 32K prompt | R0 | fp16 | `--spec 2` | 411.6 | 85% / 2.0 | UNQUALIFIED (prompt 32,233 tokens) |
| P-03 | DFlash2 | R0D | nvfp4 | `--spec 2 --drafter dflash2` | 480.5 | 82% / 2.6 | UNQUALIFIED |
| S1-02 | DFlash2 | R0D | fp16 | `--spec 2 --drafter dflash2` | 459.4 | 75% / 2.7 | S1-02 representation pass |
| S1-16 on arm | DFlash2 | R0D | fp16 | `--spec 2 --drafter dflash2` | 463.0 | 75% / 2.7 | S1-16 recorded, outputs identical to the off arm |

Ratios from the same prompt and KV type: MTP over native 428.0 / 336.6 = 1.27 (nvfp4); DFlash2 over native 463.0 / 317.4 = 1.46 (fp16, R0D pack); DFlash2 over MTP 480.5 / 428.0 = 1.12 (nvfp4). These compare single requests and carry no variance estimate.

Generate-mode MTP decode (`--spec 2`, 32 to 64 tokens, short prompts), from the cell stdout: S1-01 363.77 tok/s (W1 v3) and 359.18 tok/s (W1 v4), 55 tokens; S1-05 312.92 to 398.17 tok/s across its 14 runs. Native decode was not measured in generate mode (generate mode refuses `--spec < 2`).

DFlash2 execution evidence: the draft log of S1-02 holds 188 windows (drafter 186, lookup 2), 310 of 410 drafts accepted; the engine log shows `dflash2: dispatch big=bf16 small=bf16 selector=bf16`. The #1734 signature did not appear: P-03, the first DFlash2 request at 4-bit KV, finished in 25.9 s.

## 4. Prefill throughput and chunk sizes

Serve cells all ran `--prefill 256` (server header `prefill=256`). The engine prints `prefill MMQ` at start for every run and prints no per-chunk kernel line, so a native FP4 path at any chunk size is not shown in the logs.

Serve mode, chunk 256, `serve: prompt` lines:

| Cell | Prompt tokens | Prefill ms | Prefill tok/s | KV |
|---|---:|---:|---:|---|
| P-01 | 7,668 | 1,936 | 3,961 | nvfp4 |
| P-02 | 7,668 | 1,954 | 3,923 | nvfp4 |
| P-03 | 7,668 | server line 2.0 s | 3,932 | nvfp4 |
| P-04 | 7,668 | 1,815 | 4,224 | fp16 |
| P-05 | 7,668 | 1,816 | 4,223 | fp16 |
| P-06 | 32,233 | 7,921 | 4,069 | fp16 |
| S1-02 (R0D) | 7,668 | 1,812 | 4,233 | fp16 |
| S1-16 off arm (R0D) | 7,668 | 1.8 s (server line) | 4,242 | fp16 |

A second request with 7,907 of 7,924 tokens reused reads 17 tokens in 20 to 49 ms (a cache-reuse path, not a prefill rate).

Generate mode, chunk size as passed on the command line, `prefill N tokens in K chunks` from the engine:

| Cell | Chunk | Tokens | Chunks | Prefill tok/s |
|---|---:|---:|---:|---:|
| S1-09 base | 1,024 | 1,051 | 2 | 2,719.7 |
| S1-09 c256 | 256 | 1,051 | 5 | 2,053.1 |
| S1-04 ramp_1024 / ramp_4096 / ramp_8192 | 256 | 1,051 / 4,121 / 8,221 | 5 / 17 / 33 | 2,062.9 / 3,686.7 / 4,189.3 |
| S1-17-8K base | 256 | 7,662 | 30 | 3,692.8 |
| S1-17-8K ref | 128 | 7,662 | 60 | 2,428.4 |
| S1-17-16K base | 256 | 15,798 | 62 | 1,838.4 |
| S1-17-16K ref | 128 | 15,798 | 124 | 2,488.1 |
| S1-17-32K base | 256 | 32,249 | 126 | 3,964.3 |
| S1-17-32K ref | 128 | 32,249 | 252 | 2,551.3 |
| S1-17-64K base | 256 | 64,999 | 254 | 4,047.7 |
| S1-17-64K ref | 128 | 64,999 | 508 | 2,606.8 |

Chunk 256 gives 3,693 to 4,189 tok/s at 8K to 64K except S1-17-16K (1,838 tok/s, single run, cause not established; defect D9). Chunk 128 gives 2,428 to 2,607. Chunk 1,024 gave 2,720 against 2,053 at chunk 256 on 1,051 tokens, with different greedy output (S1-09). The upstream 16,384 default chunk (P-08) did not run, and the external 31,466 tok/s reference was not reproduced or tested.

## 5. Long-context numerical correctness

| Check | Result |
|---|---|
| S1-17 prefill 256 vs 128, greedy 32 tokens | 8K: diverged at index 17 (recorded). 16K: identical. 32K: identical. 64K: identical over 1 token. 128K and 256K: not run |
| S1-12 retrieval at 8K | pass, 2 of 2 |
| S1-18 retrieval at 8K and 32K | pass, 4 of 4 |
| S1-13, S1-14 | pass, 3 of 3 each |
| S1-19 coding tasks | pass, 4 of 4 |
| S1-06 forced-score agreement | fail, no evidence produced |
| S1-09 prefill-chunk dependence (1,024 vs 256, ramp_1024, 64 tokens) | fail, ids differ at token 32 |

S1-09 diagnosis (diagnostic cells, thresholds unchanged), teacher-forced at stream position 1,083 on the chunk-1,024 greedy stream:

| Chunk | top-1 | top-2 | Margin |
|---|---|---|---:|
| 1,024 | 1,149 (-0.6704) | 1 (-0.7192) | 0.0488 nats |
| 256 | 1 (-0.5438) | 1,149 (-0.8721) | 0.3283 nats |

Over all 64 forced rows: max |dNLL| 0.5072 nats (position 1,114), max |dlogprob| 2.7134, verdict SUSPECT (0.05 to 1.0 band). The flip is a near-tie at chunk 1,024, and the chunk size moves the distribution beyond the 0.05-nat bound.

## 6. Memory allocation (A6 items)

Whole-device figures are `nvidia-smi` samples (baseline used 993 to 1,013 MiB, total 32,607 MiB). Engine figures come from `engine.log` and the server header of the same runs. KV type is stated per row because M-06 and M-07 ran at fp16, not NVFP4.

| A6 item | Measured |
|---|---|
| GPU baseline | 993 to 1,021 MiB used before load, across all cells |
| Model load allocation | solo generate, R0: weights share on `cuda0` 20,590,321,152 B of 21,130,665,472 B total, 540,344,320 B (Q8_0 head) in RAM; serve, R0: `loaded 19.4GiB 4.8s cuda0=18.9GiB ram=0.5GiB`; load total 20,846,793,216 B (64-slot serve) |
| Expert residency and displacement | 10,240 of 10,240 slots in VRAM, 16.88 GiB (`experts live in VRAM 16.9 GiB (100%)`), profile-ranked, no eviction. Elastic KV displaces the cache's last slots until a request needs them: 1,062 slots (1.75 GiB) native nvfp4 64-slot ctx 8,192; 3,493 (5.76 GiB) MTP fp16; 3,262 (5.38 GiB) DFlash2 fp16; 10,240 (40.68 GiB) MTP fp16 ctx 32,768; 113 (0.19 GiB) 2-slot. Prompt path borrows 355 cache slots (0.59 GiB) in generate mode and 208 (0.34 GiB) in serve |
| PLE residency | `PLE on, table 160003584 rows` of the pack, host mapped; token embedding Q8_0 515 MiB in mapped host memory, first 8,192 rows (17.0 MiB) in VRAM; PLE time 3.8 ms for a 1,051-token prefill, 107.6 ms for 64,999 tokens. M-10 records no VRAM figure for the PLE table itself |
| Per-slot backing | 0.06 GiB per slot at ctx 8,192 (also printed for ctx 32,768); engine `load: kv slot` 66,186,752 B for slots 1 to 63; first slot line: 101,838,336 B (R0, spec 0, nvfp4, 8,192 cells), 160,558,592 B (R0D, fp16, DFlash2). 64 slots in all: 3.88 GiB (3.95 GiB with solo) |
| Fixed runtime allocation | main K/V fixed part 73,591,296 B (fp16 fit); draft fixed 3,488 B (fp16 fit); verify window 97.8 to 98.1 MiB (up to 4 tokens), 148.2 MiB (16), 1,155.1 MiB (256, serve); checkpoint pool 63 checkpoints of 63.1 MiB plus one, 4,040 MiB page-locked host memory (64 slots), 1,199 MiB (2 slots); page-locked expert complement 0.34 to 17.55 GiB host |
| Main KV slope | fp16: 22,020 B/position, exact fit of 96,139,776 B at 1,024 cells and 795,142,656 B at 32,768 cells (M-01, M-06). NVFP4: not measured |
| Indexer allocation | inside the main K/V group; the 22,020 B/position equals 10 x 2,048 (K/V) + 1,280 (indexer, 10 x 128) + 256 (rope) + 4 (scores). The indexer is not reported as a separate engine line |
| MTP allocation | draft layer 262 MiB at ctx 1,024, 290 MiB (ctx 8,192, 2 slots), 340 MiB (nvfp4, 8,192), 352 MiB (fp16, 8,192, 64 slots), 409 MiB (ctx 32,768). Draft K/V: fp16 2,231,712 B (1,024 cells), 17,829,280 B (8,192), 71,306,656 B (32,768), exact slope 2,176 B/position; nvfp4 5,770,720 B at 8,192 cells |
| DFlash2 allocation | `dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81`, section 790,326,352 B, device 790,757,456 B (754.1 MiB); hc8 copies 347 MiB (R0D, and R0 without the MTP draft layer) against 360 MiB with it; engine free after load 7,123 MiB (64-slot fp16, ctx 8,192); M-09 peak 25,397 MiB, minimum free 7,210 MiB. DFlash2 K/V per position: not reported separately |
| Pool granularity | not measured (M-07 repeated the 32K point, no second position) |
| Batch-window workspace | serve: a read keeps 0.34 GiB of buffers of its own and lends no cache slot; verify windows as above; M-08 recorded only the S1-07 peak (22,325 MiB) and minimum free (10,282 MiB) |
| Peak and minimum free | per cell, whole device: S1-01 21,541 / 11,066 MiB; S1-04 21,733 / 10,874; S1-05 21,871 / 10,736; S1-07 22,325 / 10,282; S1-12 24,273 / 8,334; S1-13 24,047 / 8,560; S1-14 23,717 / 8,890; S1-17-8K 22,201 / 10,406; S1-17-16K 22,177 / 10,430; S1-17-32K 22,561 / 10,046; S1-17-64K 23,321 / 9,286; S1-02 25,397 / 7,210; S1-10 22,277 / 10,330; S1-11 22,315 / 10,292; S1-16 25,283 / 7,324; S1-18 26,033 / 6,574; S1-19 23,937 / 8,670; P-01 23,121 / 9,486; P-02 23,235 / 9,372; P-03 24,809 / 7,798; P-04 24,005 / 8,602; P-05 24,005 / 8,602; P-06 24,703 / 7,904. Window minimum: W1 v4 8,334 MiB (S1-12), W2 v5 6,574 MiB (S1-18), W3 v6 7,904 MiB (P-07) |

The engine's own "VRAM free with everything loaded" line appears in serve runs only: 10,447 MiB (2 slots, MTP fp16, ctx 8,192), 9,821 MiB (native nvfp4, 64 slots), 9,437 MiB (MTP nvfp4), 8,783 MiB (MTP fp16, 64 slots), 8,695 MiB (MTP fp16, ctx 32,768), 9,087 MiB (R0D, spec 0), 7,123 MiB (R0D DFlash2).

## 7. Context capacity

| Measurement | Value |
|---|---|
| Largest context run end to end | 65,536 max-context, 64,999 prompt tokens prefilled in 508 chunks (chunk 128) and 254 chunks (chunk 256), solo generate, MTP, fp16 KV; peak 23,321 MiB, minimum free 9,286 MiB; 1 token generated |
| 128K and 256K | not run (S1-17-128K, S1-17-256K) |
| Engine elastic-KV estimate, 64 sessions x 8,192, fp16 or nvfp4 | about 524,288 cells (equal to full context) before the expert cache reaches the 335 or 336 slots a prompt chunk needs |
| Same, 64 sessions x 32,768, MTP fp16 | about 1,006,080 cells of 2,097,152 at full context |
| Same, 2 sessions x 8,192 | about 16,384 cells (full context) |

The elastic-KV figures are the engine's estimate with the expert cache treated as reclaimable. No allocation test reached them, and six full 256K contexts were not attempted (the directive forbids it on this baseline). `CONTEXT_MEMORY_MODEL.md` section 9 and `tools/phoenix/memory_slopes.py --measured` carry the model inputs updated from these numbers.

## 8. Remaining engine and evidence defects

| ID | Cell | Defect | Class |
|---|---|---|---|
| D1 | S1-06 | `--diag-logits` is accepted but writes no file when MTP drafting is on (`--spec 2`, 9 of 10 drafts accepted); its "no drafting" path never ran. Producing the evidence needs a different engine argument, outside the approved scope. Gate blocked in v5 | engine, flag silently ignored |
| D2 | S1-09 | Greedy output depends on the prefill chunk: chunk 1,024 and 256 differ at token 32 of 64; teacher-forced max |dNLL| 0.5072 nats, SUSPECT | numerical result |
| D3 | S1-11 | Server returns no `usage.prompt_tokens_details.cached_tokens` (engine log shows 209 of 225 reused); a new chat with the same system prompt gets no cache hit (`pp=182/0c`) | API evidence gap and a real shared-prefix miss |
| D4 | S1-04 | The U7 generate path prints no `cut=` value; gate blocked, prompt-id half passes | engine instrumentation gap |
| D5 | S1-02, S1-16, P-03 | DFlash2 proposal log (patch 0021) covers solo windows only. Batched serve rounds are not logged (patch 0016 not carried), so verifier consumption is not shown; proposal-log half and `mtp_exact` gate blocked | engine instrumentation gap |
| D6 | S1-15, S1-20 | Blocked: no recoverable 100-prompt source; no Qwen4 rendering | inputs |
| D7 | S1-17 | 8K diverges between prefill 256 and 128 at generated index 17; 16K to 64K identical. The 64K comparison covers 1 token | recorded result, not gated |
| D8 | S1-08, S1-17-128K, S1-17-256K, P-08 | Not run | dependency on D1 and D2 |
| D9 | S1-17-16K | Prefill at chunk 256 ran 1,838 tok/s against 3,693 to 4,189 at the neighbouring sizes; single run, cause not established | performance anomaly |
| D10 | all serve benches | Bench client `decode_tok_s` is about twice the engine rate (uncorrected event span) | evidence tool, not the engine |

## 9. Operational repairs

- W1 attempt 1 refused: the freeze resolved the recipe ledger path against the PHOENIX tree while the launcher passed the authoritative ledger. The tree's ledger copy became a symlink to the authoritative ledger (copy kept as `tree-ledger-copy.pre-symlink.md`); the authoritative ledger was not changed (vllm:vllm 0640, inode 820033, nlink 3).
- v2 to v3: DFlash2 cells moved to their own layers after the independent cells, S1-02 and S1-16 converted to serve mode, proposal-log half blocked with its reason recorded.
- v3 to v4: S1-04 `cut=` gate blocked (D4).
- v4 to v5: every launching step runs under `stage1_validate.py guard`, which skips a step whose in-plan dependency did not pass, kills it 15 s before its timeout and records the exit code; gates run record-only and `gate-final` fails the plan after all steps. S1-06 gate blocked (D1). W1 cells that already had verdicts were not rerun.
- v5 to v6: W3 ran P-01 to P-06 as UNQUALIFIED measurements under the owner exception (`results/phoenix/reforge/W3_OWNER_EXCEPTION.md`, ledger lines 23369 and 23245). Each P verdict carries `qualification.status = UNQUALIFIED`, the exception and the failed prerequisites.
- Superseded manifests are kept under `.superseded-*` names with NOTE files on the host. Each package passed CPU stub certification before freezing.

## 10. Reading the performance numbers

W3 ran with S1-06, S1-09 and S1-11 failed, so no P cell is a qualified performance result, and each is a single request without a variance estimate. The DFlash2 cells S1-02 and S1-16 ran in W2 after S1-09 failed. The directive asks that performance be measured only where applicable correctness gates pass; the owner exception covers the P cells only. The 31,466 tok/s prefill figure remains an external reference, not a prediction for this engine.

## 11. Identities

| Item | Value |
|---|---|
| Upstream baseline | `a8c99e072946458da9744423202cb2d3795cefa9` |
| Engine | `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0`, `bin/basalt` sha256 `8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297`, closure 18 paths, `nix-store --verify-path` rc 0 |
| Pack R0 | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt`, sha256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`, 44,442,523,556 B |
| Pack R0D | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt`, sha256 `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141`, 45,241,546,237 B |
| Expert profile | `results/firstlight/expert-profile-qwen4exp-40x256.prof` (10,240 ranked pairs) |

| Package | Source commit | Archive sha256 | Host manifest sha256 | Plans executed |
|---|---|---|---|---|
| v2 | `f6da79d701b41bb6fc8dcb1fda084b1bd7a15360` | `1f252625ef912157eaaf912537c32f6f76ccaccbbc911d5075d903a2ec9abd55` | `4a2492d623b6025568551dd46031543a97b081f40c0fe921849ab3c901d7b33a` | W1 v2 `3fea3538...1698` (W2 `3c5ed25d...d73b`, W3 `62eb356f...09e9` never launched) |
| v3 | `7b260dc` | `a8f446ef4db6c0fce882d49fdbbdad41b39a6fbbfe6bfb6a4bc2ad2a056bec8e` | `1bc91dd9ce5e1911b8222e49e368970b39be4b30b811305de5cf6330b3683e2d` | W1 v3 `a075d859...c510` |
| v4 | `dbb772d` | `2ee64718747b9b42583b70509b45a4d0d42f5483cb307bb81ad4e640f419decd` | `362374b690ceaafb6dca5524bf4f0778bc5f029803413defc2a4da0eafd90c9a` | W1 v4 `642120c7c6dd429dab9c111bd5990588e9996b652c32921c0cf245e4d7deb035` (W2 `5aa9846a...e6a5`, W3 `d9416653...bae8` never launched) |
| v5 | `f1b8f2e` | `6a09a215c74b05f467bf91d041f0f613c6ef5619a5fde3243fa6ec88c5bf7d6b` | `81e47bb769cfe7806779926ee17d00500d0e22678828276c1500da44aa154ef5` | W2 v5 `ae30a5c2f4feec452f43b9e432d09dda7060f9494a68d8630201f7a79a9ce16a` |
| v6 | `ab4af95` | `f869a293687ac37d46b81e15e2a7fd21cdf74af64e06da7d2d011cdb10d0079e` | `eb4cb68eeebdf17fbb9737b9cff8f7cb562f8f6a9f6224838777430f6acd38ac` | W3 v6 `c9a67ac36592f55771ba5190c56b884c81b8eb8fe8c1f9a3cbb1b56883696263` |

Active host manifest: `/var/lib/foxfire/stage/ph-host-frozen-plans.json` (v6). v5 tree sha256 `ff7431527eadaa9837022775271ba6b9c077ff2c91fb5151f3cd8ee3b3c64e57`, v6 tree `d6078aec1dcb383abfbe50994614f8a9468a59df03c8dcbd9a87bd3a3fb2d417`. Host-freeze record commits on `reforge`: `5fbc9e0` (v5), `3e1efd2` (v6). The previous executable-package records (`phoenix-stage1-w1-v2` and earlier manifests) are non-executable.

Evidence on the Mac (not committed; `.agents/tasks` is ignored by git): `.agents/tasks/foxfire-ascension/stage1/evidence/`. Host sources were read only; `/var/lib/foxfire/repo` and the ledger were not touched.
