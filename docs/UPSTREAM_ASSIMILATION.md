# Upstream assimilation (OVERDRIVE amendment 01)

Scope of this revision: FEAT-001 (pin, delta, correctness gate). Candidate engine, DFlash2 registration and HC analysis are later sections/features.
Evidence classes used below: **source-derived** (read from commits/diffs), **CPU-tested** (a test ran on a scratch extract), **GPU cell** (planned, not run).
Nothing here was run on a GPU. The R0 pack, the 13.3 control and the 13.5 candidate are untouched.

## 1. Pins (`pins/upstream.lock`)

| Row | SHA |
|---|---|
| our engine pin (unchanged, `pins/basalt.lock`) | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` |
| upstream `HEAD` (main, 2026-12-04 23:48 UTC) | `bd2629131020bb88677af5a065a3d0046126d9ba` |
| PR #1263 merge | `052c8070b06a70b4288e078ddf3a7dcefef3966b` (PR head `c658d57b3105b565ffa4828362d78f5da157254b`, an ancestor of the merge) |
| `4dbca9ce` | `4dbca9ceb6e9578f4a7b2d20bc2d9c5a25036694` (docs-only: "Qwen4-35B-A3B's speed with the fused hc read") |
| `8f2bb38` | `8f2bb38dd90a7b54abc652deaf2902bef7b7eac5` (hc8 read in two launches sized per token count) |
| `6fac3cc` | `6fac3ccdd1a358151f4d9a179124b62e4527cb15` (wide window's hc8 read in one launch pair) |
| `7896340` | `7896340aa5da08617007d084a39271390af7a5df` (convert: `--drafter` attaches a DFlash 2 drafter) |
| `b26f3a3` | `b26f3a34bf338c90c0c524edb4dd1913ee46ed45` (DFlash 2 block drafter, `--drafter dflash2`) |

HF revisions (model-info sha; no weights downloaded): `jesdga/Qwen4-35B-A3B-Basalt` `5ce31031…`, `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` `82f9c4ad…`,
`RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b21…`, `RadixArk/Qwen4-35B-A3B-NVFP4` `7d83fac3…` (the exact target revision, matches `pins/PINS.md`). Full 40-hex values are in the lock; `tools/wildfire/upstream_delta.py lock` validates them.
The branch identity for the candidate is `foxfire/upstream-assimilation` (recorded in the lock; the engine build is a later feature).

## 2. Delta `53aa09a6..bd262913`

178 commits in total (34 of them reach the PR #1263 merge). The 87 touching qwen4exp, spec or serve paths are listed in `docs/UPSTREAM_COMMITS_53aa09a6_bd262913.txt` (regenerate: `upstream_delta.py log <clone>`).
Groups relevant to FOXFIRE (source-derived from commit messages and diffs; nothing built):
- Qwen4-35B-A3B enablement: 2048-wide fused hc read (`14ce5c12`), GDN mid chain (`a9e55be2`), fused window path (`828a8296`), batch windows segmented recurrence (`f6f13abe`), hc8 wide-window tiling (`8f2bb38d`, `6fac3ccd`, `82e932df`).
- Speculation: DFlash 2 drafter (`b26f3a34`, default drafter on one card `08b705d5`), MTP draft-head 2-bit copy (`52355628`, `57b47a91`), window cost priors (`55e1c869`, `575c3c89`).
- Serve: Qwen4 dialect uses Qwen's own encoder (`e149df0c`), shared-system-prompt reuse (`c97d9d66`), GPU pool mode (`a1d3a8fa`).
- Correctness fixes: section 4.

Note: `08b705d5` makes DFlash 2 the **default** drafter upstream. Our decision stays MTP default (amendment 6); the engine candidate must pin the drafter selection explicitly.

## 3. Our patches against the pin (`git apply --check` in scratch `git archive` extracts, each initialised as its own git repo)

| Patch | on old `53aa09a6` | on pin `bd262913` | Class |
|---|---|---|---|
| 0001 F32 PLE scale (PR1257) | clean | fails (`tools/convert/model_sections.py:712`) | **superseded**: upstream converters carry F32 n-gram/PLE scales (`de4fbc0d`, `fe30bfa9`; `model_sections.py` now accepts "one BF16 or F32 value") |
| 0002 authoritative Qwen4 encoder | clean | fails (`serve/server.py:384`) | **superseded in intent, conflicts in text**: upstream `e149df0c` renders the Qwen4 dialect with Qwen's encoder (`serve/models/qwen4.py`, `serve/tests/test_qwen4_encoder.py`). Whether 0002's opt-in adapter adds value must be decided by running upstream's encoder tests against `encoding_qwen4.py` (not done) |
| 0003 opt-in native FP4 prefill | clean | clean | **complements** (new `fp4_policy.hpp`; upstream `3536659f` touches the same prefill area but not this file) |
| 0004 spectre counters | clean | clean | **complements** (`load/decode.cpp`; applies although upstream changed the file) |

All four stack in order on the pin only for 0003 and 0004; 0001/0002 need drop or rebase. Stacked-apply of the surviving set is checked when the candidate series is built (later feature).

## 4. Correctness gate (reported defects)

Method: search `53aa09a6..bd262913` by message and by diff for each claim, then test on CPU where the code is header-only. `4dbca9ce` is docs-only and contains no fix. Matrix command: `python3 tools/wildfire/upstream_gate.py matrix`.

| Id | Reported defect | Fixing commit(s) located | Status | Evidence |
|---|---|---|---|---|
| D1 | prefix/conversation-cache restore: stale solo checkpoint mounted onto trimmed KV | `51303567` | **verified-fixed** (API-level) | fixed `prompt_parts_test` fails to compile on the old pin (`merge_prefix_checkpoints` absent), passes on the fixed head. The test checks the merge rule, not a restore on a real KV. The `kv_valid_` guard is deepseek41-only |
| D2 | cache reuse: long shared system prompt not reused in new chats | `c97d9d66` | **verified-fixed** (API-level) | `root_boundary` signature differs on the old pin (compile error), fixed head passes. A reuse/latency defect |
| D4 | KV corruption on consecutive requests of differing length | none attributable; candidates `5fddcd97` (PLE window cleared in `zero_slot`), `b2381867` (M-RoPE range released on trim to 0), `ecbc548c` (prompt-split elastic KV copy), `1c15c2ce` (adaptive-copies worker race) | **gpu-cell** | no CPU reproduction; cells `seq-long-then-short`, `seq-short-then-long`, `six-sessions`, `cancel-slot-reuse` |
| D5 | incorrect windowed-attention causal masking | none found in the range by message or diff | **not-reproducible-cpu** | cannot be claimed fixed or absent; cells `long-retrieval`, `seq-long-then-short` against a per-token reference |
| D6 | fixed verify array overrun / more than 8 verify rows | related: `8f2bb38d`, `6fac3ccd`, `82e932df` (windows wider than one 8-token tile), `fafc1e01` (bf16 GEMV >8 rows), `9c51e137` (solo vs batch bits) | **gpu-cell** | the original overrun is not reproducible without the kernels; cells `verify-rows-gt8`, `spec-rejection`, `six-sessions` |
| D7 | cross-sequence / indexer contamination | `f16feaf7` (segment rotary positions of indexer appends, "Refs #1326"), `9c970028` (commit rotation by window offset), `22d2323f` (image offset applied once), `9c51e137` | **gpu-cell** | parity tests (`qsa_seg_parity`, `dec_commit_parity`) need a GPU; cells `six-sessions`, `verify-rows-gt8`, `long-retrieval` |

No defect other than D1/D2 is claimed verified. D1/D2 evidence is that a test written for the fix cannot build against the old pin; it is not a behavioural failure of the old code. `tests/upstream/test_gate.py` asserts this matrix when the clone exists (skipped with a reason otherwise).
Not pursued: `3536659f` (prefill `chunk_plan` tail bug, not on the owner's list); its test needs `split_hand_rows`, absent from the pin, so no old-vs-fixed result exists.
GPU qualification plan: `results/wildfire/upstream/gate-cells.json` (cells and order; correctness cells before concurrency cells). Not run. EOS handling and cache reuse have cells too.
The pin must not be promoted for serving until those cells pass.
