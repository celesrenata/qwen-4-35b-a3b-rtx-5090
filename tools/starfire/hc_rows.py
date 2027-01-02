#!/usr/bin/env python3
"""STARFIRE B10: duplicate BF16 hyper-connection rows, CPU identity predicate and the byte accounting of dropping them.

EVIDENCE CLASS: DERIVED FROM RECORDED SECTION SIZES AND A BYTE-COMPARISON RULE, NOT MEASURED ON AN ENGINE. No pack was read here and no
engine was built. The figures are the repository's own recorded sizes (docs/NATIVE_ARTIFACT_INSPECTION.md, docs/phoenix/MODEL_PACK_COMPARISON.md)
put through the arithmetic below. Nothing here may be cited as a measurement, and nothing here changes a pack.

The candidate (B10), stated as the repository states it:
  R0/R0D carry the hyper-connection matrices twice. The BF16 originals are in the `dense` pool and, by the container format's design, the same
  649 BF16/F32/F16 tensors are ALSO byte-identical copies in the `gguf` section (docs/NATIVE_ARTIFACT_INSPECTION.md "Duplicate packed
  representations": "the 649 BF16, F32 and F16 ones are also in the `dense` pool (809,652,736 B), byte-identical copies, by the format's design").
  `hc8` is a third, derived INT8 copy of the same matrices (377,236,736 B). R0/R0D take the BF16 path on the prompt side
  (`o.hc_bf16 = !hc_fp8 && !holds("hc_attn_down.weight")`, and neither `hc_fp8` nor `dense_i8` is in those packs), so the duplicate is on the
  path that runs, not merely on disk. Whether the engine keeps both copies resident in VRAM is recorded as [U] in
  docs/NATIVE_ARTIFACT_INSPECTION.md ("a question for the first load"); that question is what this candidate's first step answers.

  Precedent for the disposition, in the repository:
    - the upstream converter already has the pass that drops the duplicate (`--one-copy`), and the new-form packs use it: R0 is 44.44 GB and
      R0D 45.24 GB against 34.38 GB for the two upstream packs, "the difference is the PLE table form and the dropped duplicate copies"
      (docs/phoenix/MODEL_PACK_COMPARISON.md item 5, [C]);
    - the maintainer declined a duplicate representation when it was proposed for the draft head rows (docs/nightwatch/PI_I8HEAD_EXACT_PATH.md:
      `338025d` scores over the existing int8 head rows "with no second copy of the rows", and #1961's 2-bit copy was refused);
    - R0 and R0D are nevertheless the qualified reference packs and are to be kept unchanged (docs/phoenix/MODEL_PACK_COMPARISON.md item 1).
      So B10 is an ACCOUNTING and a PREDICATE candidate, not a pack rewrite: it says what would be dropped, proves the drop is identity-preserving
      for the tensors it touches, and leaves the decision to a separately authorized pack build.

What this file is:
  1. `bf16_rows_equal`: the identity predicate. Two BF16 matrices are the same row image if and only if their uint16 bit patterns are equal
     element for element (BF16 has no canonical NaN or signed-zero distinction that matters here: the comparison is on the bits, and a
     differing bit pattern is reported, not rounded away). This is the check a `--one-copy`-style drop must pass per tensor.
  2. `duplicate_bytes`: the byte accounting, from the recorded section sizes only.
  3. `hc_bf16_image_bytes`: the size of the normed-rows BF16 image `xn16` that the BF16 path allocates (T x 8192 B), so the scratch cost of
     keeping the path is countable next to B07's accounting.
"""
from __future__ import annotations

import numpy as np

MIB = 1024 * 1024

# --- recorded sizes, each with its source. None of these was measured here. ---
DENSE_POOL_BYTES = 809_652_736          # docs/NATIVE_ARTIFACT_INSPECTION.md: the `dense` pool, byte-identical to the gguf copies
HC8_BYTES = 377_236_736                 # docs/NATIVE_ARTIFACT_INSPECTION.md: `hc8`, the derived INT8 copies (250 entries, 0.351 GiB)
DENSE_AND_HC8_BYTES = DENSE_POOL_BYTES + HC8_BYTES
HC8_ENTRIES = 250                       # 40 layers x 6 + the output head's 2 + the drafter's 8 (docs/NATIVE_ARTIFACT_INSPECTION.md)
HC8_SECTION_BYTES_PER_ENTRY = HC8_BYTES // HC8_ENTRIES

HC_DIM = 8192                           # hc x n = 4 x 2048 (docs/HC_FIRE_ANALYSIS.md section 2)
HC_COUNT = 4                            # streams per token
BF16_BYTES = 2
# The normed rows' BF16 image is recorded as `xn16`, T x 8192 B (docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md 4.2 and 4.3, and the 97c10413
# row of its 4.3 table), so 8192 B per chunk row. That figure is quoted from the source, not derived from HC_DIM * BF16_BYTES (which would
# give 16384): one BF16 byte per hc_dim value, as the source states it. If a GPU run ever measures the allocation as T x 16384 B, then this
# constant and scratch_accounting.HC_BF16_ROW_BYTES are wrong together and must be corrected together; the two are asserted equal in
# tests/starfire/test_starfire_b10_hc_rows.py so they cannot drift apart unnoticed.
HC_BF16_ROW_BYTES = 8192
HC_BF16_ROW_BYTES_IF_TWO_BYTES_PER_VALUE = HC_DIM * BF16_BYTES      # 16384, what HC_DIM * 2 would give; NOT the recorded figure


def to_bf16_bits(x):
    """float32/float64 -> the uint16 bit pattern of the value truncated to BF16 (the top 16 bits of the float32).

    A caller holding the pack's tensors as floats needs this; the predicate itself compares bit patterns, so the conversion has to be the
    truncation the container format uses, not a value cast. uint16 input passes through unchanged, so both forms can be compared.
    Truncation is what the format stores, so it is what the check must reproduce: rounding instead would call two different stored bytes
    "equal".
    """
    x = np.asarray(x)
    if x.dtype == np.uint16:
        return x
    f = np.ascontiguousarray(x.astype(np.float32))
    return (f.view(np.uint32) >> np.uint32(16)).astype(np.uint16)


def bf16_rows_equal(a, b) -> tuple[bool, dict]:
    """(identical, detail) for two BF16 matrices of the same shape, given as uint16 bit patterns or as floats.

    Comparison is on the stored bits: a BF16 value and its bit pattern are the same thing, so "equal" means the drop would preserve the
    tensor exactly. A shape mismatch is reported as not identical rather than raised, because the caller is a screen over many tensors and
    one mismatch must not stop the sweep. NaN payloads are compared as bits too (the point of the check is byte identity, not value
    equality), and a signed zero against a positive zero is likewise reported as a bit difference, not rounded away.
    """
    a = to_bf16_bits(a)
    b = to_bf16_bits(b)
    if a.shape != b.shape:
        return False, {"identical": False, "reason": "shape", "shape_a": list(a.shape), "shape_b": list(b.shape), "elements": 0}
    same = bool(np.array_equal(a, b))
    n = int(a.size)
    diff = int(np.count_nonzero(a != b)) if not same else 0
    return same, {"identical": same, "reason": "" if same else "bits", "shape": list(a.shape), "elements": n, "differing_elements": diff}


def duplicate_bytes(dense_pool_bytes: int = DENSE_POOL_BYTES, hc8_bytes: int = HC8_BYTES) -> dict:
    """The accounting of the duplicate, from the recorded sizes. `dropped` is what a `--one-copy`-style pass would remove."""
    return {
        "dense_pool_bytes": int(dense_pool_bytes),
        "hc8_bytes": int(hc8_bytes),
        "hc8_entries": HC8_ENTRIES,
        "hc8_bytes_per_entry": int(HC8_SECTION_BYTES_PER_ENTRY),
        "dense_plus_hc8_mib": round((dense_pool_bytes + hc8_bytes) / MIB, 1),
        "hc8_mib": round(hc8_bytes / MIB, 1),
        "dense_pool_mib": round(dense_pool_bytes / MIB, 1),
        "note": "the hc8 INT8 copy is NOT a duplicate to drop: it is the derived copy the decode read uses. Only the BF16/`gguf` pair is.",
        "measured": None,
        "measured_scope_placeholder": "NOT MEASURED: whether the engine keeps both copies resident in VRAM is [U] in "
                                      "docs/NATIVE_ARTIFACT_INSPECTION.md and is answered by the first load of an authorized GPU run.",
    }


def hc_bf16_image_bytes(chunk_rows: int) -> int:
    """The normed rows' BF16 image the BF16 hc path allocates: T x 8192 B (the buffer `97c10413` moves, see B07)."""
    if chunk_rows < 0:
        raise ValueError("chunk rows must not be negative")
    return chunk_rows * HC_BF16_ROW_BYTES


def eligibility(hc_fp8: bool, dense_i8: bool) -> dict:
    """Which hyper-connection path a pack takes, from the engine's own switch, so the candidate's scope is stated not assumed.

    `o.hc_bf16 = !hc_fp8 && !holds("hc_attn_down.weight")` (src/models/qwen4exp/load/qfn_run.cpp at a8c99e07, quoted in
    docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md 4.2), where `holds` tests the pack's `meta.dense_i8` tensor names: a pack that stores the
    hyper-connection matrices as int8 rows (`dense_i8` naming `hc_attn_down.weight`) does not hold them as BF16. R0/R0D have neither
    `hc_fp8` nor `dense_i8`, so `holds` is false and hc_bf16 is true: the BF16 matrices are what the prompt path reads.
    """
    hc_bf16 = (not hc_fp8) and (not dense_i8)
    return {
        "hc_fp8": bool(hc_fp8),
        "dense_i8": bool(dense_i8),
        "holds_dense_i8_hc_rows": bool(dense_i8),
        "hc_bf16": hc_bf16,
        "prompt_path_reads_bf16_matrices": hc_bf16,
        # the duplicate (a BF16 copy beside its own gguf copy) is only read when the BF16 path is the one that runs
        "duplicate_is_on_the_running_path": hc_bf16,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(duplicate_bytes(), indent=1))
    print(json.dumps(eligibility(hc_fp8=False, dense_i8=False), indent=1))     # R0/R0D
    print(json.dumps(eligibility(hc_fp8=True, dense_i8=True), indent=1))       # the upstream new-form packs
    for t in (2048, 15872):
        print(f"xn16 at T = {t}: {hc_bf16_image_bytes(t) / MIB:.1f} MiB")
