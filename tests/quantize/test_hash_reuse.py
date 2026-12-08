"""Reuse of verified immutable identities in the executor's freeze (host freeze profile): same digests as a full hash, never a stale one."""
import hashlib
import os
import pathlib
import sys
import time
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "phoenix"))
import cached_freeze as cf  # noqa: E402
from foxfire_quantize import executor as xe  # noqa: E402
@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for k in (cf.CACHE_ENV, cf.MAX_AGE_ENV, cf.VERIFY_ENV):
        monkeypatch.delenv(k, raising=False)
    cf.MEMO.clear()
    cf.LOADED.clear()
    for k in cf.STATS:
        cf.STATS[k] = 0
    orig = xe._sha256_file
    yield
    xe._sha256_file = orig
    cf.MEMO.clear()
    cf.LOADED.clear()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def test_second_hash_of_an_unchanged_file_is_reused_and_equals_the_full_hash(tmp_path):
    f = tmp_path / "pack.bin"
    f.write_bytes(os.urandom(3 << 20))
    assert cf.verified_sha256(f) == cf.full_sha256(f)
    assert cf.verified_sha256(f) == cf.full_sha256(f)
    assert cf.STATS["hashed_files"] == 1 and cf.STATS["reused_files"] == 1 and cf.STATS["reused_bytes"] == 3 << 20
def test_content_change_with_same_size_and_restored_mtime_is_rehashed(tmp_path):
    f = tmp_path / "w.bin"
    f.write_bytes(b"a" * 4096)
    st = f.stat()
    first = cf.verified_sha256(f)
    f.write_bytes(b"b" * 4096)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))       # mtime forged back: ctime and the sampled digest still differ
    assert cf.verified_sha256(f) == sha(b"b" * 4096) != first
    assert cf.STATS["reused_files"] == 0
def test_change_in_the_middle_of_a_large_file_that_keeps_mtime_is_caught_by_the_probe_or_ctime(tmp_path):
    f = tmp_path / "big.bin"
    data = bytearray(os.urandom(5 << 20))
    f.write_bytes(bytes(data))
    st = f.stat()
    cf.verified_sha256(f)
    data[len(data) // 2] ^= 1
    f.write_bytes(bytes(data))
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert cf.verified_sha256(f) == sha(bytes(data))
def test_entries_older_than_the_max_age_and_verify_full_force_a_full_hash(tmp_path, monkeypatch):
    f = tmp_path / "e.bin"
    f.write_bytes(b"x" * 100)
    cf.verified_sha256(f)
    monkeypatch.setenv(cf.MAX_AGE_ENV, "0")
    time.sleep(0.01)
    cf.verified_sha256(f)
    assert cf.STATS["hashed_files"] == 2 and cf.STATS["reused_files"] == 0
    monkeypatch.delenv(cf.MAX_AGE_ENV)
    monkeypatch.setenv(cf.VERIFY_ENV, "full")
    cf.verified_sha256(f)
    cf.verified_sha256(f)
    assert cf.STATS["reused_files"] == 0
def test_persistent_cache_is_reused_by_a_new_process_state_and_refused_when_group_writable(tmp_path, monkeypatch):
    f = tmp_path / "p.bin"
    f.write_bytes(os.urandom(1 << 20))
    cache = tmp_path / "cache.json"
    monkeypatch.setenv(cf.CACHE_ENV, str(cache))
    want = cf.verified_sha256(f)
    cf.save_disk()
    assert cache.is_file() and cache.stat().st_mode & 0o777 == 0o600
    cf.MEMO.clear()
    cf.LOADED.clear()
    cf.STATS["reused_files"] = 0
    assert cf.verified_sha256(f) == want and cf.STATS["reused_files"] == 1
    cache.chmod(0o660)
    cf.MEMO.clear()
    cf.LOADED.clear()
    assert cf.verified_sha256(f) == want and cf.STATS["reused_files"] == 1, "a group-writable cache is ignored"
def test_a_forged_cache_entry_for_a_changed_file_is_not_trusted(tmp_path, monkeypatch):
    f = tmp_path / "q.bin"
    f.write_bytes(b"one" * 1000)
    monkeypatch.setenv(cf.CACHE_ENV, str(tmp_path / "c.json"))
    cf.verified_sha256(f)
    cf.save_disk()
    f.write_bytes(b"two" * 1000)
    cf.MEMO.clear()
    cf.LOADED.clear()
    assert cf.verified_sha256(f) == sha(b"two" * 1000)
def test_freeze_hashes_a_repeated_executable_and_a_shared_input_once_and_the_plan_hash_is_unchanged(tmp_path, monkeypatch):
    pack = tmp_path / "pack.bin"
    pack.write_bytes(os.urandom(2 << 20))
    exe = tmp_path / "engine"
    exe.write_bytes(b"#!/bin/sh\n" + os.urandom(1 << 20))
    exe.chmod(0o755)
    cmds = [{"id": f"c{i}", "argv": [str(exe), "run"], "cwd": str(tmp_path), "outputs": [str(tmp_path / f"o{i}")], "timeout_s": 5} for i in range(6)]
    s = {"id": "e", "backend": "cpu", "authorization_step": "x", "commands": cmds, "inputs": [{"kind": "file", "path": str(pack)}], "budgets": {}}
    before = xe.freeze(s, root=tmp_path)                       # the executor's own full hashing (what the frozen plans were made with)
    cf.install(xe)
    a = xe.freeze(s, root=tmp_path)
    b = xe.freeze({**s, "id": "e"}, root=tmp_path)
    assert a.plan_sha256 == before.plan_sha256
    assert a.plan_sha256 == b.plan_sha256
    assert cf.STATS["hashed_files"] == 2, cf.STATS           # pack + engine, once each, for 2 freezes of 6 commands
    monkeypatch.setenv(cf.VERIFY_ENV, "full")
    assert xe.freeze(s, root=tmp_path).plan_sha256 == a.plan_sha256
