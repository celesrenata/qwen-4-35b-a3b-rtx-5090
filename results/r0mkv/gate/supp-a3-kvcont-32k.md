# R0M-KV vs R0 comparison (generated)

- kld: 0.02017 CI [0.01841, 0.02201] thr 0.04 -> **PASS** (preferred 0.02: FAIL) (n=37367, clusters=151)
- dnll: -0.01617 CI [-0.01841, -0.01408] thr 0.01 -> **PASS** (preferred 0.005: PASS) (n=37367, clusters=151)
- top1_disagreement: 0.03634 CI [0.03291, 0.03973] thr 0.1 -> **PASS** (n=37367, clusters=151)
- category codeedit: KLD 0.02079 [0.01590, 0.02582] thr 0.06 -> **PASS** (n=8594)
- category needle: KLD 0.01797 [0.01566, 0.01978] thr 0.06 -> **PASS** (n=2257)
- category toolcall: KLD 0.02015 [0.01832, 0.02209] thr 0.06 -> **PASS** (n=26516)
- covered mass mean 0.9997, p5 0.9986, positions <0.9: 0

| margin bucket | n | flips | flip rate |
|---|---:|---:|---:|
| [0.0,0.1) | 598 | 326 | 0.5452 |
| [0.1,0.25) | 798 | 322 | 0.4035 |
| [0.25,0.5) | 1319 | 354 | 0.2684 |
| [0.5,1.0) | 2290 | 262 | 0.1144 |
| [1.0,2.0) | 3322 | 83 | 0.025 |
| [2.0,inf) | 29040 | 11 | 0.0004 |

Flips with margin >= 1 nat: 94; positions with |dNLL| >= 3: 5

## full_vocab
```json
"not run: no fv_*.tsv rows in both directories"
```
