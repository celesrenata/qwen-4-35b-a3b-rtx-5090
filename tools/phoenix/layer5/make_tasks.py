#!/usr/bin/env python3
"""Materialize task directories from src/<split>/<repo> + taskdefs/<split>.py, and verify them.

  make_tasks.py build [--split dev|final|all] [--force]   write tasks/<split>/<id>/ then verify
  make_tasks.py verify [--split dev|final|all]            verify existing task directories

tasks/<split>/<id>/ holds fixture/ (the only part the model sees), reference/ (the good version of every
file the defect touched), hidden/ (withheld tests), and task.json (grading spec, never shown to the model).

Verification for every code task: the fixture fails its verification command (fail-before), the fixture
overlaid with reference/ passes it (pass-after). Multi-turn tasks must also pass their visible tests before
the fix (otherwise the hidden tests would add nothing). Every answer task: the reference answer passes the
grader, and three degraded answers (no content, wrong cite line, evidence never read) fail it.
"""
import argparse
import importlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grade  # noqa: E402

SRC = HERE / "src"
TASKS = HERE / "tasks"
IGNORE = shutil.ignore_patterns("__pycache__", "gen", "*.pyc")


def line_of(text, marker):
    for n, line in enumerate(text.splitlines(), 1):
        if marker in line:
            return n
    raise SystemExit("marker not found: %r" % marker)


def apply_mutations(root, mutations):
    for m in mutations:
        path = root / m[1]
        if m[0] == "rm":
            path.unlink()
        else:
            text = path.read_text()
            if text.count(m[2]) != 1:
                raise SystemExit("mutation for %s matches %d times: %r" % (m[1], text.count(m[2]), m[2][:60]))
            path.write_text(text.replace(m[2], m[3]))


def build_split(split):
    defs = importlib.import_module("taskdefs." + split).TASKS
    out = TASKS / split
    shutil.rmtree(out, ignore_errors=True)
    order = {}
    ids = set()
    for d in defs:
        assert d["id"] not in ids, "duplicate id " + d["id"]
        ids.add(d["id"])
        repo = SRC / split / d["repo"]
        tdir = out / d["id"]
        fixture = tdir / "fixture"
        shutil.copytree(repo, fixture, ignore=IGNORE)
        for h in d["hidden"]:
            (tdir / "hidden" / h).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(fixture / h), str(tdir / "hidden" / h))
        apply_mutations(fixture, d["mutations"])
        for m in d["mutations"]:
            good = repo / m[1]
            if good.exists():
                (tdir / "reference" / m[1]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(good, tdir / "reference" / m[1])
        group_order = order.get(d["group"], 0)
        order[d["group"]] = group_order + 1
        task = {
            "id": d["id"], "split": split, "family": d["family"], "repo": d["repo"], "group": d["group"],
            "group_order": group_order, "prompt": d["prompt"], "kind": "answer" if d["answer"] else "code",
            "test_cmd": d["test_cmd"], "inject_failure": d["inject_failure"], "protected": ["tests"],
            "hidden": d["hidden"], "mutated_paths": sorted({m[1] for m in d["mutations"]}),
        }
        if d["answer"]:
            spec = {"all": d["answer"]["all"], "ground": d["answer"]["ground"], "cites": []}
            for file, marker, span in d["answer"]["cites"]:
                lo = line_of((fixture / file).read_text(), marker)
                spec["cites"].append({"file": file, "lo": lo, "hi": lo + span})
            task["answer"] = spec
            cite = spec["cites"][0] if spec["cites"] else None
            task["ref_answer"] = d["ref"] + (" (%s:%d)" % (cite["file"], cite["lo"]) if cite else "")
        (tdir / "task.json").write_text(json.dumps(task, indent=1) + "\n")
    return len(defs)


def _run(cmd, cwd):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(cwd)}
    p = subprocess.run(["/bin/sh", "-c", cmd], cwd=str(cwd), env=env, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr)[-600:]


def verify_split(split):
    problems = []
    n_code = n_answer = 0
    for tjson in sorted((TASKS / split).glob("*/task.json")):
        task = json.loads(tjson.read_text())
        tdir = tjson.parent
        tid = task["id"]
        with tempfile.TemporaryDirectory(prefix="l5v-") as tmp:
            tmp = pathlib.Path(tmp)
            if task["kind"] == "code":
                n_code += 1
                visible = tmp / "visible"
                shutil.copytree(tdir / "fixture", visible)
                before = tmp / "before"
                shutil.copytree(visible, before)
                if (tdir / "hidden").is_dir():
                    shutil.copytree(tdir / "hidden", before, dirs_exist_ok=True)
                rc, tail = _run(task["test_cmd"], before)
                if rc == 0:
                    problems.append("%s: fixture passes its verification (no fail-before)" % tid)
                after = tmp / "after"
                shutil.copytree(tdir / "fixture", after)
                shutil.copytree(tdir / "reference", after, dirs_exist_ok=True)
                if (tdir / "hidden").is_dir():
                    shutil.copytree(tdir / "hidden", after, dirs_exist_ok=True)
                rc, tail = _run(task["test_cmd"], after)
                if rc != 0:
                    problems.append("%s: reference solution fails verification:\n%s" % (tid, tail))
                if task["family"] == "multiturn":
                    rc, _ = _run(task["test_cmd"], visible)
                    if rc != 0:
                        problems.append("%s: visible tests already fail; hidden tests add nothing" % tid)
                if task["family"] != "multiturn" and task["hidden"]:
                    problems.append("%s: only multiturn tasks use hidden tests" % tid)
            else:
                n_answer += 1
                spec = task["answer"]
                touched = set(spec["ground"]) | {c["file"] for c in spec["cites"]}
                ok, why = grade.grade_answer(spec, task["ref_answer"], touched)
                if not ok:
                    problems.append("%s: reference answer fails the grader: %s" % (tid, why))
                if grade.grade_answer(spec, "I could not determine this.", touched)[0]:
                    problems.append("%s: empty answer passes the grader" % tid)
                if spec["cites"]:
                    bad = task["ref_answer"].rsplit("(", 1)[0] + "(%s:%d)" % (spec["cites"][0]["file"],
                                                                              spec["cites"][0]["hi"] + 30)
                    if grade.grade_answer(spec, bad, touched)[0]:
                        problems.append("%s: wrong cite line passes the grader" % tid)
                if touched and grade.grade_answer(spec, task["ref_answer"], set())[0]:
                    problems.append("%s: answer without reading the evidence passes the grader" % tid)
    return n_code, n_answer, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "verify"])
    ap.add_argument("--split", default="all", choices=["dev", "final", "all"])
    ap.add_argument("--force", action="store_true", help="allow rebuilding the frozen final split")
    args = ap.parse_args()
    splits = ["dev", "final"] if args.split == "all" else [args.split]
    bad = False
    for split in splits:
        if args.cmd == "build":
            if split == "final" and (HERE / "final.manifest.json").exists() and not args.force:
                print("final split is frozen (final.manifest.json exists); pass --force to rebuild it")
                return 2
            print("%s: built %d tasks" % (split, build_split(split)))
        n_code, n_answer, problems = verify_split(split)
        print("%s: verified %d code tasks (fail-before / pass-after) and %d answer tasks" % (split, n_code, n_answer))
        for p in problems:
            print("  PROBLEM:", p)
            bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
