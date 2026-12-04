#!/usr/bin/env python3
"""CPU rehearsal of the server-bearing campaign plans (wf-02, wf-04) against the REAL serve package in --mock-engine mode.
No engine, no GPU: CUDA_VISIBLE_DEVICES is empty, everything runs under `nice -n 19`, the server listens on a /tmp port, and the working directory (a patched copy of
third_party/basalt) is removed afterwards. The probe command lines come from the frozen specs (probe script, --checks, --label, --max-tokens), so the checks the campaign
will run are the checks rehearsed; only the server command and the port are replaced. The mock tokenizer is byte-level and the mock engine produces no model output:
this validates plumbing, endpoints and shutdown. It never marks a model-quality field as passed, and `quality_fields_passed` is recorded as false.
    campaign_server_rehearsal.py --third-party DIR --checkpoint DIR --out results/wildfire/campaign/server_rehearsal.json [--python PY] [--port 18491]"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATCH = ROOT / "patches" / "basalt" / "0002-serve-authoritative-qwen4-encoder.patch"
SPECS = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign"
PLANS = {"wf-02-mtp-speculation": False, "wf-04-fl03-v2-token-parity": True}     # plan -> needs the encoder directory (candidate server)


def probe_argv(cmd: dict, port: int, python: str, work: pathlib.Path) -> list[str]:
    a = cmd["argv"]
    head = a[a.index("tools/firstlight/serve_probe_v2.py" if "tools/firstlight/serve_probe_v2.py" in a else "tools/firstlight/serve_probe_v3.py"):a.index("--")]
    out, i = [], 1
    while i < len(head):
        k = head[i]
        if k in ("--label", "--checks", "--max-tokens"):
            out += [k, head[i + 1]]
            i += 2
        elif k == "--port":
            out += [k, str(port)]
            i += 2
        elif k in ("--prompts",):
            out += [k, str(ROOT / head[i + 1])]
            i += 2
        else:
            i += 2 if k in ("--mkdir", "--server-log-dir") else 1
    script = ROOT / head[0]
    return (["nice", "-n", "19", python, str(script)] + out +
            ["--mkdir", str(work / "home"), "--server-log-dir", str(work / "logs"), "--ready-timeout", "120", "--grace", "20", "--",
             "nice", "-n", "19", python, "-m", "serve.server", "--mock-engine", "--host", "127.0.0.1", "--port", str(port)])


def run_cmd(cmd: dict, port: int, python: str, work: pathlib.Path, encoder: str | None) -> dict:
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(work / "home")}
    env.pop("BASALT_QWEN4_ENCODER_DIR", None)
    if encoder:
        env["BASALT_QWEN4_ENCODER_DIR"] = encoder
    r = subprocess.run(probe_argv(cmd, port, python, work), cwd=work / "basalt", env=env, capture_output=True, text=True, timeout=600)
    steps = [json.loads(l.split("FOXFIRE_MEASURE ", 1)[1]) for l in r.stdout.splitlines() if l.startswith("FOXFIRE_MEASURE ")]
    return {"command": cmd["id"], "returncode": r.returncode, "steps": steps, "stderr_tail": r.stderr[-300:]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--third-party", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--port", type=int, default=18491)
    a = ap.parse_args(argv)
    work = pathlib.Path(tempfile.mkdtemp(prefix="wildfire-campaign-rehearsal-"))
    try:
        (work / "basalt").mkdir()
        arch = subprocess.run(["git", "-C", a.third_party, "archive", "HEAD"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(work / "basalt")], input=arch, check=True)
        subprocess.run(["git", "init", "-q"], cwd=work / "basalt", check=True)
        subprocess.run(["git", "apply", str(PATCH)], cwd=work / "basalt", check=True)
        results, port = {}, a.port
        for plan, needs_encoder in PLANS.items():
            spec = yaml.safe_load((SPECS / f"{plan}.yaml").read_text())
            results[plan] = []
            for cmd in [c for c in spec["commands"] if "--label" in c["argv"]]:
                results[plan].append(run_cmd(cmd, port, a.python, work, a.checkpoint if needs_encoder else None))
                port += 1
        steps = lambda plan: [s for r in results[plan] for s in r["steps"]]
        stepnames = lambda plan: {s["step"] for s in steps(plan)}
        from_plan = lambda plan, name: next((s for s in steps(plan) if s["step"] == name), {})
        res = {
            "kind": "mock-engine rehearsal of the campaign's server plans (CPU, plumbing only; mock tokenizer output is not qualification)",
            "patch_sha256": hashlib.sha256(PATCH.read_bytes()).hexdigest(),
            "encoder_sha256": hashlib.sha256((pathlib.Path(a.checkpoint) / "encoding_qwen4.py").read_bytes()).hexdigest(),
            "cuda_visible_devices": "", "nice": 19, "workdir": "temporary directory, removed in the finally block (a leftover prints a warning)", "quality_fields_passed": False, "results": results,
            "wf02_steps_present": sorted(stepnames("wf-02-mtp-speculation")), "wf04_steps_present": sorted(stepnames("wf-04-fl03-v2-token-parity")),
            "wf04_injection_all_ok": from_plan("wf-04-fl03-v2-token-parity", "injection").get("all_ok") is True,
            "wf04_tokenize_all_equal": from_plan("wf-04-fl03-v2-token-parity", "tokenize").get("all_equal"),
            "shutdown_clean": all(any(s["step"] == "shutdown" and not s.get("killed_after_grace") for s in r["steps"]) for p in results.values() for r in p),
        }
        res["plumbing_ok"] = all(r["returncode"] == 0 for p in results.values() for r in p) and res["shutdown_clean"]
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n")
        print(json.dumps({k: v for k, v in res.items() if k != "results"}, indent=1))
        return 0 if res["plumbing_ok"] else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
        res_dir_gone = not work.exists()
        if not res_dir_gone:
            print("WARNING: work directory still exists", work, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
