# R0M-KV vs R0 comparison (generated)

- kld: 0.03151 CI [0.02398, 0.03885] thr 0.04 -> **PASS** (preferred 0.02: FAIL) (n=12276, clusters=6)
- dnll: 0.00275 CI [-0.00267, 0.00769] thr 0.01 -> **PASS** (preferred 0.005: PROVISIONAL) (n=12276, clusters=6)
- top1_disagreement: 0.07959 CI [0.05922, 0.09791] thr 0.1 -> **PASS** (n=12276, clusters=6)
- category prose: KLD 0.04019 [0.03403, 0.04394] thr 0.06 -> **PASS** (n=6138)
- category python: KLD 0.02284 [0.01743, 0.02715] thr 0.06 -> **PASS** (n=6138)
- covered mass mean 0.9797, p5 0.8835, positions <0.9: 762

| margin bucket | n | flips | flip rate |
|---|---:|---:|---:|
| [0.0,0.1) | 631 | 320 | 0.5071 |
| [0.1,0.25) | 732 | 256 | 0.3497 |
| [0.25,0.5) | 1132 | 250 | 0.2208 |
| [0.5,1.0) | 1601 | 118 | 0.0737 |
| [1.0,2.0) | 2096 | 32 | 0.0153 |
| [2.0,inf) | 6084 | 1 | 0.0002 |

Flips with margin >= 1 nat: 33; positions with |dNLL| >= 3: 4

## full_vocab
```json
"not run: no fv_*.tsv rows in both directories"
```
