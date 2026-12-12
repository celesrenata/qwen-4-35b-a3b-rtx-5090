# CR-06 full-vocabulary scoring repair (gpuq job 20261212-070930-cr06-fv: state succeeded, verdict pass)

Label: **full-vocabulary** (score_top=0, 248,320 log-probs per position). Never merged with top-256 E2/E3.

## Diagnosis
- Reproduced with the unchanged Gate v2 probe (`run_v2_tf.py probe-fv`): `ERR score: the scored position is not inside the stream`, rc 5.
- Source of the message: `include/basalt/program/ppl_gate.hpp`, `PplGate::begin_stream` (crown-acc). It refuses `first >= n - 1`; rows `first .. n-2` are scored (the row at source position p predicts ids[p+1]).
- Defect location: **harness**. `run_v2_tf.py` (`run_fv`, `run_probe`) sent `ids[:pos+1]`, so `first == n-1`. The engine behaves as documented. **No engine change** was made.
- Repair: `tools/crown/cr06_fv.py` sends `ids[:pos+2]` (`stream_for`); everything else is unchanged.

## Unit-level check (40-token stream, positions 3, 20, 37, R0 at nvfp4)
Record size 993,292 bytes (12 + 4 x 248,320); position and target correct; sum(exp(row)) = 1 within 1e-3 (float64 values 1.0000000, 1.0000001, 1.0000003); the score_top=256 text row lists exactly the top 256 of the full row with equal log-probabilities (within 1e-4) and the same target log-prob; argmax of the full row equals the token of a plain greedy request; two identical requests give identical bytes; the old `p+1` call still gets the engine's ERR. All checks held at all three positions (`fv_job/fv/unit.json`).

## Sample size reconciliation
The stored sample (`g1/gate/fv-sample.json`) has **1433** positions with **37** outliers (fv-sample-summary.json agrees). The protocol text says 1,446 positions and 56 outliers. No stored file explains the difference. The run used the stored sample, and every figure below carries its scored and missing counts.

## R0 against itself (R0-rebuild, KV nvfp4, two independent engine runs)
Scored 1433 of 1433, **missing rows 0**. Full-vocabulary KLD mean 0.0, max 0.0; **flips 0**; max |dNLL| 0.0; bit-identical rows 1433 of 1433. The repair is valid (KLD 0, flips 0).

## Finalist (R0-dense-q8, --kv int8, FP32 indexer) against R0 (nvfp4)
Scored 1433 of 1433, **missing rows 0** (not provisional on this count).
- Full-vocabulary KLD(R0 || finalist): mean 0.05435 (cluster bootstrap, seed 1234, 10,000 resamples, one-sided 95% interval [0.04466, 0.06582]), max 2.993.
- Shared-top-256 estimate on the same rows: mean 0.05347; gap full minus top-256 +0.00088.
- Top-1 flips: 256 of 1433 (17.9%); max |dNLL| 7.717.
- The sample is the Gate v2 stratified sample (margin buckets plus outliers), not a uniform draw. These means are not comparable with the E2 means (KLD 0.01128, top-1 3.80%) and are not a qualification criterion by themselves.

| category | n | full KLD mean | one-sided 95% upper | flips |
|---|---|---|---|---|
| code | 200 | 0.01620 | 0.02199 | 20 |
| codeedit | 213 | 0.03086 | 0.04328 | 42 |
| debugging | 209 | 0.05487 | 0.06541 | 40 |
| docs | 205 | 0.03693 | 0.04175 | 36 |
| reasoning | 206 | 0.03504 | 0.04102 | 32 |
| toolcall | 200 | 0.15751 | 0.20792 | 50 |
| tooljson | 200 | 0.05158 | 0.08919 | 36 |

Outliers scored: 37 of 37.

Files: `results/crown/CR06/fv_job/` (job directory copy: stdout, repro.txt, unit.txt, reports, hashes, fv/*.json), `fv_validation.json`.
