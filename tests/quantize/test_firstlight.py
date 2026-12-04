"""FIRST LIGHT tooling on the CPU: step wrapper, validator, prompt set, frozen experiment specs."""
import json
import os
import pathlib
import signal
import stat
import subprocess
import sys
import time

import pytest

from foxfire_quantize import executor as xe
from foxfire_quantize import experiments as ex

ROOT = pathlib.Path(__file__).resolve().parents[2]
FL = ROOT / "tools" / "firstlight"
sys.path.insert(0, str(FL))
import validate as V  # noqa: E402


def fake_smi(tmp_path, used):
    p = tmp_path / "smi"
    p.write_text(f"#!/bin/sh\necho '{used}, 32607, 5'\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


def run_step(tmp_path, cmd, *extra, env=None):
    e = {**os.environ, "FL_NVIDIA_SMI": fake_smi(tmp_path, 1234), **(env or {})}
    r = subprocess.run([sys.executable, str(FL / "fl_step.py"), "--step", "s", "--stdout-file", str(tmp_path / "o"), "--stderr-file", str(tmp_path / "e"),
                        "--smi-interval", "0.1", *extra, "--", *cmd], capture_output=True, text=True, env=e)
    line = next(l for l in r.stdout.splitlines() if l.startswith("FOXFIRE_MEASURE "))
    return r, json.loads(line[len("FOXFIRE_MEASURE "):])


def test_step_records_hash_gpu_memory_and_dispatch_counts(tmp_path):
    r, m = run_step(tmp_path, [sys.executable, "-c", "import sys;print('tok 1 2 3');sys.stderr.write('nvfp4 expert\\nnvfp4 expert\\nqsa ok\\n')"],
                    "--expect", "nvfp4", "--expect", "qsa", "--expect", "ple")
    assert r.returncode == 0 and m["returncode"] == 0
    assert m["stdout_sha256"] == __import__("hashlib").sha256(b"tok 1 2 3\n").hexdigest()
    assert m["expect_counts"] == {"nvfp4": 2, "qsa": 1, "ple": 0}
    assert m["gpu_before"]["used_mib"] == 1234 and m["gpu_peak_used_mib"] == 1234


def test_step_forwards_sigterm_as_sigint_and_reports_exit_latency(tmp_path):
    code = ("import signal,sys,time\n"
            "signal.signal(signal.SIGINT, lambda *a: sys.exit(0))\n"
            "print('ready', flush=True)\n"
            "time.sleep(60)\n")
    e = {**os.environ, "FL_NVIDIA_SMI": fake_smi(tmp_path, 1)}
    p = subprocess.Popen([sys.executable, str(FL / "fl_step.py"), "--step", "s", "--stdout-file", str(tmp_path / "o"), "--stderr-file", str(tmp_path / "e"),
                          "--smi-interval", "0.1", "--grace", "5", "--", sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=e)
    for _ in range(100):
        if (tmp_path / "o").exists() and b"ready" in (tmp_path / "o").read_bytes():
            break
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    out, _ = p.communicate(timeout=20)
    m = json.loads(out.split("FOXFIRE_MEASURE ", 1)[1])
    assert m["signalled"] and not m["killed_after_grace"] and m["exit_latency_s"] < 5


def test_step_kills_after_grace_when_the_engine_ignores_sigint(tmp_path):
    code = "import signal,time\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\nprint('ready',flush=True)\ntime.sleep(60)\n"
    e = {**os.environ, "FL_NVIDIA_SMI": fake_smi(tmp_path, 1)}
    p = subprocess.Popen([sys.executable, str(FL / "fl_step.py"), "--step", "s", "--stdout-file", str(tmp_path / "o"), "--stderr-file", str(tmp_path / "e"),
                          "--smi-interval", "0.1", "--grace", "1", "--", sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=e)
    for _ in range(100):
        if (tmp_path / "o").exists() and b"ready" in (tmp_path / "o").read_bytes():
            break
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    out, _ = p.communicate(timeout=20)
    assert json.loads(out.split("FOXFIRE_MEASURE ", 1)[1])["killed_after_grace"] is True


def test_missing_nvidia_smi_does_not_kill_the_step(tmp_path):
    r, m = run_step(tmp_path, [sys.executable, "-c", "pass"], env={"FL_NVIDIA_SMI": "/nonexistent/smi"})
    assert m["returncode"] == 0 and m["gpu_before"] is None and m["gpu_peak_used_mib"] is None


# ------------------------------------------------------------------ validator
def result(**steps):
    return {"outcome": "completed", "commands": [{"returncode": 0}], "measurements": [{"step": k, **v} for k, v in steps.items()]}


def status(rows, name):
    return next(r["status"] for r in rows if r["check"] == name)


def test_missing_evidence_is_unevaluable_never_passed():
    rows = V.evaluate(result())
    for n in ("deterministic_completion", "mtp_on_vs_off_output", "structured_json", "tool_call_parsing", "actual_native_kv_allocation", "graceful_shutdown"):
        assert status(rows, n) == V.NA


def gen_out(ids, ms=12.5, prompt=(1, 2, 3)):
    """What `basalt` prints in generate mode, with a timing line that differs per run."""
    return ("prompt  : " + " ".join(map(str, prompt)) + "\noutput  : " + " ".join(map(str, ids)) +
            f"\ndecode                   {len(ids)} tokens in {ms} ms  ->  80.00 tok/s\n")
def test_determinism_compares_token_ids_not_stdout_bytes():
    ids = list(range(100, 164))
    t = lambda a, b: V.evaluate(result(greedy_run_1={"stdout_sha256": "a"}, greedy_run_2={"stdout_sha256": "b"}),
                                stdout_text={"greedy_run_1": gen_out(a, 12.5), "greedy_run_2": gen_out(b, 99.9)})
    assert status(t(ids, ids), "deterministic_completion") == V.PASS          # timing lines differ, ids equal
    assert status(t(ids, ids[:-1] + [7]), "deterministic_completion") == V.FAIL
    assert status(V.evaluate(result(greedy_run_1={}, greedy_run_2={})), "deterministic_completion") == V.NA
    assert status(t([], []), "deterministic_completion") == V.NA              # an empty completion is no evidence
def test_parse_generate_stdout_and_eos_behaviour():
    p = V.parse_generate_stdout(gen_out([5, 6, 248046]) + "stray log line\n")
    assert p["prompt"] == [1, 2, 3] and p["output"] == [5, 6, 248046] and p["other_lines"] == 1
    assert V._eos_report([5, 6, 248046], 64)["ended_by"] == "eos"
    assert V._eos_report(list(range(64)), 64)["ended_by"] == "max_new"
    assert V._eos_report([5, 248046, 7], 64)["tokens_after_eos"] == 1
    rows = V.evaluate(result(greedy_run_1={"stdout_sha256": "a", "stderr_sha256": "b", "stderr_bytes": 3}, greedy_run_2={}),
                      stdout_text={"greedy_run_1": gen_out([5, 248046, 7])})
    assert status(rows, "generation_captured_greedy_run_1") == V.FAIL        # the engine kept generating after EOS
def test_stdout_and_stderr_must_be_separate_and_clean():
    m = {"stdout_sha256": "a", "stderr_sha256": "b", "stderr_bytes": 10, "stdout_bytes": 5}
    ok = V.evaluate(result(load=m), stdout_text={"load": gen_out([5])})
    dirty = V.evaluate(result(load=m), stdout_text={"load": gen_out([5]) + "basalt: warn something\n"})
    assert status(ok, "streams_separate_load") == V.PASS and status(dirty, "streams_separate_load") == V.FAIL
    assert status(ok, "one_token_smoke") == V.PASS
def test_tool_call_grammar_matches_the_checkpoint_detector():
    text = "ok\n<tool_call>\n<function=get_weather>\n<parameter=city>\nParis\n</parameter>\n</function>\n</tool_call>"
    assert V.parse_tool_calls(text) == [{"name": "get_weather", "arguments": {"city": "Paris"}}]
    rows = V.evaluate(result(tool_call={"answer_text": text}))
    assert status(rows, "tool_call_parsing") == V.PASS
    assert status(V.evaluate(result(tool_call={"answer_text": "no call"})), "tool_call_parsing") == V.FAIL


def test_structured_json_check():
    assert status(V.evaluate(result(structured_json={"answer_text": '{"city":"Tokyo"}'})), "structured_json") == V.PASS
    assert status(V.evaluate(result(structured_json={"answer_text": "Sure! {"})), "structured_json") == V.FAIL


def test_memory_delta_is_a_threshold_and_residency_is_never_auto_passed():
    ok = {"gpu_before": {"used_mib": 400, "total_mib": 32607}, "gpu_peak_used_mib": 27000, "expect_counts": {}}
    bad = {"gpu_before": {"used_mib": 400, "total_mib": 32607}, "gpu_peak_used_mib": 3000, "expect_counts": {}}
    rows = V.evaluate(result(load=ok))
    assert status(rows, "gpu_memory_delta_threshold") == V.PASS
    assert status(rows, "actual_gpu_weight_residency") == V.NA                 # a large delta is not proof of residency
    assert status(V.evaluate(result(load=bad)), "gpu_memory_delta_threshold") == V.FAIL
    assert status(V.evaluate(result(load=bad)), "actual_gpu_weight_residency") == V.FAIL
def test_unexpected_allocation_is_recorded_as_findings():
    m = {"gpu_before": {"used_mib": 400, "total_mib": 32607}, "gpu_peak_used_mib": 32400, "expect_counts": {},
         "gpu_after_load": {"used_mib": 9000}, "gpu_samples": 5, "expect_lines": {}}
    row = next(r for r in V.evaluate(result(load=m)) if r["check"] == "actual_gpu_weight_residency")
    text = " | ".join(row["allocation_findings"])
    assert "under 512 MiB" in text and "only 8600 MiB allocated after loading" in text and "placement line" in text
    assert status(V.evaluate(result(load=m)), "memory_phases_recorded") == V.PASS
# ------------------------------------------------------------------ prompts and specs
PROMPTS = ROOT / "results" / "firstlight" / "prompts.json"


@pytest.mark.skipif(not PROMPTS.exists(), reason="prompt set not generated")
def test_prompt_set_is_hashed_and_records_template_disagreement():
    p = json.loads(PROMPTS.read_text())
    assert p["tokenizer"]["has_chat_template_in_pack"] is False
    for v in p["prompts"].values():
        assert v["n_tokens"] == len(v["token_ids"]) and len(v["sha256"]) == 64
    assert "get_weather" in p["prompts"]["tool_call"]["text"]
    assert not any(v.get("identical_to_encoder") for v in p["template_vs_encoder"]["basalt_serve_default_template"].values())


FL_SPECS = sorted((ROOT / "recipes" / "foxfire" / "firstlight").glob("fl-*.yaml"))


@pytest.mark.parametrize("path", FL_SPECS, ids=lambda p: p.stem)
def test_first_light_specs_are_gpu_plans_with_declared_variables_and_no_forbidden_targets(path, monkeypatch):
    spec = ex.load_spec(path)
    assert spec["backend"] == "gpu" and spec["authorization_step"] == f"gpu:{spec['id']}"
    for v in spec["variables"]:
        monkeypatch.setenv(v, f"/tmp/{v.lower()}")
    plan = xe.freeze(spec, hash_inputs=False)
    flat = json.dumps(plan.body["commands"]).lower()
    assert not any(t in flat for t in xe.FORBIDDEN_TOKENS)
    assert all(c["argv"][0] not in xe.REMOTE_LAUNCHERS for c in plan.body["commands"])
    assert "--kv-resident" not in flat and "1048576" not in flat           # no streaming, no 1M context at first light
    assert plan.body["resources"]["gpu_memory_gib"] <= 32


def test_first_light_spec_set_exists_and_ids_are_unique():
    ids = [ex.load_spec(p)["id"] for p in FL_SPECS]
    assert len(ids) >= 4 and len(ids) == len(set(ids))
