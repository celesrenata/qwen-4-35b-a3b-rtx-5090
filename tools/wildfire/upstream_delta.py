#!/usr/bin/env python3
"""Upstream pin parsing and patch classification (CPU only; reads files, runs git only on a local clone).
  upstream_delta.py lock                     validate pins/upstream.lock (40-hex SHAs for every commit row, 40-hex HF revisions)
  upstream_delta.py classify <patches-dir> <old-tree> <new-tree>
                                             `git apply --check` each patch (forward, reverse) on two scratch extracts
  upstream_delta.py log <clone>              commits old_pin..pin touching qwen4exp / spec / serve (one line each)
Classification of a patch against the new tree: applies cleanly -> complements; reverse-applies -> already-present;
fails forward and reverse -> conflicts (superseded only where the doc names the upstream commit that replaces it)."""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SHA40 = re.compile(r"^[0-9a-f]{40}$")
COMMIT_KEYS = ("old_pin", "head", "pr1263_merge", "pr1263_head", "commit_4dbca9ce", "commit_8f2bb38", "commit_6fac3cc",
               "commit_7896340", "commit_b26f3a3")
PATHS = ("src/models/qwen4exp", "src/spec", "src/program/serve", "serve", "include/basalt/models/qwen4exp", "include/basalt/spec")


def parse_lock(text):
    rows = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, _, v = line.partition("=")
        if k in rows:
            raise ValueError(f"duplicate key {k}")
        rows[k] = v
    return rows


def validate_lock(rows):
    errors = []
    for k in COMMIT_KEYS:
        if not SHA40.match(rows.get(k, "")):
            errors.append(f"{k}: not a 40-hex SHA")
    for k, v in rows.items():
        if k.startswith("hf_") and not SHA40.match(v):
            errors.append(f"{k}: not a 40-hex revision")
    for k in ("repo", "branch"):
        if not rows.get(k):
            errors.append(f"{k}: missing")
    return errors


def classify_patch(forward_ok, reverse_ok):
    """forward/reverse = `git apply --check` succeeded on the new tree."""
    if reverse_ok:
        return "already-present"
    if forward_ok:
        return "complements"
    return "conflicts"


def _apply_check(tree, patch, reverse=False):
    cmd = ["git", "apply", "--check"] + (["-R"] if reverse else []) + [str(patch)]
    return subprocess.run(cmd, cwd=tree, capture_output=True).returncode == 0


def classify_dir(patches, old_tree, new_tree):
    out = []
    for p in sorted(pathlib.Path(patches).glob("0*.patch")):
        f_old, f_new, r_new = _apply_check(old_tree, p), _apply_check(new_tree, p), _apply_check(new_tree, p, True)
        out.append({"patch": p.name, "applies_on_old": f_old, "applies_on_new": f_new, "reverse_on_new": r_new,
                    "class": classify_patch(f_new, r_new)})
    return out


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "lock":
        rows = parse_lock((ROOT / "pins" / "upstream.lock").read_text())
        errs = validate_lock(rows)
        print("\n".join(errs) if errs else f"ok: {len(rows)} rows")
        return 1 if errs else 0
    if cmd == "classify" and len(argv) == 5:
        for r in classify_dir(argv[2], argv[3], argv[4]):
            print(r)
        return 0
    if cmd == "log" and len(argv) == 3:
        rows = parse_lock((ROOT / "pins" / "upstream.lock").read_text())
        r = subprocess.run(["git", "-C", argv[2], "log", "--format=%h %ad %s", "--date=short",
                            f"{rows['old_pin']}..{rows['head']}", "--", *PATHS], capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        return r.returncode
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
