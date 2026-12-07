"""fixture_refs: discovery of missing gitignored data, hash pinning, tamper detection, and a materialization that
never writes into the repo or the source."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import fixture_refs as fr  # noqa: E402


@pytest.fixture
def trees(tmp_path):
    src, repo = tmp_path / "src", tmp_path / "repo"
    for rel, data in {"recon/raw/a.json": "A", "recon/raw/sub/b.txt": "B", "results/x/raw/log": "L",
                      "work/packs/p.basalt": "P", "work/upstream/basalt/src.c": "S", "recon/raw/ple_consts.json": "T", "other/file": "O"}.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(data)
    (repo / "recon/raw").mkdir(parents=True)
    (repo / "recon/raw/ple_consts.json").write_text("T")
    (repo / "tracked.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"], check=True)
    yield src, repo, tmp_path / "dest"
    for p in (tmp_path / "dest").rglob("*"):
        if p.is_dir() and not p.is_symlink():
            p.chmod(0o755)


def test_discovers_only_what_the_repo_lacks(trees):
    src, repo, _ = trees
    assert fr.discover(src, repo) == ["recon/raw/a.json", "recon/raw/sub", "results/x/raw", "work/packs/p.basalt", "work/upstream/basalt"]


def test_hashes_are_sha256_of_files_and_trees(trees):
    src, repo, _ = trees
    m = fr.build_manifest(src, repo)
    import hashlib
    assert m["entries"]["recon/raw/a.json"]["sha256"] == hashlib.sha256(b"A").hexdigest()
    assert m["entries"]["recon/raw/sub"]["kind"] == "dir" and m["entries"]["recon/raw/sub"]["files"] == 1
    assert fr.verify(m) == []


def test_verify_detects_a_changed_and_a_removed_fixture(trees):
    src, repo, _ = trees
    m = fr.build_manifest(src, repo)
    (src / "recon/raw/a.json").write_text("changed")
    (src / "work/packs/p.basalt").unlink()
    bad = fr.verify(m)
    assert any("a.json" in b and "differs" in b for b in bad) and any("p.basalt" in b and "missing" in b for b in bad)


def test_materialize_links_read_only_and_leaves_repo_and_source_untouched(trees):
    src, repo, dest = trees
    m = fr.build_manifest(src, repo)
    before = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if ".git" not in p.parts)
    env = fr.materialize(m, dest, repo=repo)
    link = dest / "links" / "results/x/raw"
    assert link.is_symlink() and link.resolve() == (src / "results/x/raw").resolve()
    assert (dest / "overlay/results/x/raw/log").read_text() == "L" and (dest / "overlay/tracked.py").is_file()
    assert subprocess.run(["git", "-C", str(dest / "overlay"), "log", "-1", "--format=%s"], capture_output=True, text=True).stdout.strip() == "c"
    assert not os.access(dest / "links", os.W_OK) or os.geteuid() == 0
    assert sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if ".git" not in p.parts) == before
    assert set(env) == {"PHOENIX_FIXTURE_LINKS", "PHOENIX_FIXTURE_OVERLAY"}


def test_materialize_refuses_tampered_source_and_protected_paths(trees):
    src, repo, dest = trees
    m = fr.build_manifest(src, repo)
    (src / "recon/raw/a.json").write_text("changed")
    with pytest.raises(SystemExit, match="not materializing"):
        fr.materialize(m, dest, repo=repo)
    with pytest.raises(SystemExit, match="protected"):
        fr.materialize(m, dest.parent / "flightcheck-wt" / "x", repo=repo)
    with pytest.raises(SystemExit, match="outside the repo"):
        fr.materialize(m, repo / "inside", repo=repo)


def test_cli_exit_codes(trees, tmp_path, capsys):
    src, repo, _ = trees
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(fr.build_manifest(src, repo)))
    assert fr.main(["verify", "--manifest", str(mf)]) == 0
    (src / "results/x/raw/log").write_text("zzz")
    assert fr.main(["verify", "--manifest", str(mf)]) == 5
