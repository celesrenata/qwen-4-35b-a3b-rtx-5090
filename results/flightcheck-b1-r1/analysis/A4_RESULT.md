# B1 runtime kernel attribution (one session only)

Source: `results/flightcheck-b1-r1/raw/` (manifest `MANIFEST.sha256` verified 0 failures before and after). All figures were produced by `tools/wildfire/*` on the Mac; raw evidence untouched. Failed verdicts below are kept as recorded.

**Status:** PARTIAL_ONE_SESSION_ONLY: the plan stopped at the first failed command (wf2b-b1-node-s0-l1-upgl, rc 1); 5 of 22 commands ran (version, then off, ctl, graph, node at s0/level 1). No level-2 cell, no mtp2 cell and no families.json compare ran, so the 1 -> 2 session change was NOT measured

Node cell failed the server-done-line gate (spliced line); verdict `failed` preserved.

One-session node-level launches: 1154861 total, 427480 mapped to families, 727381 unmapped.
