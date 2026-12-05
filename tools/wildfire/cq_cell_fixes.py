#!/usr/bin/env python3
"""Campaign Q plan-cell repairs (the defects of cq-w1-r1, docs/OVERDRIVE_CAMPAIGN_Q_W1_RESULTS.md). CPU only; data in, data out.
A generate-mode engine run refuses `--spec < 2` ("runs its experts in verify windows: it needs --spec T (T >= 2; --serve also takes 0) and --prefill CHUNK",
load/model.cpp). The committed matrices (results/wildfire/overdrive2/*-cells.json) still carry such cells; a cell a plan schedules is repaired here, by an explicit
decision per cell, so no plan ever starts a run the engine refuses:
  serve   the no-speculation arm IS the point (a reference the speculative arms are compared with): it becomes the engine's own `--serve --spec 0` protocol, fed by
          tools/wildfire/serve_stdin.py with `GEN <max_new> temperature=0 <prompt ids>` (the engine takes --spec 0 only as `--serve`); the ids are the `T <id>` lines
  spec2   no-speculation was not the point (the cell measures an allocation, or compares writer variants with identical flags): `--spec 2` (plus `--drafter mtp` where the
          engine has the flag), the same on every arm of the comparison
A scheduled generate cell with spec < 2 and no decision here raises: a person decides, the generator does not guess."""
from __future__ import annotations
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
DECISIONS = {
    "gen-up-c256-s0": ("serve", "q-01: the UP no-speculation ids are the reference of 'spec 0 equal to spec 2 removes speculation as the cause of the token-20 divergence'"),
    "df2-r0d-s0-coding8K-up": ("serve", "q-02: no speculation on the R0D pack is the control of the MTP and DFlash2 arms"),
    "pq-alloc-auto-up": ("spec2", "q-05b: the cell measures the automatic prefill chunk allocation at load; speculation was never the point"),
    "kvf6-ids-up": ("spec2", "q-07: UP versus UPF6 writer variants compare ids at identical flags; the flags only have to be the same on every arm"),
    "kvf6-ids-upf6-unset": ("spec2", "q-07: same flags as kvf6-ids-up"),
    "kvf6-ids-upf6-off": ("spec2", "q-07: same flags as kvf6-ids-up"),
    "kvf6-ids-upf6-k": ("spec2", "q-07: same flags as kvf6-ids-up"),
    "kvf6-ids-upf6-v": ("spec2", "q-07: same flags as kvf6-ids-up"),
    "kvf6-ids-upf6-kv": ("spec2", "q-07: same flags as kvf6-ids-up"),
}
def _value(a: list[str], flag: str) -> str | None:
    return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else None
def _drop(a: list[str], flag: str, has_value: bool) -> list[str]:
    out, i = [], 0
    while i < len(a):
        if a[i] == flag:
            i += 2 if has_value else 1
            continue
        out.append(a[i])
        i += 1
    return out
def needs_repair(cell: dict) -> bool:
    """A generate cell the engine would refuse: --spec below 2, or neither --spec nor a drafter."""
    a = cell.get("argv") or []
    if cell.get("mode") != "generate" or "--tokens-file" not in a:
        return False
    spec = _value(a, "--spec")
    if spec is not None:
        return not spec.isdigit() or int(spec) < 2
    return not ({"--drafter", "--mtp"} & set(a))
def fix_cell(cell: dict, engine_flags: set[str], hash_ids, spec_config_from_argv) -> tuple[dict, dict | None]:
    """(cell, decision record or None). The input cell is not modified."""
    if not needs_repair(cell):
        return cell, None
    cid = cell["id"]
    if cid not in DECISIONS:
        raise ValueError(f"{cid}: a generate cell the engine refuses (--spec < 2) and no decision in cq_cell_fixes.DECISIONS (serve or spec2)")
    kind, why = DECISIONS[cid]
    c = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in cell.items()}
    a = list(c["argv"])
    before = "generate --spec " + str(_value(a, "--spec"))
    if kind == "spec2":
        if "--spec" in a:
            a[a.index("--spec") + 1] = "2"
        else:
            a += ["--spec", "2"]
        if "--drafter" not in a and "--mtp" not in a and "--drafter" in engine_flags:
            a += ["--drafter", "mtp"]
        c["argv"] = a
        c["acceptance"] = list(c.get("acceptance", [])) + [f"decision (cq-gen-fix): converted from {before} (the engine refuses it in generate mode) to --spec 2 with a drafter; {why}"]
        after = "generate --spec 2" + (" --drafter mtp" if "--drafter" in a else "")
    else:
        ids_file, max_new = _value(a, "--tokens-file"), int(_value(a, "--max-new") or 0)
        if not max_new:
            raise ValueError(f"{cid}: serve conversion needs --max-new")
        ids = [int(x) for x in (ROOT / ids_file).read_text().replace(",", " ").split()]
        a = _drop(_drop(_drop(a, "--tokens-file", True), "--max-new", True), "--stats", False)
        a = ["--serve"] + a
        c["argv"], c["mode"] = a, "serve"
        c["stdin_feed"] = {"gen": f"GEN {max_new} temperature=0", "ids_file": ids_file, "require_ids": max_new}
        c["workload"] = {"prompt_ids_sha256": hash_ids(ids), "prompt_tokens": len(ids), "max_tokens": max_new,
                         **{k: v for k, v in spec_config_from_argv(a).items() if v is not None}}
        c["assertions"] = [x for x in c["assertions"] if not x.startswith("output line carries")] + [
            f"serve_stdin: DONE line with a finish other than cancel and exactly {max_new} `T <id>` lines (--require-done, --require-ids {max_new}); ids in ids.txt",
            "no cancel: the engine cancels a request at the end of its input, so serve_stdin keeps stdin open until DONE"]
        c["acceptance"] = list(c.get("acceptance", [])) + [
            f"decision (cq-gen-fix): converted from {before} (refused by the engine in generate mode) to the engine's `--serve --spec 0` protocol; {why}; "
            "the generated ids are the `T <id>` lines (ids.txt) of the request, not a `basalt generate` output line"]
        after = "serve --spec 0 (serve_stdin)"
    return c, {"cell": cid, "before": before, "after": after, "decision": kind, "reason": why}
