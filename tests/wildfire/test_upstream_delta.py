"""pins/upstream.lock parsing, 40-hex validation and patch classification (fixtures, plus real git apply on tiny trees)."""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import upstream_delta as ud  # noqa: E402


def test_committed_lock_is_valid():
    rows = ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())
    assert ud.validate_lock(rows) == []
    assert rows["old_pin"] == (ROOT / "pins" / "basalt.lock").read_text().split("rev=")[1].split()[0]
    assert rows["commit_4dbca9ce"].startswith("4dbca9ce") and rows["pr1263_merge"].startswith("052c8070")


def test_short_or_missing_sha_rejected():
    rows = ud.parse_lock("repo=r\nbranch=b\nold_pin=abc\nhf_x=" + "a" * 39 + "\n")
    errs = ud.validate_lock(rows)
    assert any(e.startswith("old_pin") for e in errs) and any(e.startswith("hf_x") for e in errs)
    assert any(e.startswith("head") for e in errs)


def test_duplicate_key_rejected():
    with pytest.raises(ValueError):
        ud.parse_lock("a=1\na=2\n")


@pytest.mark.parametrize("fwd,rev,cls", [(True, False, "complements"), (False, True, "already-present"), (False, False, "conflicts")])
def test_classify_fixture(fwd, rev, cls):
    assert ud.classify_patch(fwd, rev) == cls


def test_classify_dir_on_scratch_trees(tmp_path):
    def tree(name, text):
        d = tmp_path / name
        d.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=d, check=True)
        (d / "f.txt").write_text(text)
        return d
    old, same, moved = tree("old", "a\nb\nc\n"), tree("same", "a\nb\nc\n"), tree("moved", "a\nX\nc\n")
    patches = tmp_path / "p"
    patches.mkdir()
    (patches / "0001-x.patch").write_text("--- a/f.txt\n+++ b/f.txt\n@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n")
    r_same = ud.classify_dir(patches, old, same)[0]
    r_moved = ud.classify_dir(patches, old, moved)[0]
    assert (r_same["applies_on_old"], r_same["class"]) == (True, "complements")
    assert r_moved["class"] == "conflicts"
