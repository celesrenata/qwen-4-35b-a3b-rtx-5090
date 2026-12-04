"""Baseline harness: allocation precheck, step summary on the real FL-01 files, the run wrapper with a fake nvidia-smi and a fake engine, cold start on one file."""
import json
import os
import pathlib
import stat
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import baseline_harness as bh  # noqa: E402

FL01 = ROOT / "results" / "firstlight" / "fl-01-r2" / "fl-01"


def test_precheck_refuses_without_measured_calibration():
    r = bh.precheck(131072, "fp16", None, 32768, "fp16", 31744, 2048)
    assert r["allowed"] is False and "not demonstrated" in r["reason"]


def test_precheck_adds_the_models_difference_to_the_measured_peak():
    r = bh.precheck(262144, "fp16", 21700.0, 8192, "fp16", 31744, 2048)
    assert r["allowed"] and abs(r["predicted_peak_mib"] - (21700 + r["model_delta_mib"])) < 1e-6
    assert 5800 < r["model_delta_mib"] < 5900                      # kv_alloc: 6.30 GiB at 256K minus 0.58 GiB at 8K
    assert bh.precheck(262144, "fp16", 28000.0, 8192, "fp16", 31744, 2048)["allowed"] is False
    assert bh.precheck(8192, "nvfp4", 21700.0, 8192, "fp16", 31744, 2048)["model_delta_mib"] < 0     # a smaller cache needs less


def test_summarize_the_real_fl01_step():
    s = bh.summarize_step((FL01 / "greedy_run_1.stdout").read_text(), (FL01 / "greedy_run_1.stderr").read_text(), (FL01 / "greedy_run_1.stdout.gpu.jsonl").read_text())
    assert s["decode_tokens"] == 55 and s["decode_tok_s"] == 258.07 and s["prefill_tokens"] == 32 and s["ttft_ms"] == 3015.2
    assert s["expert_residency"]["vram_pct"] == 100 and s["expert_residency"]["file_pct"] == 0
    assert s["prefill_h2d"] == {"chunks": 1, "experts_streamed": 60, "by_dma": 60}
    assert s["pcie_probe_gb_s"] == 28.2 and s["gpu_mib"]["max"] > 20000
    assert "power_w" not in s                                      # FIRST LIGHT sampled memory only; the harness adds power, clocks, temperature
    assert s["speculation"]["eos_truncated_tokens"] == 1 and s["speculation"]["violations"] == []


def test_proc_status_reads_rss_and_hwm(tmp_path):
    d = tmp_path / "42"
    d.mkdir()
    (d / "status").write_text("Name:\tbasalt\nVmHWM:\t  2048 kB\nVmRSS:\t  1024 kB\n")
    assert bh.proc_status_kib(42, str(tmp_path)) == {"VmHWM": 2048, "VmRSS": 1024}
    assert bh.proc_status_kib(43, str(tmp_path)) == {}


def test_fadvise_only_regular_files(tmp_path):
    f = tmp_path / "pack.bin"
    f.write_bytes(b"x" * 4096)
    r = bh.fadvise_dontneed(str(f))
    assert r["path"] == str(f) and (r["applied"] is True or "unavailable" in r["reason"])
    with pytest.raises(SystemExit):
        bh.fadvise_dontneed(str(tmp_path))


def _fake_smi(tmp_path):
    p = tmp_path / "smi"
    p.write_text('#!/bin/sh\ncase "$*" in\n *query-compute-apps*) ;;\n *) echo "1500, 32607, 12, 310.5, 2400, 14000, 55" ;;\nesac\n')
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


def _run(tmp_path, extra, engine):
    env = {**os.environ, "FL_NVIDIA_SMI": _fake_smi(tmp_path)}
    cmd = [sys.executable, str(ROOT / "tools/wildfire/baseline_harness.py"), "run", *extra, "--step", "s", "--smi-interval", "0.1",
           "--stdout-file", str(tmp_path / "s.stdout"), "--stderr-file", str(tmp_path / "s.stderr"), "--", *engine]
    return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60, cwd=ROOT)


def _measures(out):
    return [json.loads(line[len("FOXFIRE_MEASURE "):]) for line in out.splitlines() if line.startswith("FOXFIRE_MEASURE ")]


def test_run_wrapper_records_power_clocks_temperature_and_host_rss(tmp_path):
    marker = tmp_path / "engine_ran"
    r = _run(tmp_path, [], [sys.executable, "-c", f"import time,pathlib;pathlib.Path({str(marker)!r}).write_text('1');time.sleep(0.6);print('output  : 1')"])
    assert r.returncode == 0, r.stderr
    ms = _measures(r.stdout)
    assert marker.exists() and any("host_rss_peak_mib" in m for m in ms)
    rows = [json.loads(x) for x in (tmp_path / "s.stdout.gpu.jsonl").read_text().splitlines()]
    assert rows and rows[0]["power_w"] == 310.5 and rows[0]["sm_clock_mhz"] == 2400 and rows[0]["temp_c"] == 55 and rows[0]["used_mib"] == 1500


def test_guard_without_calibration_skips_and_never_starts_the_engine(tmp_path):
    marker = tmp_path / "engine_ran"
    r = _run(tmp_path, ["--guard-context", "262144", "--guard-calib-gpu-jsonl", str(tmp_path / "missing.jsonl"), "--guard-calib-context", "32768"],
             [sys.executable, "-c", f"import pathlib;pathlib.Path({str(marker)!r}).write_text('1')"])
    assert r.returncode == 0 and not marker.exists()
    assert any("skipped" in m for m in _measures(r.stdout))


def test_guard_with_calibration_allows_the_engine(tmp_path):
    cal = tmp_path / "cal.jsonl"
    cal.write_text(json.dumps({"used_mib": 22500.0}) + "\n")
    marker = tmp_path / "engine_ran"
    r = _run(tmp_path, ["--guard-context", "131072", "--guard-calib-gpu-jsonl", str(cal), "--guard-calib-context", "32768"],
             [sys.executable, "-c", f"import pathlib;pathlib.Path({str(marker)!r}).write_text('1')"])
    assert r.returncode == 0 and marker.exists()
    assert [m for m in _measures(r.stdout) if "precheck" in m][0]["precheck"]["allowed"] is True


def test_cold_flag_touches_only_the_named_file(tmp_path):
    pack = tmp_path / "pack"
    pack.write_bytes(b"y" * 8192)
    r = _run(tmp_path, ["--cold", str(pack)], [sys.executable, "-c", "pass"])
    assert r.returncode == 0 and any(m.get("cold_start", {}).get("path") == str(pack) for m in _measures(r.stdout))
