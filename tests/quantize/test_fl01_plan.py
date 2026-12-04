"""FL-01 preflight on the CPU: the frozen plan must say exactly what runs, against the pinned engine source."""
import json
import pathlib
import re
import stat
import sys

import pytest

from foxfire_quantize import executor as xe
from foxfire_quantize import experiments as ex

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = ROOT / "recipes" / "foxfire" / "firstlight" / "fl-01-load-greedy.yaml"
ENGINE_SRC = ROOT / "third_party" / "basalt" / "src"
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import make_expert_profile as MEP  # noqa: E402


def engine_argv(spec, step):
    cmd = next(c for c in spec["commands"] if c["id"] == step)
    return cmd["argv"][cmd["argv"].index("--") + 1:]


def known_flags():
    """Every "--flag" string literal in the pinned engine's CLI sources."""
    flags = set()
    for f in ENGINE_SRC.rglob("*.cpp"):
        flags |= set(re.findall(r'"(--[a-z0-9][a-z0-9-]*)"', f.read_text(errors="replace")))
    return flags


def test_basalt_has_no_generate_subcommand():
    spec = ex.load_spec(SPEC)
    for step in ("load", "greedy_run_1", "greedy_run_2"):
        argv = engine_argv(spec, step)
        assert argv[1] != "generate" and argv[1].startswith("--"), "the engine CLI takes flags directly; `generate` is rejected as an unknown argument"


@pytest.mark.skipif(not ENGINE_SRC.exists(), reason="pinned engine source not checked out")
def test_every_engine_flag_in_fl01_exists_in_the_pinned_source():
    spec = ex.load_spec(SPEC)
    flags = known_flags()
    for step in ("load", "greedy_run_1", "greedy_run_2"):
        used = [a for a in engine_argv(spec, step) if a.startswith("--")]
        missing = [a for a in used if a not in flags]
        assert not missing, f"{step}: flags not found in the pinned engine source: {missing}"
    assert "--version" in ex.load_spec(SPEC)["commands"][0]["argv"]


def test_fl01_states_its_configuration_instead_of_inheriting_defaults():
    spec = ex.load_spec(SPEC)
    for step in ("load", "greedy_run_1", "greedy_run_2"):
        a = engine_argv(spec, step)
        pairs = {a[i]: a[i + 1] for i in range(1, len(a) - 1) if a[i].startswith("--")}
        assert pairs["--kv"] == "fp16" and pairs["--max-context"] == "8192" and pairs["--spec"] == "2"
        assert pairs["--gpu"] == "0" and "--greedy" in a and pairs["--eos-ids"] == "248046,248044"
        assert pairs["--expert-profile"].endswith("expert-profile-qwen4exp-40x256.prof")
        assert pairs["--max-new"] == {"load": "1"}.get(step, "64")
    flat = json.dumps(spec["commands"])
    for forbidden in ("--suffix-draft", "--relaxed-drafting", "--mtp-max-t", "--no-capture", "--no-pool", "--kv-resident", "nvfp4\"", "--control-vector"):
        assert forbidden not in flat.replace("nvfp4|NVFP4", "")


def test_fl01_commands_are_hermetic_and_pin_the_environment():
    spec = ex.load_spec(SPEC)
    for c in spec["commands"]:
        assert c["hermetic_env"] is True
        assert {"PATH", "HOME", "CUDA_VISIBLE_DEVICES", "CUDA_MODULE_LOADING"} <= set(c["env"])
        assert "LD_LIBRARY_PATH" not in c["env"] and "LD_PRELOAD" not in c["env"]
        assert c["env"]["HOME"].startswith("${FOXFIRE_RUN_ROOT}/")


def test_fl01_inputs_cover_engine_closure_scripts_locks_and_prompts():
    spec = ex.load_spec(SPEC)
    paths = {i["path"] for i in spec["inputs"]}
    assert {"${FOXFIRE_ENGINE_ROOT}", "${FOXFIRE_CLOSURE_MANIFEST}", "${FOXFIRE_PACK}", "results/firstlight/prompts.json",
            "results/firstlight/ids/greedy_short.txt", "results/firstlight/expert-profile-qwen4exp-40x256.prof",
            "tools/firstlight/fl_step.py", "tools/quantize/executor.py", "tools/quantize/ledger.py"} <= paths
    assert {"pins/basalt.lock", "pins/radixark-repro.lock", "pins/foxfire-candidate.lock"} <= set(spec["dependency_locks"])
    ids = ROOT / "results" / "firstlight" / "ids" / "greedy_short.txt"
    assert len(ids.read_text().split(",")) == 33


def make_host(tmp_path):
    root = tmp_path / "engine"
    (root / "bin").mkdir(parents=True)
    exe = root / "bin" / "basalt"
    exe.write_text("#!/bin/sh\necho v0.6.2\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "pack.basalt").write_bytes(b"pack")
    (tmp_path / "closure.txt").write_text("sha256:aa /nix/store/x\n")
    return {"FOXFIRE_ENGINE_BIN": str(exe), "FOXFIRE_ENGINE_ROOT": str(root), "FOXFIRE_CLOSURE_MANIFEST": str(tmp_path / "closure.txt"),
            "FOXFIRE_PACK": str(tmp_path / "pack.basalt"), "FOXFIRE_PY": sys.executable, "FOXFIRE_RUN_ROOT": str(tmp_path / "run")}


def freeze_with(monkeypatch, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return xe.freeze(ex.load_spec(SPEC))


def test_plan_hash_changes_with_engine_wrapper_closure_and_environment(monkeypatch, tmp_path):
    env = make_host(tmp_path)
    base = freeze_with(monkeypatch, env)
    wrapped = [c for c in base.body["commands"] if "wrapped_executable" in c]
    assert len(wrapped) == 3 and all(c["wrapped_executable"]["sha256"] for c in wrapped)      # the engine behind fl_step.py is hashed
    assert base.body["commands"][0]["executable"]["sha256"]
    assert all(c["hermetic"] for c in base.body["commands"])
    # the engine binary
    exe = pathlib.Path(env["FOXFIRE_ENGINE_BIN"])
    exe.write_text("#!/bin/sh\necho v0.6.3\n")
    assert freeze_with(monkeypatch, env).plan_sha256 != base.plan_sha256
    exe.write_text("#!/bin/sh\necho v0.6.2\n")
    assert freeze_with(monkeypatch, env).plan_sha256 == base.plan_sha256
    # a file elsewhere in the engine tree (a library, data/, a script) is part of the plan too
    (pathlib.Path(env["FOXFIRE_ENGINE_ROOT"]) / "bin" / "extra.sh").write_text("x")
    assert freeze_with(monkeypatch, env).plan_sha256 != base.plan_sha256
    (pathlib.Path(env["FOXFIRE_ENGINE_ROOT"]) / "bin" / "extra.sh").unlink()
    # the closure manifest
    pathlib.Path(env["FOXFIRE_CLOSURE_MANIFEST"]).write_text("sha256:bb /nix/store/x\n")
    assert freeze_with(monkeypatch, env).plan_sha256 != base.plan_sha256


def test_run_root_under_var_lib_foxfire_is_accepted_but_other_system_paths_are_not(monkeypatch, tmp_path):
    env = make_host(tmp_path)
    plan = freeze_with(monkeypatch, env)
    assert plan.body["boundaries"]["write_prefixes"] == [env["FOXFIRE_RUN_ROOT"]]
    # a synthetic plan that writes into the allowed hierarchy
    spec = {"id": "t", "backend": "gpu", "authorization_step": "gpu:t", "write_prefixes": ["/var/lib/foxfire/runs/t"],
            "commands": [{"id": "c", "argv": [sys.executable, "-c", "pass"], "outputs": ["/var/lib/foxfire/runs/t/o.txt"]}]}
    assert not any("system path" in p for p in _problems(spec))
    spec["commands"][0]["outputs"] = ["/var/lib/other/o.txt"]
    spec["write_prefixes"] = ["/var/lib/other"]
    assert any("system path" in p for p in _problems(spec))
    spec["write_prefixes"] = ["/var/lib/foxfire/runs/t"]
    spec["commands"][0]["outputs"] = ["/var/lib/foxfire/elsewhere/o.txt"]                      # inside the root, outside the declared prefix
    assert any("system path" in p or "write_prefixes" in p for p in _problems(spec))


def _problems(spec):
    plan = xe.freeze(spec, hash_inputs=False)
    try:
        xe.preflight(plan)
    except xe.PlanError as e:
        return e.problems
    return []


def test_hermetic_run_uses_only_the_frozen_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("LEAK_CHECK", "leaked")
    cmd = {"id": "c", "argv": [sys.executable, "-c", "import os,sys;sys.stdout.write(repr(sorted(os.environ)))"], "env": {"ONLY": "1"}, "hermetic": True}
    plain = dict(cmd, hermetic=False)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    r, _ = xe._run_commands([cmd], tmp_path / "a", gpu=True, tag="t")
    p, _ = xe._run_commands([plain], tmp_path / "b", gpu=True, tag="t")
    out = (tmp_path / "a" / "t-c.log").read_text()
    assert "ONLY" in out and "LEAK_CHECK" not in out and "PATH" not in out
    assert "PATH" in (tmp_path / "b" / "t-c.log").read_text()


def test_placeholder_expert_profile_matches_the_engine_format():
    blob = (ROOT / "results" / "firstlight" / "expert-profile-qwen4exp-40x256.prof").read_bytes()
    assert blob == MEP.build(40, 256)
    assert len(blob) == 20 + 10240 * 4 + 10240 * 4          # header, ranked pairs, rank table the engine's writer appends
    pairs = MEP.parse(blob, 40, 256)
    assert len(pairs) == 10240 and len(set(pairs)) == 10240           # every (layer, expert) exactly once
    assert {l for l, _ in pairs[:40]} == set(range(40))                # any 40-pair prefix covers every layer
    with pytest.raises(ValueError):
        MEP.parse(blob, 48, 512)                                       # another model's shape is refused, as the engine does
    with pytest.raises(ValueError):
        MEP.parse(blob[:100], 40, 256)


def test_check_gpu_confirms_the_authorization_without_consuming_it(monkeypatch, tmp_path, capsys):
    from foxfire_quantize import ledger
    env = make_host(tmp_path)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(xe, "preflight", lambda plan, **kw: {"stub": True})   # disk and RAM budgets are the host's business
    led = tmp_path / "ledger.md"
    args = ["check-gpu", str(SPEC), "--ledger", str(led)]
    with pytest.raises(ledger.AuthorizationRequiredError):
        ex.main(args)
    plan = xe.freeze(ex.load_spec(SPEC))
    ledger.record_authorization("gpu:fl-01-load-greedy", "owner", experiment_id="fl-01-load-greedy", plan_sha256=plan.plan_sha256, ledger_path=led)
    assert ex.main(args) == 0 and plan.plan_sha256 in capsys.readouterr().out
    assert ex.main(args) == 0                                                    # asking twice consumes nothing
    ledger.record_authorization("gpu:other", "owner", experiment_id="other", plan_sha256="0" * 64, ledger_path=led)
    (tmp_path / "pack.basalt").write_bytes(b"a different pack")                   # the plan drifts: the authorization no longer fits
    with pytest.raises(ledger.AuthorizationRequiredError):
        ex.main(args)
