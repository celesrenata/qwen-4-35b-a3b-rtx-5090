#!/usr/bin/env python3
"""Reject a DFlash 2 cell whose loaded weight representation differs from the requested precision (CPU only, reads logs).
  dflash2_repr_check.py check --stderr FILE [--also FILE ...] --want bf16|nvfp4 [--engine legacy|updf] [--json OUT]   (--also: more log files read as one, e.g. the server's stdout)
  dflash2_repr_check.py argv  --cells FILE        every `--drafter dflash2` cell must pass --dflash2-weights explicitly and run in --serve mode
  dflash2_repr_check.py drafted --stdout FILE --spec N   a generate-mode report whose non-lookup windows are all full width with no accepted draft:
                                                   the signature of a loop that never called the drafter (see GENERATE_NEVER_DRAFTS)
Exit 0 pass, 5 mismatch (the cell is invalid), 2 usage.
Why (docs/FIREBREAK_DFLASH2_RECOVERY.md): the bd262913 default of --dflash2-weights is "nvfp4" (options.hpp:87, commit a904ebd2), so a cell
that names no precision runs NVFP4, and the engine logs a line for NVFP4 only; BF16 is silent.
Two engine kinds:
  updf    the UPDF candidate (patch 0012) logs `dflash2: weights requested=R loaded=L big=B small=S tensors ... ` and, at the first
          draft, `dflash2: dispatch big=B small=S selector=bf16`.  Both must equal the request; BF16 means big=bf16 small=bf16.
  legacy  UP and earlier: no representation line exists.  The only evidence is the NVFP4 rounding line.  A BF16 request is
          rejected when that line is present and is NEVER accepted on silence alone (reported as `unproven`, exit 5 unless
          --allow-unproven), because a missing line cannot tell BF16 from a binary that does not print it.  An NVFP4 request
          is accepted when the line is present and rejected when it is absent."""
import argparse
import json
import pathlib
import re
import sys

EXIT_OK, EXIT_MISMATCH, EXIT_USAGE = 0, 5, 2
LEGACY_NVFP4_LINE = "dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)"
LOADED_RE = re.compile(r"dflash2: weights requested=(\w+) loaded=(\w+) big=(\w+) small=(\w+) tensors bf16=(\d+) q8=(\d+) nvfp4=(\d+)"
                       r" section_bytes=(\d+) device_weight_bytes=(\d+)")
DISPATCH_RE = re.compile(r"dflash2: dispatch big=(\w+) small=(\w+) selector=(\w+)")
WANT = {"bf16": {"big": "bf16", "small": "bf16"}, "nvfp4": {"big": "nvfp4", "small": "q8"}}
N_BIG_PER_LAYER, N_LAYERS = 7, 5   # q k v o gate up down


def parse(text):
    """Facts the log states. Keys: legacy_nvfp4_line (bool), loaded (dict or None), dispatch (dict or None)."""
    loaded = dispatch = None
    for line in text.splitlines():
        m = LOADED_RE.search(line)
        if m and loaded is None:
            g = m.groups()
            loaded = {"requested": g[0], "loaded": g[1], "big": g[2], "small": g[3], "bf16": int(g[4]), "q8": int(g[5]),
                      "nvfp4": int(g[6]), "section_bytes": int(g[7]), "device_weight_bytes": int(g[8])}
        m = DISPATCH_RE.search(line)
        if m and dispatch is None:
            dispatch = {"big": m.group(1), "small": m.group(2), "selector": m.group(3)}
    return {"legacy_nvfp4_line": LEGACY_NVFP4_LINE in text, "loaded": loaded, "dispatch": dispatch}


def requested_in_argv(argv):
    """The precision a cell's argv names: 'bf16', 'nvfp4' or None (relying on the engine default, the defect).
    Handles `--dflash2-weights V` and `--dflash2-weights=V`; the last occurrence wins as in the engine's flag loop."""
    val = None
    for i, a in enumerate(argv):
        if a == "--dflash2-weights" and i + 1 < len(argv):
            val = argv[i + 1]
        elif a.startswith("--dflash2-weights="):
            val = a.split("=", 1)[1]
    return val


def check(text, want, engine="updf"):
    """Returns (verdict, reasons). verdict: pass | mismatch | unproven. A cell may only be used for the precision when pass."""
    if want not in WANT:
        raise ValueError(f"want must be bf16 or nvfp4, not {want!r}")
    f = parse(text)
    why = []
    if engine == "legacy":
        if f["loaded"] or f["dispatch"]:
            why.append("a legacy check was given a log with the UPDF representation lines; use --engine updf")
            return "mismatch", why
        if want == "nvfp4":
            if f["legacy_nvfp4_line"]:
                return "pass", []
            return "mismatch", ["NVFP4 requested but the engine did not log the rounding line"]
        if f["legacy_nvfp4_line"]:
            return "mismatch", ["BF16 requested but the engine rounded the projections to NVFP4 (the Campaign Q v2 d8 defect)"]
        return "unproven", ["BF16 requested; a legacy engine logs nothing for BF16, so the representation is not proven"]
    ld, dp = f["loaded"], f["dispatch"]
    if ld is None:
        why.append("no `dflash2: weights requested=... loaded=...` line (is this an UPDF engine?)")
    else:
        w = WANT[want]
        if ld["requested"] != want:
            why.append(f"engine saw requested={ld['requested']}, the cell wanted {want}")
        if ld["loaded"] != want:
            why.append(f"loaded={ld['loaded']}, wanted {want}")
        if ld["big"] != w["big"] or ld["small"] != w["small"]:
            why.append(f"formats big={ld['big']} small={ld['small']}, wanted big={w['big']} small={w['small']}")
        nbig = N_BIG_PER_LAYER * N_LAYERS
        if want == "bf16" and (ld["q8"] or ld["nvfp4"]):
            why.append(f"BF16 load reports q8={ld['q8']} nvfp4={ld['nvfp4']} tensors")
        if want == "nvfp4" and ld["nvfp4"] != nbig:
            why.append(f"NVFP4 load reports nvfp4={ld['nvfp4']} tensors, expected {nbig}")
        if want == "bf16" and ld["device_weight_bytes"] < ld["section_bytes"]:
            why.append("BF16 device weight bytes are smaller than the section: something was rounded")
    if dp is None:
        why.append("no `dflash2: dispatch big=... small=...` line: the first draft never ran, so the kernel path is unproven")
    else:
        w = WANT[want]
        if dp["big"] != w["big"] or dp["small"] != w["small"]:
            why.append(f"dispatch big={dp['big']} small={dp['small']}, wanted big={w['big']} small={w['small']}")
        if dp["selector"] != "bf16":
            why.append(f"selector={dp['selector']}, expected bf16")
    return ("pass" if not why else "mismatch"), why


GENERATE_NEVER_DRAFTS = ("load/decode.cpp (bd262913) drives the speculative generate loop with `use_mtp = !o.mtp.empty()`; with --drafter dflash2 only "
                         "o.dflash2 is set, so the loop fills every window slot with token 0 (`: 0`, no oracle) at the fixed width --spec and never "
                         "calls Dflash2Drafter::commit or draft. Only the serve engine (qfn_solo.cpp solo_draft_block, qfn_session.cpp) drives it.")


def with_precision(argv, want):
    """argv with exactly one `--dflash2-weights WANT` (any earlier occurrence, either spelling, is removed): a generator calls this so no cell
    can rely on the engine's default."""
    if want not in WANT:
        raise ValueError(f"want must be bf16 or nvfp4, not {want!r}")
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a == "--dflash2-weights":
            skip = True
        elif not a.startswith("--dflash2-weights="):
            out.append(a)
    return out + ["--dflash2-weights", want]


def cell_assertions(want, stderr_name="stderr"):
    """The assertion strings a DFlash 2 cell of precision `want` carries (the o2_cells `assertions` field): the harness runs
    `dflash2_repr_check.py check` on the cell's stderr and the cell is invalid unless it exits 0."""
    if want not in WANT:
        raise ValueError(f"want must be bf16 or nvfp4, not {want!r}")
    w = WANT[want]
    return [f"{stderr_name}: `dflash2_repr_check.py check --engine updf --want {want}` exits 0: 'dflash2: weights requested={want} loaded={want} big={w['big']} small={w['small']}' "
            f"and 'dflash2: dispatch big={w['big']} small={w['small']} selector=bf16' are present and equal; a cell whose loaded representation differs from the request is invalid",
            f"argv names --dflash2-weights {want} explicitly (the engine's default is nvfp4) and runs --serve (the generate loop never drafts with the block drafter)"]


def check_cells(doc, serve_only=True):
    """Findings for a cells document: every `--drafter dflash2` cell must name --dflash2-weights bf16|nvfp4 and, because the generate
    decode loop never drafts with the block drafter, must run in serve mode (`mode` of the cell, or `--serve` in its argv)."""
    out = []
    for c in doc["cells"]:
        a = c.get("argv", [])
        if "--drafter" in a and a[a.index("--drafter") + 1] == "dflash2":
            r = requested_in_argv(a)
            if r not in WANT:
                out.append({"cell": c["id"], "finding": "no explicit --dflash2-weights" if r is None else f"bad value {r!r}"})
            if serve_only and c.get("mode") == "generate" and "--serve" not in a:
                out.append({"cell": c["id"], "finding": "generate mode never drafts with DFlash2 (" + GENERATE_NEVER_DRAFTS[:60] + "...)"})
    return out


def never_drafted(report_text, spec):
    """True when a generate-mode stdout (spec_counters report lines) shows the signature of a loop that never drafted: every window that is
    not a prompt-lookup window has width `spec`, none of their drafts was accepted, and there were such windows. Returns (bool, facts)."""
    import re
    m = re.search(r"non-lookup windows (\d+) \(T>1\), drafts accepted (\d+) of (\d+); lookup windows (\d+)", report_text)
    w = re.search(r"^window sizes\s+(.*)$", report_text, re.M)
    if not m or not w:
        return False, {"reason": "no spectre counters / window sizes lines (patch 0004 build needed)"}
    nl_windows, ok, offered = int(m[1]), int(m[2]), int(m[3])
    hist = {int(t): int(n) for t, n in re.findall(r"T(\d+):(\d+)", w[1])}
    full = hist.get(spec, 0)
    facts = {"non_lookup_windows": nl_windows, "accepted": ok, "offered": offered, "full_width_windows": full, "spec": spec}
    return bool(nl_windows > 0 and ok == 0 and offered == nl_windows * (spec - 1) and full >= nl_windows), facts


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--stderr", required=True)
    c.add_argument("--also", action="append", default=[])
    c.add_argument("--want", required=True)
    c.add_argument("--engine", default="updf", choices=("legacy", "updf"))
    c.add_argument("--allow-unproven", action="store_true")
    c.add_argument("--json")
    g = sub.add_parser("argv")
    g.add_argument("--cells", required=True)
    d = sub.add_parser("drafted")
    d.add_argument("--stdout", required=True)
    d.add_argument("--spec", type=int, required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return EXIT_USAGE
    if a.cmd == "drafted":
        never, facts = never_drafted(pathlib.Path(a.stdout).read_text(errors="replace"), a.spec)
        print(f"dflash2_repr_check: {facts}")
        print("dflash2_repr_check: drafted", "NEVER (the drafter was not called)" if never else "no never-drafted signature")
        return EXIT_MISMATCH if never else EXIT_OK
    if a.cmd == "argv":
        findings = check_cells(json.loads(pathlib.Path(a.cells).read_text()))
        for f in findings:
            print(f"dflash2_repr_check: {f['cell']}: {f['finding']}")
        print(f"dflash2_repr_check: argv {'OK' if not findings else 'FAILED'} ({len(findings)} cells without an explicit precision)")
        return EXIT_OK if not findings else EXIT_MISMATCH
    if a.want not in WANT:
        print(f"dflash2_repr_check: --want must be bf16 or nvfp4, not {a.want!r}", file=sys.stderr)
        return EXIT_USAGE
    p = pathlib.Path(a.stderr)
    if not p.is_file():
        print(f"dflash2_repr_check: no such file {p}", file=sys.stderr)
        return EXIT_USAGE
    extra = [pathlib.Path(x) for x in a.also]
    if not all(x.is_file() for x in extra):
        print(f"dflash2_repr_check: no such file in --also: {[str(x) for x in extra if not x.is_file()]}", file=sys.stderr)
        return EXIT_USAGE
    text = "\n".join([p.read_text(errors="replace")] + [x.read_text(errors="replace") for x in extra])
    verdict, why = check(text, a.want, a.engine)
    for w in why:
        print(f"dflash2_repr_check: {w}")
    print(f"dflash2_repr_check: want={a.want} engine={a.engine} verdict={verdict}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"want": a.want, "engine": a.engine, "verdict": verdict, "reasons": why,
                                                    "facts": parse(text)}, indent=1, sort_keys=True) + "\n")
    ok = verdict == "pass" or (verdict == "unproven" and a.allow_unproven)
    return EXIT_OK if ok else EXIT_MISMATCH


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
