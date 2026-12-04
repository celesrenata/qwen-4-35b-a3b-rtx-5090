"""Deterministic Calibration_Set selection, packing and leak checks (Req 8.5, 11.3-11.6).

CPU-only, stdlib-only. Samples are pre-tokenized (`tokens`) so selection and packing
do not depend on a tokenizer at run time.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

REFERENCE_NUM_SAMPLES = 512
REFERENCE_SEQ_LEN = 2048


class CalibrationLeakError(RuntimeError):
    """Raised when candidates overlap the RATFIRE_Split or Held_Out_Set."""

    def __init__(self, overlaps: Mapping[str, Sequence[str]]):
        self.overlaps = {k: list(v) for k, v in overlaps.items()}
        detail = "; ".join(f"{k}: {', '.join(v)}" for k, v in self.overlaps.items() if v)
        super().__init__(f"Calibration candidates overlap held-out data ({detail})")


@dataclass(frozen=True)
class Sample:
    id: str
    tokens: tuple[int, ...]
    category: str = ""

    @property
    def content_hash(self) -> str:
        return hash_tokens(self.tokens)


@dataclass(frozen=True)
class CalibrationIdentity:
    content_hash: str
    sample_count: int
    token_count: int
    seed: int
    seq_len: int = REFERENCE_SEQ_LEN
    sample_ids: tuple[str, ...] = field(default=(), compare=True)

    def to_dict(self) -> dict:
        return {
            "content_hash": self.content_hash,
            "sample_count": self.sample_count,
            "token_count": self.token_count,
            "seed": self.seed,
            "seq_len": self.seq_len,
        }


def hash_tokens(tokens: Iterable[int]) -> str:
    return hashlib.sha256(json.dumps(list(tokens), separators=(",", ":")).encode()).hexdigest()


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_overlap(
    candidates: Sequence[Sample],
    ratfire_hashes: Iterable[str] = (),
    held_out_hashes: Iterable[str] = (),
) -> dict[str, list[str]]:
    """Return {split_name: sorted overlapping candidate ids} (hash comparison)."""
    rat, held = set(ratfire_hashes), set(held_out_hashes)
    return {
        "ratfire_split": sorted(s.id for s in candidates if s.content_hash in rat),
        "held_out_set": sorted(s.id for s in candidates if s.content_hash in held),
    }


def assert_no_overlap(
    candidates: Sequence[Sample],
    ratfire_hashes: Iterable[str] = (),
    held_out_hashes: Iterable[str] = (),
) -> None:
    """Abort with the overlapping ids if any candidate is in either held-out source (11.5, 11.6)."""
    overlaps = check_overlap(candidates, ratfire_hashes, held_out_hashes)
    if any(overlaps.values()):
        raise CalibrationLeakError(overlaps)


def select_samples(candidates: Sequence[Sample], count: int, seed: int) -> list[Sample]:
    """Deterministic selection independent of input order (8.5)."""
    ordered = sorted(candidates, key=lambda s: (s.id, s.content_hash))
    if len(ordered) < count:
        raise ValueError(f"need {count} samples, only {len(ordered)} candidates")
    return random.Random(seed).sample(ordered, count)


def pack_samples(samples: Sequence[Sample], num_sequences: int, seq_len: int) -> list[list[int]]:
    """Concatenate tokens in order and cut into `num_sequences` rows of `seq_len` (11.4)."""
    stream = [t for s in samples for t in s.tokens]
    need = num_sequences * seq_len
    if len(stream) < need:
        raise ValueError(f"need {need} tokens to pack, have {len(stream)}")
    return [stream[i * seq_len : (i + 1) * seq_len] for i in range(num_sequences)]


def build_calibration_set(
    candidates: Sequence[Sample],
    seed: int,
    num_sequences: int = REFERENCE_NUM_SAMPLES,
    seq_len: int = REFERENCE_SEQ_LEN,
    ratfire_hashes: Iterable[str] = (),
    held_out_hashes: Iterable[str] = (),
    num_source_samples: int | None = None,
) -> tuple[list[list[int]], CalibrationIdentity]:
    """Leak-check all candidates, select, pack, and record identity (11.3-11.6).

    Selection takes source samples in seeded order until the packed token budget is met
    (or exactly `num_source_samples` if given).
    """
    assert_no_overlap(candidates, ratfire_hashes, held_out_hashes)
    ordered = sorted(candidates, key=lambda s: (s.id, s.content_hash))
    random.Random(seed).shuffle(ordered)
    if num_source_samples is not None:
        chosen = ordered[:num_source_samples]
    else:
        chosen, total, need = [], 0, num_sequences * seq_len
        for s in ordered:
            if total >= need:
                break
            chosen.append(s)
            total += len(s.tokens)
    packed = pack_samples(chosen, num_sequences, seq_len)
    h = hashlib.sha256()
    for row in packed:
        h.update(json.dumps(row, separators=(",", ":")).encode())
    identity = CalibrationIdentity(
        content_hash=h.hexdigest(),
        sample_count=len(packed),
        token_count=sum(len(r) for r in packed),
        seed=seed,
        seq_len=seq_len,
        sample_ids=tuple(s.id for s in chosen),
    )
    return packed, identity
