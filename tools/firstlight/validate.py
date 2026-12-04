#!/usr/bin/env python3
"""Evaluate a FIRST LIGHT result.json (written by tools/quantize/executor.py) against the checklist. CPU only.

Every check returns passed, failed or unevaluable with the evidence it used. A check whose evidence is absent is
`unevaluable`, never `passed`. Acceptance is reported here and nowhere else: the executor records criteria but does not
judge them (`acceptance_evaluated: false`).

    validate.py RESULT.json [--prompts results/firstlight/prompts.json] [--kv-model nvfp4]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
CALL_RE = re.compile(r"<tool_call>\r?\n<function=(?P<name>.*?)>\r?\n(?P<body>.*?)</function>\r?\n</tool_call>", re.DOTALL)
ARG_RE = re.compile(r"(?:^|\r?\n)<parameter=(?P<key>.*?)>\r?\n(?P<value>.*?)\r?\n</parameter>", re.DOTALL)
PASS, FAIL, NA = "passed", "failed", "unevaluable"


def parse_tool_calls(text: str) -> list[dict]:
    """Same grammar as the checkpoint's qwen4_detector.py (_CALL_RE, _ARG_RE), without its SGLang dependency."""
    calls = []
    for m in CALL_RE.finditer(text):
        args = {g["key"]: g["value"] for g in (x.groupdict() for x in ARG_RE.finditer(m["body"]))}
        calls.append({"name": m["name"], "arguments": args})
    return calls


def _m(result: dict, step: str) -> dict | None:
    for m in result.get("measurements", []):
        if m.get("step") == step:
            return m
    return None


def check(name, status, **evidence):
    return {"check": name, "status": status, **evidence}


def evaluate(result: dict, prompts: dict | None = None, kv_alloc_model: dict | None = None) -> list[dict]:
    out = []
    steps = {m["step"]: m for m in result.get("measurements", []) if "step" in m}
    out.append(check("all_commands_exited_zero", PASS if result.get("outcome") == "completed" and all(c["returncode"] == 0 for c in result["commands"]) else FAIL,
                     outcome=result.get("outcome")))
    load = steps.get("load")
    if load:
        peak, total = load.get("gpu_peak_used_mib"), (load.get("gpu_before") or {}).get("total_mib")
        base = (load.get("gpu_before") or {}).get("used_mib", 0)
        out.append(check("actual_gpu_weight_residency", PASS if peak and total and peak - base > 15_000 else FAIL if peak else NA,
                         baseline_mib=base, peak_mib=peak, total_mib=total, expected_weights_gib="20.06 (+0.275 MTP)",
                         note="peak minus baseline includes KV, windows and the CUDA context; the engine's own load lines give the weight figure"))
        for label, pat in (("native_nvfp4_expert_dispatch", "nvfp4|NVFP4"), ("ple_lookup", "ple|PLE"), ("gdn_execution", "gdn|GDN"),
                           ("qsa_execution", "qsa|QSA"), ("hyper_connection_hc8", "hc8")):
            n = (load.get("expect_counts") or {}).get(pat)
            out.append(check(label, NA if n is None else PASS if n > 0 else FAIL, pattern=pat, stderr_matches=n,
                             note="log evidence only: shows the component is reported, not that its output is correct"))
    else:
        out.append(check("actual_gpu_weight_residency", NA, reason="no `load` measurement"))
    a, b = steps.get("greedy_run_1"), steps.get("greedy_run_2")
    out.append(check("deterministic_completion", NA if not (a and b) else PASS if a["stdout_sha256"] == b["stdout_sha256"] and a["stdout_bytes"] > 0 else FAIL,
                     hashes=[x["stdout_sha256"] for x in (a, b) if x]))
    on, off = steps.get("mtp_on"), steps.get("mtp_off")
    out.append(check("mtp_on_vs_off_output", NA if not (on and off) else PASS if on["stdout_sha256"] == off["stdout_sha256"] else FAIL,
                     note="engine docs: a greedy answer can fork after some tokens when the batch shape changes; a mismatch is reported with its position by the operator, not auto-failed as a defect"))
    sj = steps.get("structured_json")
    if sj and sj.get("answer_text") is not None:
        try:
            json.loads(sj["answer_text"].strip())
            out.append(check("structured_json", PASS))
        except json.JSONDecodeError as e:
            out.append(check("structured_json", FAIL, error=str(e)))
    else:
        out.append(check("structured_json", NA))
    tc = steps.get("tool_call")
    if tc and tc.get("answer_text") is not None:
        calls = parse_tool_calls(tc["answer_text"])
        ok = len(calls) == 1 and calls[0]["name"] == "get_weather" and "city" in calls[0]["arguments"]
        out.append(check("tool_call_parsing", PASS if ok else FAIL, calls=calls))
    else:
        out.append(check("tool_call_parsing", NA))
    kv = steps.get("kv_allocation")
    out.append(check("actual_native_kv_allocation", NA if not kv else PASS if kv.get("measured_kv_bytes") else FAIL,
                     derived_model=kv_alloc_model, measured=kv.get("measured_kv_bytes") if kv else None,
                     note="compare measured against docs/KV_ALLOCATION_MODEL.md; a gap larger than the model's granule bound is a finding"))
    sd = steps.get("shutdown")
    out.append(check("graceful_shutdown", NA if not sd else PASS if sd.get("signalled") and not sd.get("killed_after_grace") and sd.get("returncode") in (0, 130, -2) else FAIL,
                     exit_latency_s=sd.get("exit_latency_s") if sd else None))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("result")
    ap.add_argument("--prompts")
    a = ap.parse_args(argv)
    res = json.loads(pathlib.Path(a.result).read_text())
    rows = evaluate(res, json.loads(pathlib.Path(a.prompts).read_text()) if a.prompts else None)
    for r in rows:
        print(f"{r['status']:12} {r['check']}")
    return 1 if any(r["status"] == FAIL for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
