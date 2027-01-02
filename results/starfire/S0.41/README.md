# S0.41 · 2026-12-29 · offline screening only

Production PHX FP8H and 1017 streamed OK and stopped normally after recovery. No change to service configuration. Current boot had zero kernel Xids at last check. Previous boot at 16:34:41 PST recorded Xid 31 on quickshell and 32 on clock. m7clock failed in prefill with unspecified launch failure. Root cause unresolved. Do not reuse m7clock as a completed control.

## S0.39–40

Run python3 compare.py m from ../S0.39-40. The 31 completed runs pass the saved count and token checks for 523 sequences across 20 prompt hashes. Recent versus CLOCK pooled +0.283% but opposing pairs (+1.379%, −0.815%) and a 5.8% loss at 16K solo. Frequency reduced misses by 1.808%, 3.795%, 2.456% at 64/128/256K. Against just m4clock the two frequency runs were +1.384% and +0.169%. No balanced estimate. The candidate matrix used 12 slots and 40960 resident cells. Production uses 16 and 35260. Do not infer production parity.

## S0.41

Compile replay.cpp with g++ -O3 -std=c++17, run from this directory to produce replay.csv and run python3 summarize.py. Four orderings (ascending and three seeded shuffles) model unknown within-epoch ordering. One sample per trace, 10240 slots per map. Rounds count 1024-slot sweep blocks, not GPU cycles. Max absolute CLOCK fill error against trace totals was 0.068%. Summary columns are insertion credit, hit credit, mean fill change %, mean round change % versus 1/1.

Shortlist 0/1 for lower traffic and fewer sweeps at all three long lengths. 16K neutral. The 0/2 variant reduces 128K fills further but saves fewer rounds. No speed or accuracy claim. candidate.py generates reuse.patch against the saved CLOCK source and compiles just the SM120 translation unit. The existing CPU admission test is independent of this kernel. Source and build inputs reference temporary sf39-celes staging. Verify provenance before rebuilding. Require GPU parity, bounded prefill canary with Xid monitoring, fresh balanced controls and full production capacity/quality checks before any promotion.
