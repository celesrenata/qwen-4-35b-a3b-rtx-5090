"""No service actions, hardware, credentials or network."""
from pathlib import Path
from unittest.mock import patch
import json
import runpy
import pytest

module = runpy.run_path(str(Path(__file__).resolve().parents[2] / "deploy/foxfire/watchdog/foxfire-restore-supervisor.py"))
Supervisor = module["Supervisor"]
flags = ["--kv-resident", "35260", "--kv-ram-pool-mib", "49152"]

def test_profile():
    assert not Supervisor.missing_flags(["engine"] + flags, flags)
    assert Supervisor.missing_flags(["--kv-resident", "49152", "--kv-ram-pool-mib", "35260"], flags)
    assert Supervisor.missing_flags(flags + ["--kv-resident=40960"], flags)
    assert Supervisor.missing_flags(flags, [])

def test_nonce():
    good = {"choices":[{"message":{"role":"assistant","content":"abc"}}]}
    assert Supervisor.valid_completion(json.dumps(good), "abc")
    assert not Supervisor.valid_completion('{"nonce":"abc"}', "abc")
    good["choices"][0]["message"]["content"] = "prompt abc"
    assert not Supervisor.valid_completion(json.dumps(good), "abc")

def test_inventory(tmp_path):
    s = Supervisor(dict(state_dir=str(tmp_path)))
    with patch.dict(s.probe_inventory.__globals__, run_cmd=lambda a,t: (0, "44, 39" if "--query-compute" in str(a) else "100, 40, 60")):
        assert s.probe_inventory()["allocations"] == [{"pid":44,"mib":39}]
    with patch.dict(s.probe_inventory.__globals__, run_cmd=lambda a,t: (1,"")):
        assert s.probe_inventory() is None
    with pytest.raises(module["RestoreFailure"], match="GPU_UNVERIFIED"):
        s.step7_vram_sufficient()

def test_duplicate(tmp_path):
    a,b = [Supervisor(dict(state_dir=str(tmp_path))) for _ in range(2)]
    assert a.acquire_lease()
    a.write_lockout()
    assert not b.acquire_lease()
    b.finish("LEASE_HELD","busy",2)
    assert Path(a.lease_path).exists() and Path(a.lockout_path).exists()
    a.finish("RESTORED","fixture",0)

def test_preflight_isolated(tmp_path):
    args=["run","--verify-only","--state-dir",str(tmp_path),"--expected-flags",json.dumps(["--model","dummy"]),"--pack-sha256","fixture"]
    with patch.object(Supervisor,"run",side_effect=AssertionError), patch.object(Supervisor,"step9_identity"), patch.object(Supervisor,"step10_health"), patch.object(Supervisor,"step11_inference"), patch.dict(module["cmd_run"].__globals__, sha256_file=lambda p:"fixture"):
        assert module["main"](args)==0
        assert module["main"](args[:-1]+["bad"])==1

def test_wrong_cgroup(tmp_path):
    s=Supervisor(dict(state_dir=str(tmp_path),incumbent_unit="foxfire-qwen4.service"))
    s.systemctl=lambda args:(0,"/system.slice/unrelated.service")
    assert s.running_incumbent_cmdline() is None

@pytest.mark.parametrize("state", ["active","activating","inactive"])
def test_retry_after_start(tmp_path,state):
    s=Supervisor(dict(state_dir=str(tmp_path),candidate_unit="foxfire-candidate.service",incumbent_unit="foxfire-qwen4.service"))
    s.systemctl=lambda args:(0,state)
    with patch.object(s,"step7_vram_sufficient") as memory, patch.object(s,"step8_start_incumbent") as start:
        s.ensure_incumbent_started()
        assert memory.call_count == start.call_count == int(state=="inactive")

def test_planner_is_not_a_server(tmp_path):
    import io
    s=Supervisor(dict(state_dir=str(tmp_path),incumbent_unit="foxfire-qwen4.service",engine_binary="/binary",engine_sha256="expected"))
    s.systemctl=lambda args:(0,"/system.slice/foxfire-qwen4.service")
    with patch("builtins.open",side_effect=lambda *a,**k:io.StringIO("10\n11\n")), patch("os.path.samefile",return_value=True), patch.dict(s.running_incumbent_cmdline.__globals__,proc_cmdline=lambda pid:["basalt","--gpu-plan" if pid==10 else "--serve"],sha256_file=lambda p:"expected"):
        assert s.running_incumbent_cmdline()==["basalt","--serve"]
