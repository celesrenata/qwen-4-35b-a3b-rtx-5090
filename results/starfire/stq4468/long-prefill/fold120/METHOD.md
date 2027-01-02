# STARFIRE experiment notes

## Replay before benchmarking

The experimental unit is one proposed engine change. Keep the control fixed and replay identical inputs. Generated text from one binary cannot stand in for a different binary. Reuse historical traces to estimate how much work can change, compile candidate patches and check model outputs on the GPU before timing. The [control](../gather120/clean-port/tile4Limit.patch) is based on Basalt commit `b10bb5c4e559155273970451ce51dd3029fcb9c5`. The four CUDA patches here apply independently after that patch. Original build scripts depend on the earlier local campaign objects and CUDA environment.

The three arithmetic candidates pair FP32 operations, share inverse scales across channel bands or load those scales earlier. [Static instruction counts](static.json) cover the two fixed-shape gate kernels together. Each retained 512 FFMA and 168 LDG.E.64.CONSTANT instructions. Scheduling could still differ, but none removed the targeted operations. They were compiled only.

[Routing replay](routing.py) uses the last 3,520 and 3,709 recorded WS64 grids from the earlier pairprobe job. Both copies at each cap agree. Count consecutive changes in partial-tile dispatch widths within one batch, excluding full tiles. Stable descending order reduces transitions from 12,454 to 7,497 at 33,536 and 59,274 to 16,716 at 8,192. The total matrix work stays fixed. These are logical transitions, not hardware stalls or measured latency. Reordering the shared plan can affect input, gate/up and downstream stages.

## GPU comparison

Each new binary must pass the kernel harness against the control, then byte-match its 160 greedy tokens and 30 top-64 scoring rows at both caps. The [job](run.sh) locks the binary hashes and checks evidence before writing its verdict. Same 4.000 bpw pack, 575 W RTX 5090, seed 4468, speculation disabled, one slot, NVFP4 KV, 10,240 expert slots and no cache reuse. Test only the long prompt. Each process runs one warmup and three measured iterations. Order is AB at 8,192, BA then AB at 33,536 and BA at 8,192. A is tile4Limit and B is wave. Both builds occupy both positions at each cap. Two process comparisons per cap provide a screen, not a precise estimate of small effects. No fresh NVFP4 measurement is mixed into this comparison.

## Decode

[Basalt issue 5685](https://github.com/jesdga95/basalt/issues/5685) reports drift in the global time scale and per-width factors. [PR 5696](https://github.com/jesdga95/basalt/pull/5696) supplies the [upstream patch](5696.patch), including tests. It rescales by powers of two, uses recent widths and ages them by measured rounds. The header changes object layout, so rebuild dependent objects together. The CPU replay first requires the pinned control to overflow, then exercises the patched policy. The separate mixed test varies widths with missing timings and checks recovery. The serving loop updates this timer under specific conditions, including solo windows. The result does not establish faster steady-state C16 inference or that the live service hit this defect.

[PR 5881](https://github.com/jesdga95/basalt/pull/5881) targets high-acceptance, repetitive single-slot generation with wider verification. [Historical replay](acceptance.py) checked 162 requests per FOXFIRE build against request totals at seven concurrency levels. None of the 324 request averages reached 90% acceptance. This diagnostic threshold does not measure eligibility for individual windows. Collect series-level acceptance and verification cost before expanding the capture budget. Include a repetitive coding workload separately. [PR 5654](https://github.com/jesdga95/basalt/pull/5654) extends the existing PAIR1 approach to a different model.

Run `bash verify.sh` in this folder for the saved measurements and historical logs in this checkout. Pass the absolute path to a Basalt checkout containing the pinned commit for the C++20 replay too.
