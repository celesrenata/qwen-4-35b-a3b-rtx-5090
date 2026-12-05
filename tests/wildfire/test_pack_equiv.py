"""pack_equiv on tiny synthetic BASALTMF packs (header and table are real-format; sections are a few bytes at 2 MiB alignment)."""
import hashlib
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import pack_equiv as pe  # noqa: E402

ALIGN = 2 << 20


def write_pack(path, sections, lie_about=None, version=2):
    entries, body, off = [], b"", pe.HEADER_BYTES
    for name, data in sections:
        off = (off + ALIGN - 1) // ALIGN * ALIGN
        body += b"\0" * (off - pe.HEADER_BYTES - len(body)) + data
        sha = hashlib.sha256(b"lie" if name == lie_about else data).digest()
        entries.append(pe.ENTRY.pack(name.encode(), off, len(data), sha, b""))
        off += len(data)
    head = pe.HEADER.pack(pe.MAGIC, version, len(entries), off, b"") + b"".join(entries)
    path.write_bytes(head + b"\0" * (pe.HEADER_BYTES - len(head)) + body)
    return path


SECS = [("dense", b"D" * 10), ("experts", b"E" * 100), ("experts.layout", b"L" * 7), ("mtp/experts", b"M" * 33)]


def test_equal_when_expert_sections_match_even_if_others_differ(tmp_path):
    a = write_pack(tmp_path / "a", SECS)
    b = write_pack(tmp_path / "b", [("dense", b"X" * 10)] + SECS[1:] + [("dflash2", b"F" * 5)])
    ok, rows = pe.compare(a, b, verify=True)
    assert ok and all(v == "equal" for _, v in rows)


def test_changed_scale_byte_is_detected(tmp_path):
    a = write_pack(tmp_path / "a", SECS)
    b = write_pack(tmp_path / "b", [SECS[0], ("experts", b"E" * 99 + b"F")] + SECS[2:])
    ok, rows = pe.compare(a, b)
    assert not ok and dict(rows)["experts"] == "differs-hash"


def test_size_difference_and_missing_section(tmp_path):
    a = write_pack(tmp_path / "a", SECS)
    b = write_pack(tmp_path / "b", [("experts", b"E" * 99), SECS[2]])
    ok, rows = pe.compare(a, b)
    d = dict(rows)
    assert not ok and d["experts"] == "differs-size" and d["mtp/experts"] == "missing-in-B"


def test_verify_catches_a_lying_table(tmp_path):
    a = write_pack(tmp_path / "a", SECS, lie_about="experts")
    b = write_pack(tmp_path / "b", SECS, lie_about="experts")
    assert pe.compare(a, b)[0]                     # table says equal
    ok, rows = pe.compare(a, b, verify=True)       # bytes say otherwise
    assert not ok and dict(rows)["experts"] == "stored-hash-mismatch"


def test_bad_magic_and_version_rejected(tmp_path):
    p = write_pack(tmp_path / "v", SECS, version=1)
    with pytest.raises(ValueError, match="version"):
        pe.read_table(p)
    q = tmp_path / "m"
    q.write_bytes(b"NOTAPACK" + b"\0" * 100)
    with pytest.raises(ValueError, match="magic"):
        pe.read_table(q)


def test_cli_exit_codes(tmp_path):
    a = write_pack(tmp_path / "a", SECS)
    b = write_pack(tmp_path / "b", [SECS[0], ("experts", b"Z")] + SECS[2:])
    assert pe.main(["compare", str(a), str(a)]) == 0
    assert pe.main(["compare", str(a), str(b)]) == 1
    assert pe.main(["table", str(a)]) == 0
