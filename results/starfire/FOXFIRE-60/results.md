## Median latency by request type

All values are client seconds to stream completion. Each cell compares the FOXFIRE 58 reference B to the adaptive F candidate. Stream counts are simultaneous client launches. Single streams use separate JSON and tool calls. The other rows use half of each.

| Effort | Window | Clients | JSON B → F | Tool B → F | F peak output overlap |
|---|---:|---:|---:|---:|---:|
| off | 4K | 1 | 0.044 → 0.042 | 0.132 → 0.130 | 1 |
| off | 4K | 4 | 0.095 → 0.102 | 0.212 → 0.236 | 3 |
| off | 4K | 8 | 0.147 → 0.148 | 0.316 → 0.319 | 6–7 |
| off | 4K | 16 | 0.242 → 0.246 | 0.576 → 0.464 | 14 |
| off | 64K | 1 | 0.068 → 0.080 | 0.188 → 0.137 | 1 |
| off | 64K | 4 | 0.108 → 0.150 | 0.396 → 0.306 | 2 |
| off | 64K | 8 | 0.169 → 0.266 | 0.949 → 0.426 | 7–8 |
| off | 64K | 16 | 0.283 → 0.405 | 3.235 → 0.642 | 9–16 |
| off | 256K | 1 | 0.120 → 0.140 | 0.382 → 0.190 | 1 |
| off | 256K | 4 | 0.239 → 0.352 | 0.997 → 0.490 | 4 |
| off | 256K | 8 | 0.388 → 0.587 | 3.124 → 0.807 | 5–7 |
| off | 256K | 16 | 0.734 → 0.950 | 11.638 → 1.375 | 9–13 |
| low | 4K | 1 | 0.098 → 0.085 | 0.234 → 0.192 | 1 |
| low | 4K | 4 | 0.192 → 0.195 | 0.332 → 0.354 | 4 |
| low | 4K | 8 | 0.319 → 0.304 | 0.488 → 0.497 | 8 |
| low | 4K | 16 | 0.724 → 0.433 | 0.886 → 0.782 | 16 |
| low | 64K | 1 | 0.137 → 0.126 | 0.170 → 0.158 | 1 |
| low | 64K | 4 | 0.360 → 0.342 | 0.486 → 0.482 | 4 |
| low | 64K | 8 | 0.582 → 0.581 | 0.670 → 0.671 | 8 |
| low | 64K | 16 | 0.983 → 0.838 | 1.132 → 1.190 | 16 |
| low | 256K | 1 | 0.240 → 0.227 | 0.305 → 0.295 | 1 |
| low | 256K | 4 | 0.639 → 0.638 | 0.691 → 0.673 | 4 |
| low | 256K | 8 | 1.105 → 1.081 | 1.166 → 1.155 | 8 |
| low | 256K | 16 | 1.797 → 1.583 | 2.112 → 2.293 | 16 |
| high | 4K | 1 | 0.403 → 0.395 | 0.232 → 0.242 | 1 |
| high | 4K | 4 | 0.489 → 0.489 | 0.443 → 0.446 | 4 |
| high | 4K | 8 | 0.623 → 0.591 | 0.626 → 0.590 | 8 |
| high | 4K | 16 | 0.889 → 0.815 | 0.971 → 1.000 | 16 |
| high | 64K | 1 | 0.169 → 0.190 | 0.250 → 0.262 | 1 |
| high | 64K | 4 | 0.685 → 0.571 | 0.742 → 0.582 | 4 |
| high | 64K | 8 | 0.844 → 0.849 | 0.870 → 0.879 | 8 |
| high | 64K | 16 | 1.263 → 1.019 | 1.413 → 1.278 | 16 |
| high | 256K | 1 | 0.347 → 0.361 | 0.420 → 0.421 | 1 |
| high | 256K | 4 | 0.768 → 0.765 | 0.925 → 0.920 | 4 |
| high | 256K | 8 | 1.194 → 1.196 | 1.426 → 1.428 | 8 |
| high | 256K | 16 | 2.071 → 1.845 | 2.457 → 2.533 | 16 |
| xhigh | 4K | 1 | 0.213 → 0.212 | 0.366 → 0.370 | 1 |
| xhigh | 4K | 4 | 0.348 → 0.335 | 0.542 → 0.543 | 4 |
| xhigh | 4K | 8 | 0.438 → 0.442 | 0.743 → 0.762 | 8 |
| xhigh | 4K | 16 | 0.771 → 0.674 | 1.133 → 1.116 | 16 |
| xhigh | 64K | 1 | 0.210 → 0.189 | 0.342 → 0.341 | 1 |
| xhigh | 64K | 4 | 0.652 → 0.657 | 0.729 → 0.739 | 4 |
| xhigh | 64K | 8 | 1.053 → 1.044 | 1.103 → 1.104 | 8 |
| xhigh | 64K | 16 | 1.161 → 1.051 | 1.623 → 1.628 | 16 |
| xhigh | 256K | 1 | 0.332 → 0.317 | 0.486 → 7.223 | 1 |
| xhigh | 256K | 4 | 0.922 → 1.063 | 1.066 → 1.194 | 4 |
| xhigh | 256K | 8 | 1.380 → 1.383 | 1.650 → 1.656 | 8 |
| xhigh | 256K | 16 | 2.308 → 2.216 | 2.900 → 2.895 | 16 |

## How scheduling changed the 16-client workload at 256K

The static reference uses native opening alone for off and the fixed FOXFIRE 59 scheduler for the three thinking modes. Tool-only rows compare against B.

| Effort | Group | Type | B p50 | Static p50 | F p50 | F p95 | F correct | F reuse |
|---|---|---|---:|---:|---:|---:|---:|---:|
| off | mixed | json | 0.7343 | 1.08477 | 0.95015 | 1.01541 | 16/16 | 99.999617% |
| off | mixed | tool | 11.6381 | 1.35585 | 1.37537 | 1.42798 | 16/16 | 99.999617% |
| low | mixed | json | 1.79671 | 1.50721 | 1.58282 | 1.68779 | 32/32 | 99.999617% |
| low | mixed | tool | 2.11232 | 2.26439 | 2.29344 | 2.37123 | 32/32 | 99.999617% |
| low | tools | tool | 2.32871 | — | 2.21887 | 2.52047 | 48/48 | 99.999618% |
| high | mixed | json | 2.07108 | 1.74821 | 1.84505 | 2.41387 | 16/16 | 99.999617% |
| high | mixed | tool | 2.45693 | 2.6826 | 2.53268 | 2.65625 | 16/16 | 99.999617% |
| xhigh | mixed | json | 2.30763 | 2.01183 | 2.21578 | 2.65613 | 16/16 | 99.999617% |
| xhigh | mixed | tool | 2.8996 | 2.91851 | 2.89535 | 3.35689 | 16/16 | 99.999617% |

## Matched cost and correctness

- B produced 92,687 completion tokens across 728 requests. Exact answers were 724/728.
- F produced 92,687 completion tokens across 728 requests. Exact answers were 724/728.

The applied workload cap was 704 completion tokens except for the eight added tool-only cases, which used 384. These are structured-output fixture measurements and do not establish performance on unrestricted reasoning.
