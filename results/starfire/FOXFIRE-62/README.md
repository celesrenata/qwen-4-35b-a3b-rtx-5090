# FOXFIRE 62 · 12 × 1,048,576

Prepared offline. No GPU measurements yet. This experiment uses FOXFIRE-61/enhanced and the pinned original engine. The 61 result tree must remain available. Only run job.sh inside a dedicated gpuq job named with foxfire62 after authorization for a production outage. The queue owns service recovery. Never run the worker directly.

The 61 capacity boot measured 10,053 expert slots despite the static predictor reporting 10,240. budget.py uses the differential slot cost and charges for 188 expert blobs to cover rounding. This is an estimate under unchanged background usage. The smaller GPU KV working set could increase transfers and reduce throughput. The host KV pool stays at 70,000 MiB.

The primary profile is 24,576 cells. Fall back to 20,480 only for an isolated expert-count gate rejection. Both arms must pass capacity and exact occupancy before speed, retrieval, native, concurrency and cancellation. Any guard stop ends testing. Review raw results and errors before qualification. Production settings remain unchanged.

Source path.sh and run "$py" -B offline_test.py to repeat the CPU checks. offline.log records the preflight. Verify production after queue recovery with verify.py.

## Measured outcome, December 30

Both requested profiles were clamped to 40,960 by the FP8 indexer. The estimates in offline.log assume an unattainable hot window on this engine. See measured.json and audit62.py. Neither profile qualified. No speed or OG run followed. Original production identity and streaming verified in restored.txt.
