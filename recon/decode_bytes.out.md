| B | experts GB | dense GB | GDN state r/w GB | total GB per step | GB per token | roofline tok/s at 1.5 TB/s (aggregate) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.566 | 4.634 | 0.126 | 5.326 | 5.326 | 282 |
| 2 | 1.115 | 4.634 | 0.252 | 6.000 | 3.000 | 500 |
| 3 | 1.646 | 4.634 | 0.377 | 6.657 | 2.219 | 676 |
| 4 | 2.161 | 4.634 | 0.503 | 7.298 | 1.824 | 822 |
| 6 | 3.143 | 4.634 | 0.755 | 8.531 | 1.422 | 1,055 |
| 8 | 4.064 | 4.634 | 1.007 | 9.704 | 1.213 | 1,237 |

| dense component | GB | share of dense |
|---|---:|---:|
| GDN projections (BF16) | 2.023 | 43.7% |
| lm_head (BF16) | 1.017 | 22.0% |
| hyper-connections (BF16) | 0.686 | 14.8% |
| QSA projections (BF16) | 0.545 | 11.8% |
| shared experts (BF16) | 0.252 | 5.4% |
| PLE projections (BF16) | 0.042 | 0.9% |
| router (BF16) | 0.042 | 0.9% |
| indexer (BF16) | 0.026 | 0.6% |

B=1: experts 0.566 GB are 10.6% of the step's bytes
