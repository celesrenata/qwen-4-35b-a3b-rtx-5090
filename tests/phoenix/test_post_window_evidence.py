import json
import os
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import post_window_evidence as pw  # noqa: E402
def test_refuses_while_the_window_lock_exists_and_never_writes(tmp_path, capsys):
    run, lock = tmp_path / "run", tmp_path / "lock"
    run.mkdir(); (run / "a").write_text("x"); lock.write_text("")
    assert pw.main([str(run), "--lock", str(lock), "--require-active", ""]) == 3
    assert not (tmp_path / "run.evidence-sha256.json").exists() and "REFUSED" in capsys.readouterr().err
def test_hashes_everything_then_reuses_unchanged_files_and_rehashes_changed_ones(tmp_path):
    run = tmp_path / "run"; (run / "d").mkdir(parents=True)
    (run / "a.txt").write_text("alpha"); (run / "d" / "b.txt").write_text("beta")
    args = [str(run), "--lock", str(tmp_path / "none"), "--require-active", ""]
    assert pw.main(args) == 0
    out = tmp_path / "run.evidence-sha256.json"
    m = json.loads(out.read_text())
    assert m["hashed"] == 2 and m["reused"] == 0 and {r["path"] for r in m["files"]} == {"a.txt", "d/b.txt"}
    assert next(r for r in m["files"] if r["path"] == "a.txt")["sha256"] == pw.sha256_file(run / "a.txt")
    assert pw.main(args) == 0 and json.loads(out.read_text())["reused"] == 2
    (run / "a.txt").write_text("alpha2")
    assert pw.main(args) == 0
    m = json.loads(out.read_text())
    assert m["hashed"] == 1 and m["reused"] == 1 and next(r for r in m["files"] if r["path"] == "a.txt")["sha256"] == pw.sha256_file(run / "a.txt")
def test_analysis_command_runs_after_the_manifest_and_its_exit_code_is_returned(tmp_path):
    run = tmp_path / "run"; run.mkdir(); (run / "a").write_text("x")
    base = [str(run), "--lock", str(tmp_path / "none"), "--require-active", ""]
    assert pw.main(base + ["--", sys.executable, "-c", "import sys; sys.exit(7)"]) == 7
    assert (tmp_path / "run.evidence-sha256.json").exists()
