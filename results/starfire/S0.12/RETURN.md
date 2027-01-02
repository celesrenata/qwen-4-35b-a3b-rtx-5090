# STARFIRE S0.12 | 2026-12-28 Pacific

D1 stopped. No candidate advanced. Production restored and verified. No deployed changes.

The first attempt stopped before measurement on a malformed warmup record. The corrected job 20261228-190322-starfire-s012b ran 19:03:32–19:11:57 PST and exited 3 after the closing incumbent check. The recovery service verified executable, arguments, health and OmniRoute inference on its first attempt. The 1 Hz telemetry repeat in job-c.sh is unrun. Do not resume a performance comparison until incumbent repeatability is understood.

## Measurements

The schedule at each concurrency was incumbent, S1, S3, S3, S1, incumbent. Each load served 12 short and 12 long synthetic requests, greedy with 256 completion tokens, split across C1 and C4 at 32768 context per slot. Data covers 288 measured generations, 73728 output tokens. S1 and S3 each matched all 96 corresponding opening references by streamed text SHA-256, finish reason and counts. These hashes cannot locate a first differing token. No branch execution counters were collected.

The closing incumbent changed text for five of twelve short C4 requests, indices 0, 5, 7, 10 and 11. Other outputs matched. See verdict.json and verify.py. Server prompt and completion counts agree with the client across all 24 groups, with no prompt prefix reuse. These are screening shapes and do not establish a production regression.

## Why no speed verdict

The server medians for the incumbent changed from 575.95 to 636.90 tok/s at C1 short, 605.45 to 650.80 at C1 long, 262.95 to 240.00 at C4 short, and 116.15 to 122.55 at C4 long. Each exceeds 1.5 tok/s absolute drift. Discard timing comparisons including the provisional single-session estimates in summary.json. The first session also lacks continuous clock/thermal telemetry. Chunk gaps do not establish token latency.

## Next investigation

Use the incumbent alone with the five affected prompts and their original C4 peers. Log token IDs and first divergence, request arrival and slot order, batch composition, expert placement and per-second telemetry. Compare fixed order and swapped order, then DFlash2 depth 8 and a non-speculative control. The C4 arena changed from 2242 to 2181 MiB and the automatic RAM expert budget from 2.2 to 2.1 GB. Neither cause is established. Do not weaken the exactness criterion.

The qualification ladder requires a demonstrated benefit at D1 and D2 to enter D3. No full frozen accuracy run was admitted. Reference checksums, corrected scorer interface and 17 CPU scorer tests are in frozen/. The 417-conversation input includes seven conversations over 5120 tokens.
