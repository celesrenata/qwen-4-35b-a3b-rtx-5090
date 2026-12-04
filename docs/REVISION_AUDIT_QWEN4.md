# Qwen4-35B-A3B revision audit: `c06f0c1…` vs `849378c…`
Method: the Hugging Face tree listing of both revisions (`results/ignition_deps/tree_qwen4_c06f0c1.json`, `tree_qwen4_849378c.json`), reduced to per-file manifests (`pins/manifests/qwen4_c06f0c1.manifest`, `qwen4_849378c.manifest`; format in `tools/quantize/lockfiles.py`). Every LFS file carries the SHA-256 of its content (the LFS object id); every other file carries its git blob id. The earlier comparison (index sizes, one shard header, one expert) is superseded.

## Result
| | |
|---|---|
| Files in each revision | 55 (33 safetensors shards totalling 113,646,722,552 bytes, 22 other files); the two path sets are identical |
| Files identical in size, git blob id and LFS SHA-256 | **54** |
| Files that differ | **1**: `README.md` (16,256 B vs 16,298 B) |
| Xet content hashes | equal for all 55 |

The 33 shards and every config, tokenizer and code file are identical by cryptographic hash between the two revisions. The README difference is one line: the first revision links the Qwen Cloud API, the second points to the model's documentation instead. The `849378c` commit changes no weight, config or tokenizer byte.

## Verification boundary
- The hashes are **the hub's assertions** (LFS object ids and blob ids reported by the Hub API for each revision), not hashes this project recomputed. No local copy of either BF16 checkpoint exists (105.87 GiB, not downloaded), so file content was not read here.
- What the result establishes: the two revisions reference the same content objects. What it does not: that the hub's stored bytes match those ids (a hub-side corruption would break both revisions equally), and nothing about the RadixArk checkpoint's relation to either revision beyond the README's statement of its base. The locally held RadixArk shards were hashed independently (`docs/NATIVE_ARTIFACT_INSPECTION.md`).
- To close the boundary, download any one shard of `c06f0c1` and hash it; the manifest line to compare against is in `pins/manifests/qwen4_c06f0c1.manifest`.

## Decision
The baseline pin `c06f0c19d9411aba77f8d5948f69ae825c7161cb` is kept in `reference.lock` and `radixark-repro.lock` (`pins/PINS.md`). `849378c8…` is recorded in `foxfire-candidate.lock` as `candidate-not-adopted` and in `PINS.md` under observed state. Adopting it would be a no-op for weights; it is not adopted automatically.
