#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE occupied-context GRIDLOCK client: agent_load.py's `conc` bursts with OCCUPIED long prompts instead of 50-token ones. (BREAKOUT's "16K" cells configured a 16,384-token
context and sent 50-token prompts: occupied context 562. Here the context is filled, and the number of tokens each session actually holds is measured.)
The prompts are built client-side by the pinned workload generator (gen_spec_workloads.build_item, a pure function of its arguments; no tokenizer is needed), one different `novel_code`
prompt per session (agent i uses variant k=i, so no two sessions share a prefix the prompt cache could reuse), at the padding length that puts the prompt near the target: the length
table `BLOCKS` is the linear fit of the six calibrated novel_code items of results/wildfire/firebreak/workloads (7,668 / 32,233 / 130,559 tokens at 18 / 75 / 301 blocks). The ACTUAL prompt and
completion tokens come from the server's usage and done lines and are what every report uses; the target is a request, never a measurement.
  occ_load.py --target-context 16384 [--max-new 512] -- <agent_load.py arguments: --base-url URL --out DIR --burst conc --levels 1,2,4,6 --repeats N --seed S --workloads DIR -- SERVER_COMMAND>
agent_load.main runs unchanged (server lifecycle, bursts, requests.json, report.json); this wrapper replaces only the burst prompts and also writes DIR/outputs.json: per request the sha256 and
head of the generated text, for the U7-versus-BATCH-A output comparison (`outputs_compare` in convergence_validate.py)."""
from __future__ import annotations
import hashlib
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent_load as al  # noqa: E402
import gen_spec_workloads as gw  # noqa: E402
CLS = "novel_code"
CAL = ((18, 7668), (75, 32233), (301, 130559))        # (padding blocks, prompt tokens) of novel_code-8K-0 / 32K-0 / 128K-0 in workloads.json
def blocks_for(prompt_tokens: int) -> int:
    """Padding blocks for about `prompt_tokens` tokens: linear interpolation in the calibrated table (the measured count, not this, is what is reported)."""
    pts = sorted(CAL)
    a, b = next(((p, q) for p, q in zip(pts, pts[1:]) if prompt_tokens <= q[1]), (pts[-2], pts[-1]))
    return max(2, round(a[0] + (prompt_tokens - a[1]) * (b[0] - a[0]) / (b[1] - a[1])))
def occupied_messages(target_context: int, max_new: int, agent: int) -> tuple[str, list[dict], int]:
    """(item name, messages, max_new): the prompt is sized so that prompt + max_new is about `target_context` (the chat template adds a few tokens)."""
    n = blocks_for(max(1024, target_context - max_new - 40))
    label = f"occ{target_context // 1024}K"
    msgs, _ref = gw.build_item(CLS, label, agent, n, 0)
    return f"{CLS}-{label}-k{agent}-n{n}", msgs, max_new
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tgt, max_new = None, al.DECODE_MAX_NEW
    rest = []
    i = 0
    while i < len(argv):
        if argv[i] == "--target-context":
            tgt = int(argv[i + 1])
            i += 2
        elif argv[i] == "--max-new":
            max_new = int(argv[i + 1])
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if not tgt or tgt < 2048:
        print("occ_load: --target-context N (at least 2048) is required", file=sys.stderr)
        return 2
    def burst_requests(pattern, level, rep, seed, workloads=al.WORKLOADS):
        if pattern != "conc":
            raise ValueError("occ_load runs the `conc` pattern only")
        return [occupied_messages(tgt, max_new, i) for i in range(level)]
    al.burst_requests = burst_requests
    run_bursts = al.run_bursts
    out_dir = pathlib.Path(rest[rest.index("--out") + 1]) if "--out" in rest else None
    def recording(*a, **k):
        recs = run_bursts(*a, **k)
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            rows = [{"key": r["key"], "agent": r["agent"], "level": r["level"], "burst": r["burst"], "item": r["item"], "prompt_tokens": r.get("prompt_tokens"), "completion_tokens": r.get("completion_tokens"),
                     "ok": r.get("ok"), "text_sha256": hashlib.sha256((r.get("text") or "").encode()).hexdigest(), "text_head": (r.get("text") or "")[:240], "text_chars": len(r.get("text") or "")} for r in recs]
            (out_dir / "outputs.json").write_text(json.dumps(rows, indent=1) + "\n")
        return recs
    al.run_bursts = recording
    (out_dir / "target.json").parent.mkdir(parents=True, exist_ok=True) if out_dir is not None else None
    if out_dir is not None:
        (out_dir / "target.json").write_text(json.dumps({"target_context": tgt, "max_new": max_new, "blocks": blocks_for(max(1024, tgt - max_new - 40)), "calibration": CAL}) + "\n")
    return al.main(rest)
if __name__ == "__main__":
    sys.exit(main())
