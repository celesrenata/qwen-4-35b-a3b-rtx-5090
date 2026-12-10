# OC-06: six simultaneously occupied maximum-context sessions

Test: `tools/ascend/capacity_exact.py`, six streaming sessions of 250,136 prompt tokens (calibrated with the engine's own token count) plus 12,000 generated,
`--max-context 262144` (262,136 accepted, 8 reserved), `--max-running 6`, R0M-KV, NVFP4 K/V. "At once" is the most sessions between their first and last
streamed token at the same time; "waits" counts the engine's `KV pool: a request ... waits for slot` lines; expert slots are the engine's own
`expert cache A -> B slots` lines (10,240 = every target expert resident). Some sessions end early on end-of-sequence (the counting prompt; a logit bias to
forbid it is refused beside other slots), which shortens the overlap but does not change "waits". Results `results/overclock/oc6/`.

| engine, indexer, mode | sessions at once | waits | fewest expert slots during the run | verifier buffers + window graphs | VRAM free after load |
|---|---|---|---|---|---|
| INTEGRATED, FP32, native (ASCEND-06) | 5 | 1 | 10,240 | 294 + 238 MiB | 10,151 MiB |
| **INTEGRATED, FP8 indexer, native** | **6** | **0** | **10,240** | 294 + 238 MiB | |
| INTEGRATED, FP8 indexer, DFlash2 depth 4 | 5 | 1 | 10,240 | | |
| 0.7.2 (+ one-part reads), FP32, native | 6 | 0 | **9,438** | 294 + 242 MiB | 10,146 MiB |
| 0.7.2, FP32, native, narrow native verifier (`BASALT_QWEN4_NATIVE_WINDOW_ROWS=1`) | 6 | 0 | **9,708** | 108 + 26 MiB | 10,576 MiB |
| 0.7.2, FP32, DFlash2 depth 8 | 6 | 0 | **8,812** | | |

## Findings
- **0.7.2 runs six maximum-context sessions at once by evicting experts.** Its elastic K/V takes expert-cache slots when the sixth session needs room (532 to 1,428 slots, 0.9 to 2.5 GiB of experts out of VRAM), which INTEGRATED refuses and queues the sixth instead. The directive's requirement (every target expert on the GPU) is met only by INTEGRATED with the FP8 indexer, native decode.
- **The verifier is sized for speculation even with speculation off.** At `--max-running 6` the verifier's window is 48 rows (a whole 8-row draft window a slot) and 48 batch-window graphs are captured at start, for `--spec 0` too. A native server needs one row a slot. The narrow-verifier switch (`patches/overclock/nwr`, one condition in `verify_window_rows`) returns 430 MiB (buffers 294 to 108 MiB, start graphs 242 to 26 MiB; VRAM free 10,146 to 10,576 MiB) and moves the fewest expert slots from 9,438 to 9,708. Corpus with it: 1,425 against 1,435 tasks per GPU-hour (no change), same validated ids and tokens. It is not enough on its own: native at 262,136 still lacks 532 expert slots (about 0.94 GiB at 1.77 MB a slot).
- **Precise deficits for six active maximum-context sessions with every expert resident** (from the slot counts): 0.7.2 FP32 native 0.94 GiB with the narrow verifier (1.42 GiB without); 0.7.2 FP32 DFlash2 depth 8 2.5 GiB; INTEGRATED FP8 native 0 (fits); INTEGRATED FP8 DFlash2 depth 4: one session queued (the deficit is not measured directly because INTEGRATED queues instead of evicting).
- **Workspace by verification width**: speculative strategies need the full width (DFlash2 depth 8: 9 rows a slot solo, the batch window up to 48 rows); native needs one row a slot. Persistent: verifier buffers, window graphs, drafter ring sets (10.3 MiB a session), the GDN fold's pending rows (34.1 MiB at six slots when on). Temporary and lent from the expert cache: prompt-read buffers (3.02 GiB at a 15,872-token chunk). Whether those temporary buffers can overlap the verifier's scratch was not tested; it would be the next reclaim (they are the largest item and they are what the sixth admission needs).
- **FP8 and FP32 indexing tested independently** on INTEGRATED. 0.7.2 has no FP8 indexer (the HAWKEYE patches 0040 to 0044 conflict with 0.7.2, OC00 audit); porting them is the step that would let the deployed 0.7.2 engine run six maximum-context native sessions with every expert resident. Four-bit indexing and HC compression were not reopened.

## What is deployed
The primary engine runs `--max-context 149504` (the measured ASCEND/OVERCLOCK configuration); its boot line reports a K/V ceiling of 897,024 cells, exactly six full 149,504-token sessions, and every corpus run kept all 10,240 experts resident. Six simultaneous full 149,504-token sessions were not run as a separate test. 262,136-token sessions on the deployed 0.7.2 engine would run six at once but with up to 1,428 experts out of VRAM under DFlash2, which this deployment does not do.
