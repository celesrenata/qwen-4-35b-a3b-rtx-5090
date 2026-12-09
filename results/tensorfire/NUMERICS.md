# TENSORFIRE numerical comparison (device, real R0 pack, `--check`)

A = original higher-precision activations with independently dequantised NVFP4 weights; B = same quantised operands as the path, FP64 arithmetic; C = the path's own arithmetic vs FP64 on identical operands.
Cell: median rel_l2 | max max_abs | mean bias | max p99.9 over the check records of the group (norm = error / reference RMS). Sources: results/tensorfire/raw/F1/warm-r1.check.jsonl, results/tensorfire/raw/F3/rpe-warm-r1.check.jsonl

## BASE

| quantity | rpe<=4 (observed) n_rec | rpe 5-8 n_rec | rpe>=16 n_rec |
|---|---|---|---|
| C gate/up vs FP64 on own operands | 7.54e-08 / 2.23e-06 / +1.4e-10 / 3.73e-07 | 7.55e-08 / 1.49e-06 / -2.9e-10 / 3.66e-07 | 7.52e-08 / 1.80e-06 / +1.3e-11 / 3.63e-07 |
| C down vs FP64 on own operands | 6.23e-08 / 1.89e-06 / +3.6e-11 / 3.73e-07 | 6.24e-08 / 1.94e-06 / -1.5e-10 / 3.59e-07 | 6.21e-08 / 1.76e-06 / +1.4e-10 / 3.68e-07 |
| C reduction vs FP64 | 6.70e-08 / 1.47e-06 / -1.6e-10 / 5.19e-07 | 6.73e-08 / 9.23e-07 / -3.5e-11 / 4.98e-07 | 6.56e-08 / 6.92e-07 / +7.8e-11 / 4.61e-07 |
| A gate vs exact activations | 9.29e-03 / 1.29e-01 / -9.3e-05 / 3.96e-02 | 9.60e-03 / 1.28e-01 / +2.1e-05 / 3.83e-02 | 9.69e-03 / 1.19e-01 / +9.1e-05 / 3.90e-02 |
| B gate (same quantisation, FP64) vs A | 9.29e-03 / 1.29e-01 / -9.3e-05 / 3.96e-02 | 9.60e-03 / 1.28e-01 / +2.1e-05 / 3.83e-02 | 9.69e-03 / 1.19e-01 / +9.1e-05 / 3.90e-02 |
| A h=SwiGLU vs exact | 1.26e-02 / 1.29e+00 / +3.2e-05 / 1.17e-01 | 1.31e-02 / 7.92e-01 / -6.0e-05 / 1.12e-01 | 1.34e-02 / 7.43e-01 / +9.3e-05 / 1.15e-01 |
| B h vs A | 1.26e-02 / 1.29e+00 / +3.2e-05 / 1.17e-01 | 1.31e-02 / 7.92e-01 / -6.0e-05 / 1.12e-01 | 1.34e-02 / 7.43e-01 / +9.3e-05 / 1.15e-01 |
| A y end-to-end vs exact | 1.53e-02 / 1.17e-01 / +1.1e-06 / 8.06e-02 | 1.55e-02 / 1.20e-01 / +3.7e-05 / 7.05e-02 | 1.59e-02 / 7.62e-02 / +8.8e-06 / 7.15e-02 |
| B y vs same-quantisation FP64 | 9.05e-08 / 1.01e-03 / -5.7e-09 / 8.53e-04 | 9.05e-08 / 9.93e-07 / -1.3e-10 / 5.96e-07 | 2.64e-06 / 1.66e-04 / +1.7e-08 / 1.59e-04 |
| B y (FP64, same quantisation) vs A | 1.53e-02 / 1.17e-01 / +1.1e-06 / 8.05e-02 | 1.55e-02 / 1.20e-01 / +3.7e-05 / 7.05e-02 | 1.59e-02 / 7.62e-02 / +8.8e-06 / 7.15e-02 |
| records | 68 | 6 | 4 |
| operand mismatches act_quant / requant (device vs host quantiser, summed) / reduce | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| nonfinite outputs | 0 | 0 | 0 |

## TC

| quantity | rpe<=4 (observed) n_rec | rpe 5-8 n_rec | rpe>=16 n_rec |
|---|---|---|---|
| C gate/up vs FP64 on own operands | 3.54e-08 / 1.09e-06 / -8.6e-11 / 2.18e-07 | 3.56e-08 / 7.70e-07 / -6.7e-11 / 2.05e-07 | 3.53e-08 / 7.77e-07 / -9.4e-11 / 2.09e-07 |
| C down vs FP64 on own operands | 3.51e-08 / 1.58e-06 / +9.1e-11 / 2.67e-07 | 3.50e-08 / 1.26e-06 / +1.3e-10 / 2.32e-07 | 3.53e-08 / 9.36e-07 / -5.8e-11 / 2.42e-07 |
| C reduction vs FP64 | 6.71e-08 / 9.30e-07 / -3.3e-11 / 5.43e-07 | 6.70e-08 / 6.65e-07 / +1.1e-10 / 4.65e-07 | 6.61e-08 / 6.64e-07 / -1.4e-11 / 4.40e-07 |
| A gate vs exact activations | 9.11e-02 / 1.80e+00 / +2.0e-03 / 3.51e-01 | 9.08e-02 / 2.23e+00 / +2.3e-03 / 3.23e-01 | 9.13e-02 / 9.60e-01 / +1.7e-03 / 3.33e-01 |
| B gate (same quantisation, FP64) vs A | 9.11e-02 / 1.80e+00 / +2.0e-03 / 3.51e-01 | 9.08e-02 / 2.23e+00 / +2.3e-03 / 3.23e-01 | 9.13e-02 / 9.60e-01 / +1.7e-03 / 3.33e-01 |
| A h=SwiGLU vs exact | 1.23e-01 / 1.44e+01 / -4.3e-04 / 1.13e+00 | 1.22e-01 / 1.44e+01 / -1.1e-03 / 9.86e-01 | 1.22e-01 / 5.97e+00 / -3.9e-04 / 9.69e-01 |
| B h vs A | 1.23e-01 / 1.44e+01 / -4.3e-04 / 1.13e+00 | 1.22e-01 / 1.44e+01 / -1.1e-03 / 9.86e-01 | 1.22e-01 / 5.97e+00 / -3.9e-04 / 9.69e-01 |
| A y end-to-end vs exact | 1.45e-01 / 8.04e-01 / +3.1e-04 / 7.16e-01 | 1.48e-01 / 9.06e-01 / +3.1e-04 / 6.52e-01 | 1.46e-01 / 6.82e-01 / +2.4e-05 / 6.54e-01 |
| B y vs same-quantisation FP64 | 1.07e-07 / 1.35e-06 / +9.9e-11 / 9.68e-07 | 1.04e-07 / 9.36e-07 / -3.1e-10 / 5.82e-07 | 1.05e-07 / 8.63e-07 / -1.9e-10 / 6.17e-07 |
| B y (FP64, same quantisation) vs A | 1.45e-01 / 8.04e-01 / +3.1e-04 / 7.16e-01 | 1.48e-01 / 9.06e-01 / +3.1e-04 / 6.52e-01 | 1.46e-01 / 6.82e-01 / +2.4e-05 / 6.54e-01 |
| records | 68 | 6 | 4 |
| operand mismatches act_quant / requant (device vs host quantiser, summed) / reduce | 0 / 11994 / 0 | 0 / 351 / 0 | 0 / 3294 / 0 |
| nonfinite outputs | 0 | 0 | 0 |

## DP8

| quantity | rpe<=4 (observed) n_rec | rpe 5-8 n_rec | rpe>=16 n_rec |
|---|---|---|---|
| C gate/up vs FP64 on own operands | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) |
| C down vs FP64 on own operands | 7.48e-08 / 3.24e-06 / +2.1e-10 / 4.75e-07 | 7.45e-08 / 3.46e-06 / -1.7e-12 / 4.41e-07 | 7.38e-08 / 2.14e-06 / -9.1e-11 / 4.61e-07 |
| C reduction vs FP64 | 6.73e-08 / 1.01e-06 / -9.4e-11 / 5.53e-07 | 6.67e-08 / 8.91e-07 / +3.9e-10 / 4.57e-07 | 6.58e-08 / 7.74e-07 / -4.3e-11 / 4.58e-07 |
| A gate vs exact activations | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) |
| B gate (same quantisation, FP64) vs A | 9.29e-03 / 1.29e-01 / -9.3e-05 / 3.96e-02 | 9.60e-03 / 1.28e-01 / +2.1e-05 / 3.83e-02 | 9.69e-03 / 1.19e-01 / +9.1e-05 / 3.90e-02 |
| A h=SwiGLU vs exact | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) | n/a (gate/up fused with SwiGLU, no intermediate; bench reports 0) |
| B h vs A | 1.26e-02 / 1.29e+00 / +3.2e-05 / 1.17e-01 | 1.31e-02 / 7.92e-01 / -6.0e-05 / 1.12e-01 | 1.34e-02 / 7.43e-01 / +9.3e-05 / 1.15e-01 |
| A y end-to-end vs exact | 1.53e-02 / 1.17e-01 / +1.1e-06 / 8.06e-02 | 1.55e-02 / 1.20e-01 / +3.7e-05 / 7.05e-02 | 1.59e-02 / 7.62e-02 / +8.8e-06 / 7.15e-02 |
| B y vs same-quantisation FP64 | 1.00e-07 / 6.48e-04 / +7.9e-11 / 5.68e-04 | 4.33e-07 / 5.46e-04 / +9.2e-08 / 4.77e-04 | 2.64e-06 / 2.73e-04 / +2.2e-08 / 2.89e-04 |
| B y (FP64, same quantisation) vs A | 1.53e-02 / 1.17e-01 / +1.1e-06 / 8.05e-02 | 1.55e-02 / 1.20e-01 / +3.7e-05 / 7.05e-02 | 1.59e-02 / 7.62e-02 / +8.8e-06 / 7.15e-02 |
| records | 68 | 6 | 4 |
| operand mismatches act_quant / requant (device vs host quantiser, summed) / reduce | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| nonfinite outputs | 0 | 0 | 0 |

## DP4

| quantity | rpe<=4 (observed) n_rec | rpe 5-8 n_rec | rpe>=16 n_rec |
|---|---|---|---|
| C gate/up vs FP64 on own operands | 3.54e-08 / 1.09e-06 / -8.6e-11 / 2.18e-07 | 3.56e-08 / 7.70e-07 / -6.7e-11 / 2.05e-07 | 3.53e-08 / 7.77e-07 / -9.4e-11 / 2.09e-07 |
| C down vs FP64 on own operands | 3.56e-08 / 1.58e-06 / +3.1e-11 / 2.41e-07 | 3.58e-08 / 9.80e-07 / -1.5e-11 / 2.32e-07 | 3.52e-08 / 9.42e-07 / +3.2e-12 / 2.43e-07 |
| C reduction vs FP64 | 6.70e-08 / 9.49e-07 / -1.3e-10 / 5.65e-07 | 6.68e-08 / 6.77e-07 / +1.4e-10 / 4.58e-07 | 6.59e-08 / 5.52e-07 / +5.3e-11 / 4.34e-07 |
| A gate vs exact activations | 9.11e-02 / 1.80e+00 / +2.0e-03 / 3.51e-01 | 9.08e-02 / 2.23e+00 / +2.3e-03 / 3.23e-01 | 9.13e-02 / 9.60e-01 / +1.7e-03 / 3.33e-01 |
| B gate (same quantisation, FP64) vs A | 9.11e-02 / 1.80e+00 / +2.0e-03 / 3.51e-01 | 9.08e-02 / 2.23e+00 / +2.3e-03 / 3.23e-01 | 9.13e-02 / 9.60e-01 / +1.7e-03 / 3.33e-01 |
| A h=SwiGLU vs exact | 1.23e-01 / 1.44e+01 / -4.3e-04 / 1.13e+00 | 1.22e-01 / 1.44e+01 / -1.1e-03 / 9.86e-01 | 1.22e-01 / 5.97e+00 / -3.9e-04 / 9.69e-01 |
| B h vs A | 1.23e-01 / 1.44e+01 / -4.3e-04 / 1.13e+00 | 1.22e-01 / 1.44e+01 / -1.1e-03 / 9.86e-01 | 1.22e-01 / 5.97e+00 / -3.9e-04 / 9.69e-01 |
| A y end-to-end vs exact | 1.45e-01 / 8.04e-01 / +3.1e-04 / 7.16e-01 | 1.48e-01 / 9.06e-01 / +3.1e-04 / 6.52e-01 | 1.46e-01 / 6.82e-01 / +2.4e-05 / 6.54e-01 |
| B y vs same-quantisation FP64 | 1.09e-07 / 1.35e-06 / -4.8e-11 / 9.68e-07 | 1.03e-07 / 7.49e-07 / -4.8e-10 / 5.81e-07 | 1.04e-07 / 9.97e-07 / -7.5e-11 / 6.61e-07 |
| B y (FP64, same quantisation) vs A | 1.45e-01 / 8.04e-01 / +3.1e-04 / 7.16e-01 | 1.48e-01 / 9.06e-01 / +3.1e-04 / 6.52e-01 | 1.46e-01 / 6.82e-01 / +2.4e-05 / 6.54e-01 |
| records | 68 | 6 | 4 |
| operand mismatches act_quant / requant (device vs host quantiser, summed) / reduce | 0 / 11994 / 0 | 0 / 351 / 0 | 0 / 3294 / 0 |
| nonfinite outputs | 0 | 0 | 0 |

