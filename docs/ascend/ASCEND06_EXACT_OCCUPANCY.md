# ASCEND-06: exact 262,144-token occupancy with six sessions executing, and the speculative allocation audit

## Answers
1. **Generated tokens count against the context, and 8 cells are reserved.** At `--max-context 262144` the engine refuses a request whose prompt plus `max_tokens` exceeds 262,136: `request exceeds the context window: prompt (250144 tokens) + max tokens (12000) exceeds the context (262144) ... Send a smaller max_tokens (at most 11992 here)` (HTTP 400, `results/ascend/a06/exact2_rejected_at_262144.json`). So an occupancy of exactly 262,144 cannot be requested; **262,136 can** (prompt 250,136 + 12,000 generated, calibrated with the engine's own `/v1/messages/count_tokens` plus a one-token offset between that route and chat completions, verified by `usage`).
2. **At 262,136 per session all six complete, but only five execute at once.** Six streaming sessions, each 250,136 prompt tokens plus 12,000 generated (finish reason `length`, `usage.prompt_tokens + completion_tokens == 262,136` in all six), native decode: five first tokens at 7.7 s and 38.8 s, all five end at 113.9 s, the **sixth first token arrives at 124.9 s**, after the others are done. The engine log says why: `KV pool: a request of 250136 tokens waits for slot 0 (the KV pool has no room and no running slot to preempt)`, and afterwards `KV pool: slot 1's idle conversation of 262135 tokens left VRAM to RAM (1888 MiB)` for the finished conversations (parking). The earlier capacity probes (NW-05, `SIX_AGENT_CAPACITY.md`) showed that six such requests *complete*; they did not show that six *run together*, and at this occupancy they do not. That statement of NW-05 is corrected here.
3. **Where the six-at-once limit is.** By the engine's `waits for slot` line and the streamed first/last token times (`results/ascend/a06/`): native, FP32 indexer, R0M-KV, all 10,240 experts resident, 16,384-token prefill chunk:

| per-session occupancy (prompt + generated) | sessions decoding at once | pool waits | note |
|---|---|---|---|
| 262,136 | 5 (6 complete) | 1 | reproduced in four runs (chunk 16,384 and 8,192, reserve 1,024 and 256 MiB) |
| 240,000 (prompt 228,000) | 5 | 1 | |
| 230,000 (prompt 218,000) | 6 | 0 | first tokens of all six before any session ended; overlap only 2.6 s because several sessions ended on end-of-sequence early |
| 220,000 and below | no wait | 0 | |
So with all experts resident the native engine runs six simultaneous sessions up to about 230,000 to 240,000 tokens each, and five at 262,136. With DFlash 2 depth 4 the sixth waits already at 220,000 (5 at once) and at 262,136 only 4 sessions overlapped (idle conversations parked 3 to 5 times), consistent with the 1.2 GiB the drafter takes (below). Early end-of-sequence in some runs (the model stopped a counting prompt after a few hundred tokens; `logit_bias` to ban it is refused beside other slots) makes the overlap windows short in the sub-262K rows; the `waits for slot` line is the stronger evidence there.
4. **Hidden parking exists and is visible in the log.** Besides the queueing above, idle conversations of finished sessions leave VRAM for RAM (1,888 MiB each, 0.8 to 1.1 s) whenever a new read needs the room: 1 to 5 times per run. That is the engine's swap preemption design, not a defect, and it is the mechanism that lets six conversations "fit" in the earlier probes.

## Allocation audit (engine log, `--max-running 6 --max-context 262144 --kv nvfp4`, FP32 indexer, R0M-KV, all experts resident)
| item | native | DFlash 2 | MTP | where |
|---|---|---|---|---|
| VRAM free with everything loaded | 10,151 MiB | 8,977 MiB | 9,813 MiB | `basalt serve: ... VRAM free with everything loaded` |
| drafter weights and workspace | 0 | about 1,174 MiB (the difference to native; ring set 10.3 MiB per session) | 312 MiB (the log splits it as experts 216, dense 0; the remainder is not itemized) + 6 MiB head | `basalt mtp: draft layer loaded, 312 MiB`; expert-cache line `+6 MiB for the draft head` |
| verifier window buffers | 294 MiB (window up to 48 tokens) | 294 | 294 | `basalt verify: window up to 48 tokens, 294.0 MiB` |
| captured batch-window graphs (48 row counts) | 238 MiB | 238 | 238 | `basalt serve: batch window graphs: 48 row counts ... 238 MiB` |
| session slots (KV and state, 6 x 0.06 GiB) | 0.37 GiB | same | same | `basalt generate: 6 slots` |
| elastic KV pool at 250K tokens a session | 1,746 MiB each (250,492 cells at 7.14 KiB) | same | same | `elastic KV: 250492 cells backed (+1746 MiB)` |
| prompt-read buffers lent from the expert cache for a 15,872-token chunk | 3.02 GiB | same | same | `a read lends cache slots ... its buffers need 3.02 GiB` |
| checkpoint pool (host RAM, page-locked) | 1,957 MiB | same | same | `checkpoint pool: 30 checkpoints of 63.1 MiB` |
Not itemized by the engine: recurrent snapshots, graph-private memory beyond the two lines above, and duplicate scratch (none logged). Peak card use 31.3 GiB native, 30.6 GiB DFlash 2.

## Reclaim: what was tried, what the numbers allow
- **`--vram-reserve-mib` is not the limit.** 1,024 (default) to 256 MiB: identical outcome (five at once, same 31,270 MiB peak); 64 MiB: the engine does not boot. The reserve is not what blocks the sixth session.
- **The verifier is sized for 48 rows in every configuration**, including `--spec 0` with six sessions (at most 6 rows) and DFlash 2 depth 4 with six sessions (at most 30): 294 MiB of buffers plus 238 MiB of captured graphs. A cap that follows sessions times window rows would return up to about 0.5 GiB. At 7.14 KiB per cell that is about 76,000 cells, or roughly 12,000 more tokens per session when six share the pool: it would move the native six-at-once limit from about 230,000 to 240,000 toward 250,000, and not to 262,136 (the sixth session misses by about 1.7 GiB less what is free). This is arithmetic from the log lines, not a measurement, and the cap is an engine change (the window size is an argument of `Verifier::init`, `decode/verify/lifecycle.cpp`), which was not made.
- **Drafter residency has a price in concurrent context**: DFlash 2 takes 1,174 MiB, about 28,000 tokens of pool per session across six; MTP 338 MiB, about 8,000. Both drafters resident (ASCEND-04 stage 3) would take about 1.5 GiB and so reduce the six-at-once limit by about 36,000 tokens a session, to about 200,000, unless the window cap above is also taken.
- **Experts were not reduced**: 10,240 of 10,240 slots in every run (`expert cache 10240 -> 10240 slots`), as required.
- Not changed in the engine: nothing in this ASCEND item altered or rebuilt the engine; the evidence above says which engine change would pay (window cap) and what it can reach.

## Reading for deployment
For the production configuration (six sessions, DFlash 2) the practical limit for six *simultaneously executing* sessions is a prompt-plus-output size below 220,000 tokens each (at 220,000 the sixth already waits with DFlash 2 depth 4), not 262,144; longer requests run, with one session queued behind the others (and parked conversations swapped through RAM), which costs latency, not correctness. Requests of 262,144 including generation are refused by design (8 cells reserved).
