import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "postint"))
import xident  # noqa: E402


def test_dry_run_prints_command_and_runs_nothing(tmp_path):
    env_file = tmp_path / "env.sh"
    env_file.write_text("EI=/e/int; PD2=/e/pd2; KVP=/p/pack; PY=py; PORT=18190; U=http://127.0.0.1:18190; T=/t; P2=/t/postint; MTPW=0\n")
    base = {"PATH": "/usr/bin:/bin", "POSTINT_ENV": str(env_file), "OUT": str(tmp_path / "o"), "DRY_RUN": "1"}
    r = subprocess.run(["bash", str(ROOT / "tools/postint/run_arm.sh"), "DF2B_off", "/e/pd2", "6", "8", "dflash2", "--exp df_batch_graph=0"], capture_output=True, text=True, env=base)
    assert r.returncode == 0, r.stderr
    assert "--agents 6 --seed 20260101 --warmup 30 --measure 240 --drain 30" in r.stdout
    assert "/e/pd2/bin/basalt serve /p/pack" in r.stdout and "--spec 8 " in r.stdout and "--drafter dflash2 --exp df_batch_graph=0" in r.stdout
    assert "CATEGORIES=iter,rows,graph,sync,kpath" in r.stdout and not (tmp_path / "o").exists()


def test_xident(tmp_path):
    for n, txt in (("a", "x"), ("b", "x"), ("c", "y")):
        (tmp_path / n).mkdir(); (tmp_path / n / "tf_p.tsv").write_text(txt)
    assert xident.compare(tmp_path / "a", tmp_path / "b")["identical"]
    assert xident.compare(tmp_path / "a", tmp_path / "c")["differ"] == ["tf_p.tsv"]
