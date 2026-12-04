"""Parse Nsight Compute output: `ncu --csv --page raw -i REPORT` (one row per kernel launch) and the text of
`ncu -i REPORT --print-details all`. Classifies every requested metric per kernel: present, not_collected (no column in the export, e.g. the
metric was not requested or the chip lacks it) or not_applicable (column present, cell empty or `n/a`)."""
from __future__ import annotations
import csv
import io
import re
NA = {"", "n/a", "N/A", "nan"}
ID_COLUMNS = ("ID", "Process ID", "Process Name", "Host Name", "Kernel Name", "Context", "Stream", "Block Size", "Grid Size", "Device", "CC")
def _num(text: str):
    t = text.strip().replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None
def parse_raw_csv(text: str) -> dict:
    """-> {"columns": [...], "units": {col: unit}, "launches": [{"id","kernel", "values": {col: float|str|None}}]}.
    Lines before the header (ncu prints `==PROF==` notes) are skipped. A second row without a numeric ID is the units row."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith('"ID"')), None)
    if start is None:
        return {"columns": [], "units": {}, "launches": []}
    rows = list(csv.reader(io.StringIO("\n".join(lines[start:]))))
    cols, units, launches = rows[0], {}, []
    for r in rows[1:]:
        if len(r) != len(cols):
            continue
        d = dict(zip(cols, r))
        if not d["ID"].strip().isdigit():
            units = {c: v for c, v in d.items() if v}
            continue
        vals = {}
        for c in cols:
            if c in ID_COLUMNS:
                continue
            n = _num(d[c])
            vals[c] = None if d[c].strip() in NA else (n if n is not None else d[c])
        launches.append({"id": int(d["ID"]), "kernel": d.get("Kernel Name", ""), "values": vals})
    return {"columns": cols, "units": units, "launches": launches}
def classify(parsed: dict, requested: list[str]) -> dict[str, dict[str, str]]:
    """{kernel: {metric: present|not_collected|not_applicable}} over all launches of that kernel."""
    cols = set(parsed["columns"])
    out: dict[str, dict[str, str]] = {}
    for L in parsed["launches"]:
        m = out.setdefault(L["kernel"], {})
        for r in requested:
            if r not in cols:
                state = "not_collected"
            elif L["values"].get(r) is None:
                state = "not_applicable"
            else:
                state = "present"
            if m.get(r) != "present":
                m[r] = state
    return out
def aggregate(parsed: dict, requested: list[str]) -> dict[str, dict]:
    """Per kernel name: launch count and, per metric, mean/min/max over launches that report it (None when none does)."""
    per: dict[str, dict] = {}
    for L in parsed["launches"]:
        e = per.setdefault(L["kernel"], {"launches": 0, "vals": {r: [] for r in requested}})
        e["launches"] += 1
        for r in requested:
            v = L["values"].get(r)
            if isinstance(v, float):
                e["vals"][r].append(v)
    out = {}
    for k, e in per.items():
        out[k] = {"launches": e["launches"], "metrics": {
            r: ({"mean": sum(v) / len(v), "min": min(v), "max": max(v), "n": len(v)} if v else None) for r, v in e["vals"].items()}}
    return out
_KHEAD = re.compile(r"^\s{0,4}(\S.*?\S)\s+\((\d+, \d+, \d+)\)x\((\d+, \d+, \d+)\)\s*,\s*Context (\d+), Stream (\d+), Device (\d+), CC ([\d.]+)")
def parse_details(text: str) -> list[dict]:
    """`--print-details all` text -> [{"kernel", "grid", "block", "stream", "metrics": {name: (unit, value)}}]; rows are
    `name  unit  value` separated by two or more spaces, under `Section:` headers."""
    kernels, cur = [], None
    for line in text.splitlines():
        m = _KHEAD.match(line)
        if m:
            cur = {"kernel": m.group(1), "grid": m.group(2), "block": m.group(3), "stream": int(m.group(5)), "metrics": {}}
            kernels.append(cur)
            continue
        if cur is None or not line.startswith("    ") or line.strip().startswith(("Section:", "---", "OPT", "INF", "WRN")):
            continue
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) == 3:
            cur["metrics"][parts[0]] = (parts[1], _num(parts[2]) if _num(parts[2]) is not None else parts[2])
        elif len(parts) == 2 and _num(parts[1]) is not None:
            cur["metrics"][parts[0]] = ("", _num(parts[1]))
    return kernels
