#!/usr/bin/env python3
"""Campaign G offline reprocessing into an append-only correction (CPU only; reads files, runs nothing, never opens a sqlite).
  python3 tools/wildfire/campaign_g_reprocess.py --raw results/campaign-g-cg-w1-r1/raw/cg-w1-r1 --out results/campaign-g-cg-w1-r1/analysis/correction-1
Part 1: the 8K and 128K s0 context cells (`bench.json` + `bench.server.stdout`) are re-gated with the repaired done-line parser. A cell is
`recovered_no_speculation` only if every contract holds: banner spec=0, ctx and kv read from the banner, one server line per request, per request
tg == client completion_tokens and pp == prompt_tokens within the workload tolerance, end stop or length and equal to the client finish_reason, the
server-done-line gate passes, and the shutdown is clean (`[server] stopped`, returncode 0, not killed). Anything else is `not_recovered` with its reasons.
No MTP measurement exists for either cell (the mtp commands never ran) and none is derived.
Part 2: gridlock_accounting.py re-emits the GL-A, GL-B and GL-C tables with the corrected accounting.
The output directory must be outside `raw/`; an existing file is never overwritten with different bytes (append-only). Exit 0 written, 2 usage or refusal."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import re
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gridlock_accounting as ga  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import spec_counters as sc  # noqa: E402
PP_TOLERANCE = 0.05           # prompt_tokens_deviation the workload contract allows (the cells measured 0.0)
CELLS = [("8K", "gl-m8k-s0-up", 8192), ("128K", "gl-m128k-s0-up", 131072)]
GL_CELLS = ["gl-a-s0-up", "gl-a-mtp2-up", "gl-a-mtp4-up", "gl-b-s0-up", "gl-b-mtp2-up", "gl-b-mtp4-up", "gl-c-s0-up", "gl-c-mtp2-up", "gl-c-mtp4-up"]
BANNER_RE = re.compile(r"^\[server\] \S+\s+ctx=(\d+)\b.*?\bkv=(\w+)\b.*?\bmax-running=(\d+)\b.*?\bspec=(\d+)\b", re.M)
INVARIANCE = ("The 8K arm used FP16 KV and the 128K arm used NVFP4 KV. Their similar server decode rates (284.7 to 297.3 versus 287.8 to 294.8 tok/s) are "
              "encouraging but do not establish context-length invariance under identical precision: context and KV precision changed together. "
              "An FP16-versus-NVFP4 comparison at one context, or the same precision at both contexts, is needed for that claim.")
def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()
def refuse_path(out: pathlib.Path, raw: pathlib.Path) -> str | None:
    o, r = out.resolve(), raw.resolve()
    if o == r or r in o.parents:
        return f"output {o} is inside the raw evidence {r}"
    if "raw" in o.parts and "campaign-g-cg-w1-r1" in o.parts:
        return f"output {o} is under a raw/ evidence directory"
    return None
def write_new(path: pathlib.Path, data: bytes) -> None:
    """Append-only: a file that exists with other bytes is an error, identical bytes are a no-op (a rerun reproduces the output)."""
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(f"{path} exists with different content: corrections are append-only")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
def recover_cell(label: str, cell: str, expect_ctx: int, raw: pathlib.Path) -> dict:
    d = raw / cell
    bench_b, out_b = (d / "bench.json").read_bytes(), (d / "bench.server.stdout").read_bytes()
    bench, text = json.loads(bench_b), out_b.decode()
    reqs = bench["requests"]
    reasons: list[str] = []
    m = BANNER_RE.search(text)
    banner = {"ctx": int(m[1]), "kv": m[2], "max_running": int(m[3]), "spec": int(m[4])} if m else None
    if banner is None:
        reasons.append("no server banner with ctx, kv, max-running and spec")
    else:
        if banner["spec"] != 0:
            reasons.append(f"banner spec={banner['spec']}, not 0")
        if banner["ctx"] != expect_ctx:
            reasons.append(f"banner ctx={banner['ctx']}, cell declares {expect_ctx}")
    lines = sc.parse_done_lines(text)
    srv = [x for x in lines if x["format"] == "server"]
    if len(srv) != len(reqs):
        reasons.append(f"{len(srv)} server done lines for {len(reqs)} requests")
    per = []
    for i, (r, s) in enumerate(zip(reqs, srv)):
        row = {"id": r["id"], "client_completion_tokens": r["completion_tokens"], "server_tg": s["generated"], "client_prompt_tokens": r["prompt_tokens"],
               "server_pp": s["prompt"], "server_decode_tok_s": s["decode_tok_s"], "server_ttft_s": s["ttft_s"], "server_prefill_tok_s": s.get("prefill_tok_s"),
               "end": s["finish"], "client_finish_reason": r["finish_reason"], "client_content_events": r.get("content_events"),
               "client_decode_tok_s_uncorrected": r.get("decode_tok_s"), "tokens_before_first_content_event": r["completion_tokens"] - (r.get("content_events") or 0),
               "prompt_tokens_deviation": r.get("prompt_tokens_deviation")}
        if r.get("status") != 200 or r.get("error"):
            reasons.append(f"request {r['id']}: status {r.get('status')} error {r.get('error')}")
        if s["generated"] != r["completion_tokens"]:
            reasons.append(f"request {r['id']}: server tg {s['generated']} != client completion_tokens {r['completion_tokens']}")
        if s["prompt"] != r["prompt_tokens"] or abs(r.get("prompt_tokens_deviation") or 0) > PP_TOLERANCE:
            reasons.append(f"request {r['id']}: pp {s['prompt']} vs client {r['prompt_tokens']} (deviation {r.get('prompt_tokens_deviation')}) outside the workload tolerance")
        if s["finish"] not in ("stop", "length") or s["finish"] != r["finish_reason"]:
            reasons.append(f"request {r['id']}: server end {s['finish']!r} vs client finish_reason {r['finish_reason']!r}")
        per.append(row)
    recs = [dict(r) for r in reqs]
    sc_attach = sbc.attach_done
    sc_attach(recs, text)
    gate = sbc.done_gate(recs, True, text)
    if gate["result"] != "pass":
        reasons.append(f"done gate {gate['result']}: {gate['reasons']}")
    stop = bench.get("server_stop") or {}
    if "[server] stopped" not in text or stop.get("returncode") != 0 or stop.get("killed_after_grace"):
        reasons.append(f"unclean shutdown: stopped line {'[server] stopped' in text}, server_stop {stop}")
    rates = [s["decode_tok_s"] for s in srv]
    return {"label": label, "cell": cell, "result": "recovered_no_speculation" if not reasons else "not_recovered", "reasons": reasons,
            "banner": banner, "requests": len(reqs), "server_done_lines": len(srv), "done_gate_original": bench.get("done_gate", {}).get("result"),
            "done_gate_reparsed": gate["result"], "shutdown": stop,
            "server_decode_tok_s": {"min": min(rates), "max": max(rates), "mean": sum(rates) / len(rates)} if rates else None,
            "server_prefill_tok_s": {"min": min(x["prefill_tok_s"] for x in srv if "prefill_tok_s" in x), "max": max(x["prefill_tok_s"] for x in srv if "prefill_tok_s" in x)} if any("prefill_tok_s" in x for x in srv) else None,
            "server_ttft_s": {"min": min(x["ttft_s"] for x in srv), "max": max(x["ttft_s"] for x in srv)} if srv else None,
            "per_request": per, "input_sha256": {"bench.json": sha(bench_b), "bench.server.stdout": sha(out_b)},
            "mtp": {"measured": False, "derived": False, "reason": "the mtp command of this plan never ran: the s0 arm failed the done-line gate (parser defect) and the safe-stop rule ended the plan. No MTP figure is derived or implied."}}
def build(raw: pathlib.Path) -> dict:
    cells = [recover_cell(*c, raw) for c in CELLS]
    gl = {}
    for name in GL_CELLS:
        p = raw / name
        if (p / "requests.json").exists() and (p / "server.stdout").exists():
            gl[name] = ga.analyze_cell(json.loads((p / "requests.json").read_text()), (p / "server.stdout").read_text())
    return {"schema": "campaign-g-correction-1", "append_only": True, "supersedes": "none: the original analysis and raw evidence are untouched",
            "source_commit": "ffedbb9", "context_cells": cells, "precision_statement": INVARIANCE, "gridlock_corrected": gl}
def markdown_cells(doc: dict) -> str:
    L = ["# Campaign G analysis correction 1", "", "Append-only. The raw evidence and the files in `analysis/` are unchanged. Generated by `tools/wildfire/campaign_g_reprocess.py`.", "",
         "## Precision and context", "", doc["precision_statement"], "", "## Recovered no-speculation evidence", "",
         "| arm | ctx | kv | spec | requests | server lines | tg = client tokens | decode t/s (server) | prefill t/s | ttft s | gate (orig / reparsed) | result |", "|---|---:|---|---:|---:|---:|---|---|---|---|---|---|"]
    for c in doc["context_cells"]:
        b, r, p, t = c["banner"] or {}, c["server_decode_tok_s"], c["server_prefill_tok_s"], c["server_ttft_s"]
        eq = all(x["server_tg"] == x["client_completion_tokens"] for x in c["per_request"])
        L.append(f"| {c['label']} | {b.get('ctx')} | {b.get('kv')} | {b.get('spec')} | {c['requests']} | {c['server_done_lines']} | {'yes' if eq else 'NO'} | "
                 f"{r['min']:.1f} to {r['max']:.1f} | {p['min']:.0f} to {p['max']:.0f} | {t['min']:.1f} to {t['max']:.1f} | {c['done_gate_original']} / {c['done_gate_reparsed']} | {c['result']} |")
    L += ["", "No MTP measurement exists for the 8K or 128K cells and none is derived: the mtp commands never ran.", "",
          "The client `decode_tok_s` (about 582 at 8K) counts all completion tokens over [first content event, end]; the thinking tokens are generated before the first content event, so that rate is about twice the server rate and is not used here.", "",
          "# GRIDLOCK corrected accounting", "",
          "Per level: `uncorrected` reproduces the original report (tokens over union of first stamp to end). `visible` counts only tokens inferred to be inside that interval (events - 1). `server decode` is the union of [t_end - tg/rate, t_end] with tg from the server line. Cold initialization is a separate column and the warmed rate leaves the cold burst out.", ""]
    for k, v in doc["gridlock_corrected"].items():
        L.append(ga.markdown(k, v).rstrip("\n"))
        L.append("")
    return "\n".join(L) + "\n"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    raw, out = pathlib.Path(a.raw), pathlib.Path(a.out)
    why = refuse_path(out, raw)
    if why:
        print(f"campaign_g_reprocess: refused: {why}", file=sys.stderr)
        return 2
    try:
        doc = build(raw)
        slim = dict(doc, gridlock_corrected={k: {x: y for x, y in v.items() if x != "per_request"} for k, v in doc["gridlock_corrected"].items()})
        files = {"correction.json": (json.dumps(slim, indent=1, sort_keys=True) + "\n").encode(), "CORRECTION.md": markdown_cells(doc).encode()}
        files["gridlock-corrected.json"] = (json.dumps(doc["gridlock_corrected"], indent=1, sort_keys=True) + "\n").encode()
        files["gridlock-corrected.md"] = ("# GRIDLOCK corrected accounting\n\n" + "".join(ga.markdown(k, v) for k, v in doc["gridlock_corrected"].items())).encode()
        files["SHA256SUMS"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
        for k, v in files.items():
            write_new(out / k, v)
    except (OSError, ValueError, KeyError) as e:
        print(f"campaign_g_reprocess: {e}", file=sys.stderr)
        return 2
    return 0
if __name__ == "__main__":
    sys.exit(main())
