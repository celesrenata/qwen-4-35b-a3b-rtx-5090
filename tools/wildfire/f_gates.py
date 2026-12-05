#!/usr/bin/env python3
"""Gate helpers of Campaign F (CPU only; reads small files, starts nothing).
  f_gates.py same-outputs --a OUTPUTS.json --b OUTPUTS.json     task_eval outputs of two engines: every task id present in both with equal, non-empty text (exit 0), else exit 5
  f_gates.py write-verdict --analysis PA.json --repr R.json [R.json ...] --out FILE [--min-windows N]
                                                               the F-02 verdict, from proposal_analysis.py --json and dflash2_repr_check.py --json files (run offline, on the dump)
  f_gates.py write-verdict-g02 --analysis PA.json --repr R.json [...] --replay REPLAY.json --out FILE [--min-windows N]
                                                               the corrected (FOXFIRE G-02) verdict: refuses to decide before the independent NumPy replay
                                                               (dflash2_oracle.py replay) has a `complete` result; an earliest divergence is a `stop`
  f_gates.py precondition --verdict FILE                       the first step of the F-03 and F-04 plans: exit 0 only for a recorded F-02 verdict `proceed`, else exit 5
Exit 0 pass, 5 refused, 2 usage.
Why: the DFlash2 performance gates must not run when the first-draft diagnostics found a fundamental defect (directive section 7). The owner authorizes the F-03/F-04 window
only after reading the F-02 evidence; this precondition is the mechanical second check inside the plan. `proceed` needs: every loader check passed (F-01/F-02 stderr), the
proposal analysis classified `sound` (not verification_defect, alignment_defect, implementation_defect or proposal_defect), no counter violations and at least --min-windows
natural DFlash2 windows (default 4). Anything else is `stop` with the reasons. The verdict is a file on the host (`/var/lib/foxfire/stage/f02-verdict.json`), outside any plan hash."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys
EXIT_OK, EXIT_REFUSED, EXIT_USAGE = 0, 5, 2
VERDICT_PATH = "/var/lib/foxfire/stage/f02-verdict.json"
SCHEMA = "foxfire-f02-verdict-v1"
def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def same_outputs(a: dict, b: dict) -> tuple[bool, list[str]]:
    why = []
    common = sorted(set(a) & set(b))
    if not common:
        why.append("no task id in common")
    for k in common:
        if not isinstance(a[k], str) or not a[k].strip():
            why.append(f"{k}: empty output on side A")
        elif a[k] != b[k]:
            i = next((i for i, (x, y) in enumerate(zip(a[k], b[k])) if x != y), min(len(a[k]), len(b[k])))
            why.append(f"{k}: texts differ at character {i}")
    return not why, why
def decide(analysis: dict, reprs: list[dict], min_windows: int = 4) -> tuple[str, list[str]]:
    why = []
    if not reprs:
        why.append("no loader (representation) check supplied")
    for r in reprs:
        if r.get("verdict") != "pass":
            why.append(f"loader check want={r.get('want')}: {r.get('verdict')}")
    cls = analysis.get("classification")
    if cls != "sound":
        why.append(f"proposal analysis classification {cls!r}, not 'sound'")
    if analysis.get("counters", {}).get("violations"):
        why.append("the source counters report violations")
    n = analysis.get("evidence", {}).get("windows", 0)
    if n < min_windows:
        why.append(f"only {n} natural DFlash2 windows (need {min_windows})")
    return ("proceed" if not why else "stop"), why
def write_verdict(analysis_path: pathlib.Path, repr_paths: list[pathlib.Path], out: pathlib.Path, min_windows: int = 4) -> dict:
    analysis = json.loads(analysis_path.read_text())
    reprs = [json.loads(p.read_text()) for p in repr_paths]
    verdict, why = decide(analysis, reprs, min_windows)
    doc = {"schema": SCHEMA, "gate": "F-02", "verdict": verdict, "reasons": why, "classification": analysis.get("classification"),
           "evidence_sha256": {str(p): sha256_file(p) for p in [analysis_path, *repr_paths]}}
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    return doc
SCHEMA_G02 = "foxfire-g02-verdict-v1"
REPLAY_SCHEMA = "foxfire-dflash2-replay-v1"
class ReplayMissing(RuntimeError):
    pass
def require_replay(replay: dict | None) -> None:
    """The diagnostic verdict is not issued before the independent replay exists: raises ReplayMissing otherwise."""
    if replay is None:
        raise ReplayMissing("no NumPy replay result: run dflash2_oracle.py replay on the captured dump before any diagnostic verdict")
    if replay.get("schema") != REPLAY_SCHEMA:
        raise ReplayMissing(f"replay file schema {replay.get('schema')!r} is not {REPLAY_SCHEMA}")
    if replay.get("status") != "complete":
        raise ReplayMissing(f"replay status {replay.get('status')!r}: the captured first drafts were not all replayed")
def decide_g02(analysis: dict, reprs: list[dict], replay: dict | None, min_windows: int = 4) -> tuple[str, list[str]]:
    require_replay(replay)
    verdict, why = decide(analysis, reprs, min_windows)
    if replay.get("earliest_divergence"):
        why.append(f"the NumPy replay finds the earliest divergence at stage {replay['earliest_divergence']}")
    return ("proceed" if not why else "stop"), why
def write_verdict_g02(analysis_path: pathlib.Path, repr_paths: list[pathlib.Path], replay_path: pathlib.Path | None, out: pathlib.Path, min_windows: int = 4) -> dict:
    replay = json.loads(replay_path.read_text()) if replay_path is not None and replay_path.is_file() else None
    require_replay(replay)
    analysis = json.loads(analysis_path.read_text())
    reprs = [json.loads(p.read_text()) for p in repr_paths]
    verdict, why = decide_g02(analysis, reprs, replay, min_windows)
    doc = {"schema": SCHEMA_G02, "gate": "G-02", "verdict": verdict, "reasons": why, "classification": analysis.get("classification"),
           "replay": {"status": replay["status"], "earliest_divergence": replay.get("earliest_divergence"), "calls": len(replay.get("calls", []))},
           "evidence_sha256": {str(p): sha256_file(p) for p in [analysis_path, *repr_paths, replay_path]}}
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    return doc
def precondition(path: pathlib.Path) -> tuple[bool, list[str]]:
    if not path.is_file():
        return False, [f"no F-02 verdict at {path}: the first-draft diagnostics have not been evaluated"]
    try:
        d = json.loads(path.read_text())
    except ValueError as e:
        return False, [f"verdict file is not JSON: {e}"]
    why = []
    if d.get("schema") != SCHEMA or d.get("gate") != "F-02":
        why.append("not an F-02 verdict of this schema")
    if d.get("verdict") != "proceed":
        why.append(f"verdict is {d.get('verdict')!r}: {d.get('reasons')}")
    ev = d.get("evidence_sha256") or {}
    if len(ev) < 2 or not all(isinstance(v, str) and len(v) == 64 for v in ev.values()):
        why.append("the verdict carries no evidence hashes")
    return not why, why
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("same-outputs")
    s.add_argument("--a", required=True)
    s.add_argument("--b", required=True)
    w = sub.add_parser("write-verdict")
    w.add_argument("--analysis", required=True)
    w.add_argument("--repr", nargs="+", required=True)
    w.add_argument("--out", required=True)
    w.add_argument("--min-windows", type=int, default=4)
    g = sub.add_parser("write-verdict-g02")
    g.add_argument("--analysis", required=True)
    g.add_argument("--repr", nargs="+", required=True)
    g.add_argument("--replay")
    g.add_argument("--out", required=True)
    g.add_argument("--min-windows", type=int, default=4)
    p = sub.add_parser("precondition")
    p.add_argument("--verdict", default=VERDICT_PATH)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return EXIT_USAGE
    if a.cmd == "same-outputs":
        try:
            ok, why = same_outputs(json.loads(pathlib.Path(a.a).read_text()), json.loads(pathlib.Path(a.b).read_text()))
        except (OSError, ValueError) as e:
            print(f"f_gates: {e}", file=sys.stderr)
            return EXIT_USAGE
        for x in why:
            print("f_gates:", x)
        print("f_gates: same-outputs", "equal" if ok else "DIFFERENT")
        return EXIT_OK if ok else EXIT_REFUSED
    if a.cmd == "write-verdict-g02":
        try:
            d = write_verdict_g02(pathlib.Path(a.analysis), [pathlib.Path(x) for x in a.repr], pathlib.Path(a.replay) if a.replay else None, pathlib.Path(a.out), a.min_windows)
        except ReplayMissing as e:
            print(f"f_gates: REFUSED: {e}", file=sys.stderr)
            return EXIT_REFUSED
        except (OSError, ValueError) as e:
            print(f"f_gates: {e}", file=sys.stderr)
            return EXIT_USAGE
        print(f"f_gates: G-02 verdict {d['verdict']} {d['reasons']}")
        return EXIT_OK
    if a.cmd == "write-verdict":
        try:
            d = write_verdict(pathlib.Path(a.analysis), [pathlib.Path(x) for x in a.repr], pathlib.Path(a.out), a.min_windows)
        except (OSError, ValueError) as e:
            print(f"f_gates: {e}", file=sys.stderr)
            return EXIT_USAGE
        print(f"f_gates: F-02 verdict {d['verdict']} {d['reasons']}")
        return EXIT_OK
    ok, why = precondition(pathlib.Path(a.verdict))
    for x in why:
        print("f_gates:", x)
    print("f_gates: precondition", "F-02 verdict proceed" if ok else "REFUSED: the DFlash2 performance cells must not run")
    return EXIT_OK if ok else EXIT_REFUSED
if __name__ == "__main__":
    sys.exit(main())
