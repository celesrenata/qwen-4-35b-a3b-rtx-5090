"""PHOTON session scripts: the dry run prints the whole plan and touches no GPU, service or remote host."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SESSION = ROOT / "tools" / "photon" / "session.sh"


def dry(tmp_path, cap="2400"):
    cmds = tmp_path / "c.cmds"
    cmds.write_text("# comment\n$BENCH_DIR/photon_attn_bench --ctx 32768\n")
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/run/current-system/sw/bin", "TMPDIR": str(tmp_path), "RAW": str(tmp_path / "raw")}
    return subprocess.run(["bash", str(SESSION), "--dry-run", "t1", str(cmds), cap], capture_output=True, text=True, env=env)


def test_dry_run_plan(tmp_path):
    r = dry(tmp_path)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "foxfire-convergence2/exec/convergence-gpu-done.json" in out
    assert "/run/foxfire-gpu.lock" in out
    assert "d1d79869788401f4" in out and "reset-failed" in out and "575 W" in out
    assert "DRY: would take flock" in out
    assert re.search(r"DRY: .*stop inkling2-rtx", out) and "restore: start inkling2-rtx" in out
    assert "photon_attn_bench" in out


def test_session_cap_over_45_minutes_refused(tmp_path):
    assert dry(tmp_path, "2701").returncode == 2
