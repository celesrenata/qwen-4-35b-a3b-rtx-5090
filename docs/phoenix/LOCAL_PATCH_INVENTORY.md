# PHOENIX A1: local patch inventory of the deployed engine

Date 2026-12-13. Deployed engine `basalt-crown-rc2` (`x0rs6pki…`, sha256 `54917840…`) = upstream `c696074aa` (v0.7.2, 2026-12-08) + **58 patch files** from 24 directories under `patches/` (list: `results/phoenix/A/rc2_patches.txt`, resolved from the flake's derivation). Plus the K8V5 representation (`patches/crown/k8v5`, 3 files), which is in `basalt-crown-rc-k8v5` and the factorial engine, not in rc2.

Note: the Basalt git branch named `crown-rc2` in `/Users/celes/work/basalt-up` is **not** the deployed engine (it lacks #2378, #2436 and #2415 and carries env-gated #2323/#2331/#2380 commits). The flake patch set is the only authoritative source. This inventory uses it.

Method (`results/phoenix/A/rc2_patch_status.tsv`): for every patch file, `git patch-id --stable` against all 630 non-merge commits `c696074aa..origin/main` (main pinned at `cd902c868`, 2026-12-13); else subject match against upstream main; else `git apply --check -3` against pinned main. PR states from the GitHub API on 2026-12-13.

Result: 9 identical in main, 1 with the same subject in main, 32 apply cleanly to main, 16 conflict.

## Classification

| Subsystem | Patch dir (files) | Status vs upstream main | Class | Note |
|---|---|---|---|---|
| Serving: readiness | overclock/c072 1/2 `--health-loading 503` | in main | **already upstream** | drop |
| Serving: Responses `allowed_tools`, cut-off tool call | overclock/lv05up (2) | in main | **already upstream** | drop |
| Serving: monitor stream lock (#2252) | crown/up2252-monitor (1) | in main (merged 12-11) | **already upstream** | drop |
| Grammar speed (#2251) | crown/up2251-grammar (1) | in main (merged 12-11) | **already upstream** | drop |
| HC wide-window reads, bf16 gemv fast path (#2385, #2387, bundle B) | crown/rc-b-hc (4) | in main (merged 12-12) | **already upstream** | drop; measured +0.2 to +3.9 % in CROWN, now free |
| DFlash2 proposal ownership (#2284) | crown/up2284-dflash2-ownership (2) | merged 12-12 (test same subject; fix rebased) | **already upstream** | drop; re-verify the ownership regression test on main |
| FIFO cancel (#2219) | crown/up2219-fifo-cancel (2) | merged 12-12, applies | **already upstream** (rebased form) | drop after confirming main's code path |
| Verify warm-up worker sync (#2253) | crown/up2253-worker-sync (2) | merged 12-12 | **already upstream** | drop |
| GDN commit fork (#2232) | crown/up2232-gdn-fork (1) | merged 12-11 | **already upstream** | drop |
| 24K MTP draft vocabulary data (#2194) | crown/up2194-draft-vocab-24k (1) | merged 12-11 | **already upstream** | drop |
| Mid-chain staging timeout (#2230) | crown/up2230-midchain-staging (1) | open, applies | **still required** (correctness: bounded wait timed out twice in 20 min on the 5090) | port |
| Prefill cancel stream sync (#2436, fixes #2433) | crown/up2436-prefill-cancel-sync (1) | open, applies | **still required** (correctness; CR-15 C1 evidence) | port |
| Batch identity tools (#2378) | crown/up2378-batch-identity (2) | open, applies | qualification infrastructure | port (tools only) |
| Verifier width in GPU plan (#2415) | crown/up2415-verifier-width (3) | open, applies | **unnecessary** (changes only `--gpu-plan` reporting; did not close the 32x256K deficit) | drop |
| `--draft-vocab` (#2177) | crown/up2177-draft-vocab (12: 7 apply, 5 conflict) | open | **experimental** (24K list refused by DFlash2; opt-in only) | do not port |
| Model/pack: RadixArk model name for DMTP | overclock/c072d (1) | applies | **still required** for R0M-KV pack naming | port |
| c072 2/2 | overclock/c072 (1) | applies | still required (bounded MTP readiness half of c072) | port, verify |
| One-part prompt reads `BASALT_QWEN4_PROMPT_WHOLE=1` (production env) | overclock/c072w (1) | **conflicts** | **still required** for the measured production line; re-measure whether main's read scheduling makes it unnecessary | adapt |
| FP8 indexer `--indexer-fp8` | overclock/as01 (1) | conflicts | **experimental** (FP32 default; needed for directive section 5 research) | adapt behind the flag |
| Speculation-off verifier rows | overclock/as01n (1) | applies | performance, opt-in env | port if native profile kept |
| PAD+HALF int8 ring candidates | overclock/as03e (1) | applies | performance (inert on Q8; +~1 % AS-03) | re-measure on main before porting |
| AS-04 memory gates (LANE1_WS, SPEC_ROWS, LANE1_VMM, GRAPH_MIB) | overclock/as04 (3) | conflict | **still required for BASIN capacity profiles** (afEnv) | adapt |
| Checkpoint restore settles last commit (#2123) | overclock/as2123 (1 of 2) | PR merged; patch conflicts | **already upstream** (#2123 merged) | drop after checking main's restore |
| BASIN tiered KV core (stream every decode path, parity tests, stats, accept cap, refusal sizing) | overclock/lv01 (8 of 11 apply) | main has related streaming work (`cc48d62c6` streamed q4_0/nvfp4 slots share batch windows) | **still required**, partly overlapped | port by subsystem; diff against main's stream path first |
| BASIN resident bypass + its two fixes (incl. patch 0011) | overclock/lv01 (3) | conflict | **still required** (correctness: the bypass defect) | adapt |
| CROWN elastic memory + prefix reuse (HostKvPool, `--kv-ram-pool-mib`, demand commit, ledger, `--kv-resident auto`, CR-08 shared host chunks, PrefixKey) | crown/rc (1, squashed) | conflicts | **still required** (non-redundant with #2511/#2553, which are open) | port by subsystem; largest item |
| K8V5 under `--kv-resident`, verify fused K/V | crown/k8v5 (3: 1 conflicts, 2 apply) | main already has `--kv k8v5` itself | **still required** for streamed K8V5 | port after B1 decides K8V5's value |

## Not carried (rejected or closed in CROWN, do not port)
F6 NVFP4 writer, BF16 HC/PLE, compressed and selective indexers (#2179 butterfly), KTOP-NORM, #2323, #2331, #2380, #2434 (rc2-pc, experimental), #2361 (rc2-p1, no gain), depth research.

## Dependency order for PHOENIX (A3)
1. Pristine main (`basalt-phx-main`) as the base; measure it (A2).
2. Pack compatibility: c072d, c072 2/2.
3. Correctness: #2230, #2436; verify #2284, #2219, #2123, #2253 behaviour on main.
4. Serving production line: c072w (or its main equivalent).
5. K8V5 streaming (only if B1 keeps K8V5).
6. BASIN: lv01 core, then bypass and fixes; AS-04 gates.
7. CROWN memory: HostKvPool, demand commit, ledger, prefix reuse.
8. Experimental flags behind defaults: `--indexer-fp8`.
9. Qualification tools: #2378.
