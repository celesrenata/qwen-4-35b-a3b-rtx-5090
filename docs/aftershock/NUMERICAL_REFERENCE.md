# Independent numerical reference (upstream #2139)

#2139 (head `09066e670804a89cb08f1ae8b59d37b746bac7dc`, docs only) reports KLD of the *upstream* pack
(`82d6bdee6ec49ecf…`) against a BF16 reference. The reference and corpus are published in the Hugging Face dataset
`jesdga/basalt-quality-v2` (directory `qwen4-35b-a3b/`); the harness is upstream `tools/quality_suite/` (vLLM generation and
`prompt_logprobs` extraction, `score.py`, `slim_ref.py`) plus `basalt-bench --quality`, which our 0.7.2 engines already ship.

## Artifact and identity checks

Stored read-only on esnixi in `/var/lib/foxfire/quality/qwen4-35b-a3b/` with `SHA256SUMS`:

| file | sha256 | check |
|---|---|---|
| `ref_qwen4_35b_assistant.safetensors` (202,788,010 B) | `6ad492ae43420865c5fa0fb73b1fab16a71a2c285f7ed9028a2293cf3dee3957` | equals #2139's stated SHA and the dataset's LFS oid |
| `ref_qwen4_35b.safetensors` (all roles) | `d8626219fa1193f6de877f7fbb9091de9bd6158116667f8b05247bd5b0ecb626` | dataset LFS oid |
| `corpus.jsonl` | `73ceaac264cee79a0b05b508000210d97bde7c4d83907ce7bb6855e1b9d42b38` | |

Reference metadata: format `basalt-quality-v2-reference`, model `Qwen/Qwen4-35B-A3B (BF16)`, vLLM `0.1.dev1+gd0635b710.d20261204`,
bfloat16, no CPU offload, max_model_len 34000, prompt_logprobs 256, cumulative cut 1 − 1e-6, cap 256, thinking off, greedy
generation, raw logprobs; slimmed to assistant rows. `model_index_sha256` = `0e83dee4…2e947`, which equals the sha256 of
`model.safetensors.index.json` at `Qwen/Qwen4-35B-A3B` main (`c93e56b8…`). Our pack (`713ac2fb…`, kaushikvira one-copy NVFP4 from
RadixArk's calibrated checkpoint) names `Qwen/Qwen4-35B-A3B` as its base model.

Tokenizer compatibility (`tools/aftershock/qref_tokcheck.py`, job `qref` 20261209-215125, against a c072w serve of our pack):
- the reference's token stream equals `corpus.jsonl`'s ids in 417 of 417 conversations;
- every non-assistant segment (template, user text, tool responses: the reference tokenizer's canonical encoding) decodes and
  re-encodes to the same ids through our pack's tokenizer: 482 of 482;
- special ids agree: `<|im_start|>` 248045, `<|im_end|>` 248046, `<|endoftext|>` 248044, `<think>` 248068, `</think>` 248069;
- full-stream round trip (reported only; generated text may be split non-canonically): 374 of 417.

## First scores (our pack; not comparable to #2139's table)

`basalt-bench --quality ref_qwen4_35b_assistant.safetensors --quality-role assistant --quality-max-context 5120 --quality-boot 2000
-- --kv nvfp4 --spec 0 --max-context 5120` (#2139's settings), job `qref`:

| engine | rows | KLD mean ± bootstrap se | median | p99 | top-1 | PPL ratio |
|---|---:|---:|---:|---:|---:|---:|
| c072w (FP32 indexer) | 201,448 (410 convs, 7 skipped) | 0.08462 ± 0.00431 | 0.000524 | 1.362 | 92.98 ± 0.27% | 1.0620 ± 0.0033 |
| as-hk `--indexer-fp8` | same | identical | | | | |

The two runs' per-row output files are byte-identical: at 5,120 cells the FP8 indexer's selection gives the same rows on this
corpus (the flag was in effect: the KV slot is 97,644,032 B against 101,838,336 B). This suite therefore cannot rank indexer storage;
it measures the pack, the KV format and kernel numerics at short context.

Estimator caveat: this is the suite's top-256 + leftover-bucket KLD over assistant rows, conversation-bootstrapped; reference ids
missing from a test row's top-256 are bounded by that row's lowest listed log-probability (3,989,688 such ids here). It is not the
wikitext KLD gate (`--kld`), and different packs against the same reference are only comparable with this same estimator and
settings; #2139's 0.0786 (nvfp4) is for a different pack and is not a baseline for ours.

## Use from here

A paired, independent check for any engine change that may move numerics (AS-03 kernels, AS-04 gates, AS-06 arms): run both
engines with the command above and compare the row files (paired difference), in addition to greedy-hash equivalence.
