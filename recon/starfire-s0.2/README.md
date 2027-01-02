# Operation STARFIRE — S0.2 acquisition unblock
## Menagerie offline handoff, 2026-12-27

This supplements STARFIRE v1.1 and S0.1. All production safeguards remain in force. No GPU allocation, production restart, routing change, privileged modification, deployment, push, or pack replacement is authorized.

## 1. Read this first

- `upstream-manifest.json`: 36 GitHub PR snapshots, each with exact head SHA, base SHA, head repository/ref, merged status and merge commit only when actually merged.
- `PINS.md`: human-readable pin table with source links.
- `reviews/`: 12 priority PRs' per-file patch hunks from the GitHub connector. All expected changed-file counts were returned and all returned patches were nonempty. These are review inputs, NOT reconstructed git patches, engine source, or validated cherry-picks. API responses can omit/clip hunks; verify against pinned Git trees, review license/attribution, and retain upstream copyright notices.
- `SHA256SUMS`: integrity of this delivered bundle, not proof of git provenance.

Do not re-run the previous unsuccessful lookup in the deployment-only checkout. Import the manifest into the evidence ledger. Separate verified PR metadata, acquired Git objects, applicable ports and qualified candidates. A PR being merged is not evidence its code has been assimilated by FOXFIRE.

The Basalt #4963/4057/4920/4973 PRs were open at this snapshot; #1673 and #3054 and the Strata #8684/#8737 PRs were closed without GitHub marking them merged. Review closure/supersession before adopting. Basalt #3355/#3491/#4919/#3093/#4981/#4992/#4118/#4983/#4634/#3946/#4251/#2177 were merged. SGLang stack #58344 and individual listed constituent PRs were merged. Do not count constituent and aggregate patches twice.

## 2. Source tree blocker: resolved at the recipe level

Read-only inspection of the public FOXFIRE repository identified the production package recipe:

- Source: https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/main/flake.nix (around lines 264–266, 307–310, and 895).
- Base Basalt repository: https://github.com/jesdga95/basalt
- Base revision: `c696074aa19b348df8efcdf2ce5da31f3a61293e` (v0.7.2).
- NAR hash: `sha256-XL+FJri0ESYZNHGE+plkNxU4AdAB1q+jVQsAbRKDewY=`.
- Flake package: `basalt-phx-fp8h`.
- Recipe: `enginePhxFp8H = ocEngine "basalt-qwen4-phx-fp8h" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/fp8-budget ./patches/phoenix/h-own ]));`
- Public `pins/upstream.lock` documents previous successful acquisition into `work/upstream/basalt` using GitHub API and git fetch refs/pull/N/head, and CPU-only Nix builds on gremlin builders. Inspect this existing workflow before inventing a new one.

These are facts about the remote recipe inspected today, not proof the host's deployed derivation was built from an identical checkout. The live engine path from S0.1 is:

`/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt`

Binary SHA256 `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b`.

Ask a host-capable Code worker to obtain the actual derivation before rebuilding. Example read-only diagnostic:

```sh
out=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
drv="$(nix-store -q --deriver "$out")"
printf 'deriver=%s\n' "$drv"
# Only if a valid existing .drv is returned:
nix derivation show "$drv"
```

Review derivation src and patch list in order; do not dump private environment or credentials into evidence. If the derivation is GC'd, use the retained build records and flake recipe and explicitly mark identity uncertainty. Public repo records warn that a prior build from the same derivation was not byte-identical even though device code was identical; do not promise identical executable hashes from a rebuild. Compare build inputs, compiled device code and behavior, and preserve original live binary.

Materialize an isolated engine source tree from the pinned source, ideally via preexisting local work/upstream/basalt or the Nix source store path; copy to writable scratch, do not edit the immutable Nix store. Replay the actual ordered patch chain or reuse the repo's reproducible prepare/build method. The source tree should contain actual Basalt src/, include/, CMakeLists.txt and tests/. Prepare a baseline first, then a STARFIRE branch; the comparatively newer upstream sources (0.11.x) are review inputs, never the base of an unqualified rebase.

Read-only Git acquisition example on a network-capable isolated worker, after ensuring the repository and paths are correct:

```sh
# From the separate upstream Basalt clone, not the production deployment worktree.
git fetch --no-tags origin refs/pull/4963/head:refs/starfire/pr4963
test "$(git rev-parse refs/starfire/pr4963)" = 2226ec029684b2f8533b51e3e358a51f546eb051
# If the PR moved, do NOT substitute the new revision. Fetch/verify the pinned SHA
# from the recorded head repository or report unavailable.
git show --stat 2226ec029684b2f8533b51e3e358a51f546eb051
```

Use the manifest's headRepo/base/head/merge fields for all other leads. A closed PR's head may be gone; use recorded review hunks only as reference, not as proof of a complete applicable diff.

If local workers lack network, have the controller route the read-only acquisition to a worker with Git/API access or use Nix's existing immutable cached source. Do not make another candidate-spec-only report as if it were an implementation. If neither route exists, return source provisioning as the one explicit blocker.

## 3. Correct B01: INT8-g16 is not i8g8

Basalt #4963 pinned head `2226ec029684b2f8533b51e3e358a51f546eb051` implements an exact two-pass QSA selector with INT8 group-16, 160-byte blocks (128 codes, 16 scales, 4-byte conservative bound, 12 padding), conservative screening, exact refinement and original FP32 fallback. The original upstream FP32 keys are 512 bytes per four-token block. The reviewer-reported 400 vs 410 bytes-per-cell accounting for a separate i8g8 representation does not establish feature equivalence or numerical validity.

Critical baseline mismatch: S0.1 proves live FOXFIRE uses `--indexer-fp8`, while the upstream selector is exact relative to its FP32 pooled index and was benchmarked with INT8 KV on SM121. The upstream benchmarks reported +2.42% at 256K spec8, +6.52% at 512K spec8; not transferable to RTX 5090/NVFP4/FP8 indexer/C16 without proof.

Implement two tracks:
- Speed-only: preserve the live FP8 indexer's actual rounding semantics, exact block decisions, tie rules, and output. Use exact refinement against the live FP8-derived reference scores if sound and practical.
- Accuracy experiment: FP32-reference exactness with candidate INT8-g16 screening, potentially changing the incumbent's selection/trajectory. This is a changed-numerics candidate, with independent accuracy and capacity gates. Do not hide it behind a "lossless relative to FP32" claim.

Do not allocate a redundant FP32 index per slot merely to make the upstream algorithm work. Account for full exact-refine backing, index sketch, bounds, alignment, COW, speculative rollback, persistent snapshots, all 10 layers, resident/host RAM and concurrent peak. If necessary adapt refinement to exact existing representation and fallback. Prove at 64K–1M including boundaries, ties, zero/nonfinite cases, truncation, mixed slots and cancellations.

## 4. Next dispatch: actual source edits, not another plan

S0.2 exits only after:
1. Root-capable read-only verification of actual production pack/sidecar identity and selected configuration, if available through authorized mechanisms. Do not run a giant pack SHA read on the production host if it would disrupt service; use prior verified manifest or schedule it. No privilege escalation without authorization. Record that live resident cap is 35,260 rather than documented 40,960 and do not alter either. Reconcile NixOS rollback through actual profile/config generations, not editing stale primary.env.
2. Materialize the actual patched Basalt source tree and confirm build recipe/patch chain. Record actual source, patch order, toolchain, build receipt and parity limitations. Use CPU-only build worker as previously practiced.
3. Import the 36 PR pins and inspect all new upstream leads source-to-source. Do not call issue/discussion numbers commit IDs. Record merged/open/closed status and whether older local pins differ.
4. Produce smallest actual applicable candidates (or code-level ALREADY_PRESENT/REJECT) in this order:
   - Basalt #3093 scratch buffers; investigate #1673 duplicate BF16 HC only if actual resident pointers show redundancy; #3054 only if the little scheduler tweak isn't already present. Check closure rationale for unmerged patches.
   - Basalt #4963 exact selector adapted to actual FP8 and NVFP4 tree, as two tracks above.
   - SGLang #55370 narrow verify tile, #55371 direct FP4 pool, #55373 native low-M MoE, Strata #8684 exact-tier kernel ideas. Isolate dependencies and compare to local CROWN stack; no wholesale cherry-pick.
   - Basalt #4057: decompose 76-file stack, no omnibus import. SGLang #58344 aggregate is a dependency map, not an additional port on top of constituents.
   - Strata #8737 and native Basalt drafting improvements, adaptive scheduler. No new target quantization or extra simultaneous draft residency without proof.
5. Compile each candidate against the real engine and run its existing CPU tests plus production-derived differential tests where possible. Use Nix packaging, avoid GPU CTest labels until approved. Synthetic tests remain useful but must not be passed off as actual engine tests.
6. Return a CPU-only compiled shortlist, including raw build receipts, minimal source patches, feature toggles, baseline comparison plan, actual GPU time estimate broken into fills/runs/soak/rollback. Do not request GPU time until then.

The owner must authorize any GPU lease, interruption, production route change or deployment, as before.

**PRESERVE THE MONSTER. The next report should demonstrate an actual source tree and real compiled engine candidates.**
