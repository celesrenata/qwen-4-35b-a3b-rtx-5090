# R0M-KV vs R0 comparison (generated)

- kld: 0.02252 CI [0.01845, 0.02657] thr 0.04 -> **PASS** (preferred 0.02: FAIL) (n=9090, clusters=34)
- dnll: 0.02188 CI [0.01546, 0.02890] thr 0.01 -> **FAIL** (preferred 0.005: FAIL) (n=9090, clusters=34)
- top1_disagreement: 0.03982 CI [0.03109, 0.04787] thr 0.1 -> **PASS** (n=9090, clusters=34)
- category codeedit: KLD 0.02627 [0.01817, 0.03363] thr 0.06 -> **PASS** (n=4114)
- category needle: KLD 0.01817 [0.01530, 0.02367] thr 0.06 -> **PASS** (n=1341)
- category toolcall: KLD 0.01988 [0.01584, 0.02305] thr 0.06 -> **PASS** (n=3635)
- covered mass mean 0.9998, p5 0.9987, positions <0.9: 0

| margin bucket | n | flips | flip rate |
|---|---:|---:|---:|
| [0.0,0.1) | 163 | 75 | 0.4601 |
| [0.1,0.25) | 215 | 96 | 0.4465 |
| [0.25,0.5) | 358 | 94 | 0.2626 |
| [0.5,1.0) | 619 | 78 | 0.126 |
| [1.0,2.0) | 881 | 18 | 0.0204 |
| [2.0,inf) | 6854 | 1 | 0.0001 |

Flips with margin >= 1 nat: 19; positions with |dNLL| >= 3: 1

## full_vocab
```json
{
 "codeedit": {
  "n": 70,
  "n_clusters": 10,
  "kld_full": {
   "mean": 0.03467489276859122,
   "lo": 0.01166252982606561,
   "hi": 0.06900885145676611
  },
  "kld_top256_same_positions": {
   "mean": 0.034607007335968075,
   "lo": 0.01165486421553146,
   "hi": 0.06883893456408674
  },
  "gap_full_minus_top256": 6.788543262314234e-05,
  "meets_200_per_category": false
 },
 "needle": {
  "n": 28,
  "n_clusters": 4,
  "kld_full": {
   "mean": 0.007546837883642614,
   "lo": 8.804876153572618e-07,
   "hi": 0.015092795279669871
  },
  "kld_top256_same_positions": {
   "mean": 0.007543626586505684,
   "lo": 8.576528623679269e-07,
   "hi": 0.015086395520149001
  },
  "gap_full_minus_top256": 3.211297136930004e-06,
  "meets_200_per_category": false
 },
 "toolcall": {
  "n": 140,
  "n_clusters": 20,
  "kld_full": {
   "mean": 0.010918545420399684,
   "lo": 0.004377478336544124,
   "hi": 0.01897555261209651
  },
  "kld_top256_same_positions": {
   "mean": 0.010898744600923585,
   "lo": 0.004363629591216685,
   "hi": 0.01895681747547434
  },
  "gap_full_minus_top256": 1.9800819476098463e-05,
  "meets_200_per_category": false
 }
}
```
