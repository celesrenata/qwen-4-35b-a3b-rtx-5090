# Serving-path investigation: why basalt-bench reads a 32K prompt at 36K tok/s and generate at 18K

Status: sections 1 to 4 are the source audit and design written before measurement. Section 5 holds the measured cells (session b3-serve; the C1 generate cell could not run, see 5.1).

The directive (section 3 of the FOXFIRE revised request) asks for one explanation of the 36K versus 18K discrepancy before any further kernel work. Scope here: what each of `basalt-bench`, `basalt` (generate) and `basalt serve` does between "request arrives" and "prompt read", and a cell design that holds everything else equal.

## 0. Source audited

Basalt `a8c99e072946458da9744423202cb2d3795cefa9` (`pins/upstream.lock` `phoenix_baseline`) plus the 13 patches of `patches/basalt/series.integrated`, applied in order with `git apply --3way` onto a `git archive` export in a scratch tree outside the worktree (`/tmp/bsrc`, read only; all 13 applied). This is the source of the INTEGRATED engine (`/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0`, not present on this machine; not inspected as a binary). File:line below refer to that patched tree. The prompt-path files cited (`bench_main.cpp`, `generate/adapter.cpp`, `serve/*.cpp`, `qwen4exp/serve/qfn_*.cpp`, `qwen4exp/prefill/run.*`) are not touched by the INTEGRATED series patch list except through the prefill attention kernel (patch 0064), so the lines also hold for U7.

## 1. Figures and their sources

| Figure | Value | Source | What it measures |
|---|---|---|---|
| `basalt-bench` prefill, PHOTON-0 NVFP4 (R0M-KV), 32K | 36,142 tok/s engine | `PHOTON_RESULTS.md` section 0 table (l.10-16), raw `results/photon/raw/S2/v3-nvfp4.json` | bench `-p`, same session, `--prefill 16384` (real chunks 11,264), warm repetition, engine tok/s = (prompt - reused) / engine prompt ms (`bench_main.cpp:617`) |
| same, 32K prompt time | 922 ms warm (U7 NVFP4 1,426 ms, U7 INT8 976 ms) | `PHOTON_RESULTS.md` section 8 | engine prompt ms |
| `generate` refill, 32K | PHOTON-0 NVFP4 18.2K, U7 NVFP4 14.3K, U7 INT8 19.6K tok/s | `PHOTON_RESULTS.md` section 8 (l.218), session S4 | single request through `basalt` generate mode; the text does not say which clock (engine log line, PP lines or wall) |
| bench INT8 32K same session | 34,142 tok/s | `PHOTON_RESULTS.md` table | for the generate/bench ratio: INT8 19.6K vs 34.1K is 57%; PHOTON-0 NVFP4 18.2K vs 36.1K is 50% |
| AFTERBURNER bench, U engine, 32K warm | 29,687 engine (29,444 wall) vs "published" 31,173 | `AFTERBURNER_RESULTS.md` section 2 | 95.2% of the upstream published figure; the file says the serve-versus-bench-driver difference "was not investigated" |
| "Published" upstream figures | 32,715 (16K), 31,173 (32K), 28,785 (65K, issue #1400) | `AFTERBURNER_RESULTS.md` section 2 | "warm, second requests through the server" per that file; the source is upstream's table, not a local measurement |

API-visible serve figure: none found. `AFTERBURNER_RESULTS.md`, `PHOTON_RESULTS.md` and `results/photon/` were searched. `results/photon/` in this worktree holds only `sha256.txt`; the `raw/` tree it lists (including S4, the generate session) is not present, so the S4 logs could not be re-read. The only HTTP-level latency data in the repo are `GRIDLOCK_TIMING_AUDIT.md` (short chat requests: "0.2 s server prefill and ttft", 512-token completions) and AFTERBURNER's "wall" column, which is the bench driver's own wall clock (`bench_main.cpp:621`, first token to request wall) and not an HTTP client. No 32K API request on a FOXFIRE engine has been timed.

Consequence: 36K (bench, engine clock) and 18K (generate, unknown clock) have not been measured on the same prompt ids with the same flags, and no client-visible serve number exists. The ratio may be partly a clock difference (section 3, H1).

## 2. What each path does (file:line)

All three paths end in the same model call, `QfnSession::prefill_chunk` (`qwen4exp/serve/qfn_session.cpp:390`) and then `QfnEngine::slot_read` (`qfn_slots.cpp:343`). `basalt-bench` does not read the prompt itself: it starts the engine (`basalt --serve`) as a subprocess and sends `GEN` requests (`bench_main.cpp:1080`, `1195`). `basalt serve` is the Python server over the same binary run as `basalt --serve` (`serve/engine/process.py:353`, `src/program/cli/serve.cpp`). Only `generate` runs without `--serve`.

| Work item | basalt-bench | generate (`basalt`, no `--serve`) | serve (`basalt serve`) |
|---|---|---|---|
| Engine process | `basalt --serve`, one fresh process per decode set and per prefill depth in `--community` mode, else one process for all (`bench_main.cpp:1062-1080`) | one process per request | `basalt --serve`, long-lived (`process.py:353`) |
| Prompt origin | pre-tokenized ids from `prefill.ids` (before, body repeated to depth, after) plus 4 random nonce ids (`bench_main.cpp:1179-1191`); no tokenizer, no template | `--tokens`/`--tokens-file` ids (`cli/arguments.cpp:31-38`); no tokenizer | OpenAI request, Python renders the chat template; text sent as `GENT` so the engine tokenizes (`process.py:11`, `:2032`; engine tokenizer `serve/protocol.cpp:213-233`); `serve/prompt.py:45` tokenizes in Python only for paths that need ids |
| Timer start (engine prompt ms) | `r0 = Clock::now()` at `Request::restore` (`serve/request_restore.cpp:66`), before prefix lookup and checkpoint mount | `t0` at entry of the read function (`generate/adapter.cpp:99`) | same as bench (same engine) |
| Timer end | `prompt_ms` after the last `read_to` and `prompt_end` (`serve/request_prefill.cpp:96`); excludes the first decode window; reported in `DONE` (`request_finish.cpp:115`) | `tm.prompt_ms` at `adapter.cpp:190`, after the one-token decode window of the last prompt token (`adapter.cpp:176`), so it includes a decode window and its drafter/verify setup | as bench |
| Rate formula | `(prompt - reused) / prompt_ms` (`bench_main.cpp:617`); wall rate `prompt / first_token_s` (`:621`) | `PP` progress lines `(at - reuse) / ms` (`adapter.cpp:112-117`) and the log line `batched prefill N tokens in MS ms` (`adapter.cpp:158`) | `prompt N tokens = R reused + X read in MS ms (T tok/s)` log (`request_finish.cpp:131`); client sees HTTP TTFT |
| Prefix and cache reuse | prompt cache on (`prompt_cache = 6`, `options.hpp:155`); the 4 nonce ids stop a match (`reused` = 0, AFTERBURNER l.67); matching and `restore_begin` still run (`request_restore.cpp:66-130`) | `reuse` argument (`adapter.cpp:87`), 0 for a fresh process; no cache machinery | prompt cache and conversation cache on; a real client reuses a prefix; a cold cell has `reused` = 0 |
| Chunk geometry | `--prefill 16384` pinned in PHOTON/AFTERBURNER runs; the engine's effective chunk is `m.T` (11,264 in PHOTON), first chunk `head` (`prefill/run.hpp:37`, `:61`; `qfn_read.cpp:95`, `:159-167` `one_card_chunks`) | the whole prompt as one `PrefillRequest` of `n - 1` tokens (`adapter.cpp:128`, `:157`); the same internal chunking applies; its `--prefill` value comes from the generate command line, which PHOTON S4 does not state | as bench; `plan_prompt_grid` (`serve/session_engine.cpp:1581`, `prompt_window.hpp:85`) adds grid slices only with batch or admitted slots, so with `--max-running 1` the grid is 0 |
| Read parts and checkpoints | `read_to` is called for `root_at`, `media_at`, `turn_at`, `n - 1` (`request_prefill.cpp:89-94`); `turn_at` from the template's last turn token (`:48`), `root_at` needs a system prompt of >= `--prompt-cache-root` 2,048 tokens (`:65`, `options.hpp:175`); each stop builds a conversation checkpoint of the model's running state; the final part of <= 64 tokens (`short_read`, `qwen4exp/options.hpp:132`) goes through verify windows (`qfn_slots.cpp:395-410`, `session_engine.cpp:1530`) | one part, no checkpoint | as bench; checkpoints are what the next turn of a chat resumes from |
| Drafter priming | `mtp.begin_request(ids, last+1)` per request (`qfn_slots.cpp:378`); `dflash2.note_prompt` if DFlash2 (`:381`); `mtp.prefill` per verify window of short parts (`:453`); the batched path feeds the drafter its rows inside `QfnRead` | same engine calls via `QfnSession`, with the generate command's `--drafter`; the final `decode_window` is also timed (`adapter.cpp:176`) | as bench |
| PLE operations | `set_ple_warm(ids, ...)` starts the next chunk's PLE rows reading on a thread (`qfn_slots.cpp:386`); `warm_ple_products(rows)` loads cuBLAS kernels for new row counts on first use (`prefill/run.cpp:36-43`); PLE rows come from RAM with `--ple-io ram`, from SSD otherwise (`run.cpp:30-32`) | same | same |
| Graph preparation | 48 captured layer graphs for decode (`generate.cpp` header comment), built at engine start, before the first request; the prefill path launches kernels directly (no capture per chunk) | same, but the process is new per request so any lazy first-use setup (cuBLAS kernel load, `warm_ple_products`) is inside the one request | engine start builds them once; a long-lived server amortizes lazy setup |
| Loan and refill of expert cache | `QfnRead::lend` takes cache slots for the chunk buffers (`qfn_read.cpp:113`), `pool_yield_read` frees idle conversations first (`session_engine.cpp:814`); `refill` puts experts back after the prompt (`qfn_read.cpp:69`); `read_finish` at `end_prompt` (`qfn_slots.cpp:463`, `qfn_session.cpp:401`) | same engine code, run once; the refill after the prompt is inside the next call, outside `prompt_ms` | as bench |
| Residency | expert profile and `--ple-io` from flags; 10,240 experts resident in PHOTON runs | flags of the generate command (not recorded for S4) | flags of the service unit |
| Scheduling | single solo request; no batch windows | none | HTTP thread, request queue, `--max-running`, batch rounds (`serve/batch_round.cpp`); with max-running 1 solo path |
| Post-prompt usage seed | `seed_usage_from_prompt` after `end_prompt` (`qfn_session.cpp:414`), solo only; outside `prompt_ms` | same | same |
| Client-visible latency | `first_token_s` from the driver's pipe (`bench_main.cpp:621`) | process wall | HTTP: socket accept, JSON parse, template, `GENT`, SSE first chunk (`handler.py:1297` completions) |

What this table already shows. Bench and serve run the same engine process with the same `read_to`/checkpoint code, so any bench-versus-serve difference sits in the Python layer (template, tokenization of text, scheduling) and in whether a real client's prompt triggers checkpoints and cache reuse. Generate differs from both: one read part, no checkpoints, a timer that includes the final decode window, and a new process per request.

## 3. Hypotheses (ordered by what the source supports)

Each names the measurement that decides it. None is assumed true.

| ID | Hypothesis | Predicts | Decided by |
|---|---|---|---|
| H1 | The 18.2K figure uses a different clock (process wall, or a rate including the decode window and lazy setup) than the 36.1K engine figure | generate's own `PP` line and `batched prefill` log give about the bench rate; only a wall or `prompt_ms` that includes `adapter.cpp:176` and startup gives 18K | cell `generate` with `PP`, log line and process wall all recorded |
| H2 | Cold-process one-time work (cuBLAS kernel loads via `warm_ple_products`, first-touch of lent slots, graph/stream setup) lands inside the single generate request but not in a bench warm repetition | generate in a fresh process is slower than a second generate request in the same process; the gap is milliseconds to a few hundred ms, not a 2x | engine arm, request 1 vs request 2 in one process (extra repetition cell) |
| H3 | Chunk geometry differs: generate runs a different effective `--prefill` (auto vs 16384, 11,264 effective) | different chunk count and sizes in `engine.log` and `PP` lines | effective chunk read from the log in every arm, identical by design |
| H4 | Drafter setting differs (`--drafter mtp` vs none, or drafter priming per chunk in one path only) | per-chunk ms differ in the drafter category of the Nsight pair | cell C1 (drafter off) and the Nsight category table |
| H5 | Residency differs (generate with fewer resident experts or `--ple-io` from SSD) | `engine.log` expert slot count and PLE read times differ | residency recorded from the engine log of each arm |
| H6 | Prefix and checkpoint work in serve (root/turn checkpoints, `restore_begin` matching, `mtp` verify windows for the tail) is not in bench's `prompt_ms` scope or is cheaper than for a real chat prompt | `prompt_ms` minus the sum of PP chunk times is large in serve | `gap_engine_chunks_ms` in `attribute.py` |
| H7 | The Python layer (template, HTTP, SSE, GENT tokenization of 32K tokens by the engine tokenizer) adds client-visible time not in any engine figure | `client_ttft_ms - engine_prompt_ms` of tens to hundreds of ms at 32K | `gap_client_engine_ms` in `attribute.py` |
| H8 | A real kernel-level difference between the paths (different attention kernel dispatch, `prompt_attn_warp_kernel` vs older kernel; INT8 vs NVFP4 KV) | Nsight pair shows different kernels per chunk | Nsight pair, section 4.3 |

Priority: H1, H3, H5 are checkable from logs alone and come first. The directive's instruction not to assume more kernel optimization is needed stays in force until H1 to H7 are excluded.

## 4. Cell design

### 4.1 Controlled variables (identical in every arm of a cell)

Defined in `results/revised/serving/run_cells.py` (`CONTROLLED`) and enforced by one `engine_args()` for all four arms.

| Variable | Value | Why |
|---|---|---|
| Prompt token ids | one ids file, 32,768-token target; serve gets the text whose `/tokenize` equals the ids (checked, cell aborts if not equal); bench is given the same ids as its `body` with a one-token `pre` and `post` (the file needs three lines), so it differs by its own 4 nonce ids and the 2 template tokens (the `prompt` count differs by 6; ids otherwise identical) | token-ID identity is the directive's first condition |
| Cache state | cold: fresh engine process per arm and repetition; `reused` = 0 asserted from `DONE` | removes prefix reuse |
| Prompt-cache setting | `--prompt-cache 6` explicit; variant C2 uses 0 | checkpoint construction is a named cost |
| Effective chunk | `--prefill 16384` in every arm; effective chunk (11,264 expected) read from the log and must be equal across arms; variant C3 pins 11,264 | geometry |
| Drafter | `--drafter mtp` in every arm; variant C1 `off` | priming |
| KV format and pack | `--kv nvfp4`, R0M-KV pack, INTEGRATED engine | the engine under test |
| Residency | all experts resident (10,240 slots, profile `qwen4exp-40x256`), `--ple-io ram`; slot count and free VRAM read from `engine.log`, must match | residency |
| Context and slots | `--max-context 262144`, `--max-running 1` | no batch windows or grid slices |
| Decode | `max_new` 1 in every arm; decode time excluded from prompt rate | the question is the prompt path |
| Sampling | greedy, `--seed 1` | determinism |
| GPU state | same session, 575 W cap, SM and memory clocks sampled before and after each arm | session conditions moved AFTERBURNER's absolute rates |
| Arm order | engine, bench, generate, serve, then reversed, in one session | order and thermal effect |
| Repetitions | 3 cold repetitions per arm; reported as median and range, not as independent samples | reproducibility, not statistics |

Cells: C0 base; C1 drafter off; C2 prompt cache 0; C3 chunk 11,264; C4 16K prompt. Each variant changes exactly one variable from C0 (`tests/revised/test_attribute.py::test_matrix_changes_one_variable`).

### 4.2 Measured per arm

- Engine prompt ms: `DONE` field 3 (`request_finish.cpp:115`) and the `prompt N tokens = ...` log line for engine and serve; the `batched prefill K tokens in MS ms` log lines and `PP` lines for generate; bench's `t/s engine` line.
- Client-visible: HTTP TTFT (first SSE data event) and total for serve; first `T` line time for the engine arm; process wall for generate; bench's `first_token_s`.
- Per chunk: differences of cumulative `PP at total ms` lines (`attribute.chunk_ms_from_pp`).
- Derived (`attribute.py`): `engine_tok_s`, `client_tok_s`, `gap_client_engine_ms = client_ttft - engine_prompt`, `gap_engine_chunks_ms = engine_prompt - sum(chunk ms)` (restore, checkpoints, drafter priming, loan/refill, `end_prompt`), ratios to bench.
- Recorded context: expert slots, free VRAM, effective chunk, drafter acceptance line, GPU clocks.

### 4.3 Nsight Systems pair (one, 32K)

`results/revised/serving/nsys_pair.sh`: generate and serve (cold, one request, `max_tokens` 1) on identical ids and flags under `nsys profile --trace=cuda,nvtx,osrt --sample=none`. Output: `cuda_gpu_kern_sum` CSV per arm, categorized by kernel-name regex (the engine has no NVTX ranges; same method as `AFTERBURNER_RESULTS.md` l.119), plus GPU wall minus busy time (idle), and the per-category difference `serve - generate` (`attribute.nsys_pair_diff`). Same session as the cells, after them. It refuses to run without both gate markers.

### 4.4 Execution constraints

GPU only after `python3 tools/infra/gpu_gate.py` on the r0mkv and integrated `gpu-done.json` markers exits 0 (neither existed at design time). Session shape: stop `inkling2-rtx`, run under `flock /run/foxfire-gpu.lock`, deadman timer, restore and verify ExecStart identity `d1d79869788401f4` and `/v1/models` (wrapper `results/revised/scripts/session_r0mkv.sh`). No rebuild; the INTEGRATED binary only.

### 4.5 Dry run (CPU, now)

`python3 results/revised/serving/run_cells.py --dry-run` prints the plan (controlled variables, per-cell differences, the four commands) and runs the serve client against a local stub HTTP server, feeds canned engine-shaped log text through the parsers and emits the attribution as JSON. Engine numbers in it are placeholders marked `synthetic`; only `stub_client` was measured. `--run` without passing gate markers exits 3.

### 4.6 Not yet verified against the binary

The `GEN` request line in `engine_request()` and the exact command-line flag spellings (`--drafter`, `--max-running`, `--ple-io`, `--prompt-cache`, `--tokens-file`, `--max-new`, `--greedy`) are taken from the protocol header (`process.py:5`) and `cli/arguments.cpp`; they are not exercised until the GPU session. `/v1/completions` accepts text only (`handler.py:1304-1311`), which is why the serve arm needs the detokenized text and a `/tokenize` round-trip check.

### 4.7 Corrections after reading `--help` of the INTEGRATED binary (CPU step, no engine started)

`basalt --help` and `basalt-bench --help` (read-only, no GPU) change four items of 4.1 and 4.6; `results/revised/serving/run_cells.py` implements the corrected forms and `exec/ambiguities.md` A24 to A27 records them.

- Generation is `basalt generate --model FILE --tokens-file IDS --max-new 1`, not `basalt ARGS`. `--max-running` and `--prompt-cache` are serve-only, so the generate arm drops them (it has no conversation cache, so a cold run is the same state).
- `--seed S` enables sampling. No arm passes it; every request is greedy. The seed is recorded only.
- `--drafter` takes `dflash2` or `mtp` only. The "drafter off" variant C1 is `--spec 0` (no speculation); the arms keep `--drafter mtp`.
- `basalt-bench` takes `--model` itself and passes every other flag to the engine; it sizes `--max-context` itself, so that flag is not passed to it.

## 5. Results
Measured in GPU session b3-serve on esnixi (INTEGRATED engine, R0M-KV pack, NVFP4 KV, 575 W, 31,177 MiB free before each arm). Raw data: `results/revised/serving-results/` (`attribution.json`, `runs.jsonl`, `arms/`, `nsys_pair/`). Three cold repetitions per arm; ranges are across repetitions, not independent samples.

### 5.1 Matched cells (C0 to C4, four arms)
Same token ids (32,768; C4 16,384), cold (`reused` 0 in every run), `--prefill 16384`, `--drafter mtp`, `--kv nvfp4`, all 10,240 experts resident, `--ple-io ram`, `max_new` 1. Engine and serve used chunks of 16,384 + 16,383 (C3: 11,008 + 11,008 + 10,751). The C1 generate cell could not run: for this pack plain generate requires `--spec` of 2 or more, only serve accepts 0. All other cells were measured.

Engine prompt time and rate (rate = prompt tokens / engine ms), median of 3:

| Cell | variable | engine arm | serve (engine clock) | generate | bench (own token count) |
|---|---|---|---|---|---|
| C0 base | MTP drafter, spec 8, prompt-cache 6 | 1,484 ms, 22.1K tok/s | 1,482 ms, 22.1K | 1,599 ms, 20.5K (range 1,593 to 1,623) | 2,385 ms for 65,534 tokens, 27.5K |
| C1 | `--spec 0` | 865 ms, 37.9K | 868 ms, 37.8K | cannot run | 1,773 ms for 65,534 tokens, 37.0K |
| C2 | prompt-cache 0 | 1,487 ms, 22.0K | 1,485 ms, 22.1K | 1,625 ms, 20.2K | 2,400 ms, 27.3K |
| C3 | chunk 11,264 | 1,502 ms, 21.8K | 1,501 ms, 21.8K | 1,624 ms, 20.2K | 2,432 ms, 26.9K |
| C4 | 16K prompt | 738 ms, 22.2K | 738 ms, 22.2K | 850 ms, 19.3K | 753 ms for 16,386 tokens, 21.8K |

Client-visible time to first token:

| Cell | engine arm (stdin protocol) | serve (HTTP, SSE) | bench |
|---|---|---|---|
| C0 | 1,501 ms | 7,425 ms (4.4K tok/s) | 2,409 ms |
| C1 | 878 ms | 6,225 ms | 1,790 ms |
| C2 | 1,503 ms | 6,926 ms | 2,421 ms |
| C3 | 1,517 ms | 6,773 ms | 2,455 ms |
| C4 (16K) | 749 ms | 6,714 ms | 765 ms |

Generate has no client. Its figures are engine lines (`basalt generate: prefill N tokens in K chunks, X ms`) and process wall. Its own summary printed `prefill 32767 tokens in 1,728 ms -> 18,967 tok/s (time to first token 5,241 ms)` and `MTP prompt 636 ms` in a C0 run, and `prefill 32767 tokens in 1,770 ms -> 18,509 tok/s (time to first token 5,350 ms)` in the nsys run.

Matching defects:
- In C0 to C3 the bench arm reports 65,534 prompt tokens (about 2 x 32,767), not 32,768. Its absolute milliseconds are not comparable with the other arms; its rate is. In C4 the counts match (16,386 vs 16,384) and the rates agree (bench 21.8K, engine 22.2K).
- The generate arm parser records one 32,767-token chunk although generate reports 2 chunks, so there is no per-chunk table for generate.
- Serve client time exceeds the server's own clock by 5.3 to 6.0 s in every cell, including 16K (6.0 s).

### 5.2 Nsight pair (generate vs serve, 32K)
GPU kernel time, cold, 32K, `max_tokens` 1 (`nsys_pair/attribution.json`):

| Category | generate | serve | serve minus generate |
|---|---|---|---|
| dense GEMM | 176 ms | 308 ms | +132 |
| attention | 155 ms | 271 ms | +116 |
| copy/memset | 368 ms | 641 ms | +274 |
| GDN/SSM | 86 ms | 151 ms | +65 |
| other | 72 ms | 120 ms | +48 |
| PLE | 6 ms | 11 ms | +5 |
| expert GEMM | 3 ms | 3 ms | 0 |
| total | 865 ms | 1,505 ms | +640 ms |

Kernel instance counts in serve are exactly twice generate's (640 vs 320 int8 GEMM launches, 40 vs 20 attention launches) with the same kernel names in both. The difference is a second pass of the same kernels, not a different kernel. Generate reported `MTP prompt 650.6 ms` in that run, and the serve-minus-generate kernel total is 640 ms. The generate kernel total (865 ms) equals the C1 spec-0 engine prompt time (865 ms), so generate's trace appears to hold the main prefill but not the drafter-priming pass, while serve's holds both. Why generate's trace lacks the second pass was not investigated.

### 5.3 Attribution of the 36K versus 18K gap
The ~36K figure is reproduced by C1, the no-speculation cell (bench 37.0K, engine 37.9K). The ~18K figure is reproduced by generate's own `prefill ... tok/s` line (18.5K to 19.0K). Same ids, cold, 32K.

Waterfall for 32,768 tokens, from C1 engine (865 ms) to generate's printed prefill (1,728 ms), 863 ms in total:

| Step | ms | Share | Evidence |
|---|---|---|---|
| Drafter on: MTP priming of the prompt (`--spec 8` instead of 0) | +619 | 72% | C0 engine 1,484 vs C1 engine 865; serve alike (1,482 vs 868); generate logs `MTP prompt` 636 ms; nsys serve minus generate 640 ms |
| generate path versus engine/serve path at identical settings | +115 | 13% | generate 1,599 vs engine 1,484 ms (range 1,593 to 1,623); also +138 in C2, +122 in C3, +112 in C4 |
| generate's printed `prefill` line versus its `basalt generate: prefill` line | +128 | 15% | 1,728 vs 1,599 ms; not decomposed |
| Total | 863 | 100% | |

Hypotheses of section 3:
- H1 (clock or scope): the two figures differ by setting (speculation off vs on), not by clock. Generate's own two prefill lines differ by 128 ms.
- H3 (chunk geometry): excluded. C3 (11,264 chunks) changes engine time by 1.2% (1,502 vs 1,484 ms), and C4 gives the same rate at 16K.
- H4 (drafter priming): confirmed, dominant (72%).
- H5 (residency): excluded as a cause. Every arm had 10,240 of 10,240 experts resident.
- Prompt cache (C2, 0 vs 6): no effect (1,487 vs 1,484 ms).
- H6 (checkpoints, restore, other engine work): `gap_engine_chunks_ms` is 2 to 5 ms in the engine arms, so no such work is visible.
- H7 (Python and HTTP layer): confirmed for serve. The server log says `pp=32768 1.5s 21622t/s ttft=1.5s` while the client saw 7.4 s. The 5.3 to 6.0 s lies outside the engine prompt and does not scale with prompt length (6.0 s at 16K). Template, tokenization, HTTP and SSE were not timed separately, so the split inside the layer is open.
- H8 (kernels): no evidence. Both traces hold the same kernels; the pair differs by a second pass.

Not explained: the 115 ms generate-versus-engine difference and the 128 ms between generate's two clocks (together 28% of the gap); the 5.3 to 6.0 s client-layer time in serve; why generate's kernel trace lacks the drafter pass; and generate's time to first token (5.2 to 5.3 s against a 1.7 s prefill), of which the drafter priming (0.64 s) explains only part.

### 5.4 Decision
Kernel work is not justified by these measurements. About 72% of the gap between 36K and 18K tok/s is the MTP drafter's prompt priming (about 620 to 650 ms per 32K prompt), which the no-speculation 36K figure omits. With the drafter on, prefill is about 22K tok/s in the engine and in serve at the same engine time. The remaining 28% sits in the generate path (115 ms plus 128 ms), not in a different kernel. The largest practical item for the integrated baseline is client-visible latency through `serve`: 7.4 s against 1.5 s of engine time at 32K. It needs per-stage timing in the serve layer before anything is changed. Reducing drafter-priming cost (for example overlapping it with the last prefill chunk) is a design change and is not made here.
