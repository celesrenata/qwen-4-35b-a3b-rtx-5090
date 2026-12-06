Real evidence of WILDFIRE II Plan C (run wf2c-r1, engine UPW2 910e21da, BF16 DFlash2, three coding tasks), copied unchanged from `results/wildfire2-c-r1/raw/run/wf2c-ids-{on,off}-upw2/`
(the raw tree is gitignored; these files are the inputs the reconciler needs). `on/` has the proposal identities (BASALT_QWEN4_PROPOSAL_IDS=1), `off/` the version-1 log.
Facts the tests rely on: 844 delivered tokens, 191 windows in 5 logical passes (3 requests), 5 prefill mini-pass windows, 186 window_decision records, 645 of 719 proposals accepted,
16 injected wrap-up tokens (one thinking-budget transition), 8 direct-decode fallback windows. The original verdict of the version-2 reconciler on this evidence (rc 1, 11 reasons) is kept in
results/wildfire2-c-r1/analysis/c_reconcile.json and is never edited.
