"""tools/wildfire/run_checks.sh keeps every exit code: a failing stub command gives a nonzero exit."""
import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "wildfire" / "run_checks.sh"


def run(pytest_cmd, deploy_cmd):
    env = dict(os.environ, RUN_CHECKS_PYTEST_CMD=pytest_cmd, RUN_CHECKS_DEPLOY_CMD=deploy_cmd)
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)


def test_all_pass_exits_zero():
    r = run("true", "true")
    assert r.returncode == 0, r.stdout
    assert "exit=0" in r.stdout


def test_failing_pytest_stub_exits_nonzero():
    r = run("python3 -c 'import sys; sys.exit(1)'", "true")
    assert r.returncode == 1
    assert "pytest exit=1" in r.stdout


def test_failing_deploy_stub_exits_nonzero_and_pytest_still_runs():
    r = run("true", "exit 3")
    assert r.returncode == 3
    assert "pytest exit=0" in r.stdout and "deploy exit=3" in r.stdout


def test_first_nonzero_wins():
    r = run("exit 4", "exit 3")
    assert r.returncode == 4


def test_failing_stub_behind_a_pipe_is_not_masked():
    r = run("false | cat", "true")
    assert r.returncode != 0
