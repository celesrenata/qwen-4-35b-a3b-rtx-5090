"""Independent restoration verifier (tools/deploy/foxfire-restoration-verify.sh + tools/wildfire/window_evidence.py). Fakes only: fake systemctl, nvidia-smi, curl,
pgrep, sha256sum, a fake /proc and /run tree in tmp_path. Nothing touches production, a GPU or the network.

Regression: Campaign F (FIREBREAK) ran its first restoration check before the window launched and printed the ExecStart identity without asserting it."""
import json
import os
import pathlib
import subprocess
import sys
import time
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import preflight as pf  # noqa: E402
import window_evidence as we  # noqa: E402

SCRIPT = ROOT / "tools" / "deploy" / "foxfire-restoration-verify.sh"
GOOD_ID = "d1d79869788401f4"
P1, P2 = "plan-one-v1", "plan-two-v1"
H1, H2 = "a" * 64, "b" * 64
PYBIN = sys.executable

FAKES = {
    "systemctl": r'''#!/usr/bin/env bash
S=$FAKE/sys
case "$1" in
  is-active) shift; [ "$1" = -q ] && { shift; [ "$(cat $S/$1.active 2>/dev/null)" = active ]; exit; }; cat $S/$1.active 2>/dev/null || echo inactive;;
  show) case "$*" in *MainPID*) cat $S/mainpid;; *ExecStart*) cat $S/execstart;; esac;;
esac''',
    "nvidia-smi": r'''#!/usr/bin/env bash
case "$*" in
  *query-compute-apps*) cat $FAKE/sys/smi_apps; exit $(cat $FAKE/sys/smi_rc 2>/dev/null || echo 0);;
  *query-gpu*) cat $FAKE/sys/smi_gpu;;
esac''',
    "curl": r'''#!/usr/bin/env bash
case "$*" in
  *chat/completions*) cat $FAKE/sys/chat || exit 22; [ -e $FAKE/sys/chat_fail ] && exit 22; touch $FAKE/sys/chat_called;;
  *v1/models*) [ -e $FAKE/sys/models_fail ] && exit 22; echo '{"data":[{"id":"inkling-2-mini"}]}';;
esac''',
    "pgrep": r'''#!/usr/bin/env bash
cat $FAKE/sys/pgrep 2>/dev/null; exit 0''',
    # the real hash of the good fake ExecStart cannot be chosen, so the fake maps the marker "argv[]=/good" to the production identity
    "sha256sum": r'''#!/usr/bin/env bash
IN=$(cat); case "$IN" in *argv\[\]=/good*) echo "d1d79869788401f4aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa  -";; *) printf %s "$IN" | shasum -a 256;; esac''',
}


def write(p, text="", mtime=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


class World:
    def __init__(self, tmp):
        self.t = tmp
        self.now = time.time()
        self.fut = self.now + 600       # a fresh artifact: written after the verifier starts
        self.past = self.now - 100000   # a previous window's artifact
        for n, body in FAKES.items():
            f = tmp / "bin" / n
            write(f, body)
            f.chmod(0o755)
        self.sys = tmp / "sys"
        for n, v in {"inkling2-rtx.service.active": "active", "mainpid": "222", "execstart": "{ path=/x ; argv[]=/good/bin/serve ; }",
                     "smi_apps": "222, 25000\n", "smi_gpu": "26000\n", "chat": '{"choices":[{"message":{"content":"ok"}}]}', "pgrep": ""}.items():
            write(self.sys / n, v)
        write(tmp / "proc/222/cgroup", "0::/system.slice/inkling2-rtx.service\n")
        (tmp / "proc/222/fd").mkdir(parents=True)
        os.symlink("/run/arcane-gpu/5090.lock", tmp / "proc/222/fd/3")
        write(tmp / "proc/sys/kernel/perf_event_paranoid", "2\n")
        write(tmp / "proc/driver/nvidia/params", "ResizableBar: 1\nRestrictProfilingToAdminUsers: 1\n")
        (tmp / "run/qwen4-window").mkdir(parents=True)
        self.manifest = write(tmp / "manifest.json", json.dumps({
            "campaign_id": "camp-g", "windows": [{"index": 1, "plans": [P1, P2], "run_root": str(tmp / "runs/w1")}, {"index": 2, "plans": ["x"], "run_root": str(tmp / "runs/w2")}],
            "plans": [{"experiment_id": P1, "window": 1, "plan_sha256": H1}, {"experiment_id": P2, "window": 1, "plan_sha256": H2},
                      {"experiment_id": "x", "window": 2, "plan_sha256": "c" * 64}]}))
        self.log = write(tmp / "window.log", "validate: ok\nLAUNCHED foxfire-fl.service (at most 2000s)\n", self.fut)
        self.snap = write(tmp / "snap", f"taken_epoch={int(self.now - 50)}\nmain_pid=111\nexec_identity={GOOD_ID}\nperf_event_paranoid=2\n"
                          "nvidia_restrict_profiling=RestrictProfilingToAdminUsers:1\n")
        self.outage(self.fut)
        self.result()
        self.script = tmp / "verify.sh"
        text = SCRIPT.read_text().replace("/run/qwen4-window", f"{tmp}/run/qwen4-window").replace("/proc/", f"{tmp}/proc/")
        write(self.script, text)

    def outage(self, t0, result="verified"):
        write(self.t / "logdir" / f"outage-{int(t0)}.txt", f"t0={int(t0)} deadline={int(t0) + 2700} window_s=2700 result={result}\noutage_s=900\n", self.fut)

    def result(self, window=1, final=True, plans=None, start=None, campaign="camp-g"):
        start = self.fut + 10 if start is None else start
        plans = plans if plans is not None else [{"experiment_id": P1, "plan_sha256": H1, "status": "passed", "started_epoch": start},
                                                  {"experiment_id": P2, "plan_sha256": H2, "status": "passed", "started_epoch": start + 5}]
        write(self.t / "runs/w1/campaign-result.json", json.dumps({"campaign": campaign, "window": window, "final": final, "plans": plans}))

    def run(self, window=1, log=None):
        env = dict(os.environ, FAKE=str(self.t), PATH=f"{self.t / 'bin'}:{os.environ['PATH']}", SYSTEMCTL="systemctl", LOG_DIR=str(self.t / "logdir"),
                   FOXFIRE_PY=PYBIN, EVIDENCE_PY=str(ROOT / "tools/wildfire/window_evidence.py"), POLL="1", WAIT_LAUNCH_S="1", WAIT_END_S="1",
                   PROCS_PY=str(ROOT / "tools/deploy/foxfire_experimental_procs.py"), PROC_ROOT=str(self.t / "proc"),
                   PROFILING_FILES=f"{self.t}/proc/sys/kernel/perf_event_paranoid {self.t}/proc/driver/nvidia/params")
        return subprocess.run(["bash", str(self.script), "verify", str(self.manifest), str(window), str(log or self.log), str(self.snap)],
                              env=env, capture_output=True, text=True, timeout=60)


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def after_window(w):
    """A restored production: new MainPID (333) since the snapshot (111)."""
    write(w.sys / "mainpid", "333")
    write(w.sys / "smi_apps", "333, 25000\n")
    write(w.t / "proc/333/cgroup", "0::/system.slice/inkling2-rtx.service\n")
    (w.t / "proc/333/fd").mkdir(parents=True)
    os.symlink("/run/arcane-gpu/5090.lock", w.t / "proc/333/fd/3")


def test_the_helper_passes_the_restoration_helper_preflight_and_asserts_the_identity():
    text = SCRIPT.read_text()
    assert pf.check_restoration_helper(text) == []
    assert '[ "$ID" = "d1d79869788401f4" ] ||' in text
    # the distinction from the restoration mechanism is stated in the helper itself, and it never restores anything
    assert "ADDITIVE" in text and "restores nothing" in text
    assert not any(c in text for c in ("systemctl start", "systemctl stop", "systemctl restart", "systemd-run", "close --reason", "restore-prod\" "))


def test_a_full_good_window_is_verified(w):
    after_window(w)
    r = w.run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "VERIFIED window 1" in r.stdout and (w.sys / "chat_called").exists()


def test_firebreak_check_before_launch_is_refused_not_certified(w):
    """Campaign F: the first check ran before launch, when production was still the pre-window production. Here the launch log has no LAUNCHED line."""
    write(w.log, "validate: ok\n", w.fut)
    r = w.run()
    assert r.returncode == 3 and "never launched" in r.stdout
    assert not (w.sys / "chat_called").exists()  # not a single production request is made before evidence


def test_pre_window_production_state_is_not_a_restoration(w):
    """Everything looks perfect and the launch log says LAUNCHED, but production's MainPID is the pre-window one: it was never stopped and restarted."""
    write(w.snap, w.snap.read_text().replace("main_pid=111", "main_pid=222"))
    r = w.run()
    assert r.returncode == 3 and "pre-window state" in r.stdout and not (w.sys / "chat_called").exists()


def test_window_still_running_is_refused(w):
    after_window(w)
    write(w.t / "run/qwen4-window/armed", "opened=now\n")
    r = w.run()
    assert r.returncode == 3 and "still armed" in r.stdout


@pytest.mark.parametrize("unit", ["qwen4-window-deadman.timer", "foxfire-fl-watch.service", "foxfire-fl.service"])
def test_deadman_or_watcher_still_active_is_refused(w, unit):
    after_window(w)
    write(w.sys / f"{unit}.active", "active")
    r = w.run()
    assert r.returncode == 3 and not (w.sys / "chat_called").exists()


def test_launch_never_happened_times_out_with_a_refusal(w):
    after_window(w)
    w.log.unlink()
    r = w.run()
    assert r.returncode == 3 and "never launched" in r.stdout and not (w.sys / "chat_called").exists()


def test_stale_launch_marker_from_a_previous_window_is_refused(w):
    after_window(w)
    os.utime(w.log, (w.past, w.past))
    r = w.run()
    assert r.returncode == 3 and "stale marker" in r.stdout


def test_stale_outage_record_and_end_record_from_a_previous_window_are_refused(w):
    after_window(w)
    for f in (w.t / "logdir").glob("outage-*"):
        os.utime(f, (w.past, w.past))
    r = w.run()
    assert r.returncode == 3 and "no outage record" in r.stdout
    w.outage(w.past)
    os.utime(next((w.t / "logdir").glob(f"outage-{int(w.past)}.txt")), (w.fut, w.fut))   # fresh file, old t0
    for f in (w.t / "logdir").glob(f"outage-{int(w.fut)}.txt"):
        f.unlink()
    r = w.run()
    assert r.returncode == 3 and "stale record" in r.stdout
    w.outage(w.fut)
    w.result(start=w.past)
    r = w.run()
    assert r.returncode == 3 and "precedes this verifier run" in r.stdout


def test_wrong_window_number_is_refused(w):
    after_window(w)
    w.result(window=2)
    r = w.run()
    assert r.returncode == 3 and "is for window 2, not window 1" in r.stdout
    assert w.run(window=2).returncode == 3     # window 2's run root has no end record


def test_wrong_plan_hash_or_plan_set_is_refused(w):
    after_window(w)
    w.result(plans=[{"experiment_id": P1, "plan_sha256": "f" * 64, "status": "passed", "started_epoch": w.fut + 10},
                    {"experiment_id": P2, "plan_sha256": H2, "status": "passed", "started_epoch": w.fut + 15}])
    r = w.run()
    assert r.returncode == 3 and "wrong plan hash" in r.stdout
    w.result(plans=[{"experiment_id": P1, "plan_sha256": H1, "status": "passed", "started_epoch": w.fut + 10}])
    r = w.run()
    assert r.returncode == 3 and "!= window 1 plans" in r.stdout


def test_controller_not_final_or_wrong_campaign_is_refused(w):
    after_window(w)
    w.result(final=False)
    assert "not final" in w.run().stdout
    w.result(campaign="other")
    assert "campaign" in w.run().stdout


def test_outage_record_not_verified_is_refused(w):
    after_window(w)
    w.outage(w.fut, result="identity-mismatch")
    r = w.run()
    assert r.returncode == 3 and "not 'verified'" in r.stdout


def test_snapshot_taken_after_the_window_opened_is_refused(w):
    after_window(w)
    write(w.snap, w.snap.read_text().replace(f"taken_epoch={int(w.now - 50)}", f"taken_epoch={int(w.fut + 100)}"))
    assert "not a pre-window snapshot" in w.run().stdout


# ---- the live checks, once the evidence passes
def fails(w, needle, code=1):
    r = w.run()
    assert r.returncode == code and needle in r.stdout, r.stdout + r.stderr


def test_identity_is_asserted_not_merely_printed(w):
    after_window(w)
    write(w.sys / "execstart", "{ path=/x ; argv[]=/other/bin/serve ; }")
    fails(w, "ExecStart identity")


def test_service_not_active_fails(w):
    after_window(w)
    write(w.sys / "inkling2-rtx.service.active", "failed")
    fails(w, "not active")


def test_lease_not_held_fails(w):
    after_window(w)
    (w.t / "proc/333/fd/3").unlink()
    fails(w, "5090.lock is not held")


def test_gpu_query_failure_and_non_finite_values_fail(w):
    after_window(w)
    write(w.sys / "smi_rc", "9")
    fails(w, "GPU process query exit code 9")
    write(w.sys / "smi_rc", "0")
    write(w.sys / "smi_apps", "333, [N/A]\n")
    fails(w, "not finite")
    write(w.sys / "smi_apps", "333, 25000\n")
    write(w.sys / "smi_gpu", "nan\n")
    fails(w, "memory.used not a finite")
    write(w.sys / "smi_apps", "")
    write(w.sys / "smi_gpu", "26000\n")
    fails(w, "no process")


def test_foreign_gpu_process_fails(w):
    after_window(w)
    write(w.sys / "smi_apps", "333, 25000\n444, 900\n")
    write(w.t / "proc/444/cgroup", "0::/system.slice/foxfire-fl.service\n")
    fails(w, "GPU compute process 444 is not production's")


def test_models_and_chat_failures_fail(w):
    after_window(w)
    write(w.sys / "models_fail")
    fails(w, "/v1/models")
    (w.sys / "models_fail").unlink()
    write(w.sys / "chat", '{"error":{"message":"boom"}}')
    fails(w, "chat completion failed")


def test_experimental_process_remaining_fails(w):
    after_window(w)
    d = w.t / "proc/999"
    write(d / "cmdline", "/nix/store/x-basalt-qwen4-0.6.2/bin/basalt\0serve\0")
    write(d / "status", "PPid:\t1\n")
    write(d / "cgroup", "0::/system.slice/foxfire-fl.service\n")
    fails(w, "experimental process remains")


def test_profiling_permission_change_fails_and_is_compared_read_only(w):
    after_window(w)
    write(w.t / "proc/sys/kernel/perf_event_paranoid", "0\n")
    fails(w, "profiling permissions changed")
    write(w.t / "proc/sys/kernel/perf_event_paranoid", "2\n")
    write(w.t / "proc/driver/nvidia/params", "RestrictProfilingToAdminUsers: 0\n")
    fails(w, "profiling permissions changed")


def test_the_chat_request_is_minimal_and_stateless():
    text = SCRIPT.read_text()
    body = next(l for l in text.splitlines() if l.lstrip().startswith("-d '{"))
    req = json.loads(body.split("-d '", 1)[1].rsplit("'", 1)[0])
    assert req["max_tokens"] <= 8 and req["stream"] is False and "tools" not in req and "user" not in req and len(req["messages"]) == 1
    assert text.count("/v1/chat/completions") == 1


def test_snapshot_mode_asserts_identity_and_never_overwrites(w):
    env = dict(os.environ, FAKE=str(w.t), PATH=f"{w.t / 'bin'}:{os.environ['PATH']}",
               PROFILING_FILES=f"{w.t}/proc/sys/kernel/perf_event_paranoid {w.t}/proc/driver/nvidia/params")
    out = w.t / "newsnap"
    r = subprocess.run(["bash", str(SCRIPT), "snapshot", str(out)], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "main_pid=222" in out.read_text() and "perf_event_paranoid=2" in out.read_text()
    assert subprocess.run(["bash", str(SCRIPT), "snapshot", str(out)], env=env, capture_output=True, text=True).returncode == 2
    write(w.sys / "execstart", "{ argv[]=/other ; }")
    assert subprocess.run(["bash", str(SCRIPT), "snapshot", str(w.t / "s2")], env=env, capture_output=True, text=True).returncode == 2


def test_evidence_function_requires_every_input_directly():
    m = {"campaign_id": "c", "windows": [{"index": 1}], "plans": [{"experiment_id": "p", "window": 1, "plan_sha256": "h"}]}
    errs = we.check_window_evidence(manifest=m, window=1, since=10, launch_log=None, launch_log_mtime=None, outage_text=None, result=None, armed_present=False,
                                    deadman_active=False, watcher_active=False, snapshot=None, current_main_pid="1")
    assert len(errs) >= 4 and any("never launched" in e for e in errs) and any("no controller end record" in e for e in errs)
