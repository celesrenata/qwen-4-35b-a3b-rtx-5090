# PHOENIX FEAT-002: model pack comparison (R0 / R0D against the upstream-published Basalt packs)
Tags: [V] verified by file or API read in this step; [M] measured, by the source named; [C] calculated here; [H] hypothesis; [U] unknown.
Source classes: maintainer, contributor, source-derived, untested. CPU only. **No weight was downloaded.** Each remote pack was read through HTTP range requests for its first 65,536 bytes (the `BASALTMF` container header and section table) and, for one pack, 4 KB of its `meta` JSON. The local packs were read only for their first 65,536 bytes (`head -c`); they were not modified. The stored section hashes are the container's own sha256 fields. They were **not** recomputed from section contents here, so "identical hash" means identical stored hash [V]; identical bytes follows if the writers were honest [H].
## Sources
| Pack / repo | Identity |
|---|---|
| R0 `work/packs/qwen4-radixark-nvfp4-text.basalt` | 44,442,523,556 B, container v2, 14 sections; whole-file sha256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (`work/packs/r0/qwen4-radixark-nvfp4-text.r0.basalt.provenance.json`, run `856d0a769d7f`, converter `basalt-patched` = base `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` + patch 0001) |
| R0D `work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt` | 45,241,546,237 B, container v2, 15 sections (R0 plus a `dflash2` section) |
| RadixArk target | `RadixArk/Qwen4-35B-A3B-NVFP4` rev `7d83fac3c8f038eebf69d6373e332853fb5001a7` (unchanged since `pins/radixark-repro.lock`; last modified 2026-12-03T19:07:44Z; manifest `pins/manifests/radixark.manifest`) |
| RadixArk drafter | `RadixArk/Qwen4-35B-A3B-Dflash2` rev `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` (unchanged; `model.safetensors` 790,326,352 B, sha256 `50dd263ecee4e8e8ec26c1a7c3d3b9630450305483c35cad2f4b60cb7ad3dc9d` = `pins/dflash2.lock`) |
| Maintainer pack | `jesdga/Qwen4-35B-A3B-Basalt` rev `8d5b27684bcfd9c4950f443ac727a8802716aa4d` (modified 2026-12-06T15:45:00Z; lock row was `5ce31031dfdbb3f7d3a1c04604162d2ec108caa8`); file `Qwen4-35B-A3B-NVFP4.basalt` 34,384,266,513 B, sha256 `82d6bdee6ec49ecf56ba38c55265d698d0954070ca8089c368820c14bfdd9371` (HF LFS id) |
| Community pack | `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` rev `3d7ac37200e3fd38219cca163f1fd4c3261b807d` (modified 2026-12-06T07:34:03Z; lock row was `82f9c4ad6810cf1fea32dc97f7853e3412e8e187`); file 34,384,262,390 B, sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (SHA256SUMS and HF LFS id agree) |
| Engine | baseline `a8c99e072946458da9744423202cb2d3795cefa9`; `tools/model_file.py` there defines the header (`HEADER = <8sIIQ40s`, `ENTRY = <64sQQ32s16s`, 64 KiB header, container version 2) |
Revisions re-fetched through the HF API on 2026-12-06 (about 22:30Z): RadixArk NVFP4, RadixArk Dflash2, jesdga and kaushikvira revisions are as recorded in the PHOENIX block of `pins/upstream.lock` [V].
## 1. Section table, side by side [V, container headers]
Size in bytes and the first 8 hex digits of each section's stored sha256.
| Section | R0 | R0D | kaushikvira | jesdga |
|---|---|---|---|---|
| `experts` | 18,119,557,120 `36bf0e63` | same `36bf0e63` | same `36bf0e63` | 18,119,557,120 **`eaab0e0a`** |
| `experts.layout` | 1,257 `af5cefc9` | same | same | same |
| `mtp/experts` | 226,492,416 `8ab77a18` | same | same | same |
| `dense` | 809,652,736 `6210f922` | same | 130,175,488 `c7cd693f` | 130,175,488 `035f1e2c` |
| `dense.index` | 77,035 | 77,035 | 61,026 | 61,383 |
| `dense_i8` | none | none | 1,420,887,040 `6641abe6` | 1,420,887,040 `e7bba652` |
| `head_i8` | none | none | 509,552,640 `9a15060e` | same `9a15060e` |
| `hc8` (int8 hyper-connection copies) | 377,236,736 `1f8ea29e` | same | none | none |
| `hc_fp8` | none | none | 353,740,800 `c4682b8f` | same `c4682b8f` |
| `gguf` (token embedding, PLE table, small tensors) | 24,803,921,920 `2dc7b790` | same | 12,060,602,368 `3e6edee8` | 12,060,602,368 `c9b2248d` |
| `mtp/dense`, `mtp/dense.index` | 69,106,688 `8df884ef`, 1,831 | same | 43,940,864 `c83dfd68`, 1,343 | same as kaushikvira |
| `mtp/draft_vocab` | none | none | 424,224 `abf73ea2` | same |
| `dflash2` | none | 790,326,352 `50dd263e` (BF16 safetensors as released) | 549,472,768 `44eed5c7` | same `44eed5c7` |
| `vision/mmproj`, `vision/text_vocab` | none | none | 902,821,632, 16,107,712 | 902,821,632, 16,107,360 |
| `tokenizer/merges.txt` | 3,353,258 `4ba69852` | same | 6,749,772 `e663719c` | same as kaushikvira |
| `tokenizer/vocab.json` | 5,737,005 | same | 5,740,407 | same |
| `tokenizer/tokenizer.json` | 530 | 530 | 530 (different hash) | same as kaushikvira |
| `meta` | 8,066,980 | 8,074,749 | 11,941,110 | 11,945,233 |
| Sections | 14 | 15 | 20 | 20 |
Full hashes of the equal rows: `experts` `36bf0e63e417e5722e671de32428b630eaaf3f316ece366537900d72594a0827`; `experts.layout` `af5cefc911f8d12f1c78c7117bd516bc5fa64f68cc5d3555a08652c131a0281e`; `mtp/experts` `8ab77a1808f11639c8604ab5d0c05fc8c067035f7dbe43c6a59bc1871451c8a0`; jesdga `experts` `eaab0e0a62f349fff69c8d7d283d9cd6f5ce75240a0b07ada3fc34b3bb9e3130`.
The first 4 KB of `meta` of R0 and of kaushikvira's pack list the same RadixArk source shards (`model-00001-of-00011.safetensors` ... with identical `fingerprint_sha256_first_last_64mib_and_size` for the shards visible in the 4 KB), so both were converted from the same RadixArk checkpoint [V, partial: shards 1 to 10 visible].
## 2. What that says [V for the table, H where marked]
1. **kaushikvira's `experts` section has the same stored sha256 as R0's.** The routed expert codes and scales are the RadixArk ones in both, under the same layout (`experts.layout` equal). It states this itself ("The converter keeps RadixArk's calibrated expert codes and scales", README). The MTP experts are identical in all four packs. [V stored hash; bytes equal H]
2. **jesdga's `experts` section is different.** It is rounded from Qwen's BF16 checkpoint with its own calibration (README: "weighted scales and GPTQ error feedback"); it is a different model numerically from R0. Same layout, different codes. [V]
3. Everything else in the two upstream packs differs from R0 in form: dense projections as int8 rows (`dense_i8`, 1.42 GB, hash different between the two upstream packs, so they differ in rounding), an int8 head (`head_i8`, identical in both upstream packs), FP8 hyper-connections (`hc_fp8`, identical), an IQ4_NL n-gram table inside a smaller `gguf` section (R0's `gguf` is 24.8 GB; both new packs 12.06 GB), a Q8-rounded DFlash 2 drafter (549 MB vs R0D's BF16 790 MB), an MTP draft vocabulary (`mtp/draft_vocab`; R0 and R0D have none), a vision tower, and a different serialization of the tokenizer sections (merges 6.75 MB vs 3.35 MB). [V]
4. R0 and R0D do not have the sections that switch on the new engine's int8 and FP8 fast paths (`dense_i8`, `head_i8`, `hc_fp8`): `hc_bf16 = true`, `native_dense = true` (UPSTREAM_CORRECTNESS_AUDIT.md 4.2). They carry `hc8`, which the new packs dropped (the `hc_fp8` rows are "their only copy"). [V]
5. File size: R0 44.44 GB, R0D 45.24 GB, upstream packs 34.38 GB. The difference is the PLE table form and the dropped duplicate copies, not the experts (identical size 18.12 GB). [C]
6. Upstream format version: container v2 for all four; `experts.layout` v6 and a 1,257-byte layout are equal across all four, and FEAT-001 read the loader as accepting "old-form" packs without conversion (LOCAL_PATCH_COMPATIBILITY.md). Nothing here contradicts it. [V container; loader behavior source-derived, never run]
## 3. DFlash 2 tensors
- R0D's `dflash2` section is the RadixArk file as released (790,326,352 B, hash `50dd263e...` equal to `pins/dflash2.lock` `model_safetensors_sha256`) [V]. With `--dflash2-weights` removed upstream, the engine reads each tensor as stored: a BF16 drafter, no draft vocabulary, the full-logits head path (FEAT-001).
- The two upstream packs store RadixArk's drafter with Q8_0 projections and BF16 convolutions and selector (README of jesdga, "stored with Q8_0 projections"): 549,472,768 B and equal hashes in both. The maintainer comment on #1646 says the first-upload pack's drafter "costs about twice what it used to" (FEAT-001 note [M, maintainer, unverified on our hardware]). So the drafter form changes both numerics and cost; our 89-90% natural acceptance (BF16 drafter, no draft vocabulary) is a property of R0D's drafter form and may not carry to a Q8 drafter [H].
## 4. Quality evidence on record
| Pack | Evidence | Class | Comparable? |
|---|---|---|---|
| R0 | conversion verification passed: `routed_experts_preserved_bit_exact`, `hc8_matches_own_bf16`, `ple_rows_independent_recompute`, `mtp_complete`, `duplicate_tensor_representations` (provenance JSON); task checks 12/12 runnable, "no 14/14 claim, no production parity claim" (`docs/FOXFIRE_GRIDLOCK_PREP_RESULTS.md` preserved findings, `results/wildfire/gridlock/gridlock-cells.json`). No KLD or top-1 against a BF16 reference exists in our evidence [U] | M, ours | no common metric with the rows below |
| jesdga pack | suite of 417 conversations, 205,459 scored assistant tokens, vLLM BF16 reference, `--kv int8`, `--ple-io ram`: KLD 0.0711, top-1 93.67%, PPL ratio 1.047; experts rounding vs Model Optimizer's rule 0.0966 vs 0.1191 KLD (chat, multilingual and 20 code conversations) | M, maintainer (README) | with PR text only: #1494 and #1554 use the same suite family (410/417 conversations, `qwen4-35b-a3b/` reference) |
| kaushikvira pack | KLD 0.0196, top-1 95.69%, PPL 1.0009 (calibrated RadixArk scales) vs 0.0230 / 95.19% / 1.0015 for the generic rule; suite and reference **not stated in the README text read** [U]; decode 488 / 1,142 / 406 tok/s (conv / struct / prose) on an RTX 5090 at 410 W, kv int8, 512k context, 24 slots; prefill 28,472 tok/s at 16K; needle 12/12 | M, contributor | not comparable with ours: different pack form, `--kv int8`, spec 8 with DFlash 2, `basalt-bench` mix (conversation row 488 vs our 312.7 native and 474.7 MTP2 single-agent is in the same range, but the workloads differ) |
The 0.0196 vs 0.0711 gap between two README tables is a different suite or reference, not a difference between the packs (their experts are, by hash, the same only for the kaushikvira pack and R0). [H]
## 5. Conclusion: keep R0/R0D, and define a separate candidate; never replace
1. **Keep R0 and R0D unchanged as the reference packs.** They are the only packs whose experts, tokenizer sections, PLE form and DFlash 2 tensors are the ones we qualified, and they carry the `hc_bf16` / old-form shape that the selected baseline's 0.7.0 fixes explicitly address.
2. **Do not substitute `jesdga/Qwen4-35B-A3B-Basalt`.** Its experts differ (`eaab0e0a` vs `36bf0e63`); it is another model for qualification purposes (no basis for "same weights").
3. **kaushikvira's pack is the closest published relative of R0: the expert codes and scales have the same stored hash.** It is nevertheless not R0: dense, head, hyper-connection, PLE, MTP dense, DFlash 2 and tokenizer sections differ. It is a candidate for a separate pack identity only (working name R0-I8; no name is registered), not a source for R0D, and only after an independent check.
4. If a new-form pack is wanted, derive it ourselves from the RadixArk checkpoint with the baseline's converter (`tools/convert/convert.py`: `--ple-q iq4_nl`, `--dense-i8 only`, `--splice ... --head-i8 --hc-fp8 --drafter`, `--one-copy`, as described in the kaushikvira README and its commits `7b2ec4e7`, `ffd9e71d`, `5abfeee7` in the baseline's history), so its provenance is ours and its expert section can be compared with R0's by hash. The original R0/R0D files stay where they are; the converter writes a new file (`exclusive` open in `tools/model_file.py`).
5. Equivalence procedure before any new pack is called "the same model" as R0 at the expert level: (a) `experts`, `experts.layout`, `mtp/experts` stored hashes equal R0's; (b) recompute the section sha256 from content and compare with the header; (c) the converter's own tensor checks (`routed_experts_preserved_bit_exact`) on the new file. Everything else (dense, head, hc, PLE, drafter, tokenizer) is a rounding or re-expression and needs a numerical comparison against R0 on fixed prompts (KLD or logit RMS) before any speed number is attributed to the engine rather than the pack.
6. What would be lost by moving to a new-form pack (and therefore needs an explicit decision): R0D's BF16 drafter, the `hc8` copy, the byte-for-byte PLE form used by our existing numerical reference data, and our tokenizer sections. What would be gained, source-derived only: the int8 and FP8 fast paths (`dense_i8`, `hc_fp8`, `head_i8`), a 10 GB smaller file, a draft vocabulary for the DFlash 2 head [H on all gains; no measurement on our hardware].
## 6. Limits
- Only headers and one 4 KB `meta` prefix were read. Section contents, tensor shapes and the `shape_index` of the remote packs were not read. Quality tables are the README texts.
- Stored hashes were not recomputed from content in this step. (R0's own provenance reports the conversion's verification as passed.)
- The kaushikvira README states its quality suite only by reference to an engine document, which was not read [U].
- The jesdga and kaushikvira repos can move again; the revisions above are the ones read.
