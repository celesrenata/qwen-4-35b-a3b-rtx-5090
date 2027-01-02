"""STARFIRE CPU-only differential numerical harness for FOXFIRE Qwen4-35B-A3B.

Everything in this package runs on the CPU in NumPy float64 (the oracle) or in a declared float32/float16 emulation
(the candidate models). No GPU is used, and no result in this package may be quoted as a GPU measurement.

Modules
  oracle        float64 reference implementations for the three numerics under study.
  nvfp4_decode  NVFP4 attention-decode block layout, scale layout, group boundaries, accumulator and tail handling.
  qsa_topk      QSA score reconstruction (4-head relu(q.k)) and exact top-K selection with tie/non-finite/boundary policy.
  gdn_state     GDN (gated delta net) recurrent state: incremental step vs full scan, and chunk-boundary commit.
  fixtures      deterministic fixture generator with sha256 content hashes.
  ledger        JSON precision ledger writer (small JSON only, exact command receipts).
"""
from __future__ import annotations

CPU_ONLY = True
ORACLE_DTYPE = "float64"
