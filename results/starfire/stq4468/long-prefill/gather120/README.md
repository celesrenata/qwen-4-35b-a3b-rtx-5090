# STARFIRE on SM120 · activation gather

Keep [tile4Limit](clean-port/tile4Limit.patch) for long prompts at the 33,536 prefill cap. It led both new finalists in both process orders. The margins were small and varied with run order. Use a four-position balanced repeat before promoting a close result.

## Warm prefill at 66,617 tokens

Means in engine tokens/s. Each row compares builds within one RTX 5090 job.

| Sweep | NVFP4 | pairsmall | tile4Limit | Finalist | Finalist rate | Forward vs tile4Limit | Reverse | Pooled |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| [Packed pairs](20270101-160846-starfire-gathersector/report.json) | 42,870.8 | 30,165.2 | 30,347.6 | sector40b10 | 30,266.9 | −0.455% | −0.075% | −0.266% |
| [Raw fragments](20270101-161552-starfire-gatherraw/report.json) | 42,894.0 | 30,160.5 | 30,368.3 | rawsector40b6 | 30,294.4 | −0.470% | −0.015% | −0.243% |

The two sweeps tested whether staging activation fragments in shared memory could make writes more efficient. One shuffled half pairs before staging. The other staged the fragments directly. Both varied shared-memory stride, launch bounds and write order. The finalists won their kernel screens among new builds. Neither displaced the incumbent in the unprofiled benchmark.

## Next run

The 16 scale-store variants in `arms3` are compiled and unmeasured. Their patches group adjacent tokens and write two scales together. No GPU result is claimed for them. The prepared `run3.sh` now checks the correctness records and actual evidence before writing a passing verdict. The first two scripts are historical copies. Their queue verdict alone could miss a mismatch. Use `verify.sh` for the independent audit of both jobs.

[Methods and patch instructions](METHOD.md) · [Kernel profiles](profiles.json) · [Delta from pairsmall](patches/tile4Limit.patch)

## Verification and restoration

All 32 new kernels passed screening. Each finalist and tile4Limit matched pairsmall on 160 generated tokens and 30 top-64 scoring rows per job. Averaged over each job's opening and closing profiles, tile4Limit's input stage took 130.92 and 130.71 ms versus 130.97 and 132.20 ms for the respective finalists. The larger opportunity remains gate/up at 445–448 ms versus 119 ms for NVFP4.

FOXFIRE resumed with the [original engine and arguments](before.json). The [restored worker](after.json) advertised 262,144 tokens and passed two live chat checks. No experimental engine was deployed.
