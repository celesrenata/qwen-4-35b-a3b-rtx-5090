"""Entry point: build the fixtures, run the check battery, write the precision ledger. CPU only.

    nix-shell -p python312Packages.numpy python312Packages.pytest --run \\
      'cd <repo> && python3 -m tools.starfire.run --write'

What it writes, all under `results/starfire/precision/` and nothing else (the ledger writer refuses any other path):

    fixtures.json   the fixture manifest - one sha256 per fixture, plus the schema and the count
    checks.json     the whole battery as one document: every named check, its status and its metrics
    <check>.json    one file per check, so a single result can be read without parsing the battery
    ledger.json     the append-only ledger: one entry per run, each with its exact command receipt

Every document carries `cpu_only: true` and `gpu_used: false`. That is not decoration: no GPU is available to this
harness and no number in it came from one. The rel-L2 figures quoted in `docs/phoenix/ATTENTION_PRECISION.md` are
engine-side GPU measurements and are *not* reproduced here - what is reproduced is the arithmetic model, and the open
items in `checks.open_items()` say which claims that leaves unproven.

Exit status: 0 when every check is `pass` or `reproduced`, 1 otherwise. A `reproduced` status is not a failure - it
means the check found a real, measurable divergence and recorded it rather than asserting it away.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
import time
from pathlib import Path

from . import checks, fixtures as fx, ledger

# statuses that mean "the harness did its job". `reproduced` is deliberately included: a check whose purpose is to
# measure a divergence that exists has succeeded when it measures it.
OK_STATUSES = ("pass", "reproduced")


def command_line(argv: list[str] | None = None) -> str:
    """The exact command that produced this run, in the form it was actually invoked.

    Under `python3 -m tools.starfire.run` the module path is what the reader re-types, so that is what is recorded;
    the interpreter that ran it is recorded separately, in `env.python` on every ledger entry and in `test_command`
    below. Recording a nix-store interpreter path here instead would make the receipt un-reproducible: the store path
    changes with every `nix-shell` invocation while the command it describes does not.
    """
    argv = list(sys.argv) if argv is None else list(argv)
    if argv and Path(argv[0]).name.startswith("tools"):
        prog = "python3 -m " + ".".join(Path(argv[0]).with_suffix("").parts)
        return prog + (" " + " ".join(shlex.quote(a) for a in argv[1:] if a) if len(argv) > 1 else "")
    return " ".join(shlex.quote(a) for a in argv)


def test_command() -> str:
    """The test command a reviewer runs.

    The battery is not the whole story: `tests/starfire/` is what a reviewer runs. Recording it next to the check
    command means the ledger names the test command rather than leaving it to be rediscovered.

    The wrapper is spelled as the portable `python3 -m pytest` form, because a nix-store interpreter path is an
    artefact of this machine's shell: it changes on every `nix-shell` invocation while the command does not. Which
    interpreter and which numpy actually ran is recorded separately, in `env.python` and `env.numpy` on every ledger
    entry.
    """
    bare = "python3 -m pytest tests/starfire -q"
    if not ledger.pytest_available():
        return f"{bare} (pytest not importable in this interpreter)"
    return f"nix-shell -p python312Packages.numpy python312Packages.pytest --run 'cd {ledger.REPO_ROOT} && {bare}'"


def run(write: bool = True, only: tuple[str, ...] | None = None, out_dir: Path | None = None) -> dict:
    """Run the battery and (by default) record it. Returns the summary document."""
    t0 = time.time()
    command = command_line()
    fx_built = fx.build_all()
    summary = checks.run_all(fx_built, only=only)
    duration = round(time.time() - t0, 3)
    summary["duration_s"] = duration
    summary["provenance"] = checks.provenance()
    summary["open_items"] = checks.open_items()

    if not write:
        return summary

    out = ledger.guard_path(out_dir if out_dir is not None else ledger.DEFAULT_DIR)
    out.mkdir(parents=True, exist_ok=True)

    # 1. the fixture hashes, with their own ledger entry
    led = ledger.write_fixture_ledger(out, fixtures=fx_built, command=command, cwd=str(ledger.REPO_ROOT),
                                      extra={"test_command": test_command()})

    # 2. the battery, as one document plus one per check
    (out / "checks.json").write_text(json.dumps(summary, indent=2, sort_keys=True, default=ledger._json_default) + "\n",
                                     encoding="utf-8")
    for r in summary["results"]:
        (out / f"{r['name']}.json").write_text(
            json.dumps({"schema": checks.CHECKS_SCHEMA, "cpu_only": True, "gpu_used": False,
                        "fixtures": ledger.fixture_index({n: {"hash": f.hash, "seed": f.seed}
                                                          for n, f in fx_built.items()}),
                        "receipt": ledger.command_receipt(command, cwd=str(ledger.REPO_ROOT), exit_code=0,
                                                          duration_s=r.get("duration_s")),
                        "check": r},
                       indent=2, sort_keys=True, default=ledger._json_default) + "\n", encoding="utf-8")

    # 3. the ledger entry for the run itself
    res = ledger.write_result_ledger(out, name="checks", results=summary, command=command,
                                     cwd=str(ledger.REPO_ROOT),
                                     exit_code=0 if summary["all_passed"] else 1, duration_s=duration,
                                     fixtures=fx_built, stdout_path=out / "checks.json")
    return {"summary_path": str(out / "checks.json"), "fixtures_path": led["path"], "result_path": res["path"],
            "ledger_path": str(out / "ledger.json"), "summary": summary}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tools.starfire.run", description="STARFIRE CPU-only precision harness")
    ap.add_argument("--write", action="store_true", help="write the ledger and per-check JSON (default: report only)")
    ap.add_argument("--only", nargs="*", default=None, help="run only these named checks")
    ap.add_argument("--out", default=None, help="output directory under results/ (guard-enforced)")
    ap.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = ap.parse_args(argv)

    out = run(write=args.write, only=tuple(args.only) if args.only else None,
              out_dir=Path(args.out) if args.out else None)
    s = out["summary"]
    if not args.quiet:
        for r in s["results"]:
            print(f"  {r['name']:<38} {r['status']:<11} {r.get('duration_s', 0):>7.3f}s")
    print(f"\nn_checks={s['n_checks']}  counts={s['counts']}  all_passed={s['all_passed']}  "
          f"{s['duration_s']}s  cpu_only={s['cpu_only']} gpu_used={s['gpu_used']}")
    if args.write:
        print(f"wrote {out['fixtures_path']}\nwrote {out['summary_path']}\nwrote {out['result_path']}\n"
              f"appended to {out['ledger_path']}")
    for item in s["open_items"]:
        print(f"  {item['id']:<8} {item['status']:<14} blocks={','.join(item['blocks']) or '-':<12} {item['item']}")
    return 0 if s["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
