# SPECTRE: speculative counters of the control engine

Source: `third_party/basalt` at `53aa09a6` (series `patches/basalt/series`, the control). Paths are under `src/models/qwen4exp/` unless they start with `src/`. Nothing here was measured on a GPU. The parser is `tools/wildfire/spec_counters.py`.

## How a round works (generate mode, `load/decode.cpp`)

One round is one verifier call (`ver.run`, line 280) on a window of T tokens: the last committed token plus T-1 drafts.
* `T` starts at the MTP depth `S_mtp` (line 226) and shrinks while the drafter's cumulative confidence rule (`draft_keep`, line 246) says the next draft is unlikely. The first window is always T=1 (line 249).
* The prompt-lookup drafter (`sfx.propose`, line 253) may replace the drafter's window with a lookup window up to `o.spec` wide, when `DraftPolicy::choose` says it pays (lines 256-257, `src/spec/draft_policy.cpp:118`).
* The verifier accepts the longest matching prefix, `a` drafts (line 292), and always yields one more token, so a window commits `a+1` tokens (`ver.commit(a + 1)`, line 301).
* `o.spec` is the verifier width. `--spec 2` with prompt lookup on (the default, `--suffix-draft 3`) becomes `mtp_max_t = 2`, `spec = min(2 + 2, 8) = 4` (`cli/options.cpp:161-166`). The `of 4` in `29 rounds of 4` is that width, not the MTP depth.

## The twelve requested counters

| # | Counter | Existing source | Where it is printed or exposed | Status |
|---|---|---|---|---|
| 1 | Verification calls | `rounds`, `++rounds` at `load/decode.cpp:305` | `speculation` line, `cli/report.cpp:99-100`. Server: `++sl.windows`, `src/program/serve/batch_round.cpp:213`, `DONE ... [windows]` (`src/program/serve/request_finish.cpp:84-91`) | present |
| 2 | MTP proposals | `drafts_total - sfx_drafts` (both exist: `decode.cpp:306`, `:309`) | not printed as such. The `speculation` line gives drafts offered of both sources together; the `suffix drafts` line gives the lookup part. Patch 0004 prints the non-lookup part (`spectre counters`). `/metrics` `basalt_draft_tokens_total` is both sources together (`serve/prometheus.py:202-203`) | derived (log), present with 0004 |
| 3 | Prompt-lookup proposals | `sfx_drafts += T - 1`, `decode.cpp:309` | `suffix drafts` line, `report.cpp:107-108` (`drafts accepted X of Y`; only when `--suffix-draft > 0`). Server: `from_sfx` in `--draft-log` lines, `src/program/serve/session_engine.cpp:1019` | present in generate mode and in the server's draft log; absent in `/metrics` |
| 4 | Accepted proposals by source | lookup: `sfx_ok += a`, `decode.cpp:309`. MTP: `drafts_ok - sfx_ok` | `suffix drafts` line (lookup); the rest derived. 0004 prints both | present (lookup), derived (MTP) |
| 5 | Rejected proposals | `drafts_total - drafts_ok` | derived from the `speculation` line (`drafts accepted X of Y`). `/metrics`: offered minus accepted | derived |
| 6 | Bonus tokens | one per window by construction (`a+1` committed for `a` accepted drafts), so it equals `rounds` | not a counter; implied by `tokens per round = (drafts_ok + rounds) / rounds` (`report.cpp:101-102`) | derived |
| 7 | Committed tokens | `drafts_ok + rounds` (the engine's own `tokens per round` numerator) | `speculation` line; the delivered count is the length of `output  :` (`decode.cpp:312`) | derived. Engine committed and delivered differ when the last window is cut (counter 8) |
| 8 | EOS-truncated windows | the loop stops pushing at the first EOS (`decode.cpp:312-314`) and `break`s (`:319`), but `rounds`, `drafts_ok` and the histograms were already updated (`:305-309`) | **absent**. Log-derived substitute: `committed - delivered` (`spec_counters.py`). Patch 0004 prints `windows cut short by EOS`, `tokens not delivered` and `tokens cut by --max-new` | absent, derived, present with 0004 |
| 9 | Actual verification width | `window_hist[T]`, `++window_hist[(size_t) T]` at `decode.cpp:261` | `window sizes` line, `report.cpp:103-105` (`T1:2 T2:26 ...`). Server: `T` of the `W` lines in `--draft-log`. The verifier's capacity is logged at `decode/verify/lifecycle.cpp:399` (`window up to 4 tokens, 97.7 MiB`) | present (generate); present with `--draft-log` (server) |
| 10 | Draft latency | `mtp.ms_draft`, `decode/mtp/draft.cpp:181`; `mtp.rounds` counts drafter calls (`:182`) | `mtp` line, `report.cpp:147-148` (`ms/round drafting (N rounds)`). The prompt-lookup proposal has no timer | present (MTP), absent (lookup) |
| 11 | Verification latency | components `ver.ms_wait`, `ms_pool`, `ms_host` (`decode/verify/execution.cpp:139,215,231,335,351`) | `verify window` line, `report.cpp:113-117` (ms per round, as components; no single total per window). Server: `window_ms` column of `--draft-log` (`session_engine.cpp:1019`: launch to accept) | components present; total per window absent in generate mode, present in the server's draft log |
| 12 | Commit and rollback latency | `ver.ms_commit`, `decode/verify/commit.cpp:242` | `verify window` line, `commit` column. The commit is asynchronous (`set_commit_async`; `wait_commit` at `decode.cpp:344`), so this is the host-side time only. **Rollback has no counter**: a rejected draft needs no separate rollback in this engine, the commit keeps `a+1` rows (`ver.commit(a + 1)`) | commit present; rollback absent |

## Other speculation counters worth knowing

* `accepted per round` histogram (`report.cpp:109-111`, `decode.cpp:308`): index `a`, sized `o.spec`, so with a verifier width of 4 it shows `0:` to `3:`.
* Prometheus (`serve/prometheus.py:202-205`): `basalt_draft_tokens_total` and `basalt_draft_tokens_accepted_total` (from `DONE` fields `drafts offered` and `drafts accepted`, `batch_round.cpp:212-213`). No source split, no EOS, no latency. `basalt_generation_tokens_total` counts delivered tokens.
* `--draft-log FILE` (`flags.cpp:134`): in server mode one `W <T> <accepted> <from_lookup> <pre_ms> <window_ms> <post_ms> [confidences]` line per window (`session_engine.cpp:1016-1020`). `pre_ms` runs from round start to launch, `window_ms` from launch to the accept decision, `post_ms` from there to the end of the round (commit and the next draft). The generate-mode loop does not write it. `spec_counters.py --draft-log` parses it.

## What patch 0004 adds

`patches/basalt/0004-qwen4exp-spectre-counters.patch` (series `series.spectre`, flake output `basalt-spectre-candidate`) adds one line after `print_speculation` in generate mode and changes nothing else. Existing lines, counter names and the control series are untouched.

```
spectre counters         non-lookup windows N (T>1), drafts accepted A of B; lookup windows N, drafts accepted A of B; windows cut short by EOS N (K tokens not delivered), tokens cut by --max-new M
```

Still absent after 0004: a timer for the lookup proposal, a single verify latency per window in generate mode, a rollback counter. The server's `--draft-log` gives the per-window split of `window_ms` and `post_ms`; the baseline harness (`wf-03`) uses generate mode for fixed prompts, so per-window latency there is the component line only.
