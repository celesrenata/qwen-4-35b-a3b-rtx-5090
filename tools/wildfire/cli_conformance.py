#!/usr/bin/env python3
"""CLI conformance gate: every engine and server argv of a campaign plan is validated against the REAL binaries' option sets before the plans are frozen.
CPU only. Nothing here executes an engine binary (a `--help` or `--version` run on esnixi could create a CUDA context while production holds the GPU; the Mac cannot run
Linux/CUDA binaries). The option sets are derived once from read-only sources and committed as tables, results/wildfire/cli-options/engine-<KEY>.json:
  engine flags   the flags the C++ of the revision parses that the binary also contains (`strings bin/basalt` over ssh on esnixi: reads the file, executes nothing)
  arity          value | switch | optional per flag, read from the C++ source of the revision (`next("--flag")` takes a value, `a == "--flag"` alone is a switch):
                 pin 53aa09a6 (third_party/basalt) for A, B, GW; upstream bd262913 (docs/UPSTREAM_ASSIMILATION.md) for every UP* engine
  server flags   the argparse of serve/config.py of that engine's store path (parsed with `ast`, never imported), None when the store path has no server
  derive    cli_conformance.py derive --host root@192.168.133.3 --pin-src DIR --upstream-src DIR     (writes the tables; ssh is read-only: strings, cat)
  check     cli_conformance.py check [--plans DIR]      validate every plan in the campaign-q recipes (exit 1 on any unknown or invalid flag)
  validate  cli_conformance.validate_argv(engine_key, argv): the argv after the binary; the controller-rehearsal stub engines call it to refuse what the real engine would
Rules beyond the flag sets, each read from the engine source of the revision: generate mode (no `serve`, no `--serve`) refuses `--spec < 2` (load/model.cpp: "runs its experts in
verify windows: it needs --spec T (T >= 2; --serve also takes 0)"); with no `--spec` it needs a drafter (`--drafter`/`--mtp` sets spec 8); `serve` and `--serve` take --spec 0 or
1 (no speculation) or >= 2; `--prefill` is `auto`, `auto:N` or a positive integer; the server's `--max-running` is 1..64 (serve/config.py running_count). A teacher-forced or
free-running `--serve` step driven through tools/wildfire/serve_stdin.py must carry `--require-done` and a `--require-file`/`--require-ids` so an empty output cannot exit 0."""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
TABLE_DIR = ROOT / "results" / "wildfire" / "cli-options"
FLAG_LITERAL = r"^--[a-z0-9][a-z0-9-]*$"
INFO_FLAGS = ("--version", "--list-flags", "--help")
ARITY_OVERRIDES = {"--relaxed-drafting": "optional", "--version": "switch", "--list-flags": "switch", "--help": "switch"}
PIN_KEYS = ("A", "B", "GW")                       # engines built from the pin 53aa09a6; every other key is upstream bd262913 (+ patches)
SERVER_ONLY = {"--python": "value"}               # consumed by `basalt serve` itself (program/cli/serve.cpp), not by the server parser
RUNNING_MAX = 64                                  # serve/config.py RUNNING_MAX
BIN_RE = re.compile(r"^\$\{FOXFIRE_ENGINE_BIN(_[A-Z0-9]+)?\}$")
class ConformanceError(RuntimeError):
    pass
# ---------------------------------------------------------------- derivation (sources, read only)
def source_arity(src_root: pathlib.Path) -> dict[str, str]:
    """{flag: value|switch} from the C++ of one revision: `next("--x")`-style readers take a value, a bare `== "--x"` comparison is a switch."""
    value, compared = set(), set()
    for sub in ("src", "include"):
        base = pathlib.Path(src_root) / sub
        if not base.is_dir():
            continue
        for p in list(base.rglob("*.cpp")) + list(base.rglob("*.hpp")):
            text = p.read_text(errors="replace")
            value.update(re.findall(r'\b(?:next|value|need|arg)\(\s*"(--[a-z0-9][a-z0-9-]*)"', text))
            compared.update(re.findall(r'==\s*"(--[a-z0-9][a-z0-9-]*)"', text))
    out = {f: "switch" for f in compared}
    out.update({f: "value" for f in value})
    return out
def server_options(config_text: str) -> dict[str, str]:
    """{--flag: value|switch} of the argparse in serve/config.py (static: add_argument calls; BooleanOptionalAction also gives --no-flag)."""
    out: dict[str, str] = {}
    for node in ast.walk(ast.parse(config_text)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument"):
            continue
        names = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("--")]
        if not names:
            continue
        action = next((k.value.value for k in node.keywords if k.arg == "action" and isinstance(k.value, ast.Constant)), None)
        action_attr = next((k.value.attr for k in node.keywords if k.arg == "action" and isinstance(k.value, ast.Attribute)), None)
        switch = action in ("store_true", "store_false", "count") or action_attr == "BooleanOptionalAction"
        for n in names:
            out[n] = "switch" if switch else "value"
            if action_attr == "BooleanOptionalAction":
                out["--no-" + n[2:]] = "switch"
    return out
def engine_flags(present: set[str], standalone: set[str], arity: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """(accepted {flag: arity}, binary-only flags). A flag is accepted when the revision's C++ parses it (arity known from the source) AND the binary contains the string
    (`present`: any occurrence in `strings`, since the compiler merges string tails: `--serve` is never a standalone string). A standalone binary string the source does not
    parse (random bytes such as `--in`, or a flag a patch added) is reported as binary-only and NOT accepted: the gate fails loudly and the table is extended by a person."""
    accepted = {f: ARITY_OVERRIDES.get(f) or a for f, a in arity.items() if f in present}
    accepted.update({f: ARITY_OVERRIDES[f] for f in INFO_FLAGS})
    return dict(sorted(accepted.items())), sorted(f for f in standalone if f not in accepted)
def _ssh(host: str, command: str) -> str:
    r = subprocess.run(["ssh", "-n", "-o", "BatchMode=yes", host, command], capture_output=True, text=True, timeout=300)
    if r.returncode not in (0, 1):                      # grep exits 1 for no match
        raise ConformanceError(f"ssh {host}: {command[:80]}: exit {r.returncode}: {r.stderr[-200:]}")
    return r.stdout
def derive_table(key: str, ident: dict, host: str, pin_arity: dict, up_arity: dict) -> dict | None:
    store = ident["store_path"]
    if _ssh(host, f"test -f {store}/bin/basalt && echo yes").strip() != "yes":
        return None
    present = set(_ssh(host, f"strings -n 3 {store}/bin/basalt | grep -o -E -e '--[a-z0-9][a-z0-9-]*' | sort -u").split())
    standalone = set(_ssh(host, f"strings -n 4 {store}/bin/basalt | grep -E '{FLAG_LITERAL}' | sort -u").split())
    config = _ssh(host, f"cat {store}/serve/config.py 2>/dev/null")
    arity = pin_arity if key in PIN_KEYS else up_arity
    accepted, binary_only = engine_flags(present, standalone, arity)
    return {"engine_key": key, "store_path": store, "bin_sha256": ident["bin_sha256"],
            "derived_from": {"engine_flags": "flags the revision's C++ parses AND `strings bin/basalt` contains, over read-only ssh (nothing executed)",
                             "arity": "C++ source of " + ("the pin 53aa09a6 (third_party/basalt)" if key in PIN_KEYS else "upstream bd262913 (docs/UPSTREAM_ASSIMILATION.md)"),
                             "server_flags": "serve/config.py argparse of the store path, parsed statically"},
            "server_config_sha256": hashlib.sha256(config.encode()).hexdigest() if config else None,
            "engine_flags": accepted, "binary_only_unverified": binary_only, "server_flags": server_options(config) if config else None}
def table_path(key: str) -> pathlib.Path:
    return TABLE_DIR / f"engine-{key}.json"
_CACHE: dict[str, dict] = {}
def load_table(key: str) -> dict:
    if key not in _CACHE:
        p = table_path(key)
        if not p.is_file():
            raise ConformanceError(f"no option table for engine {key}: run cli_conformance.py derive")
        _CACHE[key] = json.loads(p.read_text())
    return _CACHE[key]
def table_sha256(key: str) -> str:
    return hashlib.sha256(table_path(key).read_bytes()).hexdigest()
# ---------------------------------------------------------------- validation
def _walk(argv: list[str], known: dict[str, str], where: str, errors: list[str]) -> dict[str, list[str | None]]:
    """Flags of argv with their values; an unknown flag, a missing value or a value that is itself a known flag is an error."""
    seen: dict[str, list[str | None]] = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if not a.startswith("--") or len(a) == 2:
            errors.append(f"{where}: unexpected word {a!r} (a value without its flag)")
            i += 1
            continue
        if a not in known:
            errors.append(f"{where}: unknown flag {a}")
            i += 2 if i + 1 < len(argv) and not argv[i + 1].startswith("--") else 1      # its value is not a second error
            continue
        kind = known[a]
        nxt = argv[i + 1] if i + 1 < len(argv) else None
        takes = kind == "value" or (kind in ("unknown", "optional") and nxt is not None and not nxt.startswith("--"))
        if kind == "value" and (nxt is None or nxt in known and nxt.startswith("--")):
            errors.append(f"{where}: {a} needs a value")
            seen.setdefault(a, []).append(None)
            i += 1
            continue
        seen.setdefault(a, []).append(nxt if takes else None)
        i += 2 if takes else 1
    return seen
def _int(v: str | None) -> int | None:
    try:
        return int(v) if v is not None else None
    except ValueError:
        return None
def _prefill_ok(v: str | None) -> bool:
    return v is not None and (v == "auto" or re.fullmatch(r"auto:\d+", v) is not None or (_int(v) is not None and _int(v) > 0))
def validate_argv(key: str, argv: list[str], table: dict | None = None) -> list[str]:
    """Errors for the argv a binary of engine `key` is started with (the words after the binary). Empty when the real engine would accept it."""
    t = table or load_table(key)
    if list(argv) and argv[0] in INFO_FLAGS and len(argv) == 1:
        return []
    errors: list[str] = []
    engine = t["engine_flags"]
    if argv and argv[0] == "serve":                       # `basalt serve MODEL [--python PY] [server and engine flags]` -> python -m serve.server
        server = t.get("server_flags")
        if server is None:
            return [f"serve: engine {key} ({t['store_path']}) has no serve/config.py: no server mode"]
        if len(argv) < 2 or argv[1].startswith("--"):
            errors.append("serve: the MODEL.basalt path must be the first argument")
            rest = argv[1:]
        else:
            rest = argv[2:]
        known = {**engine, **server, **SERVER_ONLY}
        seen = _walk(rest, known, "serve", errors)
        for v in seen.get("--spec", []):
            if _int(v) is None or _int(v) < 0:
                errors.append(f"serve: --spec {v!r} must be a count (0 or 1 = no speculation, else T >= 2)")
        for v in seen.get("--max-running", []):
            if _int(v) is None or not 1 <= _int(v) <= RUNNING_MAX:
                errors.append(f"serve: --max-running {v!r} must be 1..{RUNNING_MAX}")
        for v in seen.get("--prefill", []):
            if not _prefill_ok(v):
                errors.append(f"serve: --prefill {v!r} must be auto, auto:N or a positive integer")
        return errors
    seen = _walk(argv, engine, "engine", errors)
    serve = "--serve" in seen
    for v in seen.get("--prefill", []):
        if not _prefill_ok(v):
            errors.append(f"engine: --prefill {v!r} must be auto, auto:N or a positive integer")
    if "--spec" in seen:
        for v in seen["--spec"]:
            n = _int(v)
            if n is None or n < 0:
                errors.append(f"engine: --spec {v!r} is not a count")
            elif not serve and n < 2:
                errors.append(f"engine: generate mode runs its experts in verify windows: it needs --spec T (T >= 2; --serve also takes 0), got --spec {v}")
    elif not serve and ("--tokens-file" in seen or "--tokens" in seen) and not ({"--drafter", "--mtp"} & set(seen)):
        errors.append("engine: generate mode needs --spec T (T >= 2) or a drafter (--drafter/--mtp sets spec 8)")
    return errors
# ---------------------------------------------------------------- plans
VALUE_ONLY_BINARY_FLAGS = ("--profiled-server-argv0",)      # agent_load.py names the server binary (to find it below the nsys wrapper); the word after it is a value, not an invocation
def names_a_binary_only(argv: list, i: int) -> bool:
    return i > 0 and argv[i - 1] in VALUE_ONLY_BINARY_FLAGS
def engine_invocations(spec: dict, suffix_to_key: dict[str, str]) -> list[dict]:
    """Every command of a plan that starts a basalt binary: {step, key, argv (after the binary), driver (serve_stdin argv before it, else None)}.
    Commands that start another program (the expert benchmark, the ncu replay programs) are returned with key None."""
    out = []
    for c in spec["commands"]:
        a = c["argv"]
        idx = next((i for i, x in enumerate(a) if isinstance(x, str) and BIN_RE.match(x) and not names_a_binary_only(a, i)), None)
        if idx is None:
            out.append({"step": c["id"], "key": None, "argv": [], "driver": None})
            continue
        m = BIN_RE.match(a[idx])
        sfx = m.group(1) or ""
        driver = None
        if any(isinstance(x, str) and x.endswith("tools/wildfire/serve_stdin.py") for x in a[:idx]):
            driver = a[:idx]
        out.append({"step": c["id"], "key": suffix_to_key[sfx], "argv": a[idx + 1:], "driver": driver})
    return out
def driver_errors(step: str, inv: dict) -> list[str]:
    """A serve_stdin-driven step must fail on an empty output: --require-done, and --require-file for its --ppl-out or --require-ids for a free-running request."""
    d, argv = inv["driver"], inv["argv"]
    if d is None:
        return []
    errs = []
    if "--require-done" not in d:
        errs.append(f"{step}: serve_stdin without --require-done (a cancelled or unanswered request would exit 0)")
    files = [d[i + 1] for i, x in enumerate(d[:-1]) if x == "--require-file"]
    if "--ppl-out" in argv and argv[argv.index("--ppl-out") + 1] not in files:
        errs.append(f"{step}: the --ppl-out output is not a --require-file of serve_stdin (an empty rows file would exit 0)")
    if "--ppl-out" not in argv and "--require-ids" not in d:
        errs.append(f"{step}: a free-running serve_stdin step has no --require-ids")
    return errs
def check_plans(specs: dict[str, dict], suffix_to_key: dict[str, str], identities: dict) -> tuple[list[str], dict]:
    """(errors, report) over {plan id: spec}. report: commands checked and not checked, and the table identities used."""
    errors: list[str] = []
    checked, unchecked, used = 0, [], {}
    for pid, spec in specs.items():
        for inv in engine_invocations(spec, suffix_to_key):
            if inv["key"] is None:
                unchecked.append(f"{pid}/{inv['step']}")
                continue
            key = inv["key"]
            try:
                t = load_table(key)
            except ConformanceError as e:
                errors.append(f"{pid}/{inv['step']}: {e}")
                continue
            if t["bin_sha256"] != identities["engines"][key]["bin_sha256"]:
                errors.append(f"{pid}/{inv['step']}: table of {key} is for binary {t['bin_sha256'][:8]}, identities.json has {identities['engines'][key]['bin_sha256'][:8]}")
            used[key] = {"bin_sha256": t["bin_sha256"], "table_sha256": table_sha256(key)}
            checked += 1
            errors += [f"{pid}/{inv['step']}: {e}" for e in validate_argv(key, inv["argv"], t)]
            errors += [f"{pid}/{e}" for e in driver_errors(inv["step"], inv)]
    return errors, {"commands_checked": checked, "not_checked_other_programs": unchecked, "tables": dict(sorted(used.items()))}
def gate(specs: dict[str, dict], suffix_to_key: dict[str, str], identities: dict, preflight_cells: list[dict] | None = None, manifest: dict | None = None) -> dict:
    """Raises before anything is frozen. With `preflight_cells` (the cells of the plans) and/or `manifest`, the FOXFIRE pre-freeze certification
    (tools/wildfire/preflight.py: context with the authoritative encoder and the derived CTX_SLACK, runtime dependencies, evidence provenance, plan-to-window) runs too."""
    errors, report = check_plans(specs, suffix_to_key, identities)
    if preflight_cells is not None or manifest is not None:
        import preflight
        try:
            errors += preflight.check_cells(preflight_cells or [])
            errors += preflight.check_manifest(manifest) if manifest is not None else []
        except preflight.PreflightError as e:
            errors.append(f"preflight: {e}")
        report["preflight"] = {"cells": len(preflight_cells or []), "manifest": manifest is not None, "gpu_only_contracts": [g["id"] for g in preflight.GPU_ONLY_CONTRACTS]}
    if errors:
        raise ConformanceError("CLI conformance failed, the plans are not frozen:\n  " + "\n  ".join(errors))
    return report
# ---------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("derive")
    d.add_argument("--host", required=True)
    d.add_argument("--pin-src", required=True)
    d.add_argument("--upstream-src", required=True)
    c = sub.add_parser("check")
    c.add_argument("--plans", default=str(ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-q"))
    a = ap.parse_args(argv)
    ident = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "identities.json").read_text())
    if a.cmd == "derive":
        pin, up = source_arity(pathlib.Path(a.pin_src)), source_arity(pathlib.Path(a.upstream_src))
        TABLE_DIR.mkdir(parents=True, exist_ok=True)
        for key, e in ident["engines"].items():
            t = derive_table(key, e, a.host, pin, up)
            if t is None:
                print(f"{key}: store path not on {a.host}, no table")
                continue
            table_path(key).write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
            print(f"{key}: {len(t['engine_flags'])} engine flags, {len(t['server_flags'] or {})} server flags")
        return 0
    import yaml
    sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
    import gen_campaign_q as gq
    specs = {p.stem: yaml.safe_load(p.read_text()) for p in sorted(pathlib.Path(a.plans).glob("*.yaml"))}
    fb = ROOT / "results" / "wildfire" / "firebreak" / "identities.json"       # FIREBREAK engines (UPDF) are not in overdrive2/identities.json
    if fb.exists():
        ident = {**ident, "engines": {**ident["engines"], **{k: v for k, v in json.loads(fb.read_text())["engines"].items() if k not in ident["engines"]}}}
    errors, report = check_plans(specs, {**{v: k for k, v in gq.SUFFIX.items()}, "_UPDF": "UPDF"}, ident)
    for e in errors:
        print("cli-conformance:", e)
    print(f"cli-conformance: {report['commands_checked']} engine/server commands in {len(specs)} plans, {len(errors)} error(s)")
    return 1 if errors else 0
if __name__ == "__main__":
    sys.exit(main())
