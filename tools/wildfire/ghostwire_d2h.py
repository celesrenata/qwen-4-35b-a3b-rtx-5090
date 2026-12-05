#!/usr/bin/env python3
"""GHOSTWIRE: device-to-host copy analysis of an Nsight Systems sqlite export. CPU only; reads one file, runs nothing.
For every device-to-host copy (copyKind 2) it reports the size histogram, per-stream counts, the memory kinds at both ends, the runtime API
that issued it (by correlation id), the runtime calls issued by the same host thread just before and after, and the next host synchronization
call of that thread with its duration. It then tests the source-derived geometry hypothesis: size = tokens x hidden x 4 bytes (FP32).
Evidence class: trace-measured (what was copied, how, when). The buffer names, the CPU consumer and the reason are source-derived
(docs/GHOSTWIRE.md); a trace cannot name them.
    python3 tools/wildfire/ghostwire_d2h.py TRACE.sqlite [--hidden 2048] [--chunk 1024] [--json]
"""
from __future__ import annotations
import argparse
import collections
import json
import sqlite3
import sys

D2H = 2
SYNC_API = ("cudaEventSynchronize", "cudaStreamSynchronize", "cudaDeviceSynchronize")
KIND = {0: "pageable", 1: "pinned", 2: "device", 3: "array", 4: "managed", 5: "device_static", 6: "managed_static", 7: "unknown"}


def _api(name: str) -> str:
    """cudaMemcpyAsync_v3020 -> cudaMemcpyAsync"""
    head, sep, tail = name.rpartition("_v")
    return head if sep and tail.isdigit() else name


def analyse(db: str, hidden: int = 2048, chunk: int | None = None, look: int = 2) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    names = dict(con.execute("select id, value from StringIds"))
    copies = con.execute(
        "select m.correlationId, m.streamId, m.bytes, m.srcKind, m.dstKind, m.start, m.end, r.start, r.end, r.globalTid, r.nameId "
        "from CUPTI_ACTIVITY_KIND_MEMCPY m left join CUPTI_ACTIVITY_KIND_RUNTIME r on r.correlationId = m.correlationId "
        "where m.copyKind = ? order by m.start", (D2H,)).fetchall()
    rt_by_tid: dict[int, list[tuple[int, int, str]]] = collections.defaultdict(list)
    tids = {c[9] for c in copies if c[9] is not None}
    for tid in tids:
        rt_by_tid[tid] = [(s, e, _api(names.get(n, "?"))) for s, e, n in con.execute(
            "select start, end, nameId from CUPTI_ACTIVITY_KIND_RUNTIME where globalTid = ? order by start", (tid,))]
    con.close()
    row_bytes = hidden * 4
    hist: dict[int, int] = collections.Counter(c[2] for c in copies)
    total = sum(c[2] for c in copies)
    out: dict = {"d2h_copies": len(copies), "d2h_bytes": total, "d2h_gib": total / 2 ** 30,
                 "size_histogram": {str(k): v for k, v in sorted(hist.items())},
                 "per_stream": dict(sorted(collections.Counter(str(c[1]) for c in copies).items())),
                 "memory_kinds": dict(collections.Counter(f"{KIND.get(c[3], c[3])}->{KIND.get(c[4], c[4])}" for c in copies))}
    # pinned-destination copies shaped like T x hidden x 4: the hypothesis rows; the rest is other traffic (pageable control copies)
    hyp = [c for c in copies if c[4] == 1 and c[2] % row_bytes == 0 and c[2] // row_bytes >= 16]   # into pinned host memory
    out["hypothesis"] = {"row_bytes": row_bytes, "meaning": f"bytes = tokens x {hidden} x 4 (FP32 hidden state)",
                         "matching_copies": len(hyp), "matching_bytes": sum(c[2] for c in hyp),
                         "share_of_d2h_bytes": (sum(c[2] for c in hyp) / total) if total else 0.0,
                         "tokens_per_copy": {str(k // row_bytes): v for k, v in sorted(collections.Counter(c[2] for c in hyp).items())}}
    if chunk is not None:
        full = sum(1 for c in hyp if c[2] == chunk * row_bytes)
        out["hypothesis"]["full_chunk_copies"] = full
        out["hypothesis"]["tail_chunk_copies"] = len(hyp) - full
    # per-copy host context: the API calls of the issuing thread around the copy, and its next host synchronization
    patterns: dict[str, int] = collections.Counter()
    sync_after: dict[str, dict] = {}
    big = {c[2] for c in hyp}
    for corr, stream, nbytes, _sk, _dk, ms, me, rs, re_, tid, nid in copies:
        if nbytes not in big or tid is None or rs is None:
            continue
        seq = rt_by_tid[tid]
        i = next((j for j, x in enumerate(seq) if x[0] == rs and x[1] == re_), None)
        if i is None:
            continue
        before = [x[2] for x in seq[max(0, i - look):i]]
        after = [x[2] for x in seq[i + 1:i + 1 + look]]
        patterns[" > ".join(before + [_api(names.get(nid, "?")) + "*"] + after)] += 1
        nxt = next((x for x in seq[i + 1:] if x[2] in SYNC_API), None)
        if nxt is not None:
            d = sync_after.setdefault(nxt[2], {"count": 0, "host_ns": 0})
            d["count"] += 1
            d["host_ns"] += nxt[1] - nxt[0]
    out["api_patterns"] = dict(patterns.most_common(5))
    out["next_host_sync"] = sync_after
    out["issuing_api"] = dict(collections.Counter(_api(names.get(c[10], "?")) if c[10] is not None else "none" for c in copies))
    if copies:
        out["copy_span_ns"] = {"first_start": copies[0][5], "last_end": max(c[6] for c in copies),
                               "summed_copy_ns": sum(c[6] - c[5] for c in copies)}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sqlite")
    ap.add_argument("--hidden", type=int, default=2048)
    ap.add_argument("--chunk", type=int)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = analyse(a.sqlite, a.hidden, a.chunk)
    if a.json:
        print(json.dumps(r, indent=1, sort_keys=True))
    else:
        h = r["hypothesis"]
        print(f"D2H copies {r['d2h_copies']}, {r['d2h_bytes']} B ({r['d2h_gib']:.3f} GiB), streams {r['per_stream']}, kinds {r['memory_kinds']}")
        print(f"T x {a.hidden} x 4 B copies: {h['matching_copies']} ({h['share_of_d2h_bytes']:.4f} of the bytes); tokens per copy {h['tokens_per_copy']}")
        print("API pattern:", r["api_patterns"])
        print("next host sync:", r["next_host_sync"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
