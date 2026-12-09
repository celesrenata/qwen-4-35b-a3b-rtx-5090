> **Correction (OVERCLOCK OC-04, 2026-12-09):** the 5 percent idle bound below was read from a node-level trace of a DFlash 2 window. For native decode a graph-level capture shows about 200 us of idle a token at the graph boundary, nearly all graph-launch latency; see `docs/overclock/OC02_OC03_OC04_KERNELS_AND_IDLE.md`.

# ASCEND-03: speculative sync, relay and graph overhead; PI-DF2 against INTEGRATED

## Conclusion
The host-side overhead the NW-03 work pointed at is small where it matters, and the two PI-DF2 candidates do not beat INTEGRATED: PI-DF2 solo (#1850) is within run-to-run noise, PI-DF2 batched (#1843) loses 47 percent at two sessions. Closed negative; nothing is adopted. This extends the NW-03 result (init effect: no effect, all arms within 2.5 us of about 3,013 us per window).

## Source reading, `src/models/qwen4exp/decode/mtp/draft.cpp` (the MTP drafter), INTEGRATED tree
- `draft()` / `draft_from()`: on one card `relay_src_` is null (`head.cpp:93-109` sets it only when the window rows live on a different device), so there is **no D2D relay and no relay sync** on this machine. `stage_rows()` returns without copying or synchronizing for the same reason. The relay path (`cudaMemcpyAsync` + `cudaStreamSynchronize` on every window) exists only in the two-card layout.
- `draft_rows()` host synchronization points: (1) `cs_busy_` is true when the previous round's conditional graph finished its drafts early and its skipped tail nodes are still running; the next round's first action is `cudaStreamSynchronize(cs_)` and clears it, so the wait is paid only when that tail has not finished behind the verify window, which is the point of deferring it; (2) the drafts are read from pinned memory by spin-waiting on `h_out_[j]` (`SpinWait`, `cudaStreamQuery` as a fallback every 1,024 spins or 64 once the spin yields), which is a host poll, not an event wait; (3) a synchronize at the end when a draft did not arrive or a profile stamp is requested (`--profile`, diag), not otherwise. Graph lifetimes: round graphs per tier and window length `T` and the chain graph (`cond_exec_`) are captured lazily on first use (`capture_cond`, `capture_round`, `capture_step`), kept for the process lifetime, and the conditional chain falls back to per-step graphs for good if its capture fails (`cond_off_`).
- Producer-consumer order: the verify window's rows reach the drafter by stream order on the drafter's stream (a D2D copy on `cs_` when pointers differ), the host orders them by calling `draft` after the window has been committed on the host; there is no event between the verify stream and `cs_`.
- Alternatives (event-based or stream-ordered handoff, direct buffer handoff): the host still has to read each draft token to build the next window, so an event replaces a spin poll without removing the host round trip; a handoff that avoids it needs device-resident draft tokens consumed by the verify kernels and device-resident acceptance, which is a change of the window protocol and not an overhead trim.
- DFlash 2 (`dflash2.cpp`, the leading drafter): per draft, an H2D copy of tokens and positions (`tok_`, 4 x `RB` ints), the draft kernels, a D2H copy of ids and confidences (`h_ids_`, `h_conf_`), and a `cudaStreamSynchronize` (lines 978 to 989) because the host consumes the drafts. One host round trip per window by design.

## Measurement: how much of a window is host overhead?
Nsight Systems capture of DFlash 2 depth 8, R0M-KV, one session, 3 x 256 tokens of a code prompt (acceptance 80 percent, 4.7 tokens per window, 830 tok/s; `results/ascend/a03/KV-df8/`): per committed token **GPU busy 1,172 us, idle 63 us, 1,235 us in all**. The idle gaps, which hold every host synchronization, launch gap and handoff between draft and verify, are **5.1 percent** of the window (about 0.3 ms of a 5.9 ms window). 36 streams participate (the drafter and verifier graphs). So any improvement of sync, relay, graph topology or dispatch overhead on the single-session speculative path is bounded by about 5 percent; the data do not show a larger prize. (Native decode idle: 196 to 249 us per token, ASCEND02_DECODE_ATTRIBUTION.md.)

## PI-DF2 against INTEGRATED, concurrency 1/2/4/6 (`tools/ascend/spec_conc_probe.py`, R0M-KV pack, 4K-token prompt, 256 new tokens, 24 requests per cell, one run)
Aggregate committed tokens per second (committed tokens per wall ms is the same number divided by 1,000):

| mode | engine | 1 | 2 | 4 | 6 |
|---|---|---|---|---|---|
| spec 0 (control) | INTEGRATED | 272 | 365 | 511 | 649 |
| | PI-DF2 solo | 269 (-1.4%) | 367 (+0.4%) | 510 (-0.3%) | 649 (0.0%) |
| | PI-DF2 batched | 270 (-1.0%) | 367 (+0.4%) | 517 (+1.1%) | 653 (+0.6%) |
| DFlash 2 depth 4 | INTEGRATED | 389 | 514 | 722 | 800 |
| | PI-DF2 solo | 393 (+1.1%) | 532 (+3.5%) | 730 (+1.1%) | 826 (+3.1%) |
| | PI-DF2 batched | 390 (+0.3%) | 279 (-45.6%) | 564 (-22.0%) | 807 (+0.8%) |
| DFlash 2 depth 8 | INTEGRATED | 394 | 547 | 725 | 833 |
| | PI-DF2 solo | 412 (+4.8%) | 533 (-2.7%) | 732 (+1.1%) | 811 (-2.6%) |
| | PI-DF2 batched | 400 (+1.8%) | 279 (-49.1%) | 638 (-12.0%) | 803 (-3.6%) |

The speculation-off control shows the run-to-run noise of the probe: within 1.4 percent. PI-DF2 solo's differences (-2.7 to +4.8 percent, no consistent sign across depths) are of that size and are not a measured gain. PI-DF2 batched at depth 8 repeated with 120 requests per cell (2 and 4 sessions, `results/ascend/a03/conc-*-long/`): INTEGRATED 526 and 735 tok/s, batched 280 and 737: the four-session loss was a warm-up effect of the per-slot-set graph captures, the **two-session loss is steady** (280 against 526). Latency (p50 / p99 s) at six sessions, depth 8: INTEGRATED 1.94 / 2.53, solo 1.86 / 2.71, batched 1.87 / 2.73; the distributions are in `results/ascend/a03_summary.json`. Not measured: the validated-task corpus on the PI engines (ASCEND-01 arms on INTEGRATED only), because nothing here suggests a gain to confirm; a gain smaller than the 3 percent noise would not change the ranking of ASCEND-01 (DFlash 2 over native by 8.6 percent).
Both PI engines were imported to esnixi from the Gremlin that built them, with the narHash checked against `build-identities.md` (solo `sha256-mGb/E/uXQkYCi9o9mMN7f+Ez1MayT5zIV0l9B3hnTzs=`, batched `sha256-m6piJw+NpXBJt6Rt9dH3FZWT+O8S7YagrxFALOe5bqA=`; each job refuses to run if the hash differs).

## Device-resident acceptance, graph bucketing, verification dispatch
Not prototyped, by the bound above: with 5 percent of the window as idle, a device-resident acceptance path (which would remove the D2H and sync of the verify result) can save at most the part of that 5 percent that is the verify-to-draft round trip, and needs the verify-window protocol and the drafter's input path rewritten. Graph bucketing (round graphs per `T`) already exists in the engine; the PI-DF2 graph capture of the draft block is the experiment that tested the dispatch-overhead idea, and measured +/-3 percent. PI-I8HEAD (the secondary item) is bounded by the head attribution: the INT8 head's cost over R0 is 62 us per token (2.1 percent of a native token), at 88 percent of memory roofline; an exact single-copy scoring path could return part of that, not more.
Closed: no further ASCEND-03 work unless a different drafter structure (device-resident drafts) is chosen as an architecture decision, which needs the owner.
