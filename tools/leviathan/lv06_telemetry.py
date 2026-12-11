#!/usr/bin/env python3
"""LV-06: aggregate summary of the FOXFIRE HTTP metadata log (/var/lib/foxfire/telemetry/http.jsonl).
Row fields used: path, method, status, stream, n_tools, max_tokens, bytes_in, bytes_out, ttfb_s, duration_s. The file holds no prompt or response text.
  lv06_telemetry.py summary FILE    JSON with per-path counts and, for request rows (POST), quantiles of bytes, ttfb and duration.
Only aggregates are printed."""
import json, sys, pathlib


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))] if xs else None


def quant(xs):
    return {k: q(xs, v) for k, v in (("p50", .5), ("p90", .9), ("max", 1))}


def summarize(rows):
    paths = {}
    for r in rows:
        k = "%s %s" % (r.get("method"), r.get("path"))
        paths[k] = paths.get(k, 0) + 1
    req = [r for r in rows if r.get("method") == "POST"]
    statuses = {}
    for r in req:
        statuses[str(r.get("status"))] = statuses.get(str(r.get("status")), 0) + 1
    num = lambda f, src=req: [r[f] for r in src if isinstance(r.get(f), (int, float))]
    streams = [r for r in req if r.get("stream") is not None]
    return {"rows": len(rows), "paths": paths, "request_rows": len(req), "status": statuses,
            "stream_share": round(sum(1 for r in streams if r["stream"]) / len(streams), 3) if streams else None,
            "tool_request_share": round(sum(1 for r in req if (r.get("n_tools") or 0) > 0) / len(req), 3) if req else None,
            "n_tools": quant(num("n_tools")), "max_tokens": quant(num("max_tokens")), "bytes_in": quant(num("bytes_in")),
            "bytes_out": quant(num("bytes_out")), "ttfb_s": quant(num("ttfb_s")), "duration_s": quant(num("duration_s"))}


def load(path):
    return [json.loads(l) for l in pathlib.Path(path).read_text().splitlines() if l.strip()]


def main(argv):
    if len(argv) == 2 and argv[0] == "summary":
        print(json.dumps(summarize(load(argv[1])), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
