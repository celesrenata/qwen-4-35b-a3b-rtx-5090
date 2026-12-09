# Serving-path investigation: why basalt-bench reads a 32K prompt at 36K tok/s and generate at 18K

Status: sections 1 to 4 are source audit and design (CPU only, written before any matched measurement). Sections 5.x are marked PENDING-GPU. Nothing here is a measurement of the matched cells.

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

## 5. Results

### 5.1 Matched cells (C0 to C4, four arms)

PENDING-GPU.

### 5.2 Nsight pair (generate vs serve, 32K)

PENDING-GPU.

### 5.3 Attribution of the 36K versus 18K gap

PENDING-GPU. Fill from `attribution.json`: share of the difference explained by clock/scope (H1), chunk and residency (H3, H5), drafter (H4), checkpoints and restore (H6), Python layer (H7), kernels (H8), and the unexplained remainder.

### 5.4 Decision

PENDING-GPU. Kernel work is justified only if the matched cells still show a gap in kernel time after H1 to H7.
