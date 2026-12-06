"""Read an Nsight Systems sqlite export (`nsys export --type sqlite`, or the .sqlite beside a .nsys-rep) with the standard library.
Tables used when present: CUPTI_ACTIVITY_KIND_KERNEL, _MEMCPY, _RUNTIME, SYNCHRONIZATION, NVTX_EVENTS, CUDA_GRAPH_EVENTS, StringIds.
A missing table yields an empty list and a name in `Trace.missing`; nothing is invented.
Time arithmetic follows one rule: wall-clock claims use the union of intervals (`union_ns`). `sum` of kernel durations counts overlapped
time on different streams twice and is only ever reported next to the union and labelled as summed kernel time."""
from __future__ import annotations
import re
import sqlite3
from dataclasses import dataclass, field
COPY_KINDS = {1: "H2D", 2: "D2H", 3: "H2A", 4: "A2H", 5: "A2A", 6: "A2D", 7: "D2A", 8: "D2D", 9: "H2H", 10: "P2P"}
NVTX_RANGE_TYPES = (59, 60, 70)       # push/pop, start/end, push/pop with category (nsys NVTX_EVENTS.eventType)
@dataclass
class Kernel:
    name: str
    start: int
    end: int
    stream: int
    device: int = 0
    graph_id: int = 0
    correlation: int = 0
    launch_start: int | None = None     # host time of the launching runtime call when the trace has it
    @property
    def dur(self) -> int:
        return self.end - self.start
@dataclass
class Copy:
    kind: str
    start: int
    end: int
    bytes: int
    stream: int
    pinned_src: bool = False
@dataclass
class Span:
    name: str
    start: int
    end: int
    domain: str = ""
@dataclass
class Trace:
    kernels: list[Kernel] = field(default_factory=list)
    copies: list[Copy] = field(default_factory=list)
    syncs: list[Span] = field(default_factory=list)
    runtime: list[Span] = field(default_factory=list)
    nvtx: list[Span] = field(default_factory=list)
    graph_launches: list[Span] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
def union_ns(intervals) -> int:
    """Total length of the union of (start, end) intervals."""
    total, cur_s, cur_e = 0, None, None
    for s, e in sorted(i for i in intervals if i[1] > i[0]):
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        elif e > cur_e:
            cur_e = e
    return total + (cur_e - cur_s if cur_e is not None else 0)
def merge(intervals) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for s, e in sorted(i for i in intervals if i[1] > i[0]):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e) for s, e in out]
def apportion(kernels, key=lambda k: k.name) -> dict[str, float]:
    """Sweep line over all kernels: every time slice is shared equally by the kernels running in it, so the shares of all keys add up to
    exactly the union of busy time. This is the 'exclusive' (self) GPU time of a kernel: overlapped time is not counted twice."""
    events = []
    for i, k in enumerate(kernels):
        if k.end > k.start:
            events.append((k.start, 1, i))
            events.append((k.end, 0, i))
    events.sort(key=lambda t: (t[0], t[1]))      # ends before starts at the same timestamp
    active: set[int] = set()
    out: dict[str, float] = {}
    prev = None
    for t, is_start, i in events:
        if prev is not None and active and t > prev:
            share = (t - prev) / len(active)
            for j in active:
                kk = key(kernels[j])
                out[kk] = out.get(kk, 0.0) + share
        if is_start:
            active.add(i)
        else:
            active.discard(i)
        prev = t
    return out
def window(tr: Trace, t0: int, t1: int) -> Trace:
    """The part of a trace whose GPU work (kernels, copies) starts in [t0, t1) and whose host spans (syncs, runtime, NVTX, graph launches) overlap it.
    Used by gridlock_trace.py to cut one scheduler iteration; nothing is clipped, so a span is attributed whole to the iteration it starts in."""
    def ov(s):
        return s.start < t1 and s.end > t0
    return Trace(kernels=[k for k in tr.kernels if t0 <= k.start < t1], copies=[c for c in tr.copies if t0 <= c.start < t1],
                 syncs=[s for s in tr.syncs if ov(s)], runtime=[s for s in tr.runtime if ov(s)], nvtx=[s for s in tr.nvtx if ov(s)],
                 graph_launches=[s for s in tr.graph_launches if t0 <= s.start < t1], missing=list(tr.missing))
def copy_ns_by_kind(copies) -> dict[str, dict]:
    """{kind: {bytes, union_ns, n}} of the copies (union of their intervals per kind: overlapping copies are not summed)."""
    out: dict[str, dict] = {}
    for kind in sorted({c.kind for c in copies}):
        cs = [c for c in copies if c.kind == kind]
        out[kind] = {"bytes": sum(c.bytes for c in cs), "union_ns": union_ns((c.start, c.end) for c in cs), "n": len(cs)}
    return out
def gaps(kernels, min_ns: int = 0) -> list[tuple[int, int]]:
    """Idle intervals of the GPU between the first kernel start and the last kernel end (all streams considered)."""
    m = merge((k.start, k.end) for k in kernels)
    return [(a[1], b[0]) for a, b in zip(m, m[1:]) if b[0] - a[1] >= min_ns]
def _tables(con) -> set[str]:
    return {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
def _cols(con, table) -> set[str]:
    return {r[1] for r in con.execute(f"pragma table_info({table})")}
def _strings(con, tables) -> dict[int, str]:
    return dict(con.execute("select id, value from StringIds")) if "StringIds" in tables else {}
def load(path: str) -> Trace:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return _load(con)
    finally:
        con.close()
def _load(con) -> Trace:
    tr, tabs = Trace(), _tables(con)
    sid = _strings(con, tabs)
    def s(i):
        return sid.get(i, f"<id {i}>") if i is not None else ""
    runtime_by_corr: dict[int, int] = {}
    if "CUPTI_ACTIVITY_KIND_RUNTIME" in tabs:
        c = _cols(con, "CUPTI_ACTIVITY_KIND_RUNTIME")
        for st, en, nm, corr in con.execute("select start, end, nameId, correlationId from CUPTI_ACTIVITY_KIND_RUNTIME"):
            tr.runtime.append(Span(s(nm), st, en))
            runtime_by_corr.setdefault(corr, st)
    else:
        tr.missing.append("CUPTI_ACTIVITY_KIND_RUNTIME")
    if "CUPTI_ACTIVITY_KIND_KERNEL" in tabs:
        c = _cols(con, "CUPTI_ACTIVITY_KIND_KERNEL")
        name_col = "demangledName" if "demangledName" in c else "shortName"
        gcol = "graphId" if "graphId" in c else "0"
        for st, en, dev, strm, nm, corr, gid in con.execute(
                f"select start, end, deviceId, streamId, {name_col}, correlationId, {gcol} from CUPTI_ACTIVITY_KIND_KERNEL"):
            tr.kernels.append(Kernel(s(nm), st, en, strm, dev, gid or 0, corr, runtime_by_corr.get(corr)))
    else:
        tr.missing.append("CUPTI_ACTIVITY_KIND_KERNEL")
    if "CUPTI_ACTIVITY_KIND_MEMCPY" in tabs:
        c = _cols(con, "CUPTI_ACTIVITY_KIND_MEMCPY")
        src = "srcKind" if "srcKind" in c else "0"
        for st, en, nb, ck, strm, sk in con.execute(f"select start, end, bytes, copyKind, streamId, {src} from CUPTI_ACTIVITY_KIND_MEMCPY"):
            tr.copies.append(Copy(COPY_KINDS.get(ck, f"kind{ck}"), st, en, nb, strm, sk == 2))
    else:
        tr.missing.append("CUPTI_ACTIVITY_KIND_MEMCPY")
    if "SYNCHRONIZATION" in tabs or "CUPTI_ACTIVITY_KIND_SYNCHRONIZATION" in tabs:
        t = "SYNCHRONIZATION" if "SYNCHRONIZATION" in tabs else "CUPTI_ACTIVITY_KIND_SYNCHRONIZATION"
        for st, en, ty in con.execute(f"select start, end, syncType from {t}"):
            tr.syncs.append(Span(f"sync{ty}", st, en))
    else:
        tr.missing.append("SYNCHRONIZATION")
    if "NVTX_EVENTS" in tabs:
        c = _cols(con, "NVTX_EVENTS")
        txt = "coalesce(text, '')" if "text" in c else "''"
        tid = "textId" if "textId" in c else "null"
        dom = "domainId" if "domainId" in c else "null"
        for st, en, text, tx, d, ty in con.execute(f"select start, end, {txt}, {tid}, {dom}, eventType from NVTX_EVENTS"):
            if ty in NVTX_RANGE_TYPES and en is not None:
                tr.nvtx.append(Span(text or s(tx), st, en, str(d) if d is not None else ""))
    else:
        tr.missing.append("NVTX_EVENTS")
    if "CUDA_GRAPH_EVENTS" in tabs:
        for row in con.execute("select start, end from CUDA_GRAPH_EVENTS"):
            tr.graph_launches.append(Span("graph", row[0], row[1]))
    else:
        for r in tr.runtime:                     # graph launches are runtime calls; their span is the host-side call
            if re.match(r"cudaGraphLaunch", r.name):
                tr.graph_launches.append(r)
        if "CUDA_GRAPH_EVENTS" not in tabs:
            tr.missing.append("CUDA_GRAPH_EVENTS")
    return tr
# ---------------------------------------------------------------- time-sliced loading (the parallel analyzer: every worker reads only its slice)
LONG_SPAN_NS = 20_000_000
_SPAN_TABLES = {"CUPTI_ACTIVITY_KIND_RUNTIME": "start, end, nameId, correlationId", "SYNCHRONIZATION": "start, end, syncType",
                "CUPTI_ACTIVITY_KIND_SYNCHRONIZATION": "start, end, syncType", "CUDA_GRAPH_EVENTS": "start, end", "NVTX_EVENTS": None}
@dataclass
class WindowContext:
    """What a slice reader needs once per trace: string ids, tables present, the longest short span per span table and the (few) spans longer than
    long_ns, which an index on `start` alone cannot bound. Built by `window_context`; picklable, so workers receive it instead of rescanning."""
    sid: dict
    tabs: set
    sel: dict                       # table -> select list
    short_max: dict                 # table -> longest duration among spans of at most long_ns
    long_rows: dict                 # table -> rows of spans longer than long_ns
    long_ns: int
    missing: list
def window_context(con, long_ns: int = LONG_SPAN_NS) -> WindowContext:
    tabs = _tables(con)
    sel, short_max, long_rows = {}, {}, {}
    for t, cols in _SPAN_TABLES.items():
        if t not in tabs:
            continue
        if cols is None:
            c = _cols(con, t)
            txt = "coalesce(text, '')" if "text" in c else "''"
            cols = f"start, end, {txt}, {'textId' if 'textId' in c else 'null'}, {'domainId' if 'domainId' in c else 'null'}, eventType"
        sel[t] = cols
        short_max[t] = con.execute(f"select coalesce(max(end - start), 0) from {t} where end - start <= ?", (long_ns,)).fetchone()[0]
        long_rows[t] = con.execute(f"select {cols} from {t} where end - start > ?", (long_ns,)).fetchall()
    missing = [n for n, t in (("CUPTI_ACTIVITY_KIND_RUNTIME", "CUPTI_ACTIVITY_KIND_RUNTIME"), ("CUPTI_ACTIVITY_KIND_KERNEL", "CUPTI_ACTIVITY_KIND_KERNEL"),
                              ("CUPTI_ACTIVITY_KIND_MEMCPY", "CUPTI_ACTIVITY_KIND_MEMCPY")) if t not in tabs]
    if "SYNCHRONIZATION" not in tabs and "CUPTI_ACTIVITY_KIND_SYNCHRONIZATION" not in tabs:
        missing.append("SYNCHRONIZATION")
    if "NVTX_EVENTS" not in tabs:
        missing.append("NVTX_EVENTS")
    if "CUDA_GRAPH_EVENTS" not in tabs:
        missing.append("CUDA_GRAPH_EVENTS")
    return WindowContext(_strings(con, tabs), tabs, sel, short_max, long_rows, long_ns, missing)
def _overlapping(con, ctx: WindowContext, table: str, lo: int, hi: int) -> list:
    """Rows of a span table that overlap [lo, hi): start < hi and end > lo. Short spans through the index on start, long ones from the context."""
    rows = con.execute(f"select {ctx.sel[table]} from {table} where start < ? and start >= ? and end > ? and end - start <= ? order by rowid",
                       (hi, lo - ctx.short_max[table], lo, ctx.long_ns)).fetchall()
    return rows + [r for r in ctx.long_rows[table] if r[0] < hi and r[1] is not None and r[1] > lo]
def load_window(con, ctx: WindowContext, lo: int, hi: int, hi_gpu: int | None = None) -> Trace:
    """The Trace restricted to [lo, hi): kernels and copies starting in [lo, hi_gpu or hi), host spans overlapping [lo, hi). `window(load_window(..), t0, t1)`
    equals `window(load(..), t0, t1)` for lo <= t0 and t1 <= hi, field for field (launch_start of a kernel launched before lo is None)."""
    hg = hi if hi_gpu is None else hi_gpu
    tr, tabs, sid = Trace(missing=list(ctx.missing)), ctx.tabs, ctx.sid
    s = lambda i: sid.get(i, f"<id {i}>") if i is not None else ""      # noqa: E731
    by_corr: dict[int, int] = {}
    t = "CUPTI_ACTIVITY_KIND_RUNTIME"
    if t in tabs:
        for st, en, nm, corr in _overlapping(con, ctx, t, lo, hi):
            tr.runtime.append(Span(s(nm), st, en))
            by_corr.setdefault(corr, st)
    t = "CUPTI_ACTIVITY_KIND_KERNEL"
    if t in tabs:
        c = _cols(con, t)
        name_col = "demangledName" if "demangledName" in c else "shortName"
        gcol = "graphId" if "graphId" in c else "0"
        for st, en, dev, strm, nm, corr, gid in con.execute(
                f"select start, end, deviceId, streamId, {name_col}, correlationId, {gcol} from {t} where start >= ? and start < ? order by rowid", (lo, hg)):
            tr.kernels.append(Kernel(s(nm), st, en, strm, dev, gid or 0, corr, by_corr.get(corr)))
    t = "CUPTI_ACTIVITY_KIND_MEMCPY"
    if t in tabs:
        c = _cols(con, t)
        src = "srcKind" if "srcKind" in c else "0"
        for st, en, nb, ck, strm, sk in con.execute(f"select start, end, bytes, copyKind, streamId, {src} from {t} where start >= ? and start < ? order by rowid", (lo, hg)):
            tr.copies.append(Copy(COPY_KINDS.get(ck, f"kind{ck}"), st, en, nb, strm, sk == 2))
    t = "SYNCHRONIZATION" if "SYNCHRONIZATION" in tabs else "CUPTI_ACTIVITY_KIND_SYNCHRONIZATION"
    if t in tabs:
        for st, en, ty in _overlapping(con, ctx, t, lo, hi):
            tr.syncs.append(Span(f"sync{ty}", st, en))
    if "NVTX_EVENTS" in tabs:
        for st, en, text, tx, d, ty in _overlapping(con, ctx, "NVTX_EVENTS", lo, hi):
            if ty in NVTX_RANGE_TYPES and en is not None:
                tr.nvtx.append(Span(text or s(tx), st, en, str(d) if d is not None else ""))
    if "CUDA_GRAPH_EVENTS" in tabs:
        for st, en in _overlapping(con, ctx, "CUDA_GRAPH_EVENTS", lo, hi):
            tr.graph_launches.append(Span("graph", st, en))
    else:
        tr.graph_launches = [r for r in tr.runtime if re.match(r"cudaGraphLaunch", r.name)]
    return tr
