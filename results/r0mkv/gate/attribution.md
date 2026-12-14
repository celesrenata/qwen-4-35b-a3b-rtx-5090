| run | factor | KLD (CI) | dNLL (CI) | top-1 disagree (CI) |
|---|---|---|---|---|
| full | R0M-KV (all factors) | 0.02689 [0.02120, 0.03183] | 0.00851 [0.00425, 0.01411] | 0.0609 [0.0436, 0.0742] |
| V1 | dense_i8 (int8 dense weights + int8 activations) | 0.02199 [0.01758, 0.02556] | 0.00788 [0.00321, 0.01467] | 0.0531 [0.0397, 0.0634] |
| V2 | hc_fp8 (E4M3 HC up-projection/mix, changed activation execution) | 0.01809 [0.01467, 0.02118] | 0.00508 [0.00188, 0.00988] | 0.0493 [0.0374, 0.0583] |
| V3 | head_i8 (int8 lm_head) | 0.00171 [0.00104, 0.00217] | 0.00150 [0.00048, 0.00249] | 0.0205 [0.0128, 0.0264] |
| V4 | IQ4_NL PLE | 0.01700 [0.01399, 0.01980] | 0.00411 [0.00000, 0.00996] | 0.0464 [0.0335, 0.0564] |

residual_dnll: full 0.00851, sum of single factors 0.01857, non-additive residual -0.01006 [-0.02176, -0.00212] (interaction: CI excludes 0)

residual_kld: full 0.02689, sum of single factors 0.05878, non-additive residual -0.03189 [-0.03702, -0.02606] (interaction: CI excludes 0)
