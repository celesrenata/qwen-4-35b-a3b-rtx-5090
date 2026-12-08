# R0M-KV MTP/DFlash2 sections vs R0, R0D and MTP1207 (CPU, read-only)

Data: `pack-sections.json` (header tables of five packs on esnixi, produced by `scripts/pack_sections.py`, 64 KiB read per pack; the per-section SHA-256 values are the ones stored in each pack's header and were recomputed from bytes for the K and U expert rows in AFTERBURNER step 1) and `hc8_verify_r0_vs_mtp1207.json` (`tools/mtp1207/hc8_verify.py --base R0 --new MTP1207`, run on esnixi against `/var/lib/foxfire/packs/...text.basalt` and `/var/lib/foxfire/packs-candidates/...r0-mtp1207.basalt`, exit 0, output `claim_drafter_only: true`).

## Section hashes (first 12 hex of the stored SHA-256)

| Section | R0 | R0D | MTP1207 | R0M-KV | UP (official) |
|---|---|---|---|---|---|
| mtp/experts | 8ab77a1808f1 | 8ab77a1808f1 | **6b8dae3e347b** | 8ab77a1808f1 | **6b8dae3e347b** |
| mtp/dense | 8df884ef39ea | 8df884ef39ea | 5c081e3d658b | c83dfd6847a6 | 23fdc4781bdb |
| mtp/dense.index | db53b6db9698 | db53b6db9698 | db53b6db9698 | 2056d1bd9f58 | 2056d1bd9f58 |
| mtp/draft_vocab | absent | absent | absent | abf73ea2085b | abf73ea2085b |
| hc8 (old hc layout, incl. mtp.* hc matrices) | 1f8ea29e85ec | 1f8ea29e85ec | a80b3e39fcec | absent | absent |
| hc_fp8 | absent | absent | absent | c4682b8f3fa9 | 639c085146b2 |
| dflash2 | absent | 50dd263ecee4 (790,326,352 B, BF16) | absent | 44eed5c70e7e (549,472,768 B) | 44eed5c70e7e |
| experts / experts.layout | 36bf0e63e417 / af5cefc911f8 | same | same | same | eaab0e0a62f3 / af5cefc911f8 |

`meta` `mtp.source_sha256` (the MTP tensors' source): R0 `1a78e31d35f5...`, **R0M-KV `1a78e31d35f5...` (same as R0)**, MTP1207 `05525c1ae946...` (its `mtp1207.base_source_sha256` is R0's `1a78e31d...`), UP `9bd05504892d...`.

`hc8_verify` R0 vs MTP1207: all target sections byte-identical by header digest (dense, dense.index, experts, experts.layout, gguf, tokenizer/*); the changed sections are mtp/dense, mtp/experts, hc8 and meta. In hc8 the entry tables are identical, 8 entries differ, all of them `mtp.*` matrices, 11,232,199 differing bytes, 0 outside any entry, no target-layer entry differs.

## Answer: is R0M-KV's MTP the Dec-7 MTP1207 revision?

**No.**

- R0M-KV's `mtp/experts` is byte-identical to R0's (`8ab77a1808f1`) and differs from MTP1207's (`6b8dae3e347b`). R0M-KV's MTP source hash equals R0's. So its drafter experts are the older RadixArk MTP weights that R0 carries.
- MTP1207's `mtp/experts` equals the official pack's (`6b8dae3e347b`), so MTP1207 carries the newer MTP experts that upstream's own pack carries. (The packs.md statement that R0M-KV's mtp/experts "equals upstream's and differs from R0" is wrong. The stored hashes and the AFTERBURNER step 1 table both show it equals R0's. The same step-1 table lists U's mtp/experts as differing from K's, which agrees.)
- The other MTP sections do not allow a like-for-like comparison. R0M-KV's `mtp/dense` is in the one-copy int8-projection layout (new index, `2056d1bd9f58`, shared with UP) and its MTP hyper-connection matrices are in `hc_fp8`, while MTP1207 keeps R0's Q6_K/Q8_0 layout and the old `hc8`. Their hashes differ for layout reasons as well as content reasons. The packs.md note that 6 `mtp.*hyper_connection*` matrices differ between K and U in `hc_fp8` shows that K's MTP hc matrices are not the newer set either.
- DFlash2: R0M-KV's `dflash2` equals the official pack's (549,472,768 B, 5 layers, block 8, target layers 19/23/27/31/35). R0D's is a different 790 MB BF16 layout. R0M-KV also carries `mtp/draft_vocab`, which R0 and MTP1207 lack.

## Decision: another candidate

- **Fidelity gate (FEAT-002): no new candidate.** The MTP and DFlash2 sections only draft. A draft token is accepted only when the target verifies it, so they cannot change target logits, only acceptance rate and speed. The gate therefore runs on R0M-KV as it is.
- **Speculative decoding in the bridge (FEAT-003): measure first.** Measure MTP acceptance and decode tok/s of R0M-KV (its older MTP experts) against the prepared MTP1207 pack on the same engine and workload. Build "R0M-KV + MTP1207 drafter" only if MTP1207 shows a clear acceptance gain. That candidate is a section transplant: `mtp/experts` 226,492,416 B from MTP1207 (identical to UP's), plus matching `mtp/dense` and MTP hc matrices in the layouts R0M-KV uses (`mtp/dense` in int8 layout, `hc_fp8` MTP rows). The last two need the existing converter's splice path on the MTP1207 source tensors (source hash `05525c1a...`), because MTP1207's own sections are in the R0 layouts. Do not build it before the acceptance measurement.
- The Rollback/isolation checks in the gate (speculative rollback with R0M-KV's own drafter) are unaffected by this question.
