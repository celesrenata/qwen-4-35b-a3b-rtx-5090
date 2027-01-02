# STARFIRE S0.23 paired run | esnixi | 2026-12-28 Pacific

No promotion. One exclusive GPU lock, one front-end interruption from 21:54:47 for 30m16s. Original engine PID 2806 remained up. Unit starfire-pair23 exited successfully, ExecStopPost restored foxfire-front, /v1/models on 18081 returned 200 loaded, lock released. No Xid or NVIDIA mapping failure in this window. This does not clear the prior crash or qualify concurrent service. Minimum sampled free VRAM 289 MiB and BAR1 170 MiB. Desktop activity varied. Treat timings as serial observations only.

Same frozen S0.21 generation family, C development then D confirmation. Each held 145 tool and 10 needle tasks. Both variants low effort, temperature zero. Order alternated within kind and length group, reversed initial order for D. No calls dispatched. C/D IDs repeat across cohorts, always join by cohort plus ID. Each needle task requires all three answers. Strict and normalized tool totals agree. 31,210,649 prompt tokens, 270,763 generated, zero reported cache hits. 620 server log records matched by sequence, prompt, cached and completion counts. Median draft acceptance and tokens/window are per-request medians of rounded server values.

| Arm | C | D | Both | Valid/h | p95 s |
|---|---:|---:|---:|---:|---:|
| Baseline |121|120|241|1094.2|6.310|
| Always focused |136|144|280|989.0|8.336|
| S0.22 selective replay |144|142|286|1000.3|n/a|

D focus gained 31, lost 7, paired two-sided exact p=0.000116. Across both sets, focused tool decoy errors fell from 49 to 5 and needle items rose from 59 to 60. Retry is a projection from observed paired responses and duration, charging both attempts for the 55 flagged tool tasks. Some focus attempts ran first. No online routing overhead or cancellation included. D selective gained 22 with 0 losses. Valid/h uses summed HTTP times. Same-family synthetic results cannot establish client performance.

## Recheck

Run python3 -B verify_run.py, python3 -B grade.py CD, and python3 -B compare.py C then D from this directory. draft.py relies on the original boot journal. Keep private receipts local. paired.py requires an isolated, monitored window with an external restore supervisor. Do not rerun in this directory. monitor.log fields are epoch, free framebuffer MiB, free BAR1 MiB, active slots, queued, host KV MiB. No other slot or queue was sampled.

See UPSTREAM.md. The CPU probe boundaries.py used the deployed tokenizer, the S0.21 pack.sh reader and common21.py. Across 145 C tool pairs the previous user header matched in 145, compared with zero at the assistant boundary. Candidate prefix 7064344/7073915 tokens. No live change to checkpoint or token flags. Test an isolated candidate for slot retention and output parity before considering an upstream port. C-cost.txt is illustrative only. The C timeout sweep found no throughput win so no time limit was selected for D. Focus quotes tool data into user content, so keep it restricted to synthetic tests.
