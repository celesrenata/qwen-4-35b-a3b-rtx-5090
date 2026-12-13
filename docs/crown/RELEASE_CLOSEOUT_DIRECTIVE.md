# CROWN — Release closeout correction (owner directive, recorded verbatim, 2026-12-13)

The final report is accepted as an accurate record of the experiments and their qualification failures. Preserve all existing results, rejected candidates and frozen protocol verdicts.

However, the report identifies an incomplete release evaluation:

- The latest integrated engine, `basalt-crown-rc2`, was not used by any measured finalist.
- Family D was evaluated using `basalt-crown-rc-k8v5`, not the engine named in its protocol.
- D's first corpus run failed, while its next two runs reproduced all 147 incumbent task identities at effectively incumbent throughput.
- RC2 contains meaningful correctness fixes, including the cancelled-prefill synchronization repair.

Do not reopen CROWN's research tracks.

Perform only the following bounded release closeout:

1. Verify the canonical RC2 engine and incumbent R0M-KV pack identities.
2. Establish a prospective compatibility qualification protocol for this actual engine identity, preserving the existing failed D verdict and without relaxing its requirements.
3. Evaluate RC2 against the incumbent using matched, repeated corpus measurements.
4. Investigate the earlier D outlier using existing evidence; do not discard it.
5. Complete the outstanding compatibility regression, cancellation, serving, memory, isolation and prefix-reuse checks.
6. Verify the elastic capacity available with the actual release configuration.
7. Evaluate the inherited cold-versus-warm discrepancy separately from newly introduced regressions. Preserve the open correctness finding and do not waive mandatory requirements.
8. Include the measured `--prefill 8192` configuration only if it can be appropriately qualified.
9. Install RC2 if it qualifies and provides a demonstrable net benefit. Otherwise retain the incumbent.
10. Record the final decision and conclude.

Do not rerun F6, KTOP-NORM, compressed indexers, dense precision permutations or rejected performance experiments.

Do not begin a new operation.

No further owner decisions are required.

The purpose is to evaluate the actual completed release engine before deciding whether CROWN's architectural improvements can be deployed.

Finish the release evaluation, deploy only what qualifies, and stop.

## Addendum, 2026-12-13 — targeted upstream findings (owner directive, verbatim)

Before completing the RC2 compatibility qualification, inspect the following upstream developments.

Priority 0 — correctness:

- https://github.com/jesdga95/basalt/issues/2300

Upstream independently reproduces cold-versus-warm greedy divergence when speculation is enabled. Disabling speculation restores identity in the reported multi-GPU MTP configurations.

Run the existing failing CROWN prefix workload with speculation disabled. Compare identical-token logits, restored GDN state, draft state, positional state and committed KV.

Determine whether the local 1.97-nat discrepancy originates from speculative restoration or genuine prompt/decode arithmetic differences.

Do not assume the upstream multi-GPU defect is identical to ours.

Priority 1 — bounded performance acquisitions:

- https://github.com/jesdga95/basalt/pull/2361
- https://github.com/jesdga95/basalt/pull/2545
- https://github.com/jesdga95/basalt/pull/2509

Review batched DFlash2 commits, deferred GDN state commits and corrected adaptive speculative scheduling.

If compatible with RC2, screen these as a small combined performance bundle. Preserve recurrent-state, rollback, cancellation and heterogeneous-memory correctness.

Priority 2 — memory implementation comparison:

- https://github.com/jesdga95/basalt/pull/2511
- https://github.com/jesdga95/basalt/pull/2553

Compare upstream physical CUDA VMM prefix sharing with CROWN's existing host-backed shared-prefix implementation.

Determine whether there is a straightforward, nonredundant improvement. Do not rewrite the completed memory subsystem.

Keep FP32 indexing. Do not reopen F6, normalized expert activation or broad precision research.

Do not delay the actual RC2 compatibility evaluation for optional performance patches. Preserve the existing release candidate and qualify any modified candidate separately.

Finish the release closeout and install the best qualified configuration autonomously.
