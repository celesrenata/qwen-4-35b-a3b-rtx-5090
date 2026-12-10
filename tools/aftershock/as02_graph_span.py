#!/usr/bin/env python3
"""AS-02: decode span per token from the graph-trace captures of job_as02_nsys.sh (chains of graphs with gaps < 2 ms; their first-to-last span summed, divided by
the tokens in the capture) and the duration median of the most frequent graph executables. Run on esnixi: as02_graph_span.py cw_r1 on_r1 ..."""
import sqlite3, sys, json, collections, statistics
out = {}
for arm in sys.argv[1:]:
    db = f"/var/lib/foxfire/aftershock/as02/nsys/{arm}/KV/decode.sqlite"
    tok = json.load(open(f"/var/lib/foxfire/aftershock/as02/nsys/{arm}/KV/summary.json"))["tokens_in_capture"]
    c = sqlite3.connect(db)
    g = list(c.execute("select start, end, graphExecId from CUPTI_ACTIVITY_KIND_GRAPH_TRACE order by start"))
    # decode runs: chains of graphs with gaps < 2 ms
    runs = []; cur = [g[0]]
    for x in g[1:]:
        if x[0] - cur[-1][1] > 2_000_000: runs.append(cur); cur = [x]
        else: cur.append(x)
    runs.append(cur)
    span = sum(r[-1][1] - r[0][0] for r in runs)
    ex = collections.defaultdict(list)
    for s, e, i in g: ex[i].append(e - s)
    out[arm] = {"tokens": tok, "runs": len(runs), "decode_span_us_per_token": round(span / 1000 / tok, 1),
                "execs": {str(i): {"n": len(v), "p50_us": round(statistics.median(v) / 1000, 1)} for i, v in sorted(ex.items(), key=lambda kv: -len(kv[1]))[:6]}}
print(json.dumps(out, indent=1))
