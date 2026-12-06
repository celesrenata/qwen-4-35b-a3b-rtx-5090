# GRIDLOCK timing-boundary audit

Scope: the four anomalous single-session rates in Campaign G window `cg-w1-r1`. CPU-only reanalysis of `gl-a-s0-up`, `gl-b-s0-up`, `gl-b-mtp2-up` (`requests.json` and `server.stdout`, copied as fixtures in `tests/wildfire/fixtures/campaign_g/`). Code: `tools/wildfire/gridlock_accounting.py`. `gridlock_report.py --accounting corrected` adds the block to a cell report; its default output is unchanged. Corrected tables for GL-A, GL-B and GL-C: `results/campaign-g-cg-w1-r1/analysis/correction-1/gridlock-corrected.{json,md}`.

## Finding

`gridlock_report.py` computes decode-active tok/s as `sum(completion_tokens) / union([first content stamp, t_end])`. The server does not stream its thinking tokens as content, so the first content stamp arrives after the thinking tokens were generated. The numerator counts those tokens. The interval does not contain them.

Evidence that the hidden tokens exist and that one content event is one token:
- `tokens - events` equals the server's thinking budget plus 16 for every budget-limited request. 8K `bench.json`: budget 176 gives 384 tokens and 192 events; budget 240 gives 512 tokens and 256 events. Requests that stopped before the budget have a smaller gap (441 tokens, 412 events; 83 tokens, 53 events).
- The median gap between stamps in GL-A s0 is 3.1 ms, which is 1 / 312.9 s (the server rate). If events carried two tokens each, the gap would be about 6.4 ms.
- `events - 1` tokens over `[first stamp, t_end]` give 310.8 tok/s for GL-A s0 level 1, within 0.3 percent of the server's 311.7 to 312.9.

Limits: the one-token-per-event inference holds for s0 and is approximate for MTP, where events are coalesced when a window accepts several drafts (median stamp gap in GL-B MTP2 is 0.1 ms). The visible numerator is flagged `inferred`. The server decode interval `[t_end - tg/rate, t_end]` has a numerator that is inside its interval by construction. At concurrency 2 and above it assumes a constant rate through the request, so it is an average, not a measured execution interval.

## Reconciliation

| figure | numerator | denominator | source | why it differs from warm decode |
|---|---|---|---|---|
| GL-A s0 624.0 tok/s (level 1) | 1,024 tokens (2 x 512) | 1.640 s (0.819 + 0.822 s, [first stamp, t_end]) | `gl-a-s0-up/requests.json`, `analysis/report-gl-a-s0-up.json` | 257 of each request's 512 tokens (the 240-token thinking budget plus 17) were generated before the first stamp. Visible tokens (2 x 255) give 310.8 tok/s. Server decode union gives 312.3 tok/s. |
| GL-B s0 816.4 tok/s (level 1) | 441 tokens (363 + 78) | 0.540 s (0.458 + 0.082 s) | `gl-b-s0-up/requests.json` | 220 and 53 tokens were generated before the first stamp. Server rate 315.5 tok/s; visible 311.0; server decode union 315.5. |
| GL-B MTP2 1,331.9 tok/s (level 1) | 441 tokens | 0.331 s (0.277 + 0.055 s) | `gl-b-mtp2-up/requests.json` | Same defect. Server rates 461.5 and 448.5 tok/s; warmed server decode union 448.5 (both level-1 requests: 459.1). The inferred visible rate (507.4) is above the server rate because MTP events are coalesced, so it is not used. |
| warm 283 tok/s | 512 tokens | 1.811 s, `[t_submit, t_end]` of GL-A s0 level 1 burst 1 | `gl-a-s0-up/requests.json` | Whole-request rate: it includes the 0.2 s server prefill and ttft and the 0.8 s of thinking. Decode is 311.7 tok/s (512 tokens in 1.643 s). Unaccounted time for this request is -0.03 s: the server's ttft and decode time cover the request. |

Cold request. The first request of each cell (level 1 burst 0, `t_submit` 0) has its first stamp at 9.48 s (GL-A s0), 9.16 s (GL-B s0) and 8.79 s (GL-B MTP2) while the server reports ttft 0.2 to 0.5 s. `unaccounted_s = (t_end - t_submit) - ttft - tg/rate` is 8.47, 7.97 and 7.78 s. That time lies before the server's own timers: engine cold initialization or request admission delay (the data cannot say which). It is reported as the `cold init` column and left out of the warmed rate. It is also why the level-1 wall baselines (84.5, 44.3, 47.3 tok/s) are not scaling baselines.

## Directive checks
- First-token and completion timestamps: per request `t_submit`, first stamp, `t_end` and the server ttft are in `gridlock-corrected.json` (`per_request`).
- Streaming coalescing: `tokens_per_event_raw` (2.0 for length-capped GL-A requests, which is the hidden tokens, not coalescing), the median stamp gap, and `visible_over_server_rate`. `delivery_not_execution` marks a request whose visible rate is more than 15 percent above the server's per-request rate. In GL-B at level 2 and above the flag is partly the server's whole-request average being lower than the rate in the visible phase after an 8K prefill stall, so it does not prove coalescing. Those stamp intervals are still not execution intervals. In GL-B MTP2 and MTP4 it also includes real coalescing.
- Warmup exclusion: the cold burst is excluded in the `warmed` columns.
- Request cohorts: server lines are matched to requests by prompt and token counts in completion order (26 of 26 in GL-A and GL-B; 64, 99 and 108 of 64, 99 and 108 in GL-C). An unmatched request is flagged, never shifted.
- Server token counters: `tg` equals client `completion_tokens` for every matched request.
- Union of active intervals: used in every aggregate, never a sum (test: two overlapping sessions count their shared interval once).
- Numerator inside interval: `numerator_outside_interval` is set on every request in GL-A, GL-B and GL-C because each has thinking tokens before its first stamp.

## What this changes about concurrency
Against a warmed single session the aggregate at two sessions is lower, not flat. GL-A s0: a warm level-1 request runs at 282.6 tok/s whole-request (311.7 decode); the level 2 aggregate is 81.2 tok/s wall and 80.2 server decode union, about 40 tok/s per session. The warm single-session baseline is one request per arm (level 1 burst 1). The original statement that the plateau begins at two sessions still holds for levels 2 to 6 (about 80 to 82 tok/s in GL-A s0). The earlier efficiency ratios (0.13 at level 2 for GL-A s0) land near the corrected ones because the same factor of about 2 inflates numerators at every level. The evidence is throughput and timestamps. It does not identify a cause.

## Cannot be established from this evidence
- Whether the 8 s of cold time is engine initialization or admission delay.
- Per-token execution intervals: stamps and the server rate are the only clocks.
- Visible-token counts for MTP (events are coalesced).
- Any MTP rate at 8K or 128K (no such run exists).
