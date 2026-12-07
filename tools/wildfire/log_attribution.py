#!/usr/bin/env python3
"""Server-log attribution with stable identities (FOXFIRE ASCENSION Part E3; CPU only; reads the files it is given and writes only a new file).
  log_attribution.py replay --cell-dir DIR --out FILE      attribute the cell's requests to the done lines of its server.stdout; append-only (an existing FILE is never overwritten)
  log_attribution.py scan --root DIR --out FILE [--workers N]   every server.stdout below DIR (process pool): anchored versus spliced-aware done-line counts, instances, fragments; append-only
WHY. FLIGHTCHECK B1's node cell failed its done-line gate although the server printed 12 complete `[server] sN done` lines for 12 requests: the profiler's export progress text
(`[1/2] [====48%   ] cell.nsys-rep`, written without a newline) shares the server's stdout, so the 12th done line (and `[server] stopped`) began in the middle of a line. The parser
anchored at the start of a line (`^\\[server\\]`), counted 11 lines for 12 requests and, because equal (prompt, generated) counts need a one to one match, gave NO request a line.
Stable identities used here (nothing is inferred from position alone):
  cell        the cell directory name (one server per cell)
  process     the server instance: a `[server] legend` / `[server] ready` banner opens one. A log with more than one instance (a restarted server, two cells' logs concatenated) is
              AMBIGUOUS: requests carry no process identity, so no request is attributed to any line
  execution   the ordinal of the done line inside its instance (the server writes one per finished request, in completion order) and its (line, column) in the text read with
              universal newlines (a `\r` of a progress bar counts as a line end, so line numbers can exceed `grep -n`'s)
  request     the report's `key` (unique in the cell: a repeated key is ambiguous)
A done line is read wherever `[server] sN done` begins in a line; `spliced` records that text precedes it. Every `[server] sN done` marker must parse completely: a marker whose
fields are cut by other output is a `fragment` and makes the cell ambiguous (the line may belong to a request nobody can name). The one-to-one matching, the cohort rule and the
fail-closed ambiguity handling are throughput_accounting.match_cell's (equal counts, completion order, never across overlapping cohorts, a count mismatch is ambiguous)."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import re
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import throughput_accounting as ta  # noqa: E402
SCHEMA = "foxfire-log-attribution-v1"
BANNER_RE = re.compile(r"\[server\] (?:legend|ready)\b")
MARKER_RE = re.compile(r"\[server\] s\d+ done\b")
STOPPED_RE = re.compile(r"\[server\] stopped\b")
ERROR_RE = re.compile(r"\[server\] s(\d+) done\s+pp=(\d+)/(\d+)c(?:\s+[\d.]+s)?\s+tg=0\s+end=(error|cancelled)\b")   # a refused (HTTP 400, e.g. over context) or cancelled request: no rate, no ttft, nothing delivered
def _ctx(text: str, pos: int, width: int = 48) -> str:
    return text[max(0, pos - width):pos]
def scan(text: str) -> dict:
    """Every done marker of a server stdout with its place: {instances, records, fragments, stopped}. `records` are complete done lines (the throughput_accounting fields plus
    instance, ordinal, line, col, spliced); `fragments` are `[server] sN done` markers that do not parse as a complete line; `rejected` are `... tg=0 end=error|cancelled` lines (a request the server refused or cancelled), neither records nor fragments."""
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    def place(pos: int) -> tuple[int, int]:
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1, pos - starts[lo]
    banners = [m.start() for m in BANNER_RE.finditer(text)]
    # a process instance opens at its first banner line; the legend and the ready lines of one start are adjacent, so a banner opens a NEW instance only after a done line or a stop
    marks = sorted([(p, "banner") for p in banners] + [(m.start(), "done") for m in MARKER_RE.finditer(text)] + [(m.start(), "stopped") for m in STOPPED_RE.finditer(text)])
    instances: list[dict] = []
    cur: dict | None = None
    complete = {m.start(): m for m in ta.SERVER_DONE_RE_ANY.finditer(text)}
    rejected = {m.start(): m for m in ERROR_RE.finditer(text)}
    records, fragments, stopped, errors = [], [], [], []
    for pos, kind in marks:
        line, col = place(pos)
        if kind == "banner":
            if cur is None or cur["done"] or cur["stopped"]:
                cur = {"index": len(instances), "first_banner_line": line, "done": 0, "stopped": False}
                instances.append(cur)
        elif kind == "done":
            if cur is None:
                cur = {"index": 0, "first_banner_line": None, "done": 0, "stopped": False}
                instances.append(cur)
            m = complete.get(pos)
            if pos in rejected:
                errors.append({"instance": cur["index"], "line": line, "col": col, "slot": int(rejected[pos].group(1)), "prompt": int(rejected[pos].group(2)), "end": rejected[pos].group(4)})
                continue
            if m is None:
                fragments.append({"instance": cur["index"], "line": line, "col": col, "text": text[pos:pos + 80].split("\n")[0]})
                continue
            d = ta.done_record(m)
            d.update(instance=cur["index"], ordinal=cur["done"], line=line, col=col, spliced=col > 0, preceded_by=_ctx(text, pos) if col > 0 else "")
            cur["done"] += 1
            records.append(d)
        else:
            if cur is not None:
                cur["stopped"] = True
            stopped.append({"line": line, "col": col, "spliced": col > 0})
    return {"instances": instances, "records": records, "fragments": fragments, "stopped": stopped, "rejected": errors}
def log_findings(text: str) -> list[str]:
    """Reasons a server stdout cannot be attributed (empty list: one process, every done marker complete)."""
    s = scan(text)
    why = []
    if len(s["instances"]) > 1:
        why.append(f"{len(s['instances'])} server instances in one log (restarted process or concatenated logs): requests carry no process identity, the attribution is ambiguous")
    for f in s["fragments"]:
        why.append(f"incomplete done line at {f['line']}:{f['col']} (instance {f['instance']}): `{f['text']}`: a request may be missing its line, the attribution is ambiguous")
    return why
def attribute_cell(cell: str, recs: list[dict], text: str) -> dict:
    """The attribution of ONE cell's completed requests to its done lines. status: attributed | ambiguous | no_evidence. A request is attributed only when the whole cell is."""
    s = scan(text)
    why = log_findings(text)
    ok = [r for r in recs if r.get("ok")]
    out = {"schema": SCHEMA, "cell": cell, "requests": len(ok), "done_lines": len(s["records"]), "instances": s["instances"], "fragments": s["fragments"], "stopped": s["stopped"], "rejected_requests": s["rejected"],
           "spliced_records": [{k: d[k] for k in ("instance", "ordinal", "line", "col", "slot", "preceded_by")} for d in s["records"] if d["spliced"]]}
    if not s["records"] and not s["fragments"]:
        return dict(out, status="no_evidence", reasons=["the server stdout holds no done line"] + why, matches={})
    m = ta.match_cell(recs, s["records"])
    bad = sorted({x for v in m["reasons"].values() for x in v})
    if m["attribution"] != "ok":
        why += bad or ["the cell's attribution is ambiguous"]
    elif any(st in ("missing", "ambiguous") for st in m["status"].values()):
        why += ["a request has no done line"]
    if m["unmatched_done"]:
        why.append(f"{len(m['unmatched_done'])} done line(s) belong to no request: {m['unmatched_done'][:6]}")
    if why:
        return dict(out, status="ambiguous", reasons=sorted(set(why)), matches={})
    matches = {k: {"instance": d["instance"], "ordinal": d["ordinal"], "line": d["line"], "col": d["col"], "slot": d["slot"], "spliced": d["spliced"], "status": m["status"][k]} for k, d in m["matches"].items()}
    return dict(out, status="attributed", reasons=[], matches=matches, within_burst_ties=sum(v["within_burst_ties"] for v in m["cohorts"].values()))
def _sha(p: pathlib.Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def replay_cell(cell_dir: str | pathlib.Path) -> dict:
    """Replay of one existing cell directory (report.json, requests.json, server.stdout), read only. The original report's done-line gate result is quoted beside the new reading."""
    d = pathlib.Path(cell_dir)
    files = {n: _sha(d / n) for n in ("report.json", "requests.json", "server.stdout")}
    if not files["requests.json"] or not files["server.stdout"]:
        return {"schema": SCHEMA, "cell": d.name, "status": "not_replayable", "reasons": ["requests.json or server.stdout is missing: nothing is inferred"], "sha256": files}
    recs = json.loads((d / "requests.json").read_text())
    text = (d / "server.stdout").read_text(errors="replace")
    old = None
    if files["report.json"]:
        try:
            old = (json.loads((d / "report.json").read_text()).get("done_gate") or {}).get("result")
        except ValueError:
            old = None
    legacy = len(ta.parse_done_lines_anchored(text))
    res = attribute_cell(d.name, recs, text)
    res.update(sha256=files, original_report_done_gate=old, legacy_anchored_parser_done_lines=legacy,
               note="append-only correction: the original report.json, requests.json and server.stdout are not edited; this file supersedes the original done-line reading only")
    return res
def _scan_one(path: str) -> dict:
    text = pathlib.Path(path).read_text(errors="replace")
    s = scan(text)
    anchored = len(ta.parse_done_lines_anchored(text))
    return {"path": path, "sha256": hashlib.sha256(text.encode(errors="replace")).hexdigest(), "done_lines": len(s["records"]), "anchored_done_lines": anchored, "spliced": sum(1 for d in s["records"] if d["spliced"]),
            "instances": len(s["instances"]), "fragments": len(s["fragments"]), "rejected": len(s["rejected"]), "stopped_spliced": sum(1 for x in s["stopped"] if x["spliced"]),
            "differs_from_anchored": len(s["records"]) != anchored}
def scan_tree(root: str | pathlib.Path, workers: int = 16) -> dict:
    """Every `server.stdout` and `bench.server.stdout` below root, analysed in a process pool; the result does not depend on the worker count (sorted by path)."""
    from concurrent.futures import ProcessPoolExecutor
    paths = sorted(str(p) for pat in ("server.stdout", "bench.server.stdout") for p in pathlib.Path(root).rglob(pat))
    with ProcessPoolExecutor(max_workers=max(1, workers)) as ex:
        rows = list(ex.map(_scan_one, paths, chunksize=8))
    return {"schema": SCHEMA, "kind": "scan", "root": str(root), "files": len(rows), "differs_from_anchored": [r["path"] for r in rows if r["differs_from_anchored"]],
            "multi_instance": [r["path"] for r in rows if r["instances"] > 1], "with_fragments": [r["path"] for r in rows if r["fragments"]], "rows": rows}
def write_new(path: pathlib.Path, doc: dict) -> None:
    """Append-only: an existing file is never rewritten (open with 'x')."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x") as f:
        f.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("replay")
    r.add_argument("--cell-dir", required=True)
    r.add_argument("--out", required=True)
    sc = sub.add_parser("scan")
    sc.add_argument("--root", required=True)
    sc.add_argument("--out", required=True)
    sc.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    if a.cmd == "scan":
        doc = scan_tree(a.root, a.workers)
        try:
            write_new(pathlib.Path(a.out), doc)
        except FileExistsError:
            print(f"log_attribution: {a.out} exists: corrections are append-only, choose a new file", file=sys.stderr)
            return 2
        print(f"scanned {doc['files']} stdout files: {len(doc['differs_from_anchored'])} differ from the anchored reading, {len(doc['multi_instance'])} multi-instance, {len(doc['with_fragments'])} with fragments")
        return 0
    res = replay_cell(a.cell_dir)
    try:
        write_new(pathlib.Path(a.out), res)
    except FileExistsError:
        print(f"log_attribution: {a.out} exists: corrections are append-only, choose a new file", file=sys.stderr)
        return 2
    print(f"{res['cell']}: {res['status']} ({res.get('done_lines')} done lines for {res.get('requests')} requests; legacy parser {res.get('legacy_anchored_parser_done_lines')})")
    return 0 if res["status"] == "attributed" else 1
if __name__ == "__main__":
    sys.exit(main())
