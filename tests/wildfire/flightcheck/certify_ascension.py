"""End-to-end certification of the ASCENSION Part E follow-up plans (E-A3 corrected 32K arm, E-B3 128K arm) against the CPU stub, plus the negative that the FLIGHTCHECK E-A v2 q/lat cells now fail.
  python tests/wildfire/flightcheck/certify_ascension.py [--only E-A3,E-B3] [--out results/wildfire/wildfire2/flightcheck/ascension/certification-v3.json]
The plan runs through the real controller (campaign.Controller) with the stub engine, which applies the server's context admission check (HTTP 400 over context) and the actual Qwen4 encoder counts of
the retrieval prompts. Every step must exit 0, every evidence output the plan names must exist, every task request must be answered with 200."""
from __future__ import annotations
import argparse
import datetime
import json
import pathlib
import subprocess
import sys
import tempfile
import shutil
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import certify as ce  # noqa: E402
import plan_runner as pr  # noqa: E402
ORDER = ["E-A3", "E-B3"]
CERT = REPO / "results" / "wildfire" / "wildfire2" / "flightcheck" / "ascension" / "certification-v3.json"
CHUNKS = (256, 1024, 2048, 4096, 8192)
def task_reports(rr: "pr.RunResult", gate: str) -> dict:
    out = {}
    for c in rr.commands:
        if c.startswith(("wf2e-q-", "wf2e-lat-")):
            rep = json.loads(rr.path(c, "report.json").read_text())
            st = {k: v["status"] for k, v in rep["requests"].items()}
            srv = rr.path(c, "server.stdout") if rr.path(c, "server.stdout").exists() else None
            out[c] = {"statuses": st, "all_200": bool(st) and all(v == 200 for v in st.values()), "refused": rep.get("refused_requests"),
                      "prompt_tokens": {k: (v.get("usage") or {}).get("prompt_tokens") for k, v in rep["requests"].items()},
                      "server_error_lines": srv.read_text().count("end=error") if srv else None, "clean_stop": (rep.get("server_stop") or {}).get("clean")}
    return out
def analysis(rr: "pr.RunResult", gate: str) -> dict:
    tr = task_reports(rr, gate)
    a = {"task_cells": tr, "task_cells_all_200": bool(tr) and all(v["all_200"] and not v["refused"] and v["clean_stop"] for v in tr.values())}
    if gate == "E-A3":
        want = {f"wf2e-{k}-32k-c{c}-upgl" for c in CHUNKS for k in ("q", "lat")}
        a["cells_expected"] = sorted(want)
        a["ok"] = a["task_cells_all_200"] and set(tr) == want and all(max(v["prompt_tokens"].values()) <= 32768 for v in tr.values())
    else:
        vr = {}
        for c in CHUNKS:
            cell = f"wf2e-128k-c{c}-upgl"
            v = json.loads(rr.path(f"{cell}-vram", "vram.json").read_text())
            s = json.loads(rr.path(f"wf2e-128k-c{c}-sum", "summary.json").read_text())
            vr[cell] = {"samples": v["samples"], "min_free_mib": v["min_free_mib"], "reserve_ok_1024": v["min_free_mib"] >= 1024, "prefill_tok_s_median": s["prefill_tok_s_median"], "clean_stop": s["clean_stop"]}
        a["bench_cells"] = vr
        a["ok"] = a["task_cells_all_200"] and len(tr) == 5 and all(x["reserve_ok_1024"] and x["clean_stop"] for x in vr.values()) \
            and all(set(v["prompt_tokens"]) == {"rt-128k-d25-v3", "rt-128k-d75-v3"} and max(v["prompt_tokens"].values()) > 130000 for v in tr.values())
    return a
def v2_negative(tmp: pathlib.Path) -> dict:
    """The FLIGHTCHECK E-A v2 latency cell at chunk 256 through the same stub: its 64.8K prompts are refused (HTTP 400) and the cell fails (task_eval exits 1)."""
    sb = ce.sandbox(tmp, "E-A")
    try:
        rr = pr.run(sb, "E-A", ["wf2e-lat-c256-upgl"], "flightcheck")
        rc = rr.commands.get("wf2e-lat-c256-upgl", {}).get("returncode")
        rep = json.loads(rr.path("wf2e-lat-c256-upgl", "report.json").read_text()) if rr.path("wf2e-lat-c256-upgl", "report.json").exists() else {}
        st = {k: v["status"] for k, v in (rep.get("requests") or {}).items()}
        return ce.neg("FLIGHTCHECK E-A v2 lat cell (rt-32k prompts of 64.8K tokens at 40,960) through the stub", "HTTP 400 for both prompts and a failed step (rc 1)",
                      f"rc {rc}, statuses {st}", rc == 1 and st and all(v == 400 for v in st.values()))
    finally:
        sb.cleanup()
def certify(only: list[str] | None = None, workdir: pathlib.Path | None = None, log=print) -> dict:
    only = only or ORDER
    base = pathlib.Path(tempfile.mkdtemp(prefix="asc-cert-", dir=workdir))
    cert = {"schema": "foxfire-ascension-fc-certification-v1", "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "git_head": subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
            "controller_sha256": pr.sha256_file(REPO / "tools/wildfire/campaign.py"), "substituted_components": pr.SUBSTITUTIONS, "plans": {}, "negatives": []}
    for gate in ORDER:
        if gate not in only:
            continue
        log(f"== {gate}")
        sb = ce.sandbox(pathlib.Path(tempfile.mkdtemp(prefix=f"asc-{gate}-", dir=base)), gate)
        try:
            rec = ce.positive(sb, gate, None, "ascension")
            rec["analysis"] = analysis(rec["_rr"], gate)
            rec["ok"] = rec["ok"] and rec["analysis"]["ok"]
            cert["plans"][rec["plan_id"]] = ce.finish(rec)
            log(f"   ok={rec['ok']} steps={rec['steps_run']}/{rec['steps_in_spec']} wall={rec['wall_s']} s")
        finally:
            sb.cleanup()
    cert["negatives"].append(v2_negative(pathlib.Path(tempfile.mkdtemp(prefix="asc-neg-", dir=base))))
    cert["negatives_all_caught"] = all(n["caught"] for n in cert["negatives"])
    cert["all_ok"] = all(p["ok"] for p in cert["plans"].values()) and cert["negatives_all_caught"] and len(cert["plans"]) == len(only)
    shutil.rmtree(base, ignore_errors=True)
    return cert
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only")
    ap.add_argument("--out", default=str(CERT))
    a = ap.parse_args(argv)
    cert = certify(a.only.split(",") if a.only else None)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cert, indent=1, sort_keys=True) + "\n")
    print(f"all_ok={cert['all_ok']} negatives_all_caught={cert['negatives_all_caught']} -> {out}")
    return 0 if cert["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
