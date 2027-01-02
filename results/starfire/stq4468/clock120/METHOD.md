# Testing the shared N64 gain under clock control

## Question

In the [original shared-kernel study](../shared120/README.md) wide was 0.146% faster overall. Its two timing blocks disagreed, and SM clocks varied. This test asks whether changing the kernel produces a repeatable throughput difference under one GPU frequency setting. It leaves boost-speed generalization open.

## Controls

The first two entries of [lock](lock) match the [previous binaries](../shared120/lock) exactly. A runs the joint 45% cumulative-confidence baseline. B runs the same policy with the [shared SM120 N64 branch](../shared120/wide.patch). Both use adaptive verification, the same DFlash2 drafter, greedy decoding and tile4Limit prefill. No source or model changes were needed.

[Historical queue replay](shared_replay.py) reuses the eight earlier unprofiled shared120 queues and their wire streams. It checks the sequence of queue items, slot assignments, completion messages and output tokens using the same driver. screen.py and replay.py also cover the older latency and joint confidence studies. All throughput measurements come from new GPU runs. The previous fixed expert replay already established byte parity on these binaries, so this study spends GPU time on the end-to-end comparison only.

## Clock calibration

The 5090 reported idle clocks of 180 MHz SM and 405 MHz memory before testing and the default 575 W power limit. Only the GPU clock range was altered. The configured minimum and maximum were equal. Memory was monitored throughout and left under the driver’s control. The queue job installs an exit handler to reset GPU clocks before FOXFIRE resumes. The default power limit and persistence mode were left unchanged.

Two initial baseline-only attempts (pilot and pilot1950) failed the clock check under load. The 2520 MHz request yielded 2272–2467 MHz in generation, and 1950 yielded 1852–1927 MHz. Both stopped before testing B. The archived job failure status records the deliberate clock check, and both jobs ran their reset handlers. Neither contributes to the comparison.

The [calibration job](run.sh) uses a prespecified sequence of baseline-only probes. Driver mode 1 is tried at 2370 and 2100 MHz, then mode 0 at 1560 and 1230 MHz. [checkclock.py](checkclock.py) selects the first probe spanning at most 8 MHz with a mean within 10 MHz of the request and zero sampled power or thermal flags. No probe met all three conditions. The predefined fallback selects the lowest coefficient of variation of measured SM clocks. The 1230 MHz request won with 1200–1207 MHz observed. The driver accepted that setting for the whole comparison. No candidate timing entered clock selection.

NVIDIA telemetry is sampled at approximately 100 ms. The driver brackets each timed queue with wall-clock timestamps and uses a monotonic clock internally for timing. [analysis.py](analysis.py) restricts samples to those brackets and checks coverage. The flag column counts samples with a software power cap or hardware/software thermal slowdown flag. Sampling cannot exclude excursions between measurements. No frequency adjustment is applied to raw rates.

## Timed design

There are sixteen unprofiled fresh processes in four four-run blocks, ABBA, BAAB, BAAB, ABBA. Each process warms up 16 slots with 64 then 96 output tokens per slot. Its timed queue contains 64 fresh coding, 32 edit and 32 repeat requests, all 256 output tokens. The first 32 arrive at zero, then six waves of 16 every 1.4 seconds. Interactive requests receive 3:1 priority over background requests within a bounded 1.4-second lookahead. Context is 4096 and all 10,240 experts are resident. The controlled frequency increases backlog relative to normal boost. The four code templates repeat, so latency samples do not represent independent new programming tasks.

[RESULTS.md](RESULTS.md) gives pooled rates (total tokens divided by total elapsed seconds), individual rates and latency in seconds. First token and completion start at scheduled arrival. Service or dispatch starts at submission. Percentiles are nearest-rank. Train and held are historical subsets within the coding group. Rows count one anchor per slot window plus offered proposals.

[CLOCKS.md](CLOCKS.md) retains all timed processes. The four balanced blocks are the replication units. The approximate 95% interval uses the mean log wide/base throughput ratio across blocks with a Student t multiplier of 3.182446 for three degrees of freedom, then transforms back to percentages. It assumes independent approximately normal block effects. Four blocks on one machine give limited precision. Adjacent pairs, order splits and leave-one-block-out checks reuse the same runs. Tokens/s per MHz is a sensitivity check assuming linear scaling, not a model of boost performance.

## Verification

Run `bash verify.sh` in this directory to check archive hashes, replay and compare tables, verify every greedy response against the frozen token IDs, audit queue policy and check the service evidence. The relative latency120, confidence120, profile120 and shared120 archives are required. Pass `/tmp/opencode/starfire/stq4468` as an argument on esnixi to recheck the live binary hashes.
