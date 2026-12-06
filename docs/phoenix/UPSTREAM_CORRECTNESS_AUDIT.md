# PHOENIX FEAT-001: post-0.7.0 correctness audit and baseline selection

Tags: [V] verified from git/gh output or source read in this step; [M] measured by someone, source named; [C] calculated here;
[H] hypothesis; [U] unknown. CPU only: no engine binary was run, no GPU touched. Facts below were fetched on 2026-12-06 between
20:15Z and 21:00Z from `jesdga95/basalt` (gh api and `git fetch` into `work/upstream/basalt`), not taken from the task text.

## 1. Selected baseline

**`a8c99e072946458da9744423202cb2d3795cefa9`** (jesdga95/basalt `main`, committed 2026-12-06T20:16:21Z, "qwen4exp: a batch round hands the
peer tiers CUDA0 without its victims ..."). Floor: it contains every commit in section 3 marked mandatory. Fallback if it regresses:
`7e84cb3512cb79fd0ea613a5f9fc2bedef914dae` (2026-12-06T17:37Z, last Qwen4 DFlash 2 change before it, CI build-single-model qwen4exp green [V]).

Why this and not the tag or the tip of main as such:

| Candidate | SHA | Has 97c10413 (HC scratch) | Verdict |
|---|---|---|---|
| Release `v0.7.0` (tag object `3f98e342`) | `bf55f01d0fcaa512f683524e24eaae744f4209d8` | no [V] | rejected: ships the bug that loses the prompt tail on packs with BF16 hc matrices, which R0/R0D are (section 4) |
| Prior UP pin | `bd2629131020bb88677af5a065a3d0046126d9ba` | no [V] | predates the bug (`8d0062af` is not in it) but also predates the old-form read path and the NVFP4 work; kept as the prior baseline row |
| Prior control pin | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` | no [V] | unchanged |
| `7e84cb35` | `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae` | yes [V] | defensible fallback |
| **main tip at fetch** | **`a8c99e072946458da9744423202cb2d3795cefa9`** | **yes [V]** | **selected** |

Why the tip is acceptable: the tip commit changes one file, `src/models/qwen4exp/serve/tiers.cpp` (9 insertions, 2 deletions [V]), in the multi-GPU peer-tier
placement code, which a one-card RTX 5090 does not take [H, source-derived: the diff touches only "peer tiers"]. GitHub check runs on the tip show
`build-single-model (qwen4exp)` and `build-test (ubuntu-24.04)` success, `build-test (windows-2022)` still `null` (pending) at 20:22Z [V].
It is 6 minutes old at selection, so it has no soak time. If a later step sees a new regression on it, fall back to `7e84cb35`; both are immutable.
No revert of any mandatory fix exists on main (`git log v0.7.0..origin/main | grep -i revert` returns one CI-only revert, `9581a1ad`) [V].

`git merge-base a8c99e07 bd262913` = `bd262913` (our UP pin is an ancestor) [V]; `bd262913..a8c99e07` is 478 commits, `v0.7.0..a8c99e07` is 122 [V].
`dd47fbf9` (origin/main when `pins/upstream.lock` was written, 15 commits after bd262913) is an ancestor of the selected SHA [V].

## 2. Ancestry report

Commands: `git merge-base --is-ancestor <commit> <ref>` against `53aa09a6` (control), `bd262913` (UP), `v0.7.0`, `a8c99e07`, and `origin/main` at fetch (same as a8c99e07). Y = ancestor.

| Commit (full SHA) | Subject | 53aa09a6 | bd262913 | v0.7.0 | a8c99e07 |
|---|---|---|---|---|---|
| `8d0062afc7883f036431dde53345302e82b637c0` | the MoE combine summed inside the next hc read (introduces the overlap) | n | n | Y | Y |
| `b6b153f767f271ac7f55230331b0291ee4ff0b82` | prefill: a pack without dense_i8, hc_fp8 or int8 hc rows reads its native GGUF blocks | n | n | Y | Y |
| `3e0ac19672140c74a1196d5402f85640326b66a0` | the 2048-wide hc read takes the pack's 8-bit copies when it has no hc_fp8 section | n | n | Y | Y |
| `6f472f6f50f9b9069889c0cfc3801b6f99ff9031` | revert the prefill gemm split-K pinning (last "good" first-parent commit in #1540 bisect) | n | n | Y | Y |
| `e513d4b9be31e8cd513b8b769c765e3046e77ca6` (merge) | "Merge the Qwen4 performance branch" (2026-12-05 15:11 -0500) | n | n | Y | Y |
| `97c10413a41a014a9163adab86623cc8c01d2a07` | **hc read that sums the MoE combine writes outside the combine's inputs** (fix for #1540) | n | n | **n** | Y |
| `40c4079b624c0bd80b9720c12a71e63d21abddf6` | verify window's int8-row projections round a token in q8_1 blocks at every width | n | n | n | Y |
| `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` | a session's pooled indexer keys share one row-interleaved range | n | n | n | Y |
| `8383c399e7636c4691fd671799e72d4b31030602` | the hc read takes sixteen K segments and up tiles of sixteen columns at every window width | n | n | n | Y |
| `8529ada96fd71836c6a5958c328819d65d02f86f` | prefill: a pack without dense_i8 dequantizes each dense projection once a chunk | n | n | n | Y |
| `4d4f67ac3c2ecbf9b8d78b78c62339b86d34fcf7` | load: a pack that indexes a tensor without a copy the engine reads says it is incomplete (#1565) | n | n | n | Y |
| `7ab3c53faea269150599b65124732cf8d519026c` | a batch window chooses its graph after the room its new row count's graphs take (#1566) | n | n | n | Y |

`v0.7.0` is a release-branch tag (`bf55f01d`, one commit beyond main's `34b99ba3`); `1de36a86` merges the tag back into main [V]. Graph excerpt (`git log --oneline --graph -14 v0.7.0`):

```
* bf55f01d prefill: the FP4 expert kernel's maps are passed as 64-byte-aligned bytes, which MSVC can pass by value
* c1de4a28 qwen4exp: the hyper-connection up kernel is a static local, which an MSVC lambda can reach
* ...
* ef1803b2 qwen4exp: the DFlash 2 head scores the pack's draft vocabulary and context rows
* aa5008ab qwen4exp: the prompt path's weight forms are fields of the geometry, set from the pack's sections
* 04da0db0 docs: Qwen4 packs in the older forms run, each tensor read in the form the pack holds
* b6b153f7 qwen4exp prefill: a pack without dense_i8, hc_fp8 or int8 hc rows reads its native GGUF blocks and ...
* 3e0ac196 qwen4exp: the 2048-wide hc read takes the pack's 8-bit copies when it has no hc_fp8 section
```

Release timing: tag `v0.7.0` published 2026-12-06T01:29:13Z, the commit is dated 2026-12-05 20:26 -0500, its changelog is headed 2026-12-05. "Released December 5" is US Eastern [V].

## 3. The named commits and issues, resolved and read

The task text describes these loosely; the source says the following. Each description in the task text that differs is noted.

| Item | Full SHA / status | What it is [V] | Mandatory for R0/R0D? |
|---|---|---|---|
| Issue #1540 | closed 2026-12-06T12:38:27Z by maintainer, "fixed on main in 97c10413a, goes out in the next release" | long prompts lose their tail on packs with BF16 hc matrices; reported on the 46,176,601,478-byte first Qwen4 pack | yes (section 4) |
| Commit 97c1041 | `97c10413a41a014a9163adab86623cc8c01d2a07`, 2026-12-06 00:34:53 -0500, not in v0.7.0 | the hc read that sums the MoE combine's inputs (Dm, slots, router weights, shared-expert rows) also wrote the row scales (`grs`) and, with BF16 hc matrices, the normed rows' BF16 image (`xn16`, T x 8192 B) over those same bytes. A token's block then summed rows that earlier tokens' blocks had overwritten, so past a few hundred rows of a chunk the residual drifted from layer 2 on. Fix: `grs` gets its own T x 4 floats in `carve`, `xn16` sits past the MoE set, `layout_fits` now fails on any overlap of written and read spans, layout test sweeps BF16 hc | **yes** |
| Commit 40c4079 | `40c4079b624c0bd80b9720c12a71e63d21abddf6`, 2026-12-06 03:15:09 -0500 | a verify window's int8-row projections (`dense_sk`) round a token in q8_1 blocks at every width; past 8 tokens runs on tensor cores (`dense_sk_mma_kernel`), removes the W8A8 path and the GDN out-projection's `w8a8_quantize` for n > 8. Task text calls it "width-dependent projection rounding": matches | contained in the baseline; **not on our weights' path** (section 4.6) |
| Commit c4beef52 | `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2`, 2026-12-06 05:52:34 -0500 | pooled indexer keys (one 512 B row per 4 cells) share the session's K/V group range, row r of layer t at row `r*layers+t`. At 1M context, `--vision dynamic`, int8 KV the first backing of a slot is 78 MiB instead of 106 [M, commit message]; 64 slots fit beside every expert. Layout change, not a numeric fix; commit message reports QSA parity tests bitwise. Task text lists it under "pooled indexer layout": matches | contained; memory benefit applies to six-agent capacity |
| Issue #1493 | **open**, updated 2026-12-06T15:33:44Z | batch identity tests fail for every KV format on Qwen4-35B-A3B (RTX PRO 4500, upstream 368e620c). Not a scratch bug. Maintainers' reading: bitwise identity holds with every expert resident; fails when experts are in RAM tiers. On `7e853f4c6` (contains 40c4079b) `tools/batch_identity.py` printed IDENTICAL for fp16 and int8 at 2/8/16/64 slots with all experts resident [M, comment by poakes28 2026-12-06T15:33Z, contributor] | not a fix to wait for; our 32 GB all-resident config is the regime where identity holds [M, contributor] |
| Issue #1624 | **open**, created 2026-12-06T14:17:26Z | cold prefill at 251K dropped 7,599 to 2,743 tok/s on Windows 10, RTX 5070 Ti 16 GB, 0.6.2-based vs 0.7.0, original 46.18 GB pack, `max-running=1` [M, reporter, no cause isolated]. Another reporter (#1540 comment 05:54Z) saw prefill at 250K go 12.6K to 19.3K tok/s on a 5090 Windows rig on 0.7.0 [M, contributor] | no fix exists; applicability to a 5090 with all experts resident [U]. Carry as an item for the prefill qualification (FEAT-003) |

Other post-0.7.0 commits that bear on our packs (all in a8c99e07, none in v0.7.0 [V]):
`8529ada9` (old-form packs: dequantize each dense projection once per chunk, a prefill speed fix for packs with no `dense_i8`), `4d4f67ac` (clearer refusal of an incomplete pack),
`7ab3c53f` (#1566: a 48/64-request burst crashed the engine, "zero-doorbell plan met an expert that is not in VRAM"), `1189d31a` (the single-card 16384-token chunk cap applies only when every expert sits in VRAM),
`8383c399` (hc read tiling, touches `hc_fp8_mix.cu` only). Open issues from the same period that are not fixed: #1575 (silent long-context loss, still open; maintainer comments at 08:28Z and 09:23Z attribute its Qwen4 case to #1540 and a one-needle case on two cards to the model); #1599 (same symptom, closed 13:01Z as a duplicate of #1540), #1638 (intermittent foreign-script tokens in generated text on two NVFP4 packs, v0.7.0 Windows, cause unknown, open) [U], #1646 (decode 18-20% slower at 26b8951a than 6f472f6f with experts in RAM on a laptop; maintainer attributes it to the drafter in the first-upload pack, open).

## 4. Does our pack exercise the overlap? (R0 and R0D)

### 4.1 Pack facts [V, read from the files' 64 KiB headers and `meta`]

- `work/packs/qwen4-radixark-nvfp4-text.basalt` (R0): `BASALTMF` version 2, 14 sections, 44,442,523,556 bytes: `tokenizer/{merges.txt,token_type.json,tokenizer.json,vocab.json}`, `dense`, `dense.index`, `experts`, `experts.layout`, `gguf`, `mtp/dense`, `mtp/dense.index`, `mtp/experts`, `hc8`, `meta`.
- `work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt` (R0D): the same plus a 790,326,352-byte `dflash2` section; 45,241,546,237 bytes, 15 sections.
- Neither has `dense_i8`, `hc_fp8`, `head_i8` or `mtp/draft_vocab`; `meta.vision` is null (`--no-vision`); `meta.mtp.draft_vocab` is false; no `tokenizer/chat_template.jinja` section. Both are the "old form" of the upstream docs.
- Converter provenance: `third_party/basalt-patched/tools/convert/convert.py` at base `53aa09a6` plus patch 0001, `--checkpoint work/models/radixark-nvfp4 --no-vision` (`work/packs/r0/*.provenance.json`) [V].

### 4.2 Hyper-connection scratch layout and MoE combine scratch: **exercised** [V, source]

`src/models/qwen4exp/load/qfn_run.cpp` (a8c99e07): `o.hc_bf16 = !hc_fp8 && !holds("hc_attn_down.weight")`, where `holds` tests the pack's `meta.dense_i8` tensor names. R0/R0D have neither `hc_fp8` nor `dense_i8`, so `hc_bf16 = true` and `native_dense = true`.
`hc_bf16` is the only switch that allocates the normed rows' BF16 image `xn16` and the gated rows (`hc_set_bytes`), which is the buffer 97c10413 moves. The `hc8` section (int8 copies, 377,236,736 B) feeds the decode read; the prompt path takes the BF16 matrices because `hc_fp8` is absent.
The upstream reproducers confirm the class of pack: RadixArk NVFP4 + DFlash 2 converted with 0.7.0's converter, and `MLXBits/Qwen4-35B-A3B-NVFP4-DFlash2-basalt`, both "old form" (`dense`, `hc8`, `gguf`, `experts`), fail on v0.7.0 and pass at `fb5945a3` and on main [M, contributors donnielrt, plz12345 in #1540]. R0D is the RadixArk-derived recipe.

### 4.3 Aliasing between intermediate buffers [V]

97c10413 adds a `layout_fits` check: spans written by the hc read (`grs`, `xn16`) must not overlap spans it reads (`w`, `slot_dev`, `Dm`, `shared`, `sg`). At the selected SHA that check is in the tree (`src/models/qwen4exp/prefill/layout.cpp`).
The condition for failure is `T` (chunk rows) large enough that the BF16 image `T x 8192 B` reaches `Dm`'s tail or the shared rows: "past the first few hundred rows of a chunk", one chunk lost its tail from about 2K tokens (1,965 ok, 2,222 bad) [M, commit message].

### 4.4 Native FP4 prefill interaction and chunk boundaries [V for mechanism, U for our numbers]

- The prompt's routed experts run as FP4 block-scaled products from 1,024 tokens (`FP4_MIN_TOKENS = 1024`, `prefill/layout.hpp:62`, same constant as our patch 0003's default). The scratch bug is in the hc read of the MoE half, independent of the expert kernel choice; 512-token chunks avoided it [M, commit message and #1540 workaround `--prefill 512/1024`].
- Chunk boundary: the 0.7.0 scheduler reads prompts in 2,048-token steps; #1540 comments report the cutoff at exactly one step (1,067-2,017 ok, 2,079+ bad) [M, contributor dayton4352].
- Our earlier qualification (R0 on `53aa09a6`/`bd262913`, e.g. the 1.31M-position memory model, 14,598 / 3,400-3,800 tok/s prefill, long-context needles) ran on engines that do not contain `8d0062af` (table, section 2), so it was not exposed to this bug. It also means that none of those measurements describes the 0.7.0 prefill path. Re-qualify: tail-instruction probe at 3K/8K/19K/41K tokens, needles at 128K-298K, with and without `--prefill 512` [H, test design for FEAT-003].

### 4.5 Batched versus single-sequence execution [V for what changed, U for effect on R0]

`40c4079b`, `8383c399` and `cde72c39`/`469f58d2` (verify windows of 2-8 rows) change batch-window kernels; they make a row's bits independent of window width for the int8-row path. #1493's maintainers say identity needs all experts resident. Our R0 target in production has all experts in VRAM (R0: 24.569 GiB GPU-resident per `docs/FOXFIRE_PACK_MATRIX.md`). Open question for GRIDLOCK: whether solo and batch windows agree on R0 at the selected SHA [U]; no engine was run.

### 4.6 Width-dependent projection rounding (40c4079) [V source, H effect]

`dense_tc()` takes the `dense_sk` path only when `type == kNativeI8Row` (`kernels/dense_tc.cu`, `dense_tc` and `dense_tc_pair`). Only packs with `dense_i8` have int8-row projections. R0/R0D read Q6_K/Q8_0 GGUF blocks, so the changed kernel is not on their projection path. The commit also removes `w8a8_quantize` calls in `record_gdn.cpp` for windows over 8 rows; those ran before the native projection. We therefore classify 40c4079 as **contained, probably not exercised** [H]: its absence from our pack's path is source-derived, not measured.

### 4.7 Pooled indexer layout (c4beef52) [V source]

Applies to every pack, since it is the KV/indexer allocation of QSA layers (`prefill/qsa.cpp`, `serve/qfn_slots.cpp`). It is a memory layout change with a reported bitwise parity claim. Whether R0 benefits is a capacity question for FEAT-003 (six 256K sessions).

## 5. Dependencies of the baseline that matter to us

- **DFlash 2 loading changed**: `--dflash2-weights` is gone; the pack's tensor `type` decides (BF16 / Q8_0 / NVFP4_PLANES) and an "old BF16 DFlash 2 section is still read as it is stored" (`docs/changelog/0.7.0.md`, Upgrading) [V]. R0D's section is BF16 safetensors, so the new engine runs the drafter in BF16, not rounded to NVFP4 as bd262913's default did [V, source]. See LOCAL_PATCH_COMPATIBILITY.md section 3.
- **`--batch`/`--slots`/`parallel` removed; `--max-running` caps slots** (up to 64) [V]. The production module and wrappers (`nix/module.nix`, `nix/wrappers.nix`) still need a flag audit before any non-compile use (FEAT-003).
- **NVFP4 KV has no batch kernels at the selected SHA**: `kv_has_batch_kernels` admits `int8`, `k8v5` and resident-less `fp16` only; nvfp4 slots "take turns" on solo windows [V, `src/models/qwen4exp/cli/kv_batch.hpp:10-12`; changelog "Upgrading"]. This is a source-derived candidate cause for the NVFP4 KV GRIDLOCK collapse, [H] until A3 measures it. The three PRs that add the kernels are open (UPSTREAM_DISCOVERY.md); their analysis belongs to FEAT-002.
- Python 3.12 minimum for `basalt serve` (#1259) [V].

## 6. Unresolved risks of the selected baseline

1. Not run on GPU. All claims about behavior with R0/R0D are source-derived [H].
2. Tip commit has 6 minutes of age and a pending Windows CI job at selection [V].
3. #1638 (foreign-script tokens) open on two NVFP4 packs; cause unknown; the only reports are on Windows 0.7.0 [U].
4. R0D's BF16 drafter will cost more than the new pack's rounded drafter (maintainer comment on #1646: "its drafter costs about twice what it used to" for the first-upload pack) [M, maintainer statement, unverified on our hardware].
5. Fixes in `main` after the tip may land while FEAT-002/003 run; do not move the baseline without re-running the ancestry table.
