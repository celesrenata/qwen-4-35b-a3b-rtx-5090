# R0M-KV revised gate V2: results

Status: **PENDING-GPU.** Nothing below is a measurement. `docs/phoenix/R0MKV_GATE_V2.md` is frozen (commit e738fa0) and is not edited to hold results, so results live here. The original FAIL verdict (`results/r0mkv/gate-verdict.md`) stands.

GPU gate at the time of writing: `tools/infra/gpu_gate.py` on `foxfire-r0mkv/gpu-done.json` (complete) and `foxfire-integrated/gpu-done.json` (absent) exited 1. No GPU session was started. Sessions are launched with `results/revised/scripts/launch_revised.sh`, which re-checks the gate and refuses otherwise.

Each section is filled by a commit after the freeze commit, after `score_v2.py --verify-freeze` exits 0.

## 1. Likelihood (independent text): mean KLD, per-category KLD, delta NLL upper 95% bound, top-1 disagreement
PENDING-GPU.

## 2. Secondary: R0-generated, R0M-KV-generated, symmetric delta NLL
PENDING-GPU.

## 3. Full-vocabulary KLD sample and probability coverage
PENDING-GPU.

## 4. Tool calling (paired noninferiority, n=176 minimum)
PENDING-GPU.

## 5. Coding (paired noninferiority, n=340, deterministic repeat)
PENDING-GPU.

## 6. Invariants (critical tool failures, retrieval, isolation, rollback)
PENDING-GPU.

## 7. Overall verdict
PENDING-GPU. Without a run the verdict is not PASS. Insufficient power yields PROVISIONAL.
