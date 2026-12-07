# PHOENIX B3: integration of the phoenix-delta research into `phoenix`

Owner directive: FOXFIRE CONVERGENCE Part B1 to B3 (Part C as direction). CPU only. No GPU, no deployment, no push, no authorization recorded, no change to the upstream pin, no change to FLIGHTCHECK files on `main`, esnixi not touched.

## B1: baseline, unchanged [V]
- Upstream pin `a8c99e072946458da9744423202cb2d3795cefa9` (fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`). `flake.nix` still fetches `upstreamSrc07` at that rev and narHash `sha256-um9H1mL46Pj+pjZUmuxo+wwX+FZ0noPxUZJALoz1Nv4=`; `pins/` is untouched by this integration.
- v0.7.1 is not adopted. The delta report establishes that its performance features are in the pin, and #1568's fix `ed381d20abdf0fc5a2edab29a1495b9e787f38e5` is an ancestor of the pin.
- R0 (`6dd4272a...`) and R0D (`7782d445...`) packs: nothing in this integration reads, writes or references a pack file; `IGNITION_STAGE1_AUTHORIZATION_REQUEST.md` keeps their recorded hashes.

## IGNITION tree stability [V]
Before the merge, `git status` in the phoenix worktree was clean at `43c5e87`, and `phoenix-delta` was clean at `671928b`. The merge base of the two is `0a0e8f39aa53fb96145646ed5b36883b70feda94`. The delta branch adds five paths relative to it (the three-dot diff `HEAD...phoenix-delta`); phoenix adds IGNITION work (40 files) the delta branch lacks. The only path changed on both sides is `docs/phoenix/CANDIDATE_DEPENDENCY_GRAPH.md`, which merged without a conflict.

## What was merged from `671928b`, and what was changed on the way
Merged with `git merge --no-commit`, edited, then committed as a two-parent merge:
| path from phoenix-delta | handling |
|---|---|
| `docs/phoenix/PHOENIX_UPSTREAM_DELTA_REPORT.md` | taken as is (new file). An integration amendment is appended: the 0030 to 0031 renumbering and the new BA drvPaths. The original text stays as the record of what was built. |
| `docs/phoenix/CANDIDATE_DEPENDENCY_GRAPH.md` | taken (section 7 added upstream of this merge). A pointer to the amendment is added to the BA row; no other row changed. |
| `docs/phoenix/UP07-BATCH-A-flake-outputs.diff` | kept as the historical record of the throwaway-copy edit. The outputs it describes were **applied by hand** to `flake.nix` (the diff's line numbers are against the delta branch's older flake and would not apply). |
| `patches/basalt/0030-qwen4exp-batch-windows-rotated-4bit-kv-pr1554.patch` | **renamed to `0031-...`**, content unchanged (SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac`). 0030 stays with G1's patch (`10a51c7832d24b4123af4775bc7f6dab2cac8c800dc6d59610a5b61d1536f7a5`). |
| `patches/basalt/series.up07-batch-a` | taken, then edited: the batch patch moved from first to last (the position it has in `series.up07-r0d-g1`) and renamed 0031; two comment tails shortened. The five R0D patch names are as in `series.up07-r0d`. |

Not merged, because the delta branch has no such change: any `flake.nix` content (the delta branch never committed its flake edit), `series.up07-r0d`, `series.up07-r0d-g1`, any G1 file, any pack or pin file. Nothing generated was taken.

`flake.nix` gained three new outputs only, after the G1 block: `basalt-up07-batch-a`, `basalt-up07-batch-a-cuda135`, `basalt-up07-batch-a-cpu-tests`, with the same `mk` parameters as the corresponding UP07-R0D outputs. No existing definition, `pname` or default was edited. The patch-number collision and the order change are reasoned in `B2_INTEGRATION_REVIEW.md`, section 2.

## drvPaths before and after [V]
Command, run at `43c5e87` (before) and on the integrated tree (after), CPU only, evaluation only: `nix eval --json .#packages.x86_64-linux --apply 'ps: builtins.mapAttrs (n: p: p.drvPath) ps'` (exit 0 both times, nix 2.36.0). Results: `.agents/tasks/foxfire-convergence/phoenix/drvpaths_before.json` and `drvpaths_after.json`.

**All 38 pre-existing outputs have identical drvPaths.** That includes the six drvPaths protected since IGNITION; the four named in the delta report (`basalt-up07-r0d` `lbvaxwpg...`, `-cuda135` `zq6361fp...`, `-cpu-tests` `fxxidyi9...`, `basalt-upstream-wildfire2` `fy77zfbk...`); the G1 pair (`basalt-up07-r0d-g1` `kp3x22r9...`, `-cpu-tests` `8kafasxy...`); and the 13.5 cpu-tests (`6vs9la6y...`). Three outputs are new.

| output | before | after | |
|---|---|---|---|
| `basalt` | `r1kzd12bhvlvcdzlv27dlqgv954851g1...` | `r1kzd12bhvlvcdzlv27dlqgv954851g1...` | unchanged |
| `basalt-expert-e2e` | `wx2m39j2axc97qlk73mibig9jlsv4zw5...` | `wx2m39j2axc97qlk73mibig9jlsv4zw5...` | unchanged |
| `basalt-fp4-candidate` | `kdpp3mxbgdygji75mqfcdpa4vs785rxk...` | `kdpp3mxbgdygji75mqfcdpa4vs785rxk...` | unchanged |
| `basalt-ghostwire-candidate` | `rv9lpfwcya0595kvdn3bbr42rsb86s2b...` | `rv9lpfwcya0595kvdn3bbr42rsb86s2b...` | unchanged |
| `basalt-ncu-replay` | `wh086lbxyiqbq7y2hc14ca9ak9xpan73...` | `wh086lbxyiqbq7y2hc14ca9ak9xpan73...` | unchanged |
| `basalt-server` | `a8y2y85nd0rz0xwd200w341p72yf1aii...` | `a8y2y85nd0rz0xwd200w341p72yf1aii...` | unchanged |
| `basalt-spectre-candidate` | `ab82d96s4k3jycz7iy70gxli0qxgc0pw...` | `ab82d96s4k3jycz7iy70gxli0qxgc0pw...` | unchanged |
| `basalt-tests` | `856as2wqpxfzr5bawknk0nf9vgm14570...` | `856as2wqpxfzr5bawknk0nf9vgm14570...` | unchanged |
| `basalt-up07-r0d` | `lbvaxwpghgd212hlfw8pmas4viiy2a4p...` | `lbvaxwpghgd212hlfw8pmas4viiy2a4p...` | unchanged |
| `basalt-up07-r0d-cpu-tests` | `fxxidyi9zcg3dn2d7k95cyfyqz2fiv89...` | `fxxidyi9zcg3dn2d7k95cyfyqz2fiv89...` | unchanged |
| `basalt-up07-r0d-cuda135` | `zq6361fp8rb5jgpi16pf6zk39qgy12pd...` | `zq6361fp8rb5jgpi16pf6zk39qgy12pd...` | unchanged |
| `basalt-up07-r0d-cuda135-cpu-tests` | `6vs9la6y5lcyxhq3zqaz18sdpf7k46gg...` | `6vs9la6y5lcyxhq3zqaz18sdpf7k46gg...` | unchanged |
| `basalt-up07-r0d-g1` | `kp3x22r9k9x71h1gn5rpxdzbsgyz7mid...` | `kp3x22r9k9x71h1gn5rpxdzbsgyz7mid...` | unchanged |
| `basalt-up07-r0d-g1-cpu-tests` | `8kafasxyq26iy79nzsmv3rl0hdxhlxj3...` | `8kafasxyq26iy79nzsmv3rl0hdxhlxj3...` | unchanged |
| `basalt-upstream-assimilation` | `yjnji443w3ggfhy1sqvgzlqzxflpkwp5...` | `yjnji443w3ggfhy1sqvgzlqzxflpkwp5...` | unchanged |
| `basalt-upstream-cpu-tests` | `47cnassqrlrah9fgmrk3mq17pw46jgjy...` | `47cnassqrlrah9fgmrk3mq17pw46jgjy...` | unchanged |
| `basalt-upstream-cuda135` | `rlwivg47ja18l45gzzf170q3l2xslhhn...` | `rlwivg47ja18l45gzzf170q3l2xslhhn...` | unchanged |
| `basalt-upstream-dflash2` | `fcyp2a42jw0qmvbglnq147bvn4ldzn4c...` | `fcyp2a42jw0qmvbglnq147bvn4ldzn4c...` | unchanged |
| `basalt-upstream-dflash2-cpu-tests` | `k4n4q471nyg96gj108f9lbxwxvjlvmqg...` | `k4n4q471nyg96gj108f9lbxwxvjlvmqg...` | unchanged |
| `basalt-upstream-diag` | `m3xn9i2sic3xlrdz1bb8rj08m8fqqslj...` | `m3xn9i2sic3xlrdz1bb8rj08m8fqqslj...` | unchanged |
| `basalt-upstream-f6` | `j2zggs9n3pbprapnih47c9sfy686rqz4...` | `j2zggs9n3pbprapnih47c9sfy686rqz4...` | unchanged |
| `basalt-upstream-gridlock` | `zvxvv402dbm0h7dycldgdpgdsc9alf9a...` | `zvxvv402dbm0h7dycldgdpgdsc9alf9a...` | unchanged |
| `basalt-upstream-gridlock-cpu-tests` | `sskzprivzwfpwk9cvzz4x11y1vyh7xm4...` | `sskzprivzwfpwk9cvzz4x11y1vyh7xm4...` | unchanged |
| `basalt-upstream-kv` | `hi3krrway3r7jbivhnrj67r3c7xqjxmk...` | `hi3krrway3r7jbivhnrj67r3c7xqjxmk...` | unchanged |
| `basalt-upstream-kvreport` | `fcz035snrrvv56wh4v2vp4aw4azfrj79...` | `fcz035snrrvv56wh4v2vp4aw4azfrj79...` | unchanged |
| `basalt-upstream-occupancy` | `kw6699c6c8sz39wv0kvcmx3farbn8q5j...` | `kw6699c6c8sz39wv0kvcmx3farbn8q5j...` | unchanged |
| `basalt-upstream-wildfire2` | `fy77zfbk1hg41mjv1m4qx1r4mn4f6h8r...` | `fy77zfbk1hg41mjv1m4qx1r4mn4f6h8r...` | unchanged |
| `basalt-upstream-wildfire2-cpu-tests` | `f4mvrhzlb5p2hyg7kv63w12rxm46546n...` | `f4mvrhzlb5p2hyg7kv63w12rxm46546n...` | unchanged |
| `default` | `3gpcldlb7vgvdp0l1c8i577hwaghh2h1...` | `3gpcldlb7vgvdp0l1c8i577hwaghh2h1...` | unchanged |
| `foxfire-python` | `xibla7xx21h702vzpzkaqqyd2yh6y1c6...` | `xibla7xx21h702vzpzkaqqyd2yh6y1c6...` | unchanged |
| `fp4-microbench` | `qq25xkn8ndpk8cxkzwmhpdw9l9z2vj05...` | `qq25xkn8ndpk8cxkzwmhpdw9l9z2vj05...` | unchanged |
| `nsight-closure` | `ciyi2gw0mh8ik4mdnk7cx04d07sn6hay...` | `ciyi2gw0mh8ik4mdnk7cx04d07sn6hay...` | unchanged |
| `nsight-compute` | `lx050swc9yrs40r7f4qldk149gjxh1iw...` | `lx050swc9yrs40r7f4qldk149gjxh1iw...` | unchanged |
| `nsight-systems` | `g7crnj8hsl7rwgh331g7w515619g4d4g...` | `g7crnj8hsl7rwgh331g7w515619g4d4g...` | unchanged |
| `qwen4` | `3gpcldlb7vgvdp0l1c8i577hwaghh2h1...` | `3gpcldlb7vgvdp0l1c8i577hwaghh2h1...` | unchanged |
| `serve-python` | `1xgylc1qdqiyn2nrckgrih96cvhszpp6...` | `1xgylc1qdqiyn2nrckgrih96cvhszpp6...` | unchanged |
| `window` | `v617vssci4pa0sni526ks4pqvnyklj5z...` | `v617vssci4pa0sni526ks4pqvnyklj5z...` | unchanged |
| `wrappers` | `4pa5gpa43a1j01fsagy1vn109j62n5f8...` | `4pa5gpa43a1j01fsagy1vn109j62n5f8...` | unchanged |
| `basalt-up07-batch-a` | (absent) | `c7wvaqijhb224l0p5h3zlzrlsifacdzr-basalt-qwen4-up07-batch-a-0.7.0.drv` | new |
| `basalt-up07-batch-a-cpu-tests` | (absent) | `gicvcqyychgf2mg6xrfv903xd993s65c-basalt-qwen4-up07-batch-a-cpu-tests-0.7.0.drv` | new |
| `basalt-up07-batch-a-cuda135` | (absent) | `r9gljslp5ddkwdgmha63cq7bh9w1yzg8-basalt-qwen4-up07-batch-a-cuda135-0.7.0.drv` | new |

The new BA drvs are not the delta report's `2nwmsssd...` (engine), `blczzhrh...` (cuda135) and `3vq2mvl5...` (cpu-tests): the patch name and series order changed (B2, section 2). They have not been built. A compile-only rebuild on the builder would show whether the binary is byte-identical to `ff5222a92f66...`; until then the earlier build is the record of what the delta step compiled, and its store path is not the identity of the renamed derivation.

## CPU tests [V]
| check | command | exit code | result |
|---|---|---|---|
| nix evaluation of all outputs | `nix eval --json .#packages.x86_64-linux --apply ...` | 0 | 41 outputs; 38 unchanged, 3 new |
| pytest, whole repository | `.venv/bin/python -m pytest -q -p no:cacheprovider --continue-on-collection-errors` (foreground, 288 s) | 1 | 37 failed, 1680 passed, 56 skipped, 3 collection errors. All 40 failing or erroring ids appear in `IGNITION_PYTEST_FAILURE_LEDGER.md` (absent gitignored data, per that ledger), the same 37 failures and 3 errors as IGNITION's recorded phoenix run. No new failure. Output: `.agents/tasks/foxfire-convergence/phoenix/pytest_after.txt` |
| series replay, G1 and BA | `patch -p1` of each series on a clean `a8c99e07` tree | 0 per patch | every hunk applied; no fuzz or offset message |
| tree equality against independent references | `diff -rq` BA vs clean cherry-pick plus R0D; G1 vs `git merge-tree` plus R0D | 0, no output | identical (B2, section 3) |
| patch 0010 applicability | `git apply --check` on both trees | 0 | applies to both; carried by neither |

Not run: the nix `-cpu-tests` build for the renamed BA derivation. It is a builder job (no GPU), but the directive asks only for evaluation of drvPaths, and the only builder, gremlin-1, is shared. Its last result, from the delta step and for the old derivation, was ctest 117 of 117 and `pdl_order` 335.

## CUDA 13.3 against 13.5 PDL audit
Explained in `PDL_AUDIT_DISCREPANCY.md` (artifact copy `.agents/tasks/foxfire-convergence/phoenix/pdl-discrepancy.md`). In short: ptxas 13.5 no longer issues the `w_down` weight load before the grid wait in ten `gr_down_staged*` kernels, and issues some loads before the wait in six `hc_fused_kernel` entries; the allow-list check passes on both with zero unaudited loads. Net -4. It does not block the CUDA 13.3 baseline; CUDA 13.5 qualification must follow the section "What CUDA 13.5 qualification must do" of that document.

## Part C: direction recorded, no action taken
One next-generation engine, converged in this order, each step only after its own qualification: fixed post-0.7.0 baseline (pin kept); correct NVFP4 packed batching (BA first, G1 as fallback, never combined); qualified native FP4 prefill (#1494's prefill work stays separate as BB); qualified BF16 or NVFP4 DFlash2; the appropriate CUDA toolchain (13.3 baseline, 13.5 only with the PDL accounting above); measured context provisioning. HAWKEYE, Four Over Six (patch 0010) and TENSORFIRE remain later independent optimizations. No engine is promoted on external benchmark claims. The promotion metric stays validated tasks per GPU-hour, with numerical correctness, latency, fairness, context capacity and reliable tool calling.

## Constraints kept
No push, no branch switch (work on `phoenix` only), no GPU, no authorization recorded or consumed, no deployment or routing change, no persistent flake or NixOS change outside this branch, no driver change, no esnixi access. Remote access was read-only on gremlin-1 (builder): listing, and streaming two saved SASS text files for the PDL analysis; nothing was written there.
