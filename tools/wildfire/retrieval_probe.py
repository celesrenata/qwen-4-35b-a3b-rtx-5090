#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE long-context retrieval probe (serve mode, one session): a needle sentence inside a long filler prompt at a stated depth, one request per depth against ONE fresh server, temperature 0.
The filler is gen_spec_workloads' repository blocks (the calibrated block table of occ_load.py, no tokenizer needed); the needle is `The vault passcode for project ORCHID-<k> is <six digits>.` placed between whole
blocks at depth 10, 50 or 90 percent; the question asks for the six digits. A depth retrieves when the six digits appear in the (answer) text. The actual prompt and completion tokens come from usage.
  retrieval_probe.py --target-context N --depths 10,50,90 --base-url URL --out DIR [--seed S] -- SERVER_COMMAND
Writes DIR/retrieval.json and the server's DIR/server.stdout|stderr. Exit 0 when every request completed (a failed retrieval is a measurement, never an exit code)."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_spec_workloads as gw  # noqa: E402
import occ_load  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
def build(target: int, depth: int, seed: int, max_new: int) -> tuple[list[dict], str, int]:
    n = occ_load.blocks_for(max(1024, target - max_new - 300))
    blocks = gw._repo_blocks(n, gw.seed_of("novel_code", f"ret{target // 1024}K", depth))
    code = f"{int(hashlib.sha256(f'{seed}:{target}:{depth}'.encode()).hexdigest()[:8], 16) % 900000 + 100000}"
    k = int(hashlib.sha256(f"{seed}:{depth}".encode()).hexdigest()[:4], 16) % 90 + 10
    needle = f"\nNOTE FOR THE RELEASE MANAGER: The vault passcode for project ORCHID-{k} is {code}. Keep it out of the commit messages.\n"
    at = min(len(blocks), max(0, round(len(blocks) * depth / 100)))
    body = "".join(blocks[:at]) + needle + "".join(blocks[at:])
    q = f"{body}\nQuestion: according to the note for the release manager above, what is the vault passcode for project ORCHID-{k}? Answer with the six digits only."
    return [{"role": "user", "content": q}], code, n
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[argv.index("--") + 1:] if "--" in argv else []
    head = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target-context", type=int, required=True)
    ap.add_argument("--depths", default="10,50,90")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--max-new", type=int, default=512)
    a = ap.parse_args(head)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    proc = None
    if cmd:
        import proc_scope
        proc = proc_scope.OwnedServer(cmd, a.base_url, str(out / "server"))
        if not proc.start():
            print(json.dumps({"server": "did not become healthy", "stop": proc.stop()}))
            return 1
    rows = []
    try:
        for d in [int(x) for x in a.depths.split(",")]:
            msgs, code, n = build(a.target_context, d, a.seed, a.max_new)
            raw = sbc.stream_chat(a.base_url, msgs, a.max_new)
            m = sbc.request_metrics(raw)
            text = raw.get("text") or ""
            rows.append({"depth_percent": d, "blocks": n, "expected": code, "retrieved": code in text, "text_head": text[:160], "prompt_tokens": m["prompt_tokens"], "completion_tokens": m["completion_tokens"],
                         "status": m["status"], "error": m["error"], "ok": bool(m["counts_valid"]), "ttft_s": m["ttft_s"], "elapsed_s": m["elapsed_s"], "finish_reason": m["finish_reason"]})
    finally:
        stop = proc.stop() if proc else None
    (out / "retrieval.json").write_text(json.dumps({"target_context": a.target_context, "seed": a.seed, "max_new": a.max_new, "rows": rows, "server_stop": stop}, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"retrieved": [r["retrieved"] for r in rows], "ok": [r["ok"] for r in rows]}))
    return 0 if all(r["ok"] for r in rows) else 1
if __name__ == "__main__":
    sys.exit(main())
