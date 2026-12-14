# Capacity frontier (FP8, one RTX 5090)

Terms. **Demonstrated**: a run held the stated occupancy and decoded. **Qualified**: demonstrated, plus corpus, retrieval and isolation checks listed below. **Deployed**: the active NixOS profile. Only F8-D is deployed. F8-H, F8-20 and F8-12M are installed as selectable profiles.

| Configuration | Accounting (engine) | Run | Result | Level |
|---|---|---|---|---|
| F8-H, 16 × 262,144 | feasible | `lv-cap-h-fp8` | 4,194,176 tokens exact, 16 decoding at once, 10,240 experts, host MemAvailable min 76.7 GiB | qualified (selectable) |
| F8-20, 20 × 262,144 | feasible | `lv-f8-20x256k` | 20 sessions exact, 5,242,720 tokens held, 20 decoding at once at 1,482.6 tok/s aggregate, 10,240 experts, peak 31,233 MiB, host min available 70.4 GiB | qualified for selection (limits below) |
| F8-24 | infeasible: surplus −1,007 MiB, 9,643 expert slots | probe only | not run | not feasible without cutting experts |
| F8-32 | infeasible: 7,572 expert slots | probe only | not run | not feasible |
| mixed 16 × 262,144 + 4 × 1,048,576 | infeasible: 9,944 expert slots | probe only | not run | not feasible |
| F8-12M, 12 × 1,048,576 | passes GPU accounting (10,240 experts, surplus 901 MiB); needs 67.5 GiB pinned KV, so POOL=70,000 MiB | `lv-f8-12x1m` | 12 sessions exact, 12,582,816 tokens held, 12 decoding at once at 634.5 tok/s aggregate, peak 30,787 MiB, wall 793.6 s, host min available 29.6 GiB | demonstrated; not fully qualified (RAM-guard stop below) |

F8-36 was not probed: F8-32 already fails the expert-slot requirement, and the directive says not to repeat infeasible configurations without a new memory mechanism. None exists, so no GPU time went to them after the probes.

## F8-20 qualification (engine `fp8h`, ring 33, `BASALT_QWEN4_OWN_MIN_RING=1`)

| Check | Result |
|---|---|
| Corpus, 185 tasks, 2 runs | 148 / 148 validated, wall 399.2 and 398.7 s: **1,335 validated tasks/GPU-h** (FP32 H 1,320, F8-H ring 1,453, F8-D 1,628). Task for task identical to F8-H (`results/foxfire/f820_taskdiff.txt`). |
| Expert-cache loans | **Not eliminated**: 185 of 185 reads lend in both runs (`buffers need 1.51 to 1.62 GiB, 1.66 GiB is free, 1.12 GiB stays free`). Free VRAM after load is 1,892 MiB, 1.7 GiB below F8-H, so the ring knob alone does not restore buffers at 20 sessions. |
| Stream | single 696.9 tok/s, aggregate C2/C4/C6 788.5 / 1,130.8 / 1,255.4; prefill 31.9 to 32.3K tok/s at 32K and 100K (`stream_F820.json`) |
| Concurrent occupied retrieval, 20 sessions of about 246K tokens (4.93M tokens in flight) | 56 of 60 slots ok, **0 cross-session contamination** (a miss carried no other session's code) |
| Control on identical prompts | FP32 H (16 sessions): 45 of 48. The same 16 prompts on F8-20: 45 of 48 (44 both ok, 1 F8-only, 1 FP32-only, 2 both missed). No retrieval difference at this load. |
| Cancellation | two sessions cancelled mid-prefill (`end=cancelled` after 25.7 s); the 18 survivors graded 52 of 54; the two freed slots served new sessions (5 of 6), no errors |
| Warm prefix (253K tokens) | cold 9.8 to 10.0 s, warm 0.7 to 0.9 s; the engine's own line reports 253,438 of 253,442 tokens cached; replies identical to the cold ones; 3 of 3 sessions |
| E4 | not re-run at these flags (E4 boots single-slot servers); the numerics are those of F8-H (704/720). |
| D3/D4 | not re-run on this profile; same engine and numerics as F8-H |

Verdict: qualified for selection as the balanced high-capacity profile, with the loan and productivity limits above. Not routed automatically.

## F8-12M checks (engine `fp8h`, ring 33, POOL 70,000 MiB, `lv-f812m-conc2`, `lv-f812m-warm`)

| Check | Result |
|---|---|
| Concurrent occupied retrieval, 12 sessions of 1.004 to 1.006M tokens (12.06M tokens in flight, 776 s) | 30 of 36 slots ok; all 6 misses are decoy codes; 0 contamination |
| Cancellation | 2 sessions cancelled mid-prefill. Survivors 25 of 27 slots ok, **one survivor (B4) returned HTTP 500**: the engine's RAM guard stopped it (`RAM low (1072 MiB free < 2048 MiB guard) and the system stalls on memory ... lower --resident-budget-gib`). Fresh sessions on the freed slots: 5 of 6 ok, no errors. |
| Warm prefix at 1.031M tokens | cold 61.6 and 64.3 s, warm 1.3 and 0.9 s; 1,031,014 of 1,031,018 and 1,031,320 of 1,031,324 tokens cached; 12 of 12 slots ok on both passes |
| 512K retrieval, 4 sequential sessions of 513K tokens | 10 of 12 slots ok (1 decoy, 1 other) |
| Loans | 31 of 31 reads lend, 0 keep (the ring knob does not help at 1M) |
| Isolation | no miss in any phase carried another session's code |

Interpretation. The 70,000 MiB pinned pool leaves the host with little headroom: the engine's guard refused one request when free RAM fell to 1,072 MiB. That is protective behaviour and not a crash, but the request failed, so the profile cannot be called reliable at this pool size under concurrent load. The 12M run was made once; I do not know whether a smaller concurrent load or a different host state avoids the event. Retrieval at 0.5M and 1M is 83 % of slots with decoy-type misses. There is no FP32 comparator at those lengths in this campaign, so I do not attribute that rate to FP8 or to the length. Prefix reuse, isolation and cancellation work at 1M.

**F8-12M is not advertised as fully qualified.** It is selectable as an extreme-context profile with these limits stated in its NixOS note and in `DEPLOYMENT.md`.

## Not done

* F8-24, F8-32, F8-36 and the mixed profile on the GPU (infeasible by accounting).
* A 12M corpus, E4 or D3 run (the profile is for occupancy, not coding throughput).
* An FP32 comparator at 512K or 1M.
* Repeats of the 12M run: it ran once with 3,000-token generation limits in the capacity run and 6,000 in the probe.
