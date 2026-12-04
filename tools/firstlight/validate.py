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
EOS_IDS = (248046, 248044)   # generation_config.json eos_token_id: <|im_end|>, <|endoftext|>
FL01_MAX_NEW = {"load": 1, "greedy_run_1": 64, "greedy_run_2": 64}
RESIDENCY_THRESHOLD_MIB = 15_000
PROTOCOL_LINE = re.compile(r"^(prompt  :|output  :|decode |prefill )")


def parse_generate_stdout(text: str) -> dict:
    """`basalt` (generate mode, qwen4exp) prints, once the run has ended (src/models/qwen4exp/cli/report.cpp print_generation):
         prompt  : <ids>      output  : <ids>      decode ... N tokens in X ms      prefill ... tokens in X ms
    The timing lines differ on every run, so stdout bytes are never expected to be identical; the id lists are what is compared."""
    out = {"prompt": None, "output": None, "other_lines": 0}
    for line in text.splitlines():
        if line.startswith("prompt  :"):
            out["prompt"] = [int(x) for x in line.split(":", 1)[1].split()]
        elif line.startswith("output  :"):
            out["output"] = [int(x) for x in line.split(":", 1)[1].split()]
        elif not PROTOCOL_LINE.match(line) and line.strip():
            out["other_lines"] += 1
    return out


def _eos_report(ids: list, max_new: int) -> dict:
    pos = next((i for i, t in enumerate(ids) if t in EOS_IDS), None)
    return {"n": len(ids), "eos_position": pos, "eos_id": ids[pos] if pos is not None else None,
            "tokens_after_eos": (len(ids) - pos - 1) if pos is not None else 0,
            "ended_by": "eos" if pos is not None else "max_new" if len(ids) == max_new else "short_without_eos"}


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


def evaluate(result: dict, prompts: dict | None = None, kv_alloc_model: dict | None = None, stdout_text: dict | None = None) -> list[dict]:
    """`stdout_text`: step name -> the engine's stdout for that step (read from the artifacts by `main`)."""
    stdout_text = stdout_text or {}
    out = []
    steps = {m["step"]: m for m in result.get("measurements", []) if "step" in m}
    out.append(check("all_commands_exited_zero", PASS if result.get("outcome") == "completed" and all(c["returncode"] == 0 for c in result["commands"]) else FAIL,
                     outcome=result.get("outcome")))
    load = steps.get("load")
    if load:
        peak, total = load.get("gpu_peak_used_mib"), (load.get("gpu_before") or {}).get("total_mib")
        base = (load.get("gpu_before") or {}).get("used_mib", 0)
        after_load = (load.get("gpu_after_load") or {}).get("used_mib")
        delta_peak = (peak - base) if peak is not None else None
        over = delta_peak is not None and delta_peak > RESIDENCY_THRESHOLD_MIB
        out.append(check("gpu_memory_delta_threshold", PASS if over else FAIL if peak else NA,
                         baseline_mib=base, peak_mib=peak, total_mib=total,
                         note="a lower bound on allocation only. It does not show that the weights are resident, nor where each category sits"))
        findings = []
        if total and peak and peak > total - 512:
            findings.append(f"peak {peak:.0f} MiB leaves under 512 MiB of {total:.0f} MiB free")
        if after_load is None:
            findings.append("no sample at the end of loading (no load marker seen in stderr)")
        elif (after_load - base) < RESIDENCY_THRESHOLD_MIB:
            findings.append(f"only {after_load - base:.0f} MiB allocated after loading: below the expected weight footprint")
        placement = (load.get("expect_lines") or {}).get("experts live in VRAM")
        if not placement:
            findings.append("the engine's own expert placement line ('experts live in VRAM ...') was not captured")
        out.append(check("actual_gpu_weight_residency", NA if over else FAIL if peak else NA,
                         baseline_mib=base, after_load_mib=after_load, peak_mib=peak,
                         expected_weights_gib="20.06 (+0.275 MTP); part of the experts may live in host RAM",
                         engine_placement_lines=placement, allocation_findings=findings,
                         gpu_processes_at_peak=load.get("gpu_processes_at_peak"),
                         note="never passed automatically: a person reconciles the engine's placement line with the sampled allocation per category (VRAM_BUDGET.md)"))
        phases = load.get("gpu_before") and after_load is not None and peak is not None and load.get("gpu_samples")
        out.append(check("memory_phases_recorded", PASS if phases else NA,
                         before=load.get("gpu_before"), after_load=load.get("gpu_after_load"), peak=peak, samples=load.get("gpu_samples"),
                         interval_s=load.get("smi_interval_s"), note="nvidia-smi samples: a transient peak shorter than the interval is not seen"))
        for label, pat in (("native_nvfp4_expert_dispatch", "nvfp4|NVFP4"), ("ple_lookup", "ple|PLE"), ("gdn_execution", "gdn|GDN"),
                           ("qsa_execution", "qsa|QSA"), ("hyper_connection_hc8", "hc8")):
            n = (load.get("expect_counts") or {}).get(pat)
            out.append(check(label, NA if n is None else PASS if n > 0 else FAIL, pattern=pat, stderr_matches=n,
                             note="log evidence only: shows the component is reported, not that its output is correct"))
        smoke = parse_generate_stdout(stdout_text["load"]) if "load" in stdout_text else None
        out.append(check("one_token_smoke", NA if smoke is None else PASS if smoke["output"] and len(smoke["output"]) == 1 else FAIL,
                         output=smoke["output"] if smoke else None,
                         note="one generated token is evidence that the pipeline ran, not that the token is right"))
    else:
        out.append(check("actual_gpu_weight_residency", NA, reason="no `load` measurement"))
    a, b = steps.get("greedy_run_1"), steps.get("greedy_run_2")
    pa = parse_generate_stdout(stdout_text["greedy_run_1"]) if "greedy_run_1" in stdout_text else None
    pb = parse_generate_stdout(stdout_text["greedy_run_2"]) if "greedy_run_2" in stdout_text else None
    have = bool(pa and pb and pa["output"] and pb["output"])
    same = have and pa["prompt"] == pb["prompt"] and pa["output"] == pb["output"]
    out.append(check("deterministic_completion", NA if not have else PASS if same else FAIL,
                     outputs=[x["output"] for x in (pa, pb) if x],
                     note="the generated token id lists are compared; stdout bytes are not (the timing lines differ on every run)"))
    for name, parsed in (("greedy_run_1", pa), ("greedy_run_2", pb)):
        if parsed and parsed["output"] is not None:
            rep = _eos_report(parsed["output"], FL01_MAX_NEW[name])
            ok = rep["tokens_after_eos"] == 0 and rep["ended_by"] != "short_without_eos"
            out.append(check(f"generation_captured_{name}", PASS if ok else FAIL, **rep, output_ids=parsed["output"],
                             note="`--eos-ids` stops the run at the first EOS id; ending by EOS or by --max-new are both valid observations"))
    for name, m in (("load", load), ("greedy_run_1", a), ("greedy_run_2", b)):
        if m:
            sep = m.get("stderr_bytes", 0) > 0 and m.get("stdout_sha256") != m.get("stderr_sha256")
            stray = parse_generate_stdout(stdout_text[name])["other_lines"] if name in stdout_text else None
            out.append(check(f"streams_separate_{name}", NA if stray is None else PASS if sep and stray == 0 else FAIL,
                             stdout_bytes=m.get("stdout_bytes"), stderr_bytes=m.get("stderr_bytes"), stray_stdout_lines=stray))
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
    ap.add_argument("--json", help="write the full evidence rows here")
    a = ap.parse_args(argv)
    res = json.loads(pathlib.Path(a.result).read_text())
    texts = {}
    for path in res.get("artifacts", {}):
        if path.endswith(".stdout") and pathlib.Path(path).exists():
            texts[pathlib.Path(path).stem] = pathlib.Path(path).read_text(errors="replace")
    rows = evaluate(res, json.loads(pathlib.Path(a.prompts).read_text()) if a.prompts else None, stdout_text=texts)
    for r in rows:
        print(f"{r['status']:12} {r['check']}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rows, indent=1, default=str) + "\n")
    return 1 if any(r["status"] == FAIL for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
