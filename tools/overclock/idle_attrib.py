#!/usr/bin/env python3
"""OC-04: attribute the GPU idle time of a native-decode nsys capture (decode.sqlite from nsys_decode.py) to its causes. Stdlib only.
GPU work = kernels + memcpys + memsets (all streams). An idle gap is an interval with no GPU work. For the first GPU operation after each gap, its
correlation id gives the host API call that issued it (CUPTI runtime activity): cudaGraphLaunch (a graph boundary), cudaLaunchKernel* (an uncaptured
kernel), cudaMemcpy* / cudaMemset* (a transfer), etc. Classification of a gap of length g that ends when operation X starts:
  host_dispatch   the issuing API call started after the gap began (the GPU waited for the host to issue X): time from gap start to API start
                  counts as host-side (synchronization or host work before the call), API start to X start as launch latency
  scheduling      the API call was issued before the gap began (X was queued; the GPU waited on a dependency or its own scheduling)
Within host_dispatch, the host time before the issuing call is further split by the host API calls running in that window (cudaStreamSynchronize,
cudaEventSynchronize, cudaStreamQuery, cudaMemcpy* sync, other) and the time in no API call (pure host work: Python/C++ between calls).
  idle_attrib.py DECODE.sqlite TOKENS --out FILE.json"""
import bisect, collections, json, sqlite3, sys
db, tokens, out = sys.argv[1], int(sys.argv[2]), sys.argv[sys.argv.index("--out") + 1]
c = sqlite3.connect(db)
def tables():
    return {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
T = tables()
ops = []   # (start, end, kind, corr)
for tab, kind in (("CUPTI_ACTIVITY_KIND_KERNEL", "kernel"), ("CUPTI_ACTIVITY_KIND_MEMCPY", "memcpy"), ("CUPTI_ACTIVITY_KIND_MEMSET", "memset")):
    if tab in T:
        cols = {r[1] for r in c.execute(f"pragma table_info({tab})")}
        g = ", graphNodeId" if "graphNodeId" in cols else ", null"
        for s, e, corr, gn in c.execute(f"select start, end, correlationId{g} from {tab}"):
            ops.append((s, e, kind, corr, gn))
ops.sort()
names = {}
if "StringIds" in T:
    names = dict(c.execute("select id, value from StringIds"))
api = {}   # correlationId -> (start, end, name)
api_list = []
if "CUPTI_ACTIVITY_KIND_RUNTIME" in T:
    for s, e, corr, nid in c.execute("select start, end, correlationId, nameId from CUPTI_ACTIVITY_KIND_RUNTIME"):
        nm = names.get(nid, str(nid)); api[corr] = (s, e, nm); api_list.append((s, e, nm))
api_list.sort(); api_starts = [a[0] for a in api_list]
# merge GPU busy intervals and find gaps
gaps = []
cur_s, cur_e = ops[0][0], ops[0][1]
for s, e, kind, corr, gn in ops[1:]:
    if s > cur_e:
        gaps.append((cur_e, s, kind, corr, gn))
        cur_s, cur_e = s, e
    else:
        cur_e = max(cur_e, e)
span = ops[-1][1] - ops[0][0]
total_idle = sum(b - a for a, b, *_ in gaps)
cls = collections.Counter(); by_api = collections.Counter(); host_split = collections.Counter(); n_by = collections.Counter()
sizes = collections.Counter()
def bucket(g):
    return "<1us" if g < 1000 else "1-5us" if g < 5000 else "5-20us" if g < 20000 else "20-100us" if g < 100000 else ">=100us"
for a, b, kind, corr, gn in gaps:
    g = b - a; sizes[bucket(g)] += g
    rec = api.get(corr)
    issuer = rec[2] if rec else "unknown"
    short = "cudaGraphLaunch" if "GraphLaunch" in issuer else "launch(uncaptured)" if "LaunchKernel" in issuer or "LaunchCooperative" in issuer else \
            "memcpy" if "Memcpy" in issuer else "memset" if "Memset" in issuer else issuer
    if rec and rec[0] > a:
        cls["host_dispatch"] += g; by_api[short] += g; n_by[short] += 1
        # host window [a, rec start): which API calls ran in it
        lo = bisect.bisect_left(api_starts, a - 50_000_000); covered = 0
        for s2, e2, nm in api_list[lo:]:
            if s2 >= rec[0]: break
            ov = min(e2, rec[0]) - max(s2, a)
            if ov > 0:
                k2 = "sync" if "Synchronize" in nm else "query" if "Query" in nm else "memcpy" if "Memcpy" in nm else "other_api"
                host_split[k2] += ov; covered += ov
        host_split["host_work_no_api"] += max(0, rec[0] - a - covered)
        host_split["launch_latency"] += b - rec[0] if b > rec[0] else 0
    else:
        cls["scheduling_or_dependency"] += g; by_api["queued:" + short] += g; n_by["queued:" + short] += 1
per = lambda v: round(v / 1000 / tokens, 1)
res = {"tokens": tokens, "span_us_per_token": per(span), "idle_us_per_token": per(total_idle), "gaps": len(gaps), "gaps_per_token": round(len(gaps) / tokens, 1),
       "classes_us_per_token": {k: per(v) for k, v in cls.items()}, "by_issuer_us_per_token": {k: per(v) for k, v in by_api.most_common()},
       "by_issuer_count_per_token": {k: round(v / tokens, 2) for k, v in n_by.most_common()},
       "host_window_split_us_per_token": {k: per(v) for k, v in host_split.most_common()}, "gap_size_us_per_token": {k: per(v) for k, v in sizes.items()},
       "graph_kernels_fraction": round(sum(1 for o in ops if o[2] == "kernel" and o[4]) / max(1, sum(1 for o in ops if o[2] == "kernel")), 4)}
open(out, "w").write(json.dumps(res, indent=1) + "\n"); print(json.dumps(res, indent=1))
