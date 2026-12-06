# Campaign G analysis correction 1

Append-only correction to `docs/CAMPAIGN_G_RESULTS.md` (window `cg-w1-r1`, evidence commit `ffedbb9`). The raw evidence, `analysis/` and the results document text are unchanged. New files are in `results/campaign-g-cg-w1-r1/analysis/correction-1/` (`correction.json`, `CORRECTION.md`, `gridlock-corrected.json`, `gridlock-corrected.md`, `SHA256SUMS`), produced offline by `tools/wildfire/campaign_g_reprocess.py`. The generator never writes under `raw/` and never overwrites a file with different content.

## 1. Done-line parser repaired

`spec_counters.parse_done_lines` now reads the real server format `[server] sN done  pp=P/Cc ...  tg=G R t/s [acc=A%] [dl=D] ttft=T s end=E` as well as the batch-mode `DONE ...` line. Each record carries `format: "batch"|"server"`. The server line prints a decode rate, not decode milliseconds, so the server record has `decode_ms_derived = generated / rate * 1000` and never a `decode_ms`. Batch-mode parsing is unchanged. Fixtures are byte copies of the real logs in `tests/wildfire/fixtures/campaign_g/` (sources and sha256 in its README).

## 2. Recovered no-speculation evidence

| arm | ctx | KV | spec | requests | server done lines | tg = client completion_tokens | decode t/s (server) | prefill t/s | ttft s | done gate (original / reparsed) | result |
|---|---:|---|---:|---:|---:|---|---|---|---|---|---|
| GL-M8K s0 | 8192 | **FP16** | 0 | 7 | 7 | yes, all 7 | 284.7 to 297.3 | 3021 to 4154 | 1.9 to 2.5 | fail / pass | recovered_no_speculation |
| GL-M128K s0 | 131072 | **NVFP4** | 0 | 3 | 3 | yes, all 3 | 287.8 to 294.8 | 3361 to 3406 | 38.3 to 38.9 | fail / pass | recovered_no_speculation |

Contracts checked per arm: banner `spec=0`, `ctx` and `kv` from the banner, one server line per request, `tg` equal to client `completion_tokens`, `pp` equal to client `prompt_tokens` with zero deviation, `end` equal to the client finish reason (`stop` or `length`), HTTP 200 for every request, and a clean shutdown (`[server] stopped`, returncode 0, not killed).

**KV precision differs between the arms.** The 8K arm used FP16 KV and the 128K arm used NVFP4 KV. Their similar decode rates are encouraging but do not establish context-length invariance under identical precision: context length and KV precision changed together. Establishing invariance needs both contexts at one precision.

**No MTP measurement exists** for either cell. The `mtp` commands never ran (the s0 arm failed the gate and the safe-stop rule ended the plans). Nothing is derived or inferred for MTP.

The client-side `decode_tok_s` in `bench.json` (582 for the first 8K request) is about twice the server rate for the reason in `docs/GRIDLOCK_TIMING_AUDIT.md`: it divides all completion tokens by a window that starts after the thinking tokens were generated. Use the server rates.

## 3. Timing accounting

See `docs/GRIDLOCK_TIMING_AUDIT.md`. The corrected tables are `analysis/correction-1/gridlock-corrected.md`. The single-session decode-active rates of 624, 816 and 1,332 tok/s come from dividing all generated tokens by an interval that starts after about half of them were generated. Warmed single-session decode is about 312 tok/s (s0) and 449 to 460 tok/s (MTP2). The 283 tok/s figure is the whole-request rate of one warm request.
