# STARFIRE candidates (B01, B07, B10, B11) — candidate specifications, NOT an applicable patch series

**Read this first.** The four files in this directory are **reviewable candidate specifications**. They are not `git format-patch` output,
they are not applicable with `git am` or `patch -p1`, and there is deliberately **no `series` file** here. `flake.nix` applies patches by
reading a `series` file (`seriesLines` / `patchFiles`, flake.nix:18-21); adding one for this directory would put four unverifiable hunks
into a build. Nothing here is built, nothing here is applied, and nothing here was measured on a GPU.

## Why they are specifications and not diffs

This worktree carries **no engine source tree**: there is no `src/` and no `third_party/` (`git ls-files | grep -c '^src/'` is 0). A patch
hunk cannot be written against context that is not present, and a hunk written from memory would be indistinguishable from a real one.
So each file states, in the repository's own style:

1. what changes, and the files it would touch (so a reviewer can check it against a tree we do have);
2. the toggle, and that the **default path is unchanged**;
3. provenance — upstream SHAs where an upstream commit is the provenance, and an explicit statement where it is not;
4. `[MEASURED-SCOPE: NOT MEASURED — PENDING GPU AUTHORIZATION]`, with the list of what that blocks.

Every candidate is **independently revertible**: dropping the one file reverts the candidate, and with its toggle unset the engine
behaves as the baseline does.

## The four candidates

| file | id | what it is | toggle (default off) | provenance | CPU reference + tests |
|---|---|---|---|---|---|
| `0001-…-STARFIRE-B01-i8g8-indexer-key-format.patch` | B01 | `--indexer-repr i8g8`: INT8 pooled indexer keys, 16 values per scale group, 160 B/row, 410.0 B/cell | `--indexer-repr i8g8` (default `fp32`, no flag) | source-derived: `patches/crown/indexer/0001-…` (`QsaKeyFmt`, `kQsaKeyFmtCount = 10`), `0002`, `0003`; CR-03's rule and its rejection | `tools/starfire/indexer_i8g8.py`, `tests/starfire/test_starfire_b01_i8g8.py` |
| `0002-…-STARFIRE-B07-hc-scratch-span-accounting.patch` | B07 | the hc read's scratch span table + `layout_fits`; accounting only, no reuse, no resize | `BASALT_QWEN4_HC_SCRATCH_AUDIT=1` / `--exp hc_scratch_report=1` | upstream `8d0062afc7883f036431dde53345302e82b637c0` (introduced the overlap), `97c10413a41a014a9163adab86623cc8c01d2a07` (the #1540 fix, adds `layout_fits`) | `tools/starfire/scratch_accounting.py`, `tests/starfire/test_starfire_b07_scratch.py` |
| `0003-…-STARFIRE-B10-duplicate-bf16-hc-row-elimination.patch` | B10 | the duplicate BF16 hyper-connection rows: identity predicate + byte accounting. Not a pack rewrite | `--one-copy` (converter) + `--exp hc_dup_report=1` | pack-format-derived (`docs/NATIVE_ARTIFACT_INSPECTION.md`), **not pinned to an engine commit — see below**; precedent `7b2ec4e7`, `ffd9e71d`, `5abfeee7`; engine switch at `a8c99e07…` | `tools/starfire/hc_rows.py`, `tests/starfire/test_starfire_b10_hc_rows.py` (12 tests) |
| `0004-…-STARFIRE-B11-lazy-gdn-commit-toggle.patch` | B11 | the #2232 lazy GDN commit fork moved after the routed experts, gated by our own flag | `BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS` unset or `=0` (default = today's order), `=1` adopts #2232's order. ONE name now: the applicable patches in [`engine/`](engine/0003-qwen4exp-STARFIRE-B11-lazy-gdn-commit-ordering-toggle.patch) and [`engine-split/`](engine-split/0003-qwen4exp-STARFIRE-B11-lazy-gdn-commit-ordering-toggle.patch) read exactly this `std::getenv`, and the `0004` specification names the same one. The earlier `--exp gdn_lazy_fork_after_experts` spelling — which no engine byte read — is retired in the `0004` file and in the manifest's `toggle` field. | upstream PR #2232 `71995133d91a2f2a571c1702c711e4aece8cfb85`; local copy `patches/crown/up2232-gdn-fork/0001-…` at `001283827c93c20ede9a88de7acdd6c680c5007b`; off-gate precedent `554ddcc8` (#1339) | `tools/starfire/gdn_commit.py`, `tests/starfire/test_starfire_b11_gdn_commit.py` (23 tests) |

## B10's provenance, and why it is not a single SHA

B01, B07 and B11 each have an upstream commit that is the provenance of the change, and each names it. **B10 does not**, and that is a
finding rather than an omission:

- The duplicate is a property of the **container format and the pack's section table**, read from the files' 64 KiB headers and `meta`
  (`docs/NATIVE_ARTIFACT_INSPECTION.md`): the 649 BF16/F32/F16 tensors are in the `dense` pool (809,652,736 B) *and* byte-identical in the
  `gguf` section, "by the format's design". No engine commit creates or removes it.
- The two upstream commits that were weighed and rejected as its provenance are `8383c399e7636c4691fd671799e72d4b31030602` (hc read
  tiling) and `40c4079b624c0bd80b9720c12a71e63d21abddf6` (int8-row verify projections). `docs/phoenix/UPSTREAM_DISCOVERY.md` D-04 states
  plainly that they "act on int8-row and FP8-hc paths our packs do not have. In our pin: no."
- The converter commits `7b2ec4e7`, `ffd9e71d`, `5abfeee7` (kaushikvira) are recorded in `docs/phoenix/MODEL_PACK_COMPARISON.md` item 4 as
  the `--one-copy` precedent. They are precedent for the **disposition**, not the origin of the duplicate in R0/R0D, and the patch file
  says so rather than citing them as the source.

Pinning one engine commit here would have been a fabricated provenance. The honest statement is the one in the patch file.

## What is blocked, and on what

Every candidate carries `[MEASURED-SCOPE: NOT MEASURED — PENDING GPU AUTHORIZATION]`. The machine-readable list is
`results/starfire/manifests/starfire-patches.sha256.json`, key `blocked_pending_gpu_authorization`. In short, what no CPU work can answer:

- **B01** — selection exactness of `i8g8` against real activations (CR-03's Stage 0 / Stage 1 harnesses, not synthetic keys); kernel time
  of the 8-group encode/decode; the memory effect of the extra 16 B/row. CR-03's recorded result is that *nothing* screened clears its
  pre-declared rule, so the prior expectation is that this arm does not either — a prior, recorded as such, not a measurement.
- **B07** — real peak and lifetime of each span on an R0/R0D run; whether `layout_fits` on the carve's own spans passes at every chunk
  size we serve. There is no reclaim claim: the only figure computed is R1's upper bound (294.0 MiB), and R1 is rejected.
- **B10** — whether the engine keeps both copies of the duplicated float tensors resident in VRAM, recorded `[U]` in
  `docs/NATIVE_ARTIFACT_INSPECTION.md` as "a question for the first load". Until it is answered the byte figures are **disk** figures and
  must not be quoted as VRAM savings.
- **B11** — kernel durations under both orders, decode throughput at a sample size that can resolve it (CR04 found the claimed ~9.5%
  invisible against a 1.5 tok/s spread), bit-exactness of the two orders, and the verifier-window shapes.
  The two static defects that made the gate unreachable (B11-1, dead gate) and misnamed (B11-2, `GND`) are
  **repaired** in both applicable `0003` patches — see [`engine-split/README.md`](engine-split/README.md) —
  so the measurement is now meaningful rather than moot. Still unmeasured: the repaired bytes have never
  been compiled, because this worktree has no engine tree (`work/starfire/basalt` is absent).

## Running the CPU references

```sh
nix build --print-build-logs --out-link ./result-sf '.#foxfire-python'
./result-sf/bin/python -m pytest tests/starfire/ -q          # 105 tests, no GPU, ~4 s
./result-sf/bin/python -m pytest tests/starfire/ -q \
    --ignore=tests/starfire/test_starfire_adaptive_drafting.py \
    --ignore=tests/starfire/test_starfire_b01_qsa_selector.py   # 205 tests, no GPU
./result-sf/bin/python tools/starfire/indexer_i8g8.py report          # class: synthetic
./result-sf/bin/python tools/starfire/scratch_accounting.py           # class: derived-not-measured
./result-sf/bin/python tools/starfire/hc_rows.py                      # recorded sizes, [U] stated
./result-sf/bin/python tools/starfire/gdn_commit.py 40                # class: model-not-measurement
```

Each reference refuses to present itself as a measurement: the first is class `synthetic`, the second `derived-not-measured`, the third
states its `[U]`, the fourth `model-not-measurement`. The tests assert those labels, so a later edit cannot quietly promote one.

The manifest can be checked against the files it names, so it cannot drift from them:

```sh
./result-sf/bin/python tools/starfire/manifest_check.py   # exit 0 = the manifest agrees with the files on disk
```

It verifies every `patch_sha256`, `cpu_reference_sha256` and `cpu_tests_sha256` against the file's bytes, every `cpu_test_count`
against the `def test_` count in that file, the presence of the candidate-specification status line, the default-off statement, the
revert line and the `[MEASURED-SCOPE: …]` placeholder in each of the four patch files, that every candidate appears in
`blocked_pending_gpu_authorization`, that the per-file test counts sum to 57, and — since the round-2 audit — every entry of
[`engine/manifest.json`](engine/manifest.json) (sha256 and bytes) against the engine patch files on disk, so the engine 0003's
repaired hash is tool-verified rather than only receipt-asserted. `engine-split/` remains outside the tool by design: its hashes
live in [`results/starfire/candidates/round2-split.json`](../results/starfire/candidates/round2-split.json) and
[`work/b11-fix/hashes.json`](../work/b11-fix/hashes.json).

Two tests are excluded from the 205 above and are not candidate tests: `test_starfire_adaptive_drafting.py`
raises `FileNotFoundError: work/starfire/basalt/adaptive_drafting_policy.py` because the engine tree is not
in this worktree, and `test_starfire_b01_qsa_selector.py` needs the same tree. Neither is a B01/B07/B10/B11
test; 57 of the 205 are the four candidate specifications (B01 12, B07 10, B10 12, B11 23).

## Also in this directory: `adaptive-drafting-policy.md`

`adaptive-drafting-policy.md` is the integration contract for the STARFIRE adaptive speculative drafting
policy controller (`work/starfire/basalt/adaptive_drafting_policy.py`, tracked via a force-add over the
`work/` ignore rule). It is not a candidate specification for this patch series: it documents the `DraftSession`
engine-facing surface, the default-off behaviour, the reset hooks, and what the engine must supply on the
on-device verification path — and records that ASCEND04 stage-3 (per-session drafter selection, mixed-shape
batching, loader `--drafter both`) is not implemented and is blocked. It is not covered by
`manifest_check.py` (the four candidates and their manifest entries are unchanged).
