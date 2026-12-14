# R0M-KV vs R0 comparison (generated)

- kld: 0.02235 CI [0.01971, 0.02506] thr 0.04 -> **PASS** (preferred 0.02: FAIL) (n=54040, clusters=191)
- dnll: 0.01516 CI [0.01208, 0.01845] thr 0.01 -> **FAIL** (preferred 0.005: FAIL) (n=54040, clusters=191)
- top1_disagreement: 0.04513 CI [0.03693, 0.05304] thr 0.1 -> **PASS** (n=54040, clusters=191)
- category codeedit: KLD 0.02088 [0.01690, 0.02494] thr 0.06 -> **PASS** (n=12727)
- category needle: KLD 0.01984 [0.01789, 0.02244] thr 0.06 -> **PASS** (n=3582)
- category prose: KLD 0.04019 [0.03403, 0.04394] thr 0.06 -> **PASS** (n=6138)
- category python: KLD 0.02284 [0.01743, 0.02715] thr 0.06 -> **PASS** (n=6138)
- category toolcall: KLD 0.01902 [0.01758, 0.02043] thr 0.06 -> **PASS** (n=25455)
- covered mass mean 0.9952, p5 0.9785, positions <0.9: 762

| margin bucket | n | flips | flip rate |
|---|---:|---:|---:|
| [0.0,0.1) | 1316 | 670 | 0.5091 |
| [0.1,0.25) | 1601 | 613 | 0.3829 |
| [0.25,0.5) | 2565 | 614 | 0.2394 |
| [0.5,1.0) | 4016 | 410 | 0.1021 |
| [1.0,2.0) | 5758 | 114 | 0.0198 |
| [2.0,inf) | 38784 | 18 | 0.0005 |

Flips with margin >= 1 nat: 132; positions with |dNLL| >= 3: 9

## tasks
```json
{
 "codeedit": {
  "n": 30,
  "both": 27,
  "ref_only": 1,
  "new_only": 2,
  "neither": 0,
  "ref_rate": 0.9333333333333333,
  "new_rate": 0.9666666666666667,
  "diff": 0.033333333333333326,
  "newcombe_lo": -0.11070795974233452,
  "newcombe_hi": 0.18377684040402273,
  "mcnemar_p": 1.0,
  "wilson_new": [
   0.8332960885388428,
   0.9940914096838022
  ],
  "provisional_n": false,
  "note": "fewer than 10 discordant pairs: quote exact McNemar only",
  "noninferior_5pp": false,
  "verdict": "PROVISIONAL"
 },
 "needle": {
  "n": 10,
  "both": 8,
  "ref_only": 0,
  "new_only": 1,
  "neither": 1,
  "ref_rate": 0.8,
  "new_rate": 0.9,
  "diff": 0.09999999999999998,
  "newcombe_lo": -0.13436526112346814,
  "newcombe_hi": 0.3623297607693247,
  "mcnemar_p": 1.0,
  "wilson_new": [
   0.5958499704752279,
   0.982123787103926
  ],
  "provisional_n": true,
  "note": "fewer than 10 discordant pairs: quote exact McNemar only",
  "verdict": "PROVISIONAL"
 },
 "toolcall": {
  "n": 145,
  "both": 118,
  "ref_only": 9,
  "new_only": 9,
  "neither": 9,
  "ref_rate": 0.8758620689655172,
  "new_rate": 0.8758620689655172,
  "diff": 0.0,
  "newcombe_lo": -0.05983556012800904,
  "newcombe_hi": 0.05983556012800904,
  "mcnemar_p": 1.0,
  "wilson_new": [
   0.8123073306237041,
   0.9200155101980165
  ],
  "provisional_n": false,
  "verdict": "PROVISIONAL",
  "critical_regression_candidates": 9
 }
}
```

## retrieval
```json
{
 "cells": {
  "128K-d10-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d10-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d10-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d50-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d50-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d50-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d90-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d90-n1": {
   "ref": false,
   "new": true,
   "ref_passes": [
    false,
    false
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "128K-d90-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d10-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d10-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d10-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d50-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d50-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d50-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d90-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d90-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "256K-d90-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d10-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d10-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d10-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d50-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d50-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d50-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d90-n0": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d90-n1": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  },
  "64K-d90-n2": {
   "ref": true,
   "new": true,
   "ref_passes": [
    true,
    true
   ],
   "new_passes": [
    true,
    true
   ]
  }
 },
 "overall": {
  "n": 27,
  "both": 26,
  "ref_only": 0,
  "new_only": 1,
  "neither": 0,
  "ref_rate": 0.9629629629629629,
  "new_rate": 1.0,
  "diff": 0.03703703703703709,
  "newcombe_lo": -0.09119053093938442,
  "newcombe_hi": 0.1828346610012782,
  "mcnemar_p": 1.0,
  "wilson_new": [
   0.8754449685379289,
   1.0
  ],
  "provisional_n": false,
  "note": "fewer than 10 discordant pairs: quote exact McNemar only"
 },
 "regressions": [],
 "by_ctx": {
  "128K": {
   "ref": 8,
   "new": 9,
   "n": 9
  },
  "256K": {
   "ref": 9,
   "new": 9,
   "n": 9
  },
  "64K": {
   "ref": 9,
   "new": 9,
   "n": 9
  }
 },
 "verdict": "PASS"
}
```

## full_vocab
```json
{
 "codeedit": {
  "n": 210,
  "n_clusters": 30,
  "kld_full": {
   "mean": 0.021401218701285755,
   "lo": 0.010669207281738197,
   "hi": 0.035545901080109826
  },
  "kld_top256_same_positions": {
   "mean": 0.021330421457425294,
   "lo": 0.0106573976406197,
   "hi": 0.03543100293020223
  },
  "gap_full_minus_top256": 7.079724386046052e-05,
  "meets_200_per_category": true
 },
 "needle": {
  "n": 70,
  "n_clusters": 10,
  "kld_full": {
   "mean": 0.01587281081752692,
   "lo": 0.006248063327727101,
   "hi": 0.02637875478141352
  },
  "kld_top256_same_positions": {
   "mean": 0.015863436405921475,
   "lo": 0.006244902556181133,
   "hi": 0.026364004127234164
  },
  "gap_full_minus_top256": 9.374411605443667e-06,
  "meets_200_per_category": false
 },
 "prose": {
  "n": 189,
  "n_clusters": 27,
  "kld_full": {
   "mean": 0.03520099977854876,
   "lo": 0.02759471094073161,
   "hi": 0.04348740899045999
  },
  "kld_top256_same_positions": {
   "mean": 0.03415812066326303,
   "lo": 0.026743458510813015,
   "hi": 0.042199094067445514
  },
  "gap_full_minus_top256": 0.001042879115285729,
  "meets_200_per_category": false
 },
 "python": {
  "n": 189,
  "n_clusters": 27,
  "kld_full": {
   "mean": 0.03054635400980518,
   "lo": 0.02017248632899075,
   "hi": 0.04142171009985748
  },
  "kld_top256_same_positions": {
   "mean": 0.029536666696468955,
   "lo": 0.019475136184062592,
   "hi": 0.040025976382986654
  },
  "gap_full_minus_top256": 0.0010096873133362237,
  "meets_200_per_category": false
 },
 "toolcall": {
  "n": 315,
  "n_clusters": 45,
  "kld_full": {
   "mean": 0.014762576603229344,
   "lo": 0.0076246822628995925,
   "hi": 0.024173683576132695
  },
  "kld_top256_same_positions": {
   "mean": 0.01473203898248403,
   "lo": 0.0076081929608885525,
   "hi": 0.02412643915240677
  },
  "gap_full_minus_top256": 3.0537620745315144e-05,
  "meets_200_per_category": true
 }
}
```
