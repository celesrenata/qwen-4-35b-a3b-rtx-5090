# OPERATION CROWN — TERMINAL DIRECTIVE (owner, 2026-12-12; supersedes all pending owner decisions)

> esnixi: always `ssh root@192.168.133.3`.

Mission: autonomously identify, optimize, qualify and install the best achievable FOXFIRE configuration on esnixi. Do not pause for
routine decisions, candidate selection, integration approval, GPU access, deployment authorization or priorities; the orchestrator and its
agents hold that authority. No further amendment will come. Preserve objectives, frozen qualification protocols, historical evidence and
completed engineering.

Priorities: 1 correctness and genuine capability; 2 validated autonomous SWE productivity; 3 efficient GPU/memory use; 4 long-context and
mixed concurrency; 5 native and speculative performance; 6 multi-turn responsiveness; 7 maintainability and reproducibility. Mandatory:
correctness and qualification. Stretch: 2,000+ tasks/GPU-h, 400+ native tok/s, 2,000+ aggregate. Missing a stretch target does not extend
CROWN; missing mandatory qualification withholds that candidate from default deployment.

Recover first (repo, branches, commits, gpuq, artifacts, endpoint); verify the actual deployed identity; keep a reproducible rollback;
do not rerun completed work. Use all four Gremlins and the 5090 via gpuq; repair bounded failures, reuse unaffected evidence, otherwise
reject and continue.

4. DFlash2 attach to R0-dense-q8 authorized (Option A): independent copy, target tensors byte-identical; verify target identity, drafter
   identity/architecture, taps, vocabulary, pack integrity, #2284 ownership, greedy speculative correctness, BASIN speculative correctness,
   snapshot/rollback; measure acceptance and committed tokens/window; full and 24K draft vocabularies; no drafter training. Correct the
   MTP-dense vs DFlash2-R0M-KV comparison before selection.
5. Candidate families: A R0-dense-q8 + FP32 indexer + INT8 KV + elastic + DFlash2; B same with K8V5 KV; C same with NVFP4 KV (elastic BASIN,
   DFlash2); D R0M-KV + integrated CROWN engine + DFlash2 + elastic/prefix (compatibility; explicit regression protocol vs the endpoint; not
   claimed as meeting accuracy objectives); E one bounded partial dense restoration if attribution justifies it; F incumbent. No Cartesian
   product: screen, eliminate, converge.
6. Accuracy: use latest evidence. act1-027: one bounded attribution/repair using GDN/QSA/shared-expert restoration results; no tailoring to
   known answers, no case-specific behavior. Retrieval: compare INT8, K8V5, NVFP4 and the partial restoration under FP32 indexing; frozen
   705/720 stays. Qualify the representation actually deployed (no FP16->INT8/K8V5 transfer). Report raw vs permission-filtered; a blocked
   unauthorized action is still a raw regression.
7. Bounded: normalized expert activation (basalt #2435, sglang #57122/#57197, arXiv 2612.13386): verify the real implementation and
   normalization formula; if practical, K8 vs K12/K16 normalized on one finalist and a reduced workload (coding, critical tools, retrieval,
   generated tokens, task time, expert traffic, workspace, DFlash2 acceptance, validated tasks/GPU-h). Behavior-changing, not a BF16
   restoration; no waived criteria; opt-in unless it qualifies on its own; close if invasive, unpromising or threatening convergence.
8. Upstream: audit now #2378 batch identity validation, #2433 cancelled-prefill sync, #2418 XML tool grammar, #2415 speculative verification
   width in memory accounting (relevant to the 32x256K DFlash2 deficit); acquire #2434 prefix checkpoint batching (issue #2429; highest-priority
   perf acquisition; verify it reproduces locally; validate short/mixed prompts, prefix reuse, greedy, logprob parity, cancellation, multi-turn).
   Keep #2284 #2385 #2387 #2177 #2194 #2173 #2167 and the host-side items. Do not reopen #2322 #2323 #2331 #2380, the 0.7.3 attention port, or
   #2384. No wholesale rebase.
9. Closed: F6; BF16 HC; BF16 PLE; compressed indexers; selective FP32 indexer; butterfly; broad precision permutations; depth research without
   a bottleneck; RAM PLE that costs KV capacity.
10. Optimize the whole engine on measured bottlenecks only; bounded tuning of depth, width, draft vocab, concurrency, hot cells, host pool,
   prefill budget, prefix cache, admission; never trade expert residency or validated productivity for raw tok/s; draft tokens are not output.
11. Identical workloads and accounting across finalists: 185-task corpus (historical), multi-turn (performance/correctness only; saturated),
   long-context cross-fork prefix workload. Report quality, performance and memory metrics listed in the directive. Reproduce the winner.
12. Selection: reject candidates with unresolved mandatory failures, correctness regressions, corruption, unsafe tool execution, instability
   or invalid evidence; then prefer meeting CROWN accuracy objectives, then validated tasks/GPU-h, then multi-turn latency, then capacity and
   lower pressure, then simplicity within noise. Separate profiles where no config dominates (default coding, high-capacity, optional
   higher-fidelity, experimental); only qualified profiles in automatic routing.
13. Deployment authorized without owner approval via the existing NixOS module. Record current identities/config, keep rollback, verify
   artifacts, admission, API and OmniRoute; after switch verify startup, health, identity, native and speculative, streaming, structured
   output, tool calls, cancellation, concurrency, long-context admission, prefix reuse, routing, no expert eviction, stable accounting; run a
   bounded post-deploy workload. On failure diagnose and repair, else roll back and try the next qualified candidate. Fallback: next precision
   candidate -> compatibility config D (if it passes its regression and serving qualification with net benefit) -> incumbent.
14. Final CROWN_REPORT.md (executive summary, engine and pack identities, exact config, verdict, matched baseline, accuracy, native and
   speculative performance, tasks/GPU-h, capacity and memory, prefix reuse, accepted upstream, rejected experiments, limitations, deployment
   verification, rollback, reproduction, artifact locations, future research). Commit, no external push, record the live endpoint, clean up
   transient resources. Stop when the winner is selected, deployed (or fallback executed), verified and documented. No further requests for
   owner input.
