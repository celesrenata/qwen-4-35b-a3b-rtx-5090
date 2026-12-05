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
# ---- target-equiv (FEAT-003): B is A plus the dflash2 section and meta.dflash2
import json  # noqa: E402
META_A = {"gguf_kv": {"general.architecture": "qwen4exp"}, "sources": [{"path": "x"}], "conversions": []}
def meta_b(**over):
    m = dict(META_A, dflash2={"section": "dflash2"}, sources=META_A["sources"] + [{"path": "model.safetensors"}])
    m.update(over)
    return m
def meta_bytes(m):
    return json.dumps(m).encode()
BASE = [("dense", b"D" * 10), ("experts", b"E" * 100), ("experts.layout", b"L" * 7), ("mtp/experts", b"M" * 33)]
def pair(tmp_path, b_sections=None, b_meta=None, a_meta=META_A, a_sections=BASE):
    a = write_pack(tmp_path / "a", a_sections + [("meta", meta_bytes(a_meta))])
    bs = b_sections if b_sections is not None else BASE + [("dflash2", b"F" * 20)]
    b = write_pack(tmp_path / "b", bs + [("meta", meta_bytes(b_meta if b_meta is not None else meta_b()))])
    return a, b
def test_target_equiv_equal_plus_dflash2(tmp_path):
    a, b = pair(tmp_path)
    ok, rep = pe.target_equiv(a, b, verify=True)
    assert ok, rep
    assert rep["sections"]["dflash2"] == "added" and rep["meta"] == {"dflash2": "added-allowed", "sources": "extended-allowed"}
    assert all(v == "equal" for k, v in rep["sections"].items() if k != "dflash2")
    assert pe.main(["target-equiv", str(a), str(b), "--verify", "--json", str(tmp_path / "r.json")]) == 0
    assert json.loads((tmp_path / "r.json").read_text())["ok"] is True
def test_target_equiv_requantized_expert_section_fails(tmp_path):
    a, b = pair(tmp_path, b_sections=[BASE[0], ("experts", b"E" * 99 + b"Q")] + BASE[2:] + [("dflash2", b"F" * 20)])
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["sections"]["experts"] == "differs-hash"
    assert pe.main(["target-equiv", str(a), str(b)]) == 1
def test_target_equiv_changed_meta_fails(tmp_path):
    changed = meta_b(gguf_kv={"general.architecture": "qwen4exp", "qwen4exp.expert_count": 128})
    a, b = pair(tmp_path, b_meta=changed)
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["meta"]["gguf_kv"] == "changed"
def test_target_equiv_unexpected_meta_key_or_rewritten_sources_fail(tmp_path):
    a, b = pair(tmp_path, b_meta=meta_b(extra_key=1))
    assert not pe.target_equiv(a, b)[0]
    a, b = pair(tmp_path, b_meta=meta_b(sources=[{"path": "other"}]))
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["meta"]["sources"] == "changed"
def test_target_equiv_missing_sections(tmp_path):
    a, b = pair(tmp_path, b_sections=[BASE[0], BASE[1], BASE[2], ("dflash2", b"F")])        # mtp/experts gone from B
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["sections"]["mtp/experts"] == "missing-in-B"
    a, b = pair(tmp_path, b_sections=BASE)                                                  # dflash2 never added
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["sections"]["dflash2"] == "missing-in-B"
    a, b = pair(tmp_path, a_sections=BASE[:3] + [("other", b"o")])                          # section only in A / only in B
    ok, rep = pe.target_equiv(a, b)
    assert not ok and rep["sections"]["other"] == "missing-in-B" and rep["sections"]["mtp/experts"] == "missing-in-A"
def test_target_equiv_dflash2_already_in_a_and_lying_table(tmp_path):
    a, b = pair(tmp_path, a_sections=BASE + [("dflash2", b"F")])
    assert pe.target_equiv(a, b)[1]["sections"]["dflash2"] == "present-in-A"
    a = write_pack(tmp_path / "la", BASE + [("meta", meta_bytes(META_A))], lie_about="experts")
    b = write_pack(tmp_path / "lb", BASE + [("dflash2", b"F"), ("meta", meta_bytes(meta_b()))], lie_about="experts")
    assert pe.target_equiv(a, b)[0]
    ok, rep = pe.target_equiv(a, b, verify=True)
    assert not ok and rep["sections"]["experts"] == "stored-hash-mismatch"
def test_committed_dflash2_pack_record_and_real_pair():
    rec = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "dflash2-pack.json").read_text())
    assert rec["original_pack"]["unchanged"] and rec["original_pack"]["sha256_before"].startswith("6dd4272a")
    assert rec["target_equiv"]["ok"] and rec["dflash2_section"]["equals_checkpoint_sha256"]
    assert all(v["verdict"] == "equal" for k, v in rec["target_equiv"]["sections"].items() if k not in ("dflash2", "meta"))
    main_root = ROOT.parent.parent
    a = next((p for p in (ROOT, main_root) if (p / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt").is_file()), None)
    if a is None:
        pytest.skip("work/packs not present")
    pa = a / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"
    pb = a / "work" / "packs" / "qwen4-radixark-nvfp4-text-dflash2.basalt"
    if not pb.is_file():
        pytest.skip("dflash2 pack not built")
    ok, rep = pe.target_equiv(pa, pb)          # tables and meta only; --verify (whole-file reads) ran when the record was made
    assert ok, rep
    assert rep["sections"]["dflash2"] == "added" and rep["info"]["moved_sections"] == []
