# 16-slot priority profile

One queue contains 128 requests and 32,768 output tokens. Values below are mean milliseconds per queue for the two mirrored observations of each mode. Positive savings favour the oracle.

| Host interval | Normal | Oracle | Saved | Share of normal wall |
|---|---:|---:|---:|---:|
| Target verification including folded prompt rows | 9527.76 | 8486.90 | 1040.87 | 73.67% |
| Acceptance and setup | 13.74 | 13.36 | 0.39 | 0.11% |
| Commit submission | 41.97 | 42.74 | -0.77 | 0.32% |
| Emission, draft and result handling | 1229.52 | 1155.21 | 74.31 | 9.51% |
| Remaining wall time including standalone prefill | 2119.79 | 2123.87 | -4.08 | 16.39% |
| End to end | 12932.78 | 11822.08 | 1110.70 | 100.00% |

| Order | Wall ms | Verification ms | Draft interval ms | Output t/s |
|---|---:|---:|---:|---:|
| Normal A | 12927.72 | 9523.56 | 1227.79 | 2534.7 |
| Oracle A | 11828.78 | 8490.16 | 1156.41 | 2770.2 |
| Oracle B | 11815.38 | 8483.64 | 1154.01 | 2773.3 |
| Normal B | 12937.85 | 9531.97 | 1231.25 | 2532.7 |

## Summed kernel durations in ms

| Activity | Normal | Oracle | Difference |
|---|---:|---:|---:|
| All verification kernels | 11343.99 | 10228.42 | 1115.57 |
| Routed gate/up and down | 4482.25 | 3906.84 | 575.41 |
| Expert input, middle, output and copy | 988.81 | 853.35 | 135.46 |
| Draft interval excluding commit kernels | 1166.98 | 1133.99 | 32.98 |
| Including Q8 A16 MMA | 469.72 | 447.41 | 22.31 |
| Including head top-k | 198.39 | 195.85 | 2.54 |
| Concurrent commit kernels in draft interval | 1129.72 | 1035.89 | 93.83 |

Separate projection trace, one observation per mode. The final two rows count overlapping kernel time once by start phase.

| Activity | Normal ms | Oracle ms | Difference ms |
|---|---:|---:|---:|
| Gate/up | 2502.66 | 2209.48 | 293.17 |
| Down | 1971.25 | 1695.57 | 275.68 |
| Combined projection | 4473.91 | 3905.05 | 568.85 |
| Verification GPU union | 8734.51 | 7706.96 | 1027.55 |
| Draft interval GPU union including commits | 1201.81 | 1132.95 | 68.86 |

## Normal run draft accounting

| Slice | Windows | Offered | Accepted | Acceptance | Rejected | Rejected within budget |
|---|---:|---:|---:|---:|---:|---:|
| All | 6714 | 34201 | 26310 | 76.93% | 7891 | 7832 |
| repeat | 613 | 7633 | 7590 | 99.44% | 43 | 43 |
| neural | 5950 | 23475 | 16548 | 70.49% | 6927 | 6868 |
| edit | 1259 | 8989 | 7039 | 78.31% | 1950 | 1931 |
| lookup | 764 | 10726 | 9762 | 91.01% | 964 | 964 |
| code | 4842 | 17579 | 11681 | 66.45% | 5898 | 5858 |

Neural and lookup are an alternative partition by window source. The initial admission token can be outside the grouped verifier.

- Normal used 480 verifier groups, 349 at 16 active slots and 479 nonempty draft calls. At full occupancy the mean verification interval was 20.636 ms and the draft interval was 2.700 ms per group. 3072 input rows were folded. 0 proposed rows were trimmed before verification.
- Oracle used 475 verifier groups, 352 at 16 active slots and 474 nonempty draft calls. At full occupancy the mean verification interval was 18.433 ms and the draft interval was 2.536 ms per group. 3072 input rows were folded. 8561 proposed rows were trimmed before verification.
