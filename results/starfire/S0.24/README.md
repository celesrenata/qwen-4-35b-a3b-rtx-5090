# STARFIRE S0.24 | 2026-12-28 Pacific

Checkpoint reuse demonstrated. No deployment of the candidate. All inputs synthetic and all tool calls inert. The focus transformation quotes untrusted tool data inside user content. Never run this on client traffic.

## Window and recovery

Eight A pairs on the original engine gave no hits even with session pinning. Automatic placement then started the 846 candidate with 10195 expert slots. The guard halted before inference, and automatic restoration started the original with 10188 slots. The second attempt requested exactly 10240 experts, kept the 128 MiB reserve and ran the complete screen and C/D trials without further switches. Loopback 18084, same pinned executable and pack. Candidate arena 2410 MiB versus 2444 originally. Differences include start state, placement planning and read segmentation. The candidate used --tail-role-token 846 and --expert-cache 10240. This is not a single-variable speed comparison.

A one-start runtime override requested 10240 on the restored original without the checkpoint change. DropInPaths empty after restoration, Restart on-failure, original PID after restore 2147178. Metrics showed -1 tail, 10240 slots for experts, 16 x 262144, NVFP4 KV, spec 8, arena 2444. Front end returned loaded and produced OK in a completion. GPU lock released. No new Xid or mapping errors found. Next startup uses automatic sizing, so check the expert count again.

## Evidence

Screen 8/8 hits with 481137 of 482325 focused tokens reused. Three outputs went from correct to incorrect across 16 responses. Candidate used unpinned sessions on C/D. Exactly one focused attempt on a flagged first proposal when evidence was available. No grading data fed into generation. C and D were already measured under S0.23. These are repeated synthetic cases, not unseen samples.

| Cohort | S0.23 low | S0.24 first | S0.24 final | Retries | Valid/h first to final |
|---|---:|---:|---:|---:|---:|
| C |121|118|139|27|1029.4 to 1048.2|
| D |120|123|145|25|1043.9 to 1093.0|
| Combined |241|241|284|52|1036.8 to 1070.6|

All 52 retry requests hit, with 2719791 of 2727374 retry tokens reused. Only 47 used the same logged slot. Grading of final vs candidate first answers gave 43 gains and 0 losses, but vs S0.23 low it gave 56 gains and 13 losses. First answers alone changed 19 each way. Rates use summed HTTP durations, excluding between-call work. Whole candidate elapsed on C/D gives 1065 correct/h. S0.23 original was 1094.2 correct/h by summed request time under different desktop load. No general speed claim. The four slowest retries took 62.09 of 118.17 retry seconds. limits.py is post hoc, charges timed-out tasks as failures, and omits cancellation and cache recovery costs. Test an explicit bounded retry budget and compare first-attempt output stability before promotion.

## Local reproduction

In this directory run python3 -B report.py CD and python3 -B limits.py with the sibling S0.21, S023-paired, S0.22-replay, S0.20 and Inkling grading modules intact. verified.jsonl contains candidate records matched to engine journal order by prompt, cached and generated counts. checks.py and screen.py need the original boot journal. supervisor.txt is a record only. The controller and guard need a separate isolated window and fresh output paths. Keep raw files private. See dspine/README.md for metadata-only compatibility work.
