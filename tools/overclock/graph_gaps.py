#!/usr/bin/env python3
"""OC-04: the gaps between consecutive CUDA graph executions of a decode capture taken with `--cuda-graph-trace=graph` (low tracing overhead: graphs
are recorded whole). For each gap [end of graph i, start of graph i+1] on the GPU, the host API call that launched graph i+1 (cudaGraphLaunch, by
correlation id) splits it into: host_after_done (graph i ended -> the host's cudaGraphLaunch call began: noticing completion, sampling, scheduling,
the serving loop) and launch (the call began -> graph i+1 started on the GPU). The host calls that run inside host_after_done are summed by name.
Only gaps below --max-gap-us (default 2000) count as decode gaps; larger ones are request boundaries.
  graph_gaps.py DECODE.sqlite TOKENS --out FILE.json"""
import collections, json, sqlite3, statistics, sys
db, tokens = sys.argv[1], int(sys.argv[2]); out = sys.argv[sys.argv.index("--out") + 1]
mx = float(sys.argv[sys.argv.index("--max-gap-us") + 1]) * 1000 if "--max-gap-us" in sys.argv else 2_000_000.0 / 1000 * 1000
c = sqlite3.connect(db)
names = dict(c.execute("select id, value from StringIds"))
g = list(c.execute("select start, end, correlationId, graphExecId, streamId from CUPTI_ACTIVITY_KIND_GRAPH_TRACE order by start"))
api = {corr: (s, e, names.get(n, str(n))) for s, e, corr, n in c.execute("select start, end, correlationId, nameId from CUPTI_ACTIVITY_KIND_RUNTIME")}
apis = sorted(api.values())
execs = collections.Counter(x[3] for x in g)
host_after = []; launch = []; gaps = []; by_api = collections.Counter(); n = 0; overlap = 0
for i in range(len(g) - 1):
    end_i, (s1, e1, corr1, ex1, st1) = g[i][1], g[i + 1]
    gap = s1 - end_i
    if gap <= 0: overlap += 1; continue
    if gap > mx: continue
    a = api.get(corr1)
    if not a: continue
    n += 1; gaps.append(gap)
    ha = max(0, a[0] - end_i); la = s1 - max(a[0], end_i)
    host_after.append(ha); launch.append(la)
    for s2, e2, nm in apis:
        if s2 > a[0]: break
        ov = min(e2, a[0]) - max(s2, end_i)
        if ov > 0: by_api[nm] += ov
q = lambda xs, p: sorted(xs)[int(p * (len(xs) - 1))] if xs else None
res = {"graphs": len(g), "graph_execs_distinct": len(execs), "graphs_per_token": round(len(g) / tokens, 2), "decode_gaps": n, "overlapping_pairs": overlap,
       "graph_duration_us": {"p50": q([b - a for a, b, *_ in g], .5) / 1000},
       "gap_us": {"p10": q(gaps, .1) / 1000, "p50": q(gaps, .5) / 1000, "p90": q(gaps, .9) / 1000, "sum_per_token": sum(gaps) / 1000 / tokens},
       "host_after_done_us": {"p50": q(host_after, .5) / 1000, "sum_per_token": sum(host_after) / 1000 / tokens},
       "launch_us": {"p50": q(launch, .5) / 1000, "sum_per_token": sum(launch) / 1000 / tokens},
       "host_calls_in_host_after_done_us_per_token": {k: round(v / 1000 / tokens, 1) for k, v in by_api.most_common(12)}}
open(out, "w").write(json.dumps(res, indent=1) + "\n"); print(json.dumps(res, indent=1))
