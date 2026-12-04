"""Staging verifier: read-only, strict about mismatches, honest about identities that do not exist yet."""
import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "deploy"))
import foxfire_stage as fs  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def make(tmp_path, build=True):
    (tmp_path / "packs").mkdir()
    (tmp_path / "repo" / "results").mkdir(parents=True)
    out = tmp_path / "engine"
    (out / "bin").mkdir(parents=True)
    (out / "bin" / "basalt").write_bytes(b"binary")
    (tmp_path / "packs" / "p.basalt").write_bytes(b"pack-bytes")
    (tmp_path / "repo" / "results" / "prof").write_bytes(b"prof")
    (tmp_path / "repo" / "results" / "prompts").write_bytes(b"prompts")
    m = {"engine": {"out": str(out), "bin_sha256": sha(b"binary") if build else None, "closure_sha256": None},
         "pack": {"path": "packs/p.basalt", "bytes": 10, "sha256": sha(b"pack-bytes")},
         "profile": {"path": "repo/results/prof", "sha256": sha(b"prof")}, "prompts": {"path": "repo/results/prompts", "sha256": sha(b"prompts")}}
    return m


def status(rows, name):
    return next(s for n, s, *_ in rows if n == name)


def test_verify_accepts_matching_staging(tmp_path):
    ok, rows = fs.verify(make(tmp_path), tmp_path, require_build=False)
    assert ok and status(rows, "pack.sha256") == "match" and status(rows, "engine.bin_sha256") == "match"


def test_verify_reports_each_mismatch(tmp_path):
    m = make(tmp_path)
    (tmp_path / "packs" / "p.basalt").write_bytes(b"pack-bytez")
    (tmp_path / "engine" / "bin" / "basalt").write_bytes(b"other")
    ok, rows = fs.verify(m, tmp_path, require_build=False)
    assert not ok and status(rows, "pack.sha256") == "MISMATCH" and status(rows, "engine.bin_sha256") == "MISMATCH"


def test_missing_files_are_not_a_match(tmp_path):
    m = make(tmp_path)
    (tmp_path / "packs" / "p.basalt").unlink()
    ok, rows = fs.verify(m, tmp_path, require_build=False)
    assert not ok and status(rows, "pack.bytes") == "MISMATCH"


def test_unrecorded_build_identities_pass_only_without_require_build(tmp_path):
    m = make(tmp_path, build=False)
    ok, rows = fs.verify(m, tmp_path, require_build=False)
    assert ok and status(rows, "engine.bin_sha256") == "not-recorded"
    ok, _ = fs.verify(m, tmp_path, require_build=True)
    assert not ok


def test_verify_changes_nothing(tmp_path):
    m = make(tmp_path)
    before = sorted((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in tmp_path.rglob("*") if p.is_file())
    fs.verify(m, tmp_path, require_build=False)
    assert before == sorted((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in tmp_path.rglob("*") if p.is_file())


def test_closure_text_is_sorted_and_hashed():
    body, digest = fs.closure_text(["b 1 /nix/store/b", "a 2 /nix/store/a"])
    assert digest == sha(body.encode()) and body.endswith("\n")


@pytest.mark.parametrize("key", ["profile", "prompts"])
def test_committed_manifest_matches_the_repo_files(key):
    m = json.loads((ROOT / "results" / "firstlight" / "stage-manifest.json").read_text())
    f = ROOT / m[key]["path"].replace("repo/", "", 1)
    assert sha(f.read_bytes()) == m[key]["sha256"]
    assert m["pack"]["sha256"].startswith("6dd4272a")
    # build identities are recorded by `record-build` on the builder: both 64-hex, and the committed closure manifest is the one hashed
    import re
    assert all(re.fullmatch(r"[0-9a-f]{64}", m["engine"][k] or "") for k in ("bin_sha256", "closure_sha256"))
    assert sha((ROOT / "results" / "firstlight" / "closure-manifest.txt").read_bytes()) == m["engine"]["closure_sha256"]
