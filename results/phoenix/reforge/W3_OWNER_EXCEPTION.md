# PHOENIX Stage 1 W3: owner exception (UNQUALIFIED performance measurements)

Owner decision in chat, relayed by the workflow parent session on 2026-12-07 after W2 v5 (`/var/lib/foxfire/runs/phoenix-s1-w2-r5`): "run them".

- The W3 P cells P-01, P-02, P-03, P-04, P-05 and P-06 run as **UNQUALIFIED** performance measurements. No W3 result is a qualification pass.
- Correctness-before-performance is waived for these W3 measurements only.
- Failed prerequisites:
  - S1-09: chunk-dependent drift. Teacher-forced max |dNLL| is 0.51 nats (SUSPECT), and both chunk sizes log `prefill MMQ`.
  - S1-06: `--diag-logits` is ignored under MTP (engine defect).
  - S1-11: the cache-reuse assertions failed.
- Not run: S1-08, S1-17-128K, S1-17-256K (dependency failed) and S1-15 (blocked).
- P-08 is excluded because it depends on S1-06 and its only_if needs S1-09 to have passed.
- Unchanged:
  - the 49,152 MiB host RSS and 31,583 MiB GPU limits
  - the 1,024 MiB free-VRAM reserve
  - the deadman timer, exclusive GPU access and the independent restoration verifier
- This file is a bound input of every W3 P cell, so the ledger run entry of the W3 plan names it with its sha256. The W3 authorization note cites it.
