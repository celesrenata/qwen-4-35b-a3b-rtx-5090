# Immediate refill on the STARFIRE STQ engine

## Implementation

[refill.py](refill.py) drives Basalt's existing continuous batching protocol over local pipes. Both modes send the same initial set of BGEN commands with more=1 on all but the last. Waves wait until the entire set finishes. Refill submits the next FIFO entry to the slot that just returned BDONE, before reading the next line. The driver maps untagged admission tokens to pending requests in order, checks BADM slot identity and tracks subsequent BT tokens by active slot. It rejects incomplete generations, unexpected waits and slot mixups. It is for this controlled greedy benchmark. It has no production traffic, retry or cancellation path.

Each server has 16 slots and issues at most four or sixteen requests concurrently. A single backlog supplies the next free slot. Eight waves of work include the initial fill and final drain. The 4-client queue contains 32 requests and the 16-client queue contains 128. Each has 50% fresh Python, Go, TypeScript or Rust generation, 25% Python edits and 25% repetitive Python. The four prior mixed batches are replayed twice per queue. Every output has 256 tokens. The prompts are short, synthetic and repeated. This test measures throughput with a backlog. It does not model arrivals over a network.

## Controls

[freeze.py](freeze.py) checks the original [adaptive comparison](../adaptive120/README.md) and freezes queues and token references before GPU use. [replay.py](replay.py) feeds recorded events and synthetic slot reuse through the live dispatch loop. [validate.py](validate.py) replays all new raw engine streams, including warmups, and compares measured records with the frozen IDs. Replaying responses saves testing time for the driver. Every timed output was generated on the GPU.

The [locked job](run.sh) uses the same tile4Limit and adaptive builds as the previous study. Fixed 8 uses spec 8. Adaptive uses spec 14 and suffix draft 3 for an 8-row neural block and up to 16 lookup rows. Both use STQ 4.000 bpw, all 10,240 experts resident, 4,096 context, NVFP4 KV, greedy DFlash2, prefill 2,048 and prompt cache off. Draft logging is off in both arms. Compare against the controls here because earlier experiments used different instrumentation.

Four processes ran fixed, adaptive, adaptive, fixed. Each of the first two ran C4 then C16, waves then refill at both loads. The last two reversed both orders. Two excluded warmups of 64 and 96 tokens precede each client count. Rates pool tokens over wall time. Two process observations per cell give limited precision, especially for small width differences.

## Reading the tables

* Output rate includes prompt processing, local dispatch and draining all work. Outstanding counts requests from dispatch to completion. Admitted counts from BADM to completion. Both are time averages and neither measures GPU utilization.
* Time to first token and completion latency start at each dispatch and exclude time waiting in the FIFO. Backlog completion times start at the queue launch and include waiting. Percentiles use nearest rank across both orders.
* Refill send gap runs from reading BDONE to starting the next submission on that slot. Admission delay measures submission through reading BADM. These include host-side timing effects.
* From this directory, run `bash verify.sh` with the adjacent adaptive120 archive available. This checks hashes, replays previous and current streams, validates runtime recovery and rebuilds the report without using the GPU.

## Upstream checks

[Basalt PR 5880](https://github.com/jesdga95/basalt/pull/5880) describes missed window counts for tokens produced at admission. The driver counts token IDs directly. [PR 5885](https://github.com/jesdga95/basalt/pull/5885) covers overlapped prompt reads with adapters. This experiment uses no adapters. [Issue 3698](https://github.com/jesdga95/basalt/issues/3698) reports premature concurrent termination, so each request must finish at the exact reference length. [Issue 3358](https://github.com/jesdga95/basalt/issues/3358) concerns short requests waiting behind a long prompt read. These short coding prompts leave long-prefill interference untested.
