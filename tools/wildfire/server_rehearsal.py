#!/usr/bin/env python3
"""CPU rehearsal of patch 0002 against the real serve package in --mock-engine mode (no engine, no GPU, nice 19, /tmp port, cleaned up).
Applies the patch to a copy of third_party/basalt, then runs tools/firstlight/serve_probe_v3.py twice: with BASALT_QWEN4_ENCODER_DIR (the
`injection` check must pass) and without (the negative control: the check must fail). The mock tokenizer is byte-level, so this validates
plumbing and the injection property only; it is never qualification evidence.
    server_rehearsal.py --third-party DIR --checkpoint DIR --out results/wildfire/server_rehearsal.json [--python PY] [--port 18391]"""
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

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATCH = ROOT / "patches" / "basalt" / "0002-serve-authoritative-qwen4-encoder.patch"
PROBE = ROOT / "tools" / "firstlight" / "serve_probe_v3.py"


def run_probe(label, work, python, port, env_extra):
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1", **env_extra}
    prompts = work / "prompts.json"
    prompts.write_text(json.dumps({"prompts": {}}))
    cmd = ["nice", "-n", "19", python, str(PROBE), "--label", label, "--prompts", str(prompts), "--port", str(port), "--checks", "injection",
           "--ready-timeout", "120", "--grace", "20", "--server-log-dir", str(work / "logs"), "--",
           "nice", "-n", "19", python, "-m", "serve.server", "--mock-engine", "--host", "127.0.0.1", "--port", str(port)]
    r = subprocess.run(cmd, cwd=work / "basalt", env=env, capture_output=True, text=True, timeout=300)
    steps = [json.loads(l.split("FOXFIRE_MEASURE ", 1)[1]) for l in r.stdout.splitlines() if l.startswith("FOXFIRE_MEASURE ")]
    return {"returncode": r.returncode, "steps": steps, "stderr_tail": r.stderr[-400:]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--third-party", required=True, help="third_party/basalt (read only; copied)")
    ap.add_argument("--checkpoint", required=True, help="directory holding encoding_qwen4.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--port", type=int, default=18391)
    a = ap.parse_args(argv)
    work = pathlib.Path(tempfile.mkdtemp(prefix="wildfire-rehearsal-"))
    try:
        (work / "basalt").mkdir()
        arch = subprocess.run(["git", "-C", a.third_party, "archive", "HEAD"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(work / "basalt")], input=arch, check=True)
        subprocess.run(["git", "init", "-q"], cwd=work / "basalt", check=True)
        subprocess.run(["git", "apply", str(PATCH)], cwd=work / "basalt", check=True)
        enc = pathlib.Path(a.checkpoint) / "encoding_qwen4.py"
        candidate = run_probe("candidate", work, a.python, a.port, {"BASALT_QWEN4_ENCODER_DIR": a.checkpoint})
        control = run_probe("control_no_encoder_dir", work, a.python, a.port + 1, {})
        def inj(r):
            return next((s for s in r["steps"] if s["step"] == "injection"), {})
        result = {
            "kind": "mock-engine server rehearsal (CPU, plumbing only; mock tokenizer output is not qualification)",
            "patch_sha256": hashlib.sha256(PATCH.read_bytes()).hexdigest(),
            "encoder_sha256": hashlib.sha256(enc.read_bytes()).hexdigest(),
            "candidate": candidate, "control": control,
            "candidate_injection_all_ok": inj(candidate).get("all_ok") is True,
            "control_injection_fails": inj(control).get("all_ok") is not True,
            "template_labelled_diagnostic": inj(candidate).get("template_labelled_diagnostic") is True,
            "shutdown_clean": all(any(s["step"] == "shutdown" and not s.get("killed_after_grace") for s in r["steps"]) for r in (candidate, control)),
        }
        result["passed"] = all(result[k] for k in ("candidate_injection_all_ok", "control_injection_fails", "template_labelled_diagnostic", "shutdown_clean"))
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps({k: v for k, v in result.items() if k not in ("candidate", "control")}, indent=2))
        return 0 if result["passed"] else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
