# Plan C formal verdict (corrected, actual run)

Source: `results/flightcheck-c-r1/raw/` (manifest `MANIFEST.sha256` verified 0 failures before and after). All figures were produced by `tools/wildfire/*` on the Mac; raw evidence untouched. Failed verdicts below are kept as recorded.

**Formal verdict: `proceed`** bound to `wf2-c-proposal-reconcile-v2` (plan sha256 `ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e`), verdict.json sha256 `abaa626b192236d5d25826e86774639099d318519ee87f725e8d7dc518c2f626`. Reconciler v3 ran inside the plan: `wf2c-requests` rc 0, `wf2c-compare` rc 0 (191 windows identical on/off), both repr cells pass.

Totals: {"accepted": 645, "decode_windows": 186, "delivered_client": 844, "direct_decode_fallback_windows": 8, "emitted": 828, "end_cut": 5, "eos_truncated_requests": 3, "injected": 16, "logged_committed": 836, "offered": 719, "output_budget_truncated_requests": 0, "pass_boundary_cut": 3, "prefill_windows": 5, "requests": 3, "thinking_budget_reached_lines": 1, "windows": 191, "wrapup_transitions": 1}.

Mac replay: requests.json and compare.json byte-identical to the host files. Preserved earlier verdicts: `results/wildfire2-c-r1/analysis/c_reconcile.json` (sha256 `21c9f25e09e999ecb66c8dd0d04d8deeb8c92328d812ea53fae2cffb34a767f9`, gate failed under v2) and `results/wildfire/wildfire2/flightcheck/c-replay-v3.json` (OFFLINE_RECONCILED_NOT_PROCEED, sha256 `13d8ab9c437555d06af1b821eb2372da110fffec18f05908734564a3a35a59f0`). The actual run does not replace them; it is an appended correction.

D1-A: not executed (conditions b, c missing).
