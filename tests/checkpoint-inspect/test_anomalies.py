"""Tests for foxfire_inspect.anomalies (Task 4.4; Req 5.1, 5.2, 5.3, 5.5). Synthetic records only."""
import random

from foxfire_inspect import anomalies as an
from foxfire_inspect.inspect import TensorRecord

GIB = 2 ** 30


def rec(name, dtype, nbytes, source=None, qf=None):
    return TensorRecord(
        name=name, shape=(1,), dtype=dtype, storage_bytes=nbytes, source_tensor=source, quant_format=qf,
        block_size=None, weight_scale=None, weight_scale_2=None, activation_scale=None, residency="gpu",
        engine_format=(qf or dtype).lower(), engine_supported=True, tied_to=None, sensitivity="assumed",
        verification="computed")


def kinds(flags):
    return sorted((f.kind, f.tensor) for f in flags)


# ---- Property 8: detectors fire exactly on their trigger condition (randomized, CPU-only)

def test_silent_expansion_fires_iff_strictly_wider_and_undocumented():
    dts = ["F8_E4M3", "BF16", "F32", "I8", "F16"]
    rng = random.Random(0)
    for _ in range(300):
        sd, cd = rng.choice(dts), rng.choice(dts)
        s, c = rec("w", sd, 10), rec("w", cd, 10)
        documented = {"w": "why"} if rng.random() < 0.3 else None
        flags = an.detect_silent_expansion([(s, c)], documented)
        wider = an._BITS[cd] > an._BITS[sd]
        assert bool(flags) == (wider and not documented)


def test_re_encoding_fires_iff_encoding_differs_with_byte_delta():
    assert an.detect_re_encoding([(rec("w", "BF16", 100), rec("w", "BF16", 100))]) == []
    f, = an.detect_re_encoding([(rec("w", "BF16", 100), rec("w", "U8", 40, qf="Q6_K"))])
    assert f.kind == "re_encoding" and f.byte_delta == -60


def test_duplicate_requires_multiple_encodings_and_ignores_scales():
    same = [rec("a", "BF16", 8), rec("a.copy", "BF16", 8, source="a")]
    assert an.detect_duplicate_packed_weight(same) == []
    scales = [rec("m.weight", "U8", 8, qf="nvfp4"), rec("m.weight_scale", "F8_E4M3", 1, source="m.weight")]
    assert an.detect_duplicate_packed_weight(scales) == []
    f, = an.detect_duplicate_packed_weight([rec("a", "BF16", 8), rec("a8", "I8", 5, source="a")])
    assert (f.tensor, f.source_tensor, f.byte_delta) == ("a8", "a", 5)


def test_flag_json_roundtrip():
    f = an.AnomalyFlag("re_encoding", "t", "s", -3, "n")
    assert an.AnomalyFlag.from_json(f.to_json()) == f


# ---- Regression fixtures: known findings from docs/TENSOR_INVENTORY.md (Req 5.5)

def _known():
    src = [
        rec("model.language_model.layers.0.linear_attn.in_proj_qkv.weight", "BF16", int(1.884 * GIB)),
        rec("model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight", "F8_E4M3",
            int(19.074 * GIB)),
        rec("model.language_model.layers.0.hc.weight", "BF16", int(0.639 * GIB)),
    ]
    cand = [
        rec(src[0].name, "U8", int(0.769 * GIB), qf="Q6_K"),
        rec(src[1].name, "U8", int(20.266 * GIB), qf="Q8_0"),
        rec(src[2].name, "BF16", int(0.640 * GIB)),
        rec("model.language_model.layers.0.hc.hc8", "I8", int(0.351 * GIB), source=src[2].name),
    ]
    return src, cand


def test_known_q6k_requantization_is_reencoding_with_savings():
    src, cand = _known()
    f, = [x for x in an.detect_re_encoding(an.pair_records(src, cand)) if x.tensor == src[0].name]
    assert f.byte_delta == int(0.769 * GIB) - int(1.884 * GIB) < 0


def test_known_ple_q8_0_is_larger_and_flagged_both_ways():
    src, cand = _known()
    flags = an.detect_anomalies(src, cand)
    ple = src[1].name
    delta = int(20.266 * GIB) - int(19.074 * GIB)
    assert ("re_encoding", ple) in kinds(flags) and ("silent_expansion", ple) in kinds(flags)
    assert all(f.byte_delta == delta for f in flags if f.tensor == ple and f.kind != "duplicate_packed_weight")
    # a documented reason suppresses only the silent_expansion flag
    flags = an.detect_anomalies(src, cand, documented={ple: "converter re-rounds FP8"})
    assert ("silent_expansion", ple) not in kinds(flags) and ("re_encoding", ple) in kinds(flags)


def test_known_hc8_int8_copy_is_duplicate_packed_weight():
    src, cand = _known()
    f, = an.detect_duplicate_packed_weight(cand)
    assert f.tensor.endswith("hc.hc8") and f.source_tensor == src[2].name and f.byte_delta == int(0.351 * GIB)


def test_all_known_findings_present():
    src, cand = _known()
    ks = {k for k, _ in kinds(an.detect_anomalies(src, cand))}
    assert ks == {"re_encoding", "silent_expansion", "duplicate_packed_weight"}
