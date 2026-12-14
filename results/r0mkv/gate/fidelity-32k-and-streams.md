# R0M-KV vs R0 comparison (generated)

- kld: 0.02232 CI [0.01920, 0.02540] thr 0.04 -> **PASS** (preferred 0.02: FAIL) (n=44950, clusters=157)
- dnll: 0.01380 CI [0.01075, 0.01724] thr 0.01 -> **FAIL** (preferred 0.005: FAIL) (n=44950, clusters=157)
- top1_disagreement: 0.04621 CI [0.03636, 0.05522] thr 0.1 -> **PASS** (n=44950, clusters=157)
- category codeedit: KLD 0.01831 [0.01437, 0.02235] thr 0.06 -> **PASS** (n=8613)
- category needle: KLD 0.02084 [0.01860, 0.02386] thr 0.06 -> **PASS** (n=2241)
- category prose: KLD 0.04019 [0.03403, 0.04394] thr 0.06 -> **PASS** (n=6138)
- category python: KLD 0.02284 [0.01743, 0.02715] thr 0.06 -> **PASS** (n=6138)
- category toolcall: KLD 0.01888 [0.01732, 0.02043] thr 0.06 -> **PASS** (n=21820)
- covered mass mean 0.9943, p5 0.9701, positions <0.9: 762

| margin bucket | n | flips | flip rate |
|---|---:|---:|---:|
| [0.0,0.1) | 1153 | 595 | 0.516 |
| [0.1,0.25) | 1386 | 517 | 0.373 |
| [0.25,0.5) | 2207 | 520 | 0.2356 |
| [0.5,1.0) | 3397 | 332 | 0.0977 |
| [1.0,2.0) | 4877 | 96 | 0.0197 |
| [2.0,inf) | 31930 | 17 | 0.0005 |

Flips with margin >= 1 nat: 113; positions with |dNLL| >= 3: 8

## full_vocab
```json
{
 "codeedit": {
  "n": 140,
  "n_clusters": 20,
  "kld_full": {
   "mean": 0.014764381667633018,
   "lo": 0.00561007763562919,
   "hi": 0.02633741414327618
  },
  "kld_top256_same_positions": {
   "mean": 0.014692128518153904,
   "lo": 0.0056056773068149665,
   "hi": 0.02615800227027708
  },
  "gap_full_minus_top256": 7.22531494791144e-05,
  "meets_200_per_category": false
 },
 "needle": {
  "n": 42,
  "n_clusters": 6,
  "kld_full": {
   "mean": 0.021423459440116456,
   "lo": 0.0076379387710538635,
   "hi": 0.03522379141469399
  },
  "kld_top256_same_positions": {
   "mean": 0.021409976285532,
   "lo": 0.007631687245942913,
   "hi": 0.035200752409964155
  },
  "gap_full_minus_top256": 1.348315458445451e-05,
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
  "n": 175,
  "n_clusters": 25,
  "kld_full": {
   "mean": 0.017837801549493073,
   "lo": 0.006687835712986807,
   "hi": 0.033572902902379395
  },
  "kld_top256_same_positions": {
   "mean": 0.017798674487732383,
   "lo": 0.006665294865317456,
   "hi": 0.0335121738398586
  },
  "gap_full_minus_top256": 3.9127061760690224e-05,
  "meets_200_per_category": false
 }
}
```
