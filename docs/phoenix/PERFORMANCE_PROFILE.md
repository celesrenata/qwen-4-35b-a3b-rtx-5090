# PHOENIX performance profile (workstream E): where the measured costs are

All numbers are from this campaign's jobs (telemetry once per second, `tools/phoenix/telemetry.sh`) or are labelled with their CROWN source. Same pack (R0M-KV) unless stated. "Corpus" = the 185-task historical corpus at six client workers, whose cost is dominated by prompt reads (9.76M prompt tokens against about 72K generated per run).

## 1. Prompt scheduling beside running slots (`BASALT_QWEN4_PROMPT_WHOLE`)
| engine | PROMPT_WHOLE | corpus wall s | validated | tasks/GPU-h | source |
|---|---|---:|---:|---:|---|
| crown-rc-k8v5 | unset | 389.8, 397.9, 402.4 | 145, 145, 143 | 1,312 median | CR-11 D, B1 P00 n1/n2 |
| crown-rc-k8v5 | 1 | 339.5, 338.1 | 147, 147 | 1,562 | CR-14 D r2/r3 |
| upstream main | (not supported) | 383.2, 375.9, 381.7 | 143, 144, 144 | 1,358 median | A2 |
The local one-part read is worth about +19 % corpus productivity on the same engine. Engine lines "read gives way" fall from 92 to 32 per run with it. Every CROWN factorial arm (CR-11 B 170, C 162, D 145) ran without it; their throughput is therefore not comparable with the incumbent's 1,567 without this correction.

## 2. KV representation: K8V5 against NVFP4 (same engine `7ff2705f…`, PROMPT_WHOLE=1)
| component | NVFP4 | K8V5 | ratio |
|---|---:|---:|---:|
| prefill tok/s at 32K / 100K | 38.7K / 37.9K | 27.1K / 26.6K | 0.70 |
| single-stream accepted tok/s | 713.0 | 653.5 | 0.917 |
| aggregate at concurrency 2 / 4 / 6 | 831 / 1,163 / 1,309 | 783 / 1,114 / 1,252 | 0.94 / 0.96 / 0.96 |
| corpus wall s | 339 | 460 | 1.36 |
Cause of the prefill cost (source): K8V5 prompt attention runs the older gather kernel (KV_MODE 7) instead of the v3 warp kernel that decodes NVFP4 in its MMA fragments, and has no gated fusion. The decode cost (8 %) remains even if prefill were fixed, so K8V5 cannot meet the 95 % single-stream constraint (`ACCURACY_FACTORIAL.md`).

## 3. Dense weights (CROWN evidence, reused)
CR-11 probe (short prompts, dflash8): the dense Q8_0 pack costs about 9 % at concurrency 1 and 24 % at 6 against R0M-KV with equal acceptance. CR-02 corpus (with PROMPT_WHOLE): R0 (Q6_K dense, Q8_0 head and PLE) 1,082 tasks/GPU-h against R0M-KV 1,438 on the same engine. R0M-KV keeps its dense projections, head and hyper-connections in INT8/FP8 sections (`dense_i8`, `head_i8`, `hc_fp8`) and its PLE table in IQ4_NL; that is the speed the accurate packs give up.

## 4. Upstream main against the deployed engine (production line, A2)
Decode, aggregate and prefill kernels are faster on main (+7.1 % single, +1 to +8 % aggregate, +3 to +5 % prefill); its corpus is slower because it lacks the one-part read (section 1). mtbench decode on main is 413 tok/s against 574 (cause not yet profiled).

## 5. Speculation
DFlash2 acceptance on the corpus runs: 66.8 to 67.8 % on every arm; on the stream probe 74.0 % (rc2) against 66.8 % (upstream main, changed numerics). No depth or width sweep was run (directive E3).

## 6. Telemetry over the campaign (busy-sample medians)
SM clock 2,752 to 2,797 MHz, memory clock 13,801 MHz, maximum temperature 82 to 84 C, throttle reasons only software power cap (`0x4`) and `0x400`; no run met the hardware-slowdown disturbance rule. Peak VRAM 28.4 to 30.5 GiB on the corpus.
