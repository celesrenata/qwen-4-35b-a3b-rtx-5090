"""WILDFIRE workflow state record: results/wildfire/state.json is the machine-readable twin of docs/WILDFIRE_STATE.md.

`validate(path)` returns a list of problems (empty when the record is sound): fixed status vocabulary, known dependencies
without cycles, every evidence path present in the repository. FEATs append to the JSON with `update_workstream`."""
from __future__ import annotations
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
STATE = ROOT / "results" / "wildfire" / "state.json"
STATUSES = ("pending", "in_progress", "completed", "blocked", "failed")
WORKSTREAM_KEYS = {"title", "feat", "status", "depends_on", "evidence", "notes"}


def load(path: pathlib.Path = STATE) -> dict:
    return json.loads(pathlib.Path(path).read_text())


def save(state: dict, path: pathlib.Path = STATE) -> None:
    pathlib.Path(path).write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def validate(path: pathlib.Path = STATE, root: pathlib.Path = ROOT) -> list[str]:
    problems: list[str] = []
    s = load(path)
    ws = s.get("workstreams", {})
    for name, w in ws.items():
        missing = WORKSTREAM_KEYS - set(w)
        if missing:
            problems.append(f"{name}: missing keys {sorted(missing)}")
            continue
        if w["status"] not in STATUSES:
            problems.append(f"{name}: status {w['status']!r} not in {STATUSES}")
        for d in w["depends_on"]:
            if d not in ws:
                problems.append(f"{name}: unknown dependency {d!r}")
        for e in w["evidence"]:
            if not (root / e).exists():
                problems.append(f"{name}: evidence path missing: {e}")
    for name in ws:                                  # cycles
        seen, stack = set(), [name]
        while stack:
            for d in ws.get(stack.pop(), {}).get("depends_on", []):
                if d == name:
                    problems.append(f"{name}: dependency cycle")
                    stack = []
                    break
                if d not in seen:
                    seen.add(d)
                    stack.append(d)
    for key in ("failed_attempts", "blockers"):
        for i, item in enumerate(s.get(key, [])):
            if not isinstance(item, dict) or "workstream" not in item or item["workstream"] not in ws:
                problems.append(f"{key}[{i}]: needs a known 'workstream'")
            for e in (item.get("evidence", []) if isinstance(item, dict) else []):
                if not (root / e).exists():
                    problems.append(f"{key}[{i}]: evidence path missing: {e}")
    return problems


def update_workstream(name: str, path: pathlib.Path = STATE, **fields) -> dict:
    state = load(path)
    state["workstreams"][name].update(fields)
    save(state, path)
    return state


if __name__ == "__main__":
    probs = validate()
    print("\n".join(probs) if probs else "state.json ok")
    sys.exit(1 if probs else 0)
