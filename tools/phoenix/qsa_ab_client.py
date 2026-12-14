#!/usr/bin/env python3
"""PHOENIX II QSA restoration A/B client: a fixed, frozen set of greedy requests against one running server, sent one
at a time, each reply's text and usage recorded. Two servers that compute the same bits give byte-identical replies;
`--compare A.json B.json` reports per request whether the replies are identical and where they first differ.

The long prompts are slices of a frozen source file (sha256 checked) so the prompt path runs several 8192-row chunks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request

SRC = "/var/lib/foxfire/crown/basalt-tools-acc/tools/convert/convert.py"
SRC_SHA = None  # filled from the file on first run and recorded; --src-sha pins it


def requests(src: str):
    lines = src.splitlines()
    doc_a = "\n".join(lines[:700])       # about 9K tokens: two chunks
    doc_b = "\n".join(lines[:1900])      # about 24K tokens: three chunks
    return [
        ("short-math", [{"role": "user", "content": "What is 17 times 23? Show the steps, then the answer."}], 160),
        ("short-code", [{"role": "user", "content": "Write a Python function that returns the n-th Fibonacci number iteratively, with a docstring."}], 200),
        ("tool-json", [{"role": "system", "content": "Reply with one JSON object only."},
                       {"role": "user", "content": "Give a JSON object with keys city, country and population for the capital of Japan."}], 96),
        ("long-a-summary", [{"role": "user", "content": "Here is a program.\n\n```python\n" + doc_a +
                            "\n```\n\nIn five bullet points, what does it do?"}], 256),
        ("long-b-recall", [{"role": "user", "content": "Here is a program.\n\n```python\n" + doc_b +
                           "\n```\n\nWhich function writes the int8 dense copy as the only copy of the projections, and which "
                           "sections does it copy byte for byte? Quote its name exactly."}], 256),
        ("long-b-detail", [{"role": "user", "content": "```python\n" + doc_b + "\n```\n\nWhat is the value of GGUF_TYPES "
                           "used by splice_restore, and which representations may a dense projection be restored to?"}], 200),
    ]


def post(port: int, body: dict, timeout: int = 600) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def run(a) -> int:
    raw = open(SRC, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    if a.src_sha and sha != a.src_sha:
        print(f"source sha {sha} != pinned {a.src_sha}", file=sys.stderr)
        return 2
    out = {"src": SRC, "src_sha256": sha, "label": a.label, "replies": []}
    for name, msgs, mt in requests(raw.decode("utf-8")):
        body = {"messages": msgs, "max_tokens": mt, "temperature": 0, "reasoning_effort": "none"}
        t0 = time.time()
        r = post(a.port, body)
        dt = time.time() - t0
        c = r["choices"][0]["message"].get("content") or ""
        out["replies"].append({"name": name, "content": c, "finish": r["choices"][0].get("finish_reason"),
                               "usage": r.get("usage"), "secs": round(dt, 3),
                               "sha256": hashlib.sha256(c.encode()).hexdigest()})
        print(f"{name:16} {r.get('usage')} {dt:6.2f}s {hashlib.sha256(c.encode()).hexdigest()[:12]}", flush=True)
    json.dump(out, open(a.out, "w"), indent=1)
    return 0 if all(x["content"] for x in out["replies"]) else 1


def compare(a_path: str, b_path: str) -> int:
    A, B = json.load(open(a_path)), json.load(open(b_path))
    same = 0
    rows = []
    for x, y in zip(A["replies"], B["replies"]):
        eq = x["content"] == y["content"]
        same += eq
        first = None
        if not eq:
            first = next((i for i, (p, q) in enumerate(zip(x["content"], y["content"])) if p != q),
                         min(len(x["content"]), len(y["content"])))
        rows.append({"name": x["name"], "identical": eq, "first_diff_char": first,
                     "prompt_tokens": (x.get("usage") or {}).get("prompt_tokens")})
    res = {"a": A["label"], "b": B["label"], "identical": same, "of": len(rows), "rows": rows}
    print(json.dumps(res, indent=1))
    return 0 if same == len(rows) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18599)
    ap.add_argument("--out")
    ap.add_argument("--label", default="")
    ap.add_argument("--src-sha", default="")
    ap.add_argument("--compare", nargs=2)
    a = ap.parse_args()
    sys.exit(compare(*a.compare) if a.compare else run(a))
