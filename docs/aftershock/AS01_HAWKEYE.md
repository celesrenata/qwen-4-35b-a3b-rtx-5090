# AS-01: HAWKEYE (FP8 indexer) on Basalt 0.7.2

Engine as-hk: c072w + HAWKEYE port (`patches/overclock/as01`, from upstream #1739's integrated 0040 commit) + narrow native verifier
switch (`as01n`, `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1`). `/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2`, bin
sha256 `3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702`. FP32 indexer is the default; `--indexer-fp8` opts in.
Selection budget: the pack's own (2048 cells, 513 blocks) in both modes. Control c072w `9450ff8a…`; INTEGRATED (0.7.0 + HAWKEYE)
`430c8624…`.

## Results

| check | job | result |
|---|---|---|
| matched corpus, DFlash2 d8 (validated tasks / tasks per GPU-hour) | `as-hk-fp32-D8`, `as-hk-fp8-D8`, `as-int-fp8-D8` (20261209-173043) | hk FP32 147 / 1,558; hk FP8 145 / 1,569; INTEGRATED FP8 145 / 1,494; c072w 147 / 1,563–1,569 (OVERCLOCK). All 185 of 185 matched, 0 failed |
| greedy equivalence vs c072w (5 kinds x spec0, dflash8) | `as01-eq` (cw, hk-fp32) + `as01-eq2` (hk-fp8, int-fp8) | hk FP32 10/10 identical. hk FP8 2/5 per mode, INTEGRATED FP8 2/5 per mode; hk FP8 vs INTEGRATED FP8 identical on json and tool, differ on text, code, reasoning (first difference within the first 0–110 characters) |
| 262K passkey retrieval (5 depths x 2 keys, ~258,002 prompt tokens, native) | `as01-needle2` (20261209-215147), pass | c072w FP32 10/10, hk FP32 10/10, hk FP8 10/10 (pack budget), INTEGRATED FP8 10/10 |
| isolation, parking reuse, cancellation, retrieval (state_probe) | `as01-state2` (20261209-174524) | isolation, cancel and ~81K retrieval pass on every engine (c072w, hk FP32/FP8, INTEGRATED FP8, hk FP32/FP8 with DFlash2). Reuse hits the parked conversation (14,796–14,797 cached of 14,818–14,819) on every engine; the warm answer differs from a cold read of the same prompt on every engine including c072w (a restored conversation runs its last rows through decode, a cold one through the prompt path), so warm==cold is not a valid criterion and is not a HAWKEYE regression |
| six sessions x 262,136 tokens, all 10,240 experts | `asx-cap2` (20261209-214850), pass | hk FP8 + narrow verifier, native: six exact sessions decoding at once, min_expert_slots 10,240, no pool waits, peak 31,127 MiB (attempt a1). DFlash2: see AS-04 (needs its gates and `--vram-reserve-mib 128`) |

Capacity note: the serve layer ends replies on the chat template's stop tokens whatever `--eos-ids` says, and refuses `logit_bias`
beside other slots, so a capacity attempt can end a session early; `asx-cap2` repeats an attempt until all six are exact and keeps
every attempt.

DFlash2 capacity is measured, not assumed: with HAWKEYE FP8 + narrow verifier alone, depth 8 keeps 9,668 expert slots and depth 4
9,738 (`as01-cap2`), i.e. experts are evicted. AS-04 closes the rest.

## Upstream #1739 at dce3ae66 (resolved 2026-12-09)

Head `dce3ae66cebe62195fc006e04d51a362ecf7820e`, base `36ce9ad1ca45`, 9 commits. Our port already carries c401c651, 1891ddf7
(snapshot page span and partial zero in one-byte rows), 5932fd46 (spare-key recode on the null stream), 8df1be41 (grouped range sized
for one-byte rows) and abe8ff35 (BF16 scorer opt-in for both instantiations): checked line by line in `qfn`/`layer.cpp`,
`conversation_snapshot.cpp`, `native_qsa_indexer.cu`, `qsa_select.cu`.

Not acquired:
- **ad97d277 + dce3ae66, FP8 budget doubling (decode/verify only).** Upstream's evidence is one watched row of 250 at 262,144 cells,
  depth 0.5, whose needle block ranked 599 against a 513-block budget, flipping one passkey. Our 10 needles at ~258K pass at the
  pack's budget on both FP8 engines, and the FP8 corpus arm validates the same 145 tasks as INTEGRATED FP8. Per the owner, the
  original budget stays the default. dce3ae66's own split is sound if the doubling is ever wanted: the prompt path keeps 2,051 cells
  (513 blocks) so the partitioned select and the BF16 scorer gates still hold, decode/verify take 4,099; the streamed-KV residency
  floor (`qsa_kv_resident_min`) doubles with it, which costs nothing unless `--kv-resident` streaming is on (+40 MiB a layer fp16,
  +20.6 int8 per upstream). We do not stream KV in the deployed configuration.
- **8ef40cec, the selection watch (BASALT_QSA_WATCH_BLOCK).** Diagnostic only; superseded for our purposes by the full selection
  trace added for AS-04 (`BASALT_QWEN4_QSA_TRACE`, `patches/overclock/astrace`).
- **678817e8, score-parity harness over FP8 rows (BF16, 3xTF32, two-pass, wide readers).** A test, not an engine change; our port
  ships the parity program from 8df1be41. Worth running if the FP8 path is adopted; it does not change the deployed FP32 path.

## Verdict for AS-06

HAWKEYE FP32 is bit-identical to c072w and neutral in throughput. HAWKEYE FP8 is neutral in throughput (1,569 vs 1,563–1,569), keeps
retrieval at 262K, loses the same 2 validated tasks as INTEGRATED FP8, and changes greedy text on 3 of 5 kinds; its value is memory
(the AS-04 capacity result depends on it). Arm B in AS-06 = as-hk FP8 + narrow verifier.
