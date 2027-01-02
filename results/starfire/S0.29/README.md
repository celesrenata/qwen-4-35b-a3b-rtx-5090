# STARFIRE S0.29 | esnixi | 2026-12-29 Pacific

Keep production DFlash2 and the adaptive eight-row ceiling. No promotion. Stock FOXFIRE restored after one 16m50s window. See restored.txt and smoke.txt. The isolated DMTP clone was removed after use.

| Input | Stock | Draft graph + fusion | Graph + fusion + router | DMTP with router |
|---:|---:|---:|---:|---:|
|1024|586.71|578.75|570.16|490.11|
|4096|498.70|483.63|492.94|419.67|
|16384|507.94|518.22|506.60|447.29|
|32768|533.92|541.02|533.14|443.91|
|65536|521.74|531.12|522.09|431.70|
|131072|464.33|469.15|463.49|408.95|
|262144|479.95|479.95|482.57|382.45|
|Pooled decode tok/s|510.99|512.23|508.23|430.30|

All four arms matched every reference token (5278 each). Graph and fusion alone measured -0.11% and +0.61% relative to stock across passes. With router the differences were -0.15% and -0.92%. The 256K request mean was 8.510s stock vs 8.502s combined. No material improvement. The combined port beat DMTP on 41/42 decode comparisons. See results.txt for each arm. 22/22 fused normalization and all 2014 plan and 32 paired router windows passed. The patch reproduced all 16 edited files byte-for-byte from a clean source copy.

## What changed

[Basalt #4057](https://github.com/jesdga95/basalt/pull/4057) landed as 0a7208ec73e4994b2969d374b1c68491b083d111. The merge diff conflicts with FOXFIRE 0.7.2, including files not split out in this tree. This is a selective backport. The single-session greedy draft graph uses device position inputs to the Q/K preparation and sliding attention. The first window warms the path. A nonzero ring floor still in range and sampled proposals use eager launches. Output copies and synchronization stay in the older ABI. Fused dynamic convolution + residual + RMSNorm + BF16 packing is applied after both attention and MLP, skipping the anchor in the last normalization. The existing S0.14 fusion kernel and test were reused. The merged router source and test are adapted to the older exception and plan interfaces. The verifier pairs BF16 gate and router multiplication with resident top-8 planning on supported windows. No upstream sampler, draft voting, prefix pricing, or wholesale GDN, FP8-read and commit subsystem migration. Only single-stream greedy is qualified by these tests.

The first diagnostic sweep exposed an ineffective session-level cap on solo requests. Its files under unused/ are excluded. The active cap clips the number of offered proposals at the solo handoff, leaving the eight-position draft unchanged. One row is the anchor. The second sweep verified each observed maximum and compared all 28 continuations with the short reference from S0.26. The 16 pattern/code and 12 varied cases generated 96 tokens apiece. All cap tests use trace logging for actual window sizes, including warmups in the window histogram, with warmups excluded from throughput. width 8 won both subgroups. No confidence multiplier was selected. See widths.txt (cap, aggregate, pattern/code, varied, misses, traced windows, mean width, histogram). The earlier untraced graph and fusion screen used the draft-only port before adding the paired router. DMTP short screening used the same pre-router build.

## Pack and context

The older on-host DMTP pack has different HC and native MTP sections and was excluded. Added Piggy12/Qwen4-35B-A3B-dmtp at dfa64aaed366e4e7082ab7959e0b1bd47c29d3fe to an isolated clone of the installed kaushikvira-3d7ac372 pack. A local converter copy accepted the model name alias qwen4-35b-a3b-nvfp4. The original 19 non-metadata section descriptors including digests matched. Only dmtp and sources changed in metadata. The checkpoint digest matches HF LFS and the appended section. The first scratch open (fd9-error.log) was refused by the cloned file mode before loading. The test process then received read-only access inside a private root directory. DMTP uses native MTP for proposal one and the NVFP4 DMTP block for the rest. The test build sizes its full-attention ring and planner to the test slot ceiling (263168) so 262144 input tokens plus the continuation fit. No changes to production context or production files.

## Benchmark design

One RTX 5090, one greedy local GEN stream, all 10,240 expert slots configured, NVFP4 target and KV, FP8 indexer, prefill 8192, spec 8, suffix and prompt caches off. ladder.gz is unchanged from S0.27. Each pass runs 21 prompts (log retrieval, Python retry client, incident review at seven lengths). Max output 128, some EOS earlier. Two warmups per cold start are excluded. Rates divide total output by summed engine generation milliseconds. Seconds measure local request through DONE, excluding startup. Paired forward/reverse with fresh processes, stock0, tuned0, dm0, dm1, tuned1, stock1. Two additional isolated draft-only passes follow that block. Only the main comparison balances engine order. All long outputs are checked against the same independent stock greedy target pass. The early df preflight overlapped CPU compilation and is excluded. GPU graph and convolution tests are single-session only. No sampling, batching, long-output reasoning or production concurrency claims.

## Reproduction on esnixi

Use the clean ../S0.14/base tree and ../S0.27 compile environment. The tested combined build is captured in foxfire-4057.patch, including both GPU parity tests. Apply with patch -p1 in a fresh copy. Build basalt, route_plan_parity, dense_conv_norm_parity. patch-check.txt records the dry run. The separate draft-only binary corresponds to backport.py before router.py and has SHA-256 6a4f1c0263b7d0a2b34633885418a7a643d8a6c79c9c9a167937669852d443db. The complete patch is self-contained against the base. Generator scripts use external scratch files and historical phase trees. See binaries.txt and router-binaries.txt.

Benchmark scripts overwrite logs. Use a fresh result copy and exclusive GPU window. Paths are local to this machine. Pass the original target pack read-only on fd 8 and DMTP clone on fd 9. The scripts do not manage production. Run bash campaign.sh reference for the oracle, TRACE=1 WIDTH=n bash campaign.sh short capN dflash2 and python3 -B validate.py capN n for n=2..8, bash final.sh 8, then bash draft-only.sh. Recompute with python3 -B all29.py and python3 -B widths_report.py. All file paths relative to this directory unless absolute.

