# NW-01 GPU smoke window smoke1: result and defects
Window: 2026-12-08 22:19 to 22:21 (-08:00), started by the queue gate after 45 quiet minutes, 92 s of payload, 130 s Inkling outage. Restoration verified (service active, ExecStart identity `d1d79869788401f4`, `/v1/models` 200, every GPU compute pid in the Inkling cgroup, no NW-01 process, 575 W). Marker written: `.agents/tasks/nightwatch/nw01-gpu-done-smoke1.json`, scientific verdict recorded as **GPU-SMOKE-FAIL**. It stays FAIL; NW-01 is not GPU-SMOKE-PASS.
Raw data: `results/nightwatch/nw01-smoke-smoke1/`.

## What the run showed [M]
| Objective | Outcome |
|---|---|
| 1 pack hash on esnixi | verified before the stop: R0M-KV `713ac2fb…`, MTP1207 `9feaeed8…`, engine binary `430c8624…` |
| 2 boot, NVFP4 KV, FP32 indexer | five boots, no `--indexer-fp8` |
| 3 10,240 experts resident | met in all five boots: expert cache 10,240 slots, pre-filled 10,240 of 10,240, token-graph hit path 10,240 (controls: `ctl-*/engine.err` on the host; served runs: engine logs). The driver scored the two controls FAIL because it read the wrong log file (D3) |
| 5 control, speculation off | MTP1207 against R0M-KV: all four score requests (top-256 rows for two 2,048-token streams, two full-vocabulary slices) byte-identical, 96 greedy tokens identical. Target logits unchanged by the pack splice |
| 9 allocations | whole-card peak, with 994 MiB of other use at baseline: controls 21,670 MiB; served speculation off 21,928 MiB; served with a drafter 23,210 MiB (the drafter was DFlash 2, see D1) |
| 10 restoration | verified, see above |
| 4 MTP sections load | **not met**: the MTP drafter was never loaded (D1) |
| 6 coding and structured prompts with MTP | the prompts ran and gave valid output (code containing the function, schema-valid JSON), but with DFlash 2 as the drafter (D1) |
| 7 proposals, acceptance, commits | 673 proposed, 535 accepted (79.5 percent), 4.2 / 3.2 / 4.2 tokens per window, 757 / 611 / 806 tok/s against 324 / 323 / 333 tok/s with speculation off. These are DFlash 2 figures, not MTP |
| 8 forced rejection | **not met**: the corrupt run was identical to the clean run (D2) |
Served text with speculation 4 equals speculation 0 on all three requests (DFlash 2 drafter).

## Defects in my driver, not in the pack
- **D1: the drafter was DFlash 2, not MTP.** The pack carries both drafters and the engine picks DFlash 2 unless `--drafter mtp` is given (`flags.cpp:82`; `--help`: "the pack's drafter decides"). The engine log has `basalt dflash2: draft head over 40282 listed tokens` and no `basalt mtp: draft layer loaded` line. My `mtp_sections_loaded` check matched the substring `mtp` in the pack's file name `r0mkv-mtp1207`, so it passed. The MTP1207 drafter (mtp/dense, mtp/experts, the mtp.* matrices in hc_fp8) has therefore not been loaded on the GPU.
- **D2: `--spec-corrupt` does nothing in `basalt serve`.** It is applied only in the generate loop (`load/decode.cpp:271-280`); the earlier forced-rejection tests (`gen_specs.py` fl-04, `gen_campaign_r.py` cr-02) used the generate command. The served corrupt run showed the same 535 of 673 accepted and the same per-request counts as the clean run, and its "text identical" check was vacuous.
- **D3: the control residency check read the HOME engine log**, which the stdin-protocol engine does not write (it logs to stderr).

## What is established and what is not
Established: the splice does not change the target (score rows and tokens identical to R0M-KV with speculation off), the pack boots, 10,240 experts stay resident, the restoration procedure and the marker work. Not established: that the MTP1207 drafter loads, proposes, is accepted, or survives forced rejection. The acceptance numbers above must not be quoted as MTP results, and they are not a DFlash 2 benchmark either (one prompt pair, one boot, no controls).

## Fixes made (driver v2, `tools/nightwatch/gpu/nw01_smoke.py`)
- `--drafter mtp` is explicit for speculating runs; the check requires `basalt mtp: draft layer loaded` and the absence of `basalt dflash2: draft head`.
- Forced rejection runs in the generate loop (`basalt --model … --tokens-file … --spec 4 --drafter mtp --max-new 96`, clean and `--spec-corrupt 3`): the corrupt run must accept a smaller share and produce the same 96 tokens.
- The stdin-protocol controls are harvested from their `engine.err`.
- Tested against the fake engine only, including that a DFlash 2 default is distinguishable from MTP.
- The collector now writes one marker per window and keeps the latest as `nw01-gpu-done.json`.
A second window (smoke2) is needed to close objectives 4, 6, 7 and 8. It exceeds the one window that was authorized, so it needs a decision.
