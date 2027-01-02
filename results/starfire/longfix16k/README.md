# STARFIRE 16K indexer accuracy

**Keep shared N64 with FP32 index keys as the baseline.** The closest tested approximation preserves FP32 on ordinary prompt writes and rounds only fused writes to E4M3. The [shared patch](shared-protected.patch) and [0008 patch](nv-protected.patch) are isolated accuracy experiments. Neither changes the production engine. They retain FP32 allocation, so there is no index-cache memory saving.

## Fixed selection budget

Every measured prompt row selected 512 complete blocks of four cells plus its unfinished tail. The table averages 1,120 paired sets near the end of seven 16K prompts. The output columns use 448 teacher-forced next-token distributions per arm. Each reference is the corresponding engine with FP32 keys. Lower KL indicates a closer distribution.

| Engine and precision | First layer overlap | All layers | Top pick matches | Mean KL | PPL change |
|---|---:|---:|---:|---:|---:|
| Shared N64, E4M3 round trip | 98.20% | 79.60% | 299 | 1.4263 | −14.71% |
| Shared N64, protected | 100% | 100% | 447 | 0.0027 | −0.36% |
| NVFP4 0008, FP8 bytes | 98.20% | 77.73% | 325 | 1.2777 | +23.77% |
| NVFP4 0008, protected | 100% | 100% | 446 | 0.0015 | −0.09% |
| NVFP4 0008, packed BF16 | 100% | 100% | 354 | 0.8884 | +5.08% |

The original NVFP4 loss reproduced exactly. Its direction did not generalize to STQ. Rounding changed about nine of the first layer's 512 blocks on average. By the last selector layer only 66.26% of shared N64 blocks and 63.84% of NVFP4 blocks still matched. The [layer breakdown](layers.txt) includes upstream changes to hidden states. The [earlier storage control](../fp8-boundary/README.md) matched rounded FP32 and FP8 bytes exactly. Together these observations support sensitivity to key rounding and subsequent changes in selection.

Protecting the prompt recovered all 4,570 sampled sets per family across all 25 original prompts. Full distributions matched exactly on 334 shared N64 rows and 413 NVFP4 rows. Packed BF16 reproduced the BF16 round-trip score file byte for byte. Its matching prompt sets and remaining output drift show why selection alone is insufficient to qualify a smaller cache.

## Assistant continuations

The original target windows are inside user messages. Shared N64 and NVFP4 FP32 chose the end-of-text token on 116 and 108 of 448 predictions respectively, even though the reference tokens continued the file. A sensitivity test gave the model an explicit continuation instruction and a forced assistant prefix. The 448 targets and their absolute positions stayed fixed. This changes the preceding context as well as the role, so it cannot isolate a single template token.

| Engine | FP32 PPL | E4M3 PPL | Protected PPL | E4M3 top picks matching FP32 | Protected top picks matching FP32 |
|---|---:|---:|---:|---:|---:|
| Shared N64 | 1.4981 | 1.4895 | 1.4983 | 420/448 | 447/448 |
| NVFP4 0008 | 1.4980 | 1.4921 | 1.4980 | 420/448 | 448/448 |

None of these six arms predicted end-of-text. The earlier 23.77% NVFP4 penalty is a real result on that input format, with no comparable loss here. The protected variant improves agreement with the reference. Agreement does not establish better task accuracy.

## Retrieval and coding

All eight clean variants passed all 12 three-label retrieval and 12 single-record Python tasks at 16,384 tokens. Protected outputs exactly matched all 24 baseline responses in each family. The original multi-line coding fixture could associate unrelated fields with the target module and is excluded. Each replacement coding task checks 203 integer inputs with a restricted evaluator.

The harder suite required following two references for each label or combining three separate configuration records into one Python function.

| Engine | Two-step retrieval, FP32 / E4M3 / protected | Individual labels, same order | Distributed coding, same order |
|---|---:|---:|---:|
| Shared N64 | 7 / 8 / 7 of 12 | 31 / 33 / 31 of 36 | 12 / 12 / 12 of 12 |
| NVFP4 0008 | 8 / 7 / 8 of 12 | 30 / 29 / 30 of 36 | 12 / 12 / 12 of 12 |

Protected matched the baseline response text on all 48 clean and distributed cases per engine, including failed lookups. Full E4M3 gained one two-step task on shared N64 and lost one on NVFP4. These small synthetic suites support a fidelity improvement. They do not establish a general coding or retrieval gain.

## Decision

Retain shared N64 and the standard FP32 pool for accuracy-sensitive use. Use the protected build to test future compressed implementations against this reference. Require continuation scoring and generated tasks as well as block comparisons. Neither a larger selection budget nor a kernel change was needed to recover reference behavior.

See the [reproduction guide](METHOD.md), [numerical summary](summary.txt), [isolated builder](build_protected.py) and [offline checks](verify.sh).

All four queue jobs succeeded. FOXFIRE resumed with the same engine, arguments and 262,144-token context. A live request returned OK. See [health](final-health.json).
