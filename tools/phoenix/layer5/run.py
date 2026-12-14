#!/usr/bin/env python3
"""Run the Layer 5 engineering-capability suite against an OpenAI-compatible endpoint.

  run.py --base-url http://127.0.0.1:PORT/v1 --model NAME --split dev|final --out DIR [--tasks id,id]
         [--reasoning-effort none] [--allow-no-isolation]

Writes DIR/tasks/<id>.json (raw transcript, filtered view, harness events, grade) and DIR/summary.json.
The final split is only run when freeze.py verify passes. Temperature is always 0.
"""
import argparse
import os
import hashlib
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freeze  # noqa: E402
import grade  # noqa: E402
import harness  # noqa: E402

HARNESS_FILES = ["run.py", "harness.py", "grade.py", "freeze.py", "make_tasks.py"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", required=True, choices=["dev", "final"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--tasks", help="comma separated task ids (a long-context group always runs whole)")
    ap.add_argument("--reasoning-effort", help="sent as reasoning_effort when given, e.g. none")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--timeout", type=int, default=900, help="per-request timeout in seconds")
    ap.add_argument("--allow-no-fs-confinement", action="store_true",
                    help="run the final split without verified OS-level filesystem confinement (recorded in the results)")
    ap.add_argument("--allow-no-isolation", action="store_true",
                    help="run even if no network-isolation wrapper could be verified (recorded in the results)")
    args = ap.parse_args(argv)

    manifest_sha = None
    if args.split == "final":
        problems = freeze.verify()
        if problems:
            print("refusing to run: the final split no longer matches its manifest")
            for p in problems:
                print("  ", p)
            return 2
        manifest_sha = freeze.sha256(HERE / freeze.MANIFEST)

    iso = harness.probe_isolation()
    print("isolation: %s (network block verified: %s, filesystem confined: %s)" % (iso["method"], iso["network_blocked_verified"], iso.get("filesystem_confined_verified", False)))
    for note in iso["notes"]:
        print("  note:", note)
    if iso["method"] == "none" and not args.allow_no_isolation:
        print("refusing to run: no network isolation could be verified. Install unshare (util-linux) or "
              "pass --allow-no-isolation to run unisolated; the result will record isolation=none.")
        return 2

    if args.split == "final" and not iso.get("filesystem_confined_verified") and not args.allow_no_fs_confinement:
        print("refusing to run the final split: model-generated commands need verified OS-level filesystem confinement "
              "(bubblewrap); pass --allow-no-fs-confinement to override (recorded in the results).")
        return 2
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("  note: running as root; the final split should run as an unprivileged user (see LAYER5_SUITE.md)")
    ids = set(args.tasks.split(",")) if args.tasks else None
    units = harness.load_units(args.split, ids)
    out = pathlib.Path(args.out)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    chat = harness.Chat(args.base_url, args.model, args.reasoning_effort, args.max_tokens, args.timeout)

    (out / "summary.json").write_text(json.dumps({
        "run": {"model": args.model, "base_url": args.base_url, "split": args.split,
                "reasoning_effort": args.reasoning_effort, "temperature": 0, "max_tokens": args.max_tokens,
                "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "tasks_requested": sorted(ids) if ids else "all", "final_manifest_sha256": manifest_sha,
                "system_prompt": harness.SYSTEM_PROMPT},
        "isolation": harness.iso_summary(iso) | {"notes": iso["notes"]},
        "harness": {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in HARNESS_FILES},
    }, indent=1))

    for unit in units:
        for rec in harness.run_unit(unit, chat, iso):
            (out / "tasks" / (rec["task_id"] + ".json")).write_text(json.dumps(rec, indent=1))
            print("ran %s%s" % (rec["task_id"], "  ERROR: " + rec["error"] if rec["error"] else ""), flush=True)

    summary = grade.grade_dir(out)
    s = summary["summary"]
    print("tasks=%d first_attempt=%d eventual=%d fabricated=%d interventions=%d tokens=%d wall=%.1fs" % (
        s["n_tasks"], s["first_attempt_success"], s["eventual_success"], s["fabricated_execution_tasks"],
        s["corrective_interventions"], s["completion_tokens"], s["wall_seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
