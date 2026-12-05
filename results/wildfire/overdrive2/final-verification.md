# Final verification (read-only on production)

- inkling2-rtx: active, MainPID 2318374 == results/wildfire/overdrive2/prod-start.json (FEAT-001). No service drop-in dirs under /run or /etc/systemd/system.
- nvidia-smi compute apps: only 2318785 basalt-inkling2-ratfire-pool-0.5.7 (20964 MiB), the production process.
- No experimental process running. Stale failed unit foxfire-dropintest-2.service (not running) is left from an earlier test; not touched.
- bash tools/wildfire/run_checks.sh: exit 0 (pytest 1028 passed, 6 skipped; deploy 18 passed, 0 failed).
- pytest tests/wildfire/test_campaign_q.py -k rehearsal: exit 0 (4 passed).
- git diff 427b198 HEAD for QUANTIZATION_EXECUTION_LEDGER.md, campaign.py, qwen4-window.sh: empty. No authorization recorded.
- No GPU use, nothing pushed.
