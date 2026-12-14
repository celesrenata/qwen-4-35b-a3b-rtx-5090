#!/usr/bin/env python3
"""PHOENIX B4: the pinned engine's own flag grammar, read from source, for the host-independent check of the generated Stage 1 engine commands (CPU only; no engine runs).
The grammar comes from two files of the pinned upstream (a8c99e07, see SOURCE_FILES; read with `git show` only, identified by git blob id and sha256):
  src/program/cli/arguments.cpp          the common flags, `else if (a == "--flag") ... next("--flag")`
  src/models/qwen4exp/flags.cpp          the Qwen3.6-35B-A3B (Flash-Next, qwen4exp) flags
A flag takes a value when its branch calls next(...) / args.next(...); its value is an integer when the branch uses atoi/atoll/from_chars and a float when it uses atof/strtof.
Value rules that the source states in prose are checked only when the pinned source still contains the statement (VALUE_RULES).
validate(argv_flags) -> list of problems (empty = the flags are accepted by the engine's parser). A generated command is a flag template: the engine also needs `--model PACK` and one
token input (`--tokens-file IDS`), which the Stage 1 driver binds per prompt (cell "pack" and "ids"); bind_inputs() adds them so the whole argv is checked, as tools/wildfire/gen_baseline_specs.py does."""
from __future__ import annotations
import hashlib
import os
import pathlib
import re
import subprocess

UPSTREAM_COMMIT = "a8c99e072946458da9744423202cb2d3795cefa9"
SOURCE_FILES = {
    "src/program/cli/arguments.cpp": ("bdf7dc702bd42ed684d9be8342fa66f00c6f1a23", "650f87da77f71ed70dbd9193ac2da2f8629857cc2ddfab7998674207e1716fed"),
    "src/models/qwen4exp/flags.cpp": ("611760e884961517cf05467e450ea0ced0dc0946", "f2fc6e0a022b7358638521c3056925a21aec3d9ce0bc5b418973cba1bb82f2be"),
}
# source statement that must still be present for the extra value rule to apply
VALUE_RULES = {
    "--drafter": ('o.drafter != "mtp" && o.drafter != "dflash2"', lambda v: v in ("mtp", "dflash2")),
    "--prefill": ('v == "auto" || v.rfind("auto:", 0) == 0', lambda v: v == "auto" or bool(re.fullmatch(r"auto:\d+|\d+", v))),
    "--eos-ids": ("parse_i64_list(next(\"--eos-ids\")", lambda v: bool(re.fullmatch(r"-?\d+(,-?\d+)*", v))),
}
_MATCH = re.compile(r'(?:else\s+)?if\s*\(\s*a\s*==\s*"(--[A-Za-z0-9-]+)"')
_FLAG = re.compile(r'a\s*==\s*"(--[A-Za-z0-9-]+)"')
_INT = re.compile(r"\b(atoi|atoll|from_chars)\b")
_FLT = re.compile(r"\b(atof|strtof)\b")
_NUM_INT, _NUM_FLT = re.compile(r"-?\d+"), re.compile(r"-?\d+(\.\d+)?([eE]-?\d+)?")


def default_upstream_repo() -> str:
    r = subprocess.run(["git", "-C", str(pathlib.Path(__file__).resolve().parent), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True,
                       env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    return str(pathlib.Path(r.stdout.strip()).parent / "work" / "upstream" / "basalt") if r.returncode == 0 and r.stdout.strip() else ""


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"})


def read_source(repo, commit: str = UPSTREAM_COMMIT, files: dict | None = None) -> tuple[dict[str, str] | None, list[str]]:
    """-> ({path: text}, []) when every pinned blob id and sha256 matches, else (None, reasons). Reads git objects only."""
    files, why, out = files or SOURCE_FILES, [], {}
    if not repo or not pathlib.Path(repo).is_dir():
        return None, [f"pinned engine source repository {repo or '(unset)'} does not exist"]
    for path, (blob, sha) in sorted(files.items()):
        b = _git(repo, "rev-parse", f"{commit}:{path}")
        got = b.stdout.decode().strip() if b.returncode == 0 else None
        data = _git(repo, "show", f"{commit}:{path}").stdout if got else b""
        if got != blob:
            why.append(f"{path}: blob {got and got[:12]} != pinned {blob[:12]}")
        elif hashlib.sha256(data).hexdigest() != sha:
            why.append(f"{path}: sha256 differs from the pin")
        else:
            out[path] = data.decode()
    return (None, why) if why else (out, [])


def parse_grammar(texts: dict[str, str]) -> dict[str, dict]:
    """-> {flag: {"value": bool, "kind": "int"|"float"|"str"|None, "from": path}}. A branch runs from its `a == "--flag"` to the next such `if`."""
    g: dict[str, dict] = {}
    for path, text in sorted(texts.items()):
        lines = text.split("\n")
        starts = [0]
        for ln in lines:
            starts.append(starts[-1] + len(ln) + 1)
        for m in _MATCH.finditer(text):
            first = text.count("\n", 0, m.start())
            base = len(lines[first]) - len(lines[first].lstrip())
            last = first + 1
            while last < len(lines) and (not lines[last].strip() or len(lines[last]) - len(lines[last].lstrip()) > base):
                last += 1
            block = "\n".join(lines[first:last])  # the branch: its condition lines and everything indented deeper than the `else if`
            cond = []
            for ln in lines[first:last]:
                if "a ==" not in ln:
                    break
                cond.append(ln)
            cond = "\n".join(cond)
            has_value = "next(" in block
            kind = None if not has_value else "int" if _INT.search(block) else "float" if _FLT.search(block) else "str"
            for flag in dict.fromkeys(_FLAG.findall(cond)) or [m.group(1)]:
                g.setdefault(flag, {"value": has_value, "kind": kind, "from": path})
    return g


def load(repo=None) -> tuple[dict | None, dict | None, list[str]]:
    """-> (grammar, source texts, reasons). None grammar when the pinned source is not readable."""
    texts, why = read_source(repo if repo is not None else default_upstream_repo())
    return (parse_grammar(texts), texts, []) if texts else (None, None, why)


def bind_inputs(flags: list[str], pack: str = "PACK.basalt", ids: str = "IDS.txt") -> list[str]:
    return ["--model", pack, "--tokens-file", ids, *flags]


def validate(argv_flags: list[str], grammar: dict, texts: dict[str, str] | None = None) -> list[str]:
    """Problems with a flag list under the engine's parser: unknown flag, missing or flag-like value, a value on a boolean flag, a non-numeric number, a rule the source states."""
    why, i = [], 0
    while i < len(argv_flags):
        a = argv_flags[i]
        spec = grammar.get(a)
        if spec is None:
            why.append(f"unknown flag {a}")
            i += 1
            continue
        if not spec["value"]:
            i += 1
            continue
        if i + 1 >= len(argv_flags):
            why.append(f"{a} needs a value")
            break
        v = argv_flags[i + 1]
        if v.startswith("--"):
            why.append(f"{a} needs a value, got flag {v}")
        else:
            if spec["kind"] == "int" and not _NUM_INT.fullmatch(v) and a != "--prefill":
                why.append(f"{a} needs an integer, got {v!r}")
            if spec["kind"] == "float" and not _NUM_FLT.fullmatch(v):
                why.append(f"{a} needs a number, got {v!r}")
            rule = VALUE_RULES.get(a)
            if rule and texts is not None and any(rule[0] in t for t in texts.values()) and not rule[1](v):
                why.append(f"{a} value {v!r} is refused by the engine")
        i += 2
    return why
