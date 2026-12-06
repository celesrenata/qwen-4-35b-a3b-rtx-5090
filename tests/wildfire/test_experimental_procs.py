"""Experimental-process detection by identity (tools/deploy/foxfire_experimental_procs.py, used by foxfire-restoration-verify.sh).
Fixtures are fake /proc trees. Regression: Campaign H's RESTORE_FAILED verdict was a false positive on the operator's polling ssh shell, whose command line
contained `foxfire-fl`. The original verdict file is preserved and only read here."""
import hashlib
import os
import pathlib
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN = ROOT / "tools/deploy/foxfire_experimental_procs.py"
VERIFY = ROOT / "tools/deploy/foxfire-restoration-verify.sh"
sys.path.insert(0, str(ROOT / "tools/deploy"))
import foxfire_experimental_procs as ep  # noqa: E402
VERDICT = ROOT / "results/campaign-h-ch-w1-r1/raw/stage/ch-verdict-w1.json"
H_SHELL_PID = 3625675
H_SHELL_CMD = ('bash -c sleep 1500; systemctl is-active foxfire-fl.service inkling2-rtx.service; journalctl -u foxfire-fl.service --since "01:29" --no-pager '
               '| grep -iE "plan|step|admit|defer|fail|gate|h-0" | tail -25 | cut -c1-250')
SSH_SCOPE = "0::/user.slice/user-1000.slice/session-12.scope\n"
def proc(root, pid, argv, ppid=1, cgroup="0::/system.slice/other.service\n", exe=""):
    d = root / str(pid)
    d.mkdir(parents=True)
    (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")
    (d / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n")
    (d / "cgroup").write_text(cgroup)
    if exe:
        os.symlink(exe, d / "exe")
def base(root):
    proc(root, 10, ["/nix/store/p-basalt-inkling2/bin/basalt", "serve"], cgroup="0::/system.slice/inkling2-rtx.service\n", exe="/nix/store/p-basalt-inkling2/bin/basalt")
    proc(root, 20, ["sshd: celes@pts/0"], cgroup=SSH_SCOPE, exe="/usr/sbin/sshd")
    proc(root, 30, ["-bash"], ppid=20, cgroup=SSH_SCOPE, exe="/bin/bash")
    proc(root, 40, ["python3", "verify.py"], cgroup="0::/system.slice/other.service\n", exe="/usr/bin/python3")   # the verifier itself
    return root
def found(root, self_pid=40):
    return {pid: why for pid, why, _ in ep.scan(str(root), self_pid)}
def test_campaign_h_monitoring_shell_with_foxfire_fl_in_its_cmdline_is_not_experimental(tmp_path):
    base(tmp_path)
    proc(tmp_path, H_SHELL_PID, ["bash", "-c", H_SHELL_CMD[len("bash -c "):]], ppid=30, cgroup=SSH_SCOPE, exe="/bin/bash")
    proc(tmp_path, H_SHELL_PID + 1, ["sleep", "1500"], ppid=H_SHELL_PID, cgroup=SSH_SCOPE, exe="/bin/sleep")
    proc(tmp_path, H_SHELL_PID + 2, ["journalctl", "-u", "foxfire-fl.service"], ppid=H_SHELL_PID, cgroup=SSH_SCOPE, exe="/bin/journalctl")
    assert found(tmp_path) == {}
def test_the_old_substring_rule_would_have_matched_that_shell(tmp_path):
    assert "foxfire-fl" in H_SHELL_CMD   # the original false positive; the identity rules above do not look at it
def test_a_monitor_shell_naming_basalt_qwen4_is_not_experimental_either(tmp_path):
    base(tmp_path)
    proc(tmp_path, 50, ["bash", "-c", "pgrep -fa basalt-qwen4; tail -f /var/log/basalt-qwen4.log"], ppid=30, cgroup=SSH_SCOPE, exe="/bin/bash")
    proc(tmp_path, 51, ["tail", "-f", "/var/lib/foxfire/runs/x/foxfire-fl.log"], ppid=50, cgroup=SSH_SCOPE, exe="/usr/bin/tail")
    assert found(tmp_path) == {}
def test_engine_in_the_experiment_cgroup_is_detected(tmp_path):
    base(tmp_path)
    proc(tmp_path, 60, ["/nix/store/x-basalt-qwen4-upstream-0.6.2/bin/basalt", "serve"], cgroup="0::/system.slice/foxfire-fl.service\n",
         exe="/nix/store/x-basalt-qwen4-upstream-0.6.2/bin/basalt")
    assert found(tmp_path) == {60: "cgroup foxfire-fl.service"}
def test_old_experiment_service_cgroup_is_detected_for_any_executable(tmp_path):
    base(tmp_path)
    proc(tmp_path, 61, ["sleep", "infinity"], cgroup="0::/system.slice/qwen4-rtx-exp.service\n", exe="/bin/sleep")
    assert found(tmp_path) == {61: "cgroup qwen4-rtx-exp.service"}
def test_engine_binary_outside_the_service_cgroup_is_detected_by_executable(tmp_path):
    base(tmp_path)
    proc(tmp_path, 62, ["basalt", "serve", "--port", "18082"], ppid=30, cgroup=SSH_SCOPE, exe="/nix/store/x-basalt-qwen4-0.6.2/bin/basalt")
    assert found(tmp_path) == {62: "exe /nix/store/x-basalt-qwen4-0.6.2/bin/basalt"}
def test_a_deleted_engine_binary_is_still_detected(tmp_path):
    base(tmp_path)
    proc(tmp_path, 63, ["basalt"], cgroup=SSH_SCOPE, exe="/nix/store/x-basalt-qwen4-0.6.2/bin/basalt (deleted)")
    assert 63 in found(tmp_path)
def test_controller_started_by_hand_is_detected_but_its_validate_is_not(tmp_path):
    base(tmp_path)
    proc(tmp_path, 64, ["python3", "tools/wildfire/campaign.py", "run", "--manifest", "m.json"], ppid=30, cgroup=SSH_SCOPE, exe="/usr/bin/python3")
    proc(tmp_path, 65, ["python3", "tools/wildfire/campaign.py", "validate", "--manifest", "m.json"], ppid=30, cgroup=SSH_SCOPE, exe="/usr/bin/python3")
    assert found(tmp_path) == {64: "script campaign.py run"}
def test_children_of_an_experimental_process_are_detected_even_outside_its_cgroup(tmp_path):
    base(tmp_path)
    proc(tmp_path, 66, ["/nix/store/x-basalt-qwen4-0.6.2/bin/basalt", "serve"], cgroup=SSH_SCOPE, exe="/nix/store/x-basalt-qwen4-0.6.2/bin/basalt")
    proc(tmp_path, 67, ["python3", "worker.py"], ppid=66, cgroup="0::/user.slice/other.scope\n", exe="/usr/bin/python3")
    proc(tmp_path, 68, ["sh", "-c", "x"], ppid=67, cgroup="0::/user.slice/other.scope\n", exe="/bin/sh")
    assert found(tmp_path) == {66: "exe /nix/store/x-basalt-qwen4-0.6.2/bin/basalt", 67: "child of 66", 68: "child of 67"}
def test_production_and_the_verifier_ancestry_are_never_experimental(tmp_path):
    base(tmp_path)
    proc(tmp_path, 70, ["/nix/store/x-basalt-qwen4-0.6.2/bin/basalt"], ppid=1, cgroup="0::/system.slice/inkling2-rtx.service\n", exe="/nix/store/x-basalt-qwen4-0.6.2/bin/basalt")
    proc(tmp_path, 71, ["bash", "foxfire-restoration-verify.sh"], cgroup=SSH_SCOPE, exe="/bin/bash")
    proc(tmp_path, 72, ["python3", "x"], ppid=71, cgroup="0::/system.slice/foxfire-fl.service\n", exe="/usr/bin/python3")   # the verifier's own scanner under a (mis)labelled cgroup
    assert found(tmp_path, self_pid=72) == {}
def test_command_line_only_matches_never_count(tmp_path):
    base(tmp_path)
    proc(tmp_path, 80, ["grep", "-r", "foxfire-fl", "basalt-qwen4", "/etc"], ppid=30, cgroup=SSH_SCOPE, exe="/bin/grep")
    proc(tmp_path, 81, ["vim", "foxfire-fl.service"], ppid=30, cgroup=SSH_SCOPE, exe="/usr/bin/vim")
    assert found(tmp_path) == {}
def run_cli(root, tmp_path):
    env = dict(os.environ, PROC_ROOT=str(root), VERIFY_SELF_PID="40")
    return subprocess.run([sys.executable, str(SCAN)], env=env, capture_output=True, text=True)
def test_cli_exit_codes_and_output(tmp_path):
    base(tmp_path)
    assert run_cli(tmp_path, tmp_path).returncode == 0
    proc(tmp_path, 90, ["basalt"], cgroup="0::/system.slice/foxfire-fl.service\n", exe="/nix/store/x-basalt-qwen4-0.6.2/bin/basalt")
    r = run_cli(tmp_path, tmp_path)
    assert r.returncode == 1 and r.stdout.startswith("90\tcgroup foxfire-fl.service\t")
def test_verifier_scan_mode_uses_the_scanner(tmp_path):
    base(tmp_path)
    env = dict(os.environ, PROC_ROOT=str(tmp_path), PY=sys.executable, FOXFIRE_PY=sys.executable)
    assert subprocess.run(["bash", str(VERIFY), "scan-experimental"], env=env, capture_output=True).returncode == 0
    proc(tmp_path, 91, ["basalt"], cgroup="0::/system.slice/foxfire-fl.service\n", exe="/bin/basalt-qwen4")
    assert subprocess.run(["bash", str(VERIFY), "scan-experimental"], env=env, capture_output=True).returncode == 1
def test_the_verifier_no_longer_greps_command_lines():
    t = VERIFY.read_text()
    assert "pgrep" not in t.replace("pgrep-free", "")
def test_campaign_h_original_verdict_is_preserved_untouched():
    if not VERDICT.exists():
        pytest.skip("raw evidence is not in this checkout (gitignored)")
    assert hashlib.sha256(VERDICT.read_bytes()).hexdigest().startswith("b1169b49")   # the RESTORE_FAILED verdict as recorded
    import json
    v = json.loads(VERDICT.read_text())
    assert v["verdict"] == "RESTORE_FAILED" and str(H_SHELL_PID) in json.dumps(v["checks"])
