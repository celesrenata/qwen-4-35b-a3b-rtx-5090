#!/usr/bin/env python3
"""OVERDRIVE phase 2 cell schema, validator and loader (CPU only; plans data, never runs anything).
  o2_cells.py validate [DIR]   load results/wildfire/overdrive2/*-cells.json and print the errors (exit 1 when any)

Cell: {id, feat, engine_key, mode: generate|serve|bench|ncu, argv|args, inputs, est_s, worst_s, evidence_class,
       assertions[], acceptance[]} plus, for comparison cells, `comparison: true` and `controls` (PR 1337: the four things
       that must be held fixed when two outputs are compared); correctness cells (`kind: correctness`) also carry
       `teacher_forced_input`, `metric`, `thresholds`, and a `group` + `spec` (off|on) so each engine has a within-engine pair.
engine_key names an entry of results/wildfire/overdrive2/identities.json (engines)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OVERDRIVE2 = ROOT / "results" / "wildfire" / "overdrive2"
MODES = ("generate", "serve", "bench", "ncu")
EVIDENCE_CLASSES = ("source-derived", "compiled", "engine-log claim", "runtime dispatch",
                    "measured numerical correctness", "qualified performance")
CONTROL_KEYS = ("expert_placement", "cache_residency", "prefill_chunking", "conversation_restore")
REQUIRED = ("id", "feat", "engine_key", "mode", "inputs", "est_s", "worst_s", "evidence_class", "assertions", "acceptance")
CORRECTNESS_REQUIRED = ("teacher_forced_input", "metric", "thresholds", "group", "spec")


def known_engines(directory=None):
    path = pathlib.Path(directory or OVERDRIVE2) / "identities.json"
    return set(json.loads(path.read_text())["engines"]) if path.exists() else set()


def _nonempty_str_list(v):
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) and x.strip() for x in v)


def validate_cell(cell, engines=None):
    """Return a list of error strings for one cell dict (empty when valid)."""
    errors = []
    cid = cell.get("id", "<no id>") if isinstance(cell, dict) else "<not an object>"
    if not isinstance(cell, dict):
        return [f"{cid}: cell is not an object"]
    for k in REQUIRED:
        if k not in cell:
            errors.append(f"{cid}: missing {k}")
    if not ("argv" in cell or "args" in cell):
        errors.append(f"{cid}: missing argv/args")
    if errors and any(e.endswith("missing evidence_class") or e.endswith("missing assertions") for e in errors):
        return errors
    if cell.get("evidence_class") not in EVIDENCE_CLASSES:
        errors.append(f"{cid}: evidence_class {cell.get('evidence_class')!r} is not one of {EVIDENCE_CLASSES}")
    if not _nonempty_str_list(cell.get("assertions")):
        errors.append(f"{cid}: assertions must be a non-empty list of strings")
    if not isinstance(cell.get("acceptance"), list):
        errors.append(f"{cid}: acceptance must be a list")
    if cell.get("mode") not in MODES:
        errors.append(f"{cid}: mode {cell.get('mode')!r} not in {MODES}")
    est, worst = cell.get("est_s"), cell.get("worst_s")
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in (est, worst)):
        errors.append(f"{cid}: est_s and worst_s must be positive numbers")
    elif est > worst:
        errors.append(f"{cid}: est_s {est} exceeds worst_s {worst}")
    if engines is not None and cell.get("engine_key") not in engines:
        errors.append(f"{cid}: engine_key {cell.get('engine_key')!r} not in identities.json {sorted(engines)}")
    if cell.get("comparison"):
        controls = cell.get("controls")
        if not isinstance(controls, dict):
            errors.append(f"{cid}: comparison cell must declare controls (PR 1337: {', '.join(CONTROL_KEYS)})")
        else:
            for k in CONTROL_KEYS:
                if not (isinstance(controls.get(k), str) and controls[k].strip()):
                    errors.append(f"{cid}: controls.{k} missing or empty")
    if cell.get("kind") == "correctness":
        for k in CORRECTNESS_REQUIRED:
            if k not in cell or cell[k] in ("", None, {}, []):
                errors.append(f"{cid}: correctness cell missing {k}")
        if cell.get("spec") not in ("off", "on", None):
            errors.append(f"{cid}: spec must be off or on")
        th = cell.get("thresholds")
        if isinstance(th, dict) and not all(isinstance(v, (int, float, str)) for v in th.values()):
            errors.append(f"{cid}: thresholds values must be numbers or strings")
        if not cell.get("comparison"):
            errors.append(f"{cid}: correctness cells compare two outputs and must set comparison: true")
    return errors


def validate_pairs(cells):
    """Every correctness (engine, group) that has a spec-on cell has the spec-off cell, and the reverse."""
    seen = {}
    for c in cells:
        if c.get("kind") == "correctness":
            seen.setdefault((c.get("engine_key"), c.get("group")), set()).add(c.get("spec"))
    return [f"group {g!r} on engine {e!r} lacks its spec {'off' if 'on' in s else 'on'} partner"
            for (e, g), s in sorted(seen.items(), key=str) if s != {"off", "on"}]


def validate_all(cells, engines=None):
    errors = []
    ids = [c.get("id") for c in cells if isinstance(c, dict)]
    for i in sorted({x for x in ids if ids.count(x) > 1}, key=str):
        errors.append(f"{i}: duplicate cell id")
    for c in cells:
        errors += validate_cell(c, engines)
    return errors + validate_pairs([c for c in cells if isinstance(c, dict)])


def load_all(directory=None, strict=True):
    """Cells of every *-cells.json in the directory, in file then document order. strict: raise ValueError listing every error."""
    directory = pathlib.Path(directory or OVERDRIVE2)
    engines = known_engines(directory) or None
    cells = []
    for path in sorted(directory.glob("*-cells.json")):
        doc = json.loads(path.read_text())
        for c in doc["cells"]:
            if isinstance(c, dict):
                c = dict(c, _file=path.name)
            cells.append(c)
    errors = validate_all(cells, engines)
    if strict and errors:
        raise ValueError("; ".join(errors))
    return cells


def main(argv):
    if argv[:1] == ["validate"]:
        try:
            cells = load_all(argv[1] if len(argv) > 1 else None)
        except ValueError as e:
            print(e)
            return 1
        print(f"{len(cells)} cells valid")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
