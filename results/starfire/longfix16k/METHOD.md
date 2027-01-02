# Reproducing the 16K selection experiment

## Controls

The RTX 5090 runs used two distinct engines and packs. Compare each arm with the FP32 pooled index keys from its own family. Both used NVFP4 attention KV, a 20,480-token context, 4,096-token prompt chunks, 10,240 expert slots, no prompt cache or adaptation, and the same expert profile. All jobs used the FOXFIRE queue. Timings include instrumentation, so these are accuracy tests only.

* **shared** uses the existing shared N64 STQ binary (SHA-256 b8c10e558b968f7c5738d8f1fc31d36b58dd5776c4c977b0549ee05746030265). Its port is based on b10bb5c4e559155273970451ce51dd3029fcb9c5 plus local overlays. The STQ model is the 58b1cbd6 pack.
* **nv** uses the NVFP4 3d7ac372 pack and 0008 control from [the boundary experiment](../fp8-boundary/METHOD.md), based on 081288a0e76bd9654083719bea7df0c7bd52fe1a plus local work. NVFP4 and shared N64 results are not interchangeable. The previous NVFP4 FP32 and FP8 runs each reproduced all 448 original full-vocabulary rows bit for bit.

| Arm | Ordinary pooled writes | Fused writes | Physical pool |
|---|---|---|---|
| base | FP32 | FP32 | FP32 |
| shared-e4 | E4M3 | E4M3 | FP32 round trip |
| nv-e4 | E4M3 | E4M3 | 0008 byte path |
| protected | FP32 | E4M3 | FP32 round trip |
| half | FP16 | FP16 | FP32 round trip |
| bf16 | BF16 | BF16 | FP32 round trip |
| nv-packed | BF16 | BF16 | two-byte BF16 |

The protected patches leave ordinary prompt writes untouched and change four stores in the fused writer. The spare copy in the pool is rounded too. Live tail and dead buffers retain FP32. This tests a precision policy on the exercised dispatch paths. It does not partition the cache by token number, guarantee every generated key uses the fused writer, or save storage. The NV protected binary runs **without** --indexer-fp8. Enabling that switch would select the original byte path.

The packed BF16 build is an isolated prototype. It repurposes 0008's --indexer-fp8 switch and reader templates **only in that binary**. The patch changes the allocator, copies, snapshot tag, strides, spare-key reconstruction, stores and reads. Its old flag name and some inherited comments do not describe the new encoding. Do not substitute it for a stock engine or share its caches. Disk, snapshot restore, multi-GPU and concurrent sessions were outside this test. No pack, production launcher or baseline binary was changed.

## Measurements

BASALT_QSA_FP8_BUDGET_MULT=1 keeps verification at the normal width. The prompt dumper checks the actual cell lists, including 512 complete four-cell blocks and any open tail. It rejects duplicates, future IDs and incomplete blocks. Independent executions use the same input tokens. Downstream layers can see different hidden states, so their differences include propagation. No decode block sets are inferred from prefill.

Seven Firebreak streams each supply a 16,385-token prefix and 64 held-out tokens. The score table covers zero-based prediction positions 16,384 through 16,447. For the main selection comparison, each of ten QSA layers contributes 16 prompt positions from 16,368 through 16,383, giving 1,120 paired sets. Generation prompts yield 15 sampled final prefill positions because the final token is handled separately. All dumps also sample positions 4,095, 8,191 and 12,287.

[sets](sets) stores the membership bits for all 4,570 sets per arm. Each decompressed row is a little-endian 4,096-bit integer indexed by block ID. Order is prompt insertion order, position, then layer. A .same file refers to an identical complete set archive. The CSV files at the top level record intersection counts. Overlap is mean intersection divided by 512. Ordering within a selected set is ignored.

[rows](rows) contains per-token scores. Exact equality checks the complete binary row including all 248,320 FP32 log probabilities. KL uses normalized FP32 log probabilities promoted to double and direction FP32 to candidate. PPL ratio is exp(mean candidate NLL minus mean reference NLL). Top-1 agreement measures consistency while hits measure correctness against corpus tokens. Adjacent rows are correlated. Seven streams give limited evidence for generalization. Per-stream ratios are in each metrics JSON.

## Generated tasks

* The original screening prompts in fixtures.py insert individual fields into multi-line distractors. A newline can fall inside a distractor, making the target assignment ambiguous. Keep these for reproduction and block analysis. Exclude the original coding scores from conclusions.
* [confirm](confirm) uses one complete configuration record per module and a three-label lookup. [distributed](distributed) uses independent field paths for each module and two-step shipment-to-bin-to-label lookup. Every prompt has exactly 16,384 tokens. All arms within a suite share identical IDs. The generator keeps answers out of engine input files.
* Generation is greedy, seed 4468, at most 96 tokens. Retrieval checks the ordered sequence of three six-digit labels. Coding checks one transform(x) return expression with a restricted arithmetic AST on 203 inputs spanning negative, positive and larger integers. Optional Markdown fences are stripped. No generated Python is executed. These are synthetic retrieval and small Python implementation tasks.
* [continuation](continuation) tests the original 448 targets after a new user instruction and a forced assistant prefix. It replaces earlier system instructions and adjusts leading context to preserve target positions. The final 128 or more prefix tokens remain unchanged. This sensitivity control changes more than the role marker.

## Offline replay

Run bash verify.sh from this folder with Python 3.11 or later. It needs no GPU, model or NumPy. report.py reconstructs intersections from compressed bitsets, recomputes metrics from paired rows and regrades saved replies. The large source logits and full engine logs remain under the host's temporary stq4468/runs directories named by each job.id. Their long-term availability is not guaranteed.

For a fresh isolated protected build use python3 build_protected.py /tmp/opencode/starfire/stq4468 NEW_OUTPUT_DIRECTORY on the original host. This needs its original Ninja trees, CUDA 13.5 toolchain, GNU patch and prebuilt overlays. The baseline commits alone do not contain those overlays. [check_build.py](check_build.py) compares both source files and complete disassembly with only the anonymous namespace hash normalized. Different build paths produced different executable hashes. [lock](lock) records the tested binaries and [rebuild.log](rebuild.log) records the separate rebuild.

The remaining build, probe and staging files are experiment records tied to this host. Each run script expects GPUQ_JOB_DIR and verifies a frozen manifest. Running an additional GPU experiment is unnecessary for offline verification.

## Evidence checks

[validate_fixtures.py](validate_fixtures.py) independently decoded both clean suites using the pack tokenizer, looked up the requested identifiers and verified all 48 expected answers. See [fixture-audit.txt](fixture-audit.txt). The primary screen's measured selection counts include both score prompts and generation prompts. The clean, distributed and assistant follow-ups disabled dumping to avoid instrumenting generation throughput. Their task results and score rows are separate from the selection data.

[verify.sh](verify.sh) checks the saved results against the observed protected-variant range. Those numerical bounds are regression checks for the recorded run, not statistical confidence limits. The test report compares two precision policies within a family. A changed response may be a different valid formatting of identical arithmetic.
