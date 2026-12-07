#!/usr/bin/env python3
"""Reject a DFlash 2 cell whose loaded weight representation differs from the requested precision (CPU only, reads logs).
  dflash2_repr_check.py check --stderr FILE [--also FILE ...] --want bf16|nvfp4|stored [--engine legacy|updf] [--json OUT]   (--also: more log files read as one, e.g. the server's stdout)
  dflash2_repr_check.py serve-check --stdout SERVER.stdout --home HOME --want bf16|nvfp4|stored [--provenance FILE] [--proposals FILE] [--min-windows N] [--json OUT]
                                                   serve mode: the evidence is the engine log the server NAMES on its stdout (`[server] engine log: PATH`) under an isolated
                                                   per-cell HOME, bound to this server process, engine identity and request, plus real proposals consumed by the verifier
  dflash2_repr_check.py provenance-begin --out FILE --cell ID --home HOME --engine-bin BIN --expected-sha256 SHA [--prompt-tokens N]
                                                   written by a CPU step BEFORE the server cell: start stamp (engine-log clock), the engine binary's real SHA-256 against the frozen one
  dflash2_repr_check.py argv  --cells FILE [--want stored]   every `--drafter dflash2` cell must pass --dflash2-weights explicitly and run in --serve mode
                                                   (--want stored, U7 engines: the flag no longer exists, so a cell must NOT pass it)
  dflash2_repr_check.py drafted --stdout FILE --spec N   a generate-mode report whose non-lookup windows are all full width with no accepted draft:
                                                   the signature of a loop that never called the drafter (see GENERATE_NEVER_DRAFTS)
Exit 0 pass, 5 mismatch (the cell is invalid), 2 usage.
Why (docs/FIREBREAK_DFLASH2_RECOVERY.md): the bd262913 default of --dflash2-weights is "nvfp4" (options.hpp:87, commit a904ebd2), so a cell
that names no precision runs NVFP4, and the engine logs a line for NVFP4 only; BF16 is silent.
Three representations (want):
  bf16 / nvfp4  the UPDF candidate on bd262913 (`--dflash2-weights` exists); behaviour unchanged.
  stored        the U7 engine (a8c99e07, patch 0020): `--dflash2-weights` was removed in 0.7.0, the pack's tensor types decide and the line says
                `requested=stored`.  For the R0D drafter (BF16 as stored) the gate demands loaded=bf16 big=bf16 small=bf16, exactly 81 tensors
                (6 + 15 x 5 layers) all BF16, q8=0 nvfp4=0, device_weight_bytes >= section_bytes, dispatch big=bf16 small=bf16 selector=bf16.
                Every string must be one the loader can print (unknown requested/loaded/format/selector is a mismatch).  The loader prints no tensor
                names, so tensor provenance is: the counts above plus the absence of the new-pack-only evidence (`draft head over N listed tokens`,
                printed only when the pack has a draft vocabulary; the legacy NVFP4 rounding line).  New-pack-only tensors are never required.
Two engine kinds:
  updf    the UPDF candidate (patch 0012) logs `dflash2: weights requested=R loaded=L big=B small=S tensors ... ` and, at the first
          draft, `dflash2: dispatch big=B small=S selector=bf16`.  Both must equal the request; BF16 means big=bf16 small=bf16.
  legacy  UP and earlier: no representation line exists.  The only evidence is the NVFP4 rounding line.  A BF16 request is
          rejected when that line is present and is NEVER accepted on silence alone (reported as `unproven`, exit 5 unless
          --allow-unproven), because a missing line cannot tell BF16 from a binary that does not print it.  An NVFP4 request
          is accepted when the line is present and rejected when it is absent."""
import argparse
import hashlib
import json
import pathlib
import re
import sys
import time

EXIT_OK, EXIT_MISMATCH, EXIT_USAGE = 0, 5, 2
LEGACY_NVFP4_LINE = "dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)"
LOADED_RE = re.compile(r"dflash2: weights requested=(\w+) loaded=(\w+) big=(\w+) small=(\w+) tensors bf16=(\d+) q8=(\d+) nvfp4=(\d+)"
                       r" section_bytes=(\d+) device_weight_bytes=(\d+)")
DISPATCH_RE = re.compile(r"dflash2: dispatch big=(\w+) small=(\w+) selector=(\w+)")
NO_POOL_CELL_PREFIXES = ("g02-dump",)                  # G-02 capture cells run `--no-capture --no-pool` (diagnostic_only); the cell id is in the provenance stamp
RESIDENT_LINE = "every expert is resident"
WANT = {"bf16": {"big": "bf16", "small": "bf16"}, "nvfp4": {"big": "nvfp4", "small": "q8"}, "stored": {"big": "bf16", "small": "bf16"}}
N_BIG_PER_LAYER, N_LAYERS = 7, 5   # q k v o gate up down
STORED_TENSORS = 6 + 15 * N_LAYERS   # patch 0020 dflash2_report_problem: 6 besides each layer's 15 -> 81 for the R0D drafter
KNOWN_LOADED, KNOWN_FORMATS, KNOWN_REQUESTED = ("bf16", "q8", "nvfp4"), ("bf16", "q8", "nvfp4"), ("stored",)   # strings patch 0020's loader can print
DRAFT_VOCAB_RE = re.compile(r"draft head over (\d+) listed tokens")   # src/models/qwen4exp/decode/dflash2.cpp:420 (a8c99e07): only when the pack has a draft vocabulary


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
    return {"legacy_nvfp4_line": LEGACY_NVFP4_LINE in text, "loaded": loaded, "dispatch": dispatch,
            "draft_vocab_tokens": [int(n) for n in DRAFT_VOCAB_RE.findall(text)]}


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
        raise ValueError(f"want must be bf16, nvfp4 or stored, not {want!r}")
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
    if want == "stored":
        return _check_stored(f)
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


def _check_stored(f):
    """The U7 `requested=stored` rule for a BF16-stored R0D drafter. Unknown strings are rejected, not passed. Returns (verdict, reasons)."""
    ld, dp, why = f["loaded"], f["dispatch"], []
    if ld is None:
        why.append("no `dflash2: weights requested=... loaded=...` line (is this a U7 engine with patch 0020?)")
    else:
        if ld["requested"] not in KNOWN_REQUESTED:
            why.append(f"unknown requested={ld['requested']!r}: a U7 engine prints requested=stored (it has no --dflash2-weights)")
        elif ld["requested"] != "stored":
            why.append(f"engine saw requested={ld['requested']}, the cell wanted stored")
        for k in ("loaded",):
            if ld[k] not in KNOWN_LOADED:
                why.append(f"unknown {k}={ld[k]!r}")
        for k in ("big", "small"):
            if ld[k] not in KNOWN_FORMATS:
                why.append(f"unknown {k} format {ld[k]!r}")
        if ld["loaded"] in KNOWN_LOADED and ld["loaded"] != "bf16":
            why.append(f"loaded={ld['loaded']}, the R0D drafter is stored BF16")
        if ld["big"] in KNOWN_FORMATS and ld["small"] in KNOWN_FORMATS and (ld["big"], ld["small"]) != ("bf16", "bf16"):
            why.append(f"formats big={ld['big']} small={ld['small']}, the stored BF16 drafter is big=bf16 small=bf16")
        if ld["q8"] or ld["nvfp4"]:
            why.append(f"stored BF16 load reports q8={ld['q8']} nvfp4={ld['nvfp4']} tensors")
        if ld["bf16"] != STORED_TENSORS:
            why.append(f"tensor provenance: bf16={ld['bf16']} tensors, the R0D drafter section has exactly {STORED_TENSORS} (6 + 15 x {N_LAYERS} layers)")
        if ld["device_weight_bytes"] < ld["section_bytes"]:
            why.append("device weight bytes are smaller than the section: something was rounded")
    if f["legacy_nvfp4_line"]:
        why.append("the engine logged the NVFP4 rounding line: not a stored-BF16 load")
    if f["draft_vocab_tokens"]:
        why.append(f"`draft head over {f['draft_vocab_tokens'][0]} listed tokens`: the pack has a draft vocabulary, which R0D does not (a different target-weight identity)")
    if dp is None:
        why.append("no `dflash2: dispatch big=... small=...` line: the first draft never ran, so the kernel path is unproven")
    else:
        if (dp["big"], dp["small"]) != ("bf16", "bf16"):
            why.append(f"dispatch big={dp['big']} small={dp['small']}, wanted big=bf16 small=bf16")
        if dp["selector"] != "bf16":
            why.append(f"selector={dp['selector']}, expected bf16")
    return ("pass" if not why else "mismatch"), why
# ---------------------------------------------------------------- serve mode (FOXFIRE FIREBREAK recovery)
# Campaign F's check read server.stdout/stderr, but a serve-mode engine writes the representation and dispatch lines only to HOME/.cache/basalt/<id>/engine.log.
# The server names that file on its own stdout, so the log of THIS process is found by what the process says, never by globbing a shared HOME.
ENGINE_LOG_RE = re.compile(r"^\[server\] engine log: (\S+)", re.M)
STAMP_RE = re.compile(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ", re.M)
DONE_RE = re.compile(r"^\[server\] s\d+ done\s+pp=(\d+)/(\d+)c\s+[\d.]+s(?:\s+[\d.]+t/s)?\s+tg=(\d+)", re.M)   # the prefill rate appears on long prompts
MIN_WINDOWS = 3
def home_of(log_path):
    """HOME of an engine log path .../<HOME>/.cache/basalt/<id>/engine.log, else None."""
    parts = pathlib.PurePosixPath(log_path).parts
    return str(pathlib.PurePosixPath(*parts[:-4])) if len(parts) >= 5 and parts[-4:-2] == (".cache", "basalt") and parts[-1] == "engine.log" else None
def proposal_facts(text):
    """Counts from a BASALT_QWEN4_PROPOSAL_LOG (patch 0013): natural dflash2 windows, proposed tokens, windows the verifier consumed
    (target_rows of the window's width and a commit of accepted+1 tokens), accepted and committed totals. Malformed lines are counted, never skipped silently."""
    f = {"records": 0, "malformed": 0, "dflash2_windows": 0, "proposed": 0, "verified": 0, "accepted": 0, "committed": 0, "other_sources": {}}
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            f["malformed"] += 1
            continue
        f["records"] += 1
        src = r.get("source")
        if src != "dflash2" or r.get("corrupted"):
            f["other_sources"][str(src)] = f["other_sources"].get(str(src), 0) + 1
            continue
        f["dflash2_windows"] += 1
        props, rows, com, acc = r.get("proposals") or [], r.get("target_rows") or [], r.get("committed") or [], r.get("accepted")
        f["proposed"] += len(props)
        if props and len(rows) == r.get("T") and isinstance(acc, int) and len(com) == acc + 1:
            f["verified"] += 1
            f["accepted"] += acc
            f["committed"] += len(com)
    return f
def serve_check(stdout_text, log_texts, want, prov=None, proposals_text=None, min_windows=MIN_WINDOWS):
    """Verdict for a serve-mode DFlash 2 cell. log_texts: {path: text} of the engine logs the harness collected. Returns (verdict, reasons, facts).
    pass needs, all of: the server's own stdout names exactly one engine log under an isolated HOME and that log was read; the log is this process's (one load line,
    stamps inside the provenance window, engine and pid identity equal to the expected ones, the cell's request served); requested and loaded representation and the
    dispatch equal the request (`check`); proposal evidence: at least `min_windows` natural dflash2 windows whose proposals the verifier consumed.
    Initialisation or a first dispatch alone is `mismatch`."""
    why, facts = [], {}
    named = ENGINE_LOG_RE.findall(stdout_text)
    if len(set(named)) != 1:
        why.append(f"the server stdout names {len(set(named))} engine logs ({sorted(set(named))[:3]}); exactly one `[server] engine log:` line is required (is this a serve-mode stdout?)")
        facts["evidence_absent"] = ["engine-log-name"] if not named else []
        return "mismatch", why, facts
    path = named[0]
    home = home_of(path)
    facts["engine_log"], facts["home"] = path, home
    if home is None:
        why.append(f"{path} is not HOME/.cache/basalt/<id>/engine.log")
    elif prov and prov.get("home") and prov["home"] != home:
        why.append(f"engine log HOME {home} is not the cell's isolated HOME {prov['home']} (a shared HOME mixes the evidence of several servers)")
    elif prov and prov.get("cell") and prov["cell"] not in home:
        why.append(f"HOME {home} does not carry the cell id {prov['cell']}: not an isolated per-cell log directory")
    text = log_texts.get(path)
    if text is None:
        why.append(f"the engine log {path} was not collected: the evidence is absent, not negative")
        facts["evidence_absent"] = ["engine-log-file"]
        return "mismatch", why, facts
    loads = len(re.findall(r"dflash2: weights requested=", text))
    facts["load_lines"] = loads
    if loads != 1:
        why.append(f"the engine log holds {loads} `dflash2: weights requested=` lines: more than one server start (stale or shared log), or none")
    if prov:
        stamps = STAMP_RE.findall(text)
        lo, hi = prov.get("start_stamp"), prov.get("end_stamp")
        if stamps and lo and stamps[0] < lo:
            why.append(f"the engine log starts at {stamps[0]}, before this server started ({lo}): a stale log")
        if stamps and hi and stamps[-1] > hi:
            why.append(f"the engine log runs to {stamps[-1]}, after this cell ended ({hi}): another process wrote it")
        if prov.get("expected_engine_sha256") and prov.get("engine_sha256") != prov["expected_engine_sha256"]:
            why.append(f"engine binary {str(prov.get('engine_sha256'))[:8]} is not the frozen identity {prov['expected_engine_sha256'][:8]}")
        if prov.get("server_pid") is not None and prov.get("request_pid") != prov["server_pid"]:
            why.append(f"the request was served by pid {prov.get('request_pid')}, the server this cell started is pid {prov['server_pid']}")
        want_pp = prov.get("prompt_tokens")
        done = [int(m.group(1)) for m in DONE_RE.finditer(stdout_text)]
        facts["served_prompt_tokens"] = done
        if want_pp is not None and want_pp not in done:
            why.append(f"no `[server] sN done pp={want_pp}` line: the request of this cell was not served by this server")
    verdict, rwhy = check(text, want, "updf")
    why += rwhy
    facts["representation"] = parse(text)
    pf = proposal_facts(proposals_text) if proposals_text is not None else None
    facts["proposals"] = pf
    if prov and str(prov.get("cell", "")).startswith(NO_POOL_CELL_PREFIXES):
        resident = RESIDENT_LINE in text or RESIDENT_LINE in stdout_text
        facts["residency"] = {"expected": "every expert resident, no CPU pool (--no-pool)", "line_found": resident}
        pooled = [int(n) for n in re.findall(r"on the CPU (\d+)", text + "\n" + stdout_text) if int(n) > 0]
        facts["residency"]["cpu_pool_rows"] = pooled
        if pooled:
            why.append(f"`on the CPU {pooled[0]}` in the log: experts ran on the CPU pool in a --no-pool cell")
        if not resident:
            why.append(f"no `{RESIDENT_LINE}` line in the engine log or server output: a --no-pool cell whose experts are not all resident did not run the configuration it names")
    if pf is None:
        facts.setdefault("evidence_absent", []).append("proposal-log")
        why.append("no proposal log: a load line and a first dispatch prove initialisation, not that DFlash2 proposals reached the verifier")
    else:
        if pf["malformed"]:
            why.append(f"proposal log has {pf['malformed']} malformed lines")
        if pf["dflash2_windows"] < min_windows:
            why.append(f"only {pf['dflash2_windows']} natural dflash2 windows in the proposal log, at least {min_windows} required")
        elif pf["verified"] < min_windows:
            why.append(f"{pf['verified']} windows show verifier consumption (target_rows and a commit of accepted+1), at least {min_windows} required")
    return ("pass" if not why else "mismatch"), why, facts
def gate_result(verdict, facts):
    """The explicit gate outcome of a serve-check: pass, fail (the evidence exists and contradicts the contract) or inconclusive (the evidence is absent).
    Neither exit code 0 of the harness, initialised kernels nor a complete set of files is a pass: only `verdict == pass` is."""
    if verdict == "pass":
        return "pass"
    return "inconclusive" if facts.get("evidence_absent") else "fail"
GENERATE_NEVER_DRAFTS = ("load/decode.cpp (bd262913) drives the speculative generate loop with `use_mtp = !o.mtp.empty()`; with --drafter dflash2 only "
                         "o.dflash2 is set, so the loop fills every window slot with token 0 (`: 0`, no oracle) at the fixed width --spec and never "
                         "calls Dflash2Drafter::commit or draft. Only the serve engine (qfn_solo.cpp solo_draft_block, qfn_session.cpp) drives it.")


def with_precision(argv, want):
    """argv with exactly one `--dflash2-weights WANT` (any earlier occurrence, either spelling, is removed): a generator calls this so no cell
    can rely on the engine's default."""
    if want not in WANT:
        raise ValueError(f"want must be bf16, nvfp4 or stored, not {want!r}")
    out, skip = [], False
    if want == "stored":   # U7: the flag no longer exists (0.7.0), a cell passes none; every earlier occurrence is removed
        for a in argv:
            if skip:
                skip = False
            elif a == "--dflash2-weights":
                skip = True
            elif not a.startswith("--dflash2-weights="):
                out.append(a)
        return out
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
        raise ValueError(f"want must be bf16, nvfp4 or stored, not {want!r}")
    w = WANT[want]
    if want == "stored":
        return [f"{stderr_name}: `dflash2_repr_check.py check --engine updf --want stored` exits 0: 'dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0' "
                f"and 'dflash2: dispatch big=bf16 small=bf16 selector=bf16' are present; a cell whose loaded representation is anything else is invalid",
                "argv passes no --dflash2-weights (0.7.0 removed the flag; the pack's stored types decide) and runs --serve"]
    return [f"{stderr_name}: `dflash2_repr_check.py check --engine updf --want {want}` exits 0: 'dflash2: weights requested={want} loaded={want} big={w['big']} small={w['small']}' "
            f"and 'dflash2: dispatch big={w['big']} small={w['small']} selector=bf16' are present and equal; a cell whose loaded representation differs from the request is invalid",
            f"argv names --dflash2-weights {want} explicitly (the engine's default is nvfp4) and runs --serve (the generate loop never drafts with the block drafter)"]


def check_cells(doc, serve_only=True, want=None):
    """Findings for a cells document: every `--drafter dflash2` cell must name --dflash2-weights bf16|nvfp4 and, because the generate
    decode loop never drafts with the block drafter, must run in serve mode (`mode` of the cell, or `--serve` in its argv)."""
    out = []
    for c in doc["cells"]:
        a = c.get("argv", [])
        if "--drafter" in a and a[a.index("--drafter") + 1] == "dflash2":
            r = requested_in_argv(a)
            if want == "stored":
                if r is not None:
                    out.append({"cell": c["id"], "finding": f"--dflash2-weights {r!r} on a U7 engine: the flag was removed in 0.7.0 and the engine would refuse to start"})
            elif r not in ("bf16", "nvfp4"):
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
    g.add_argument("--want", choices=("stored",), help="U7 engines: the cells must not pass --dflash2-weights")
    sv = sub.add_parser("serve-check")
    sv.add_argument("--stdout", required=True)
    sv.add_argument("--home", required=True)
    sv.add_argument("--want", required=True)
    sv.add_argument("--provenance")
    sv.add_argument("--proposals")
    sv.add_argument("--min-windows", type=int, default=MIN_WINDOWS)
    sv.add_argument("--json")
    sv.add_argument("--seal", action="store_true", help="stamp the end of the cell now (the check runs right after the server stopped)")
    pb = sub.add_parser("provenance-begin")
    pb.add_argument("--out", required=True)
    pb.add_argument("--cell", required=True)
    pb.add_argument("--home", required=True)
    pb.add_argument("--engine-bin", required=True)
    pb.add_argument("--expected-sha256", required=True)
    pb.add_argument("--prompt-tokens", type=int)
    d = sub.add_parser("drafted")
    d.add_argument("--stdout", required=True)
    d.add_argument("--spec", type=int, required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return EXIT_USAGE
    if a.cmd == "provenance-begin":
        h = hashlib.sha256()
        with open(a.engine_bin, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        doc = {"cell": a.cell, "home": a.home, "start_stamp": time.strftime("%m-%d %H:%M:%S", time.localtime(time.time() - 2)), "engine_sha256": h.hexdigest(),
               "expected_engine_sha256": a.expected_sha256, "prompt_tokens": a.prompt_tokens}
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        print(f"dflash2_repr_check: provenance {a.cell} engine {doc['engine_sha256'][:8]} start {doc['start_stamp']}")
        return EXIT_OK if doc["engine_sha256"] == a.expected_sha256 else EXIT_MISMATCH
    if a.cmd == "serve-check":
        if a.want not in WANT:
            print(f"dflash2_repr_check: --want must be bf16, nvfp4 or stored, not {a.want!r}", file=sys.stderr)
            return EXIT_USAGE
        so = pathlib.Path(a.stdout)
        if not so.is_file():
            print(f"dflash2_repr_check: no such file {so}", file=sys.stderr)
            return EXIT_USAGE
        stdout_text = so.read_text(errors="replace")
        logs = {str(p): p.read_text(errors="replace") for p in pathlib.Path(a.home).glob(".cache/basalt/*/engine.log")}     # only the cell's isolated HOME is read
        prov = json.loads(pathlib.Path(a.provenance).read_text()) if a.provenance else None
        if prov is not None and a.seal:
            prov["end_stamp"] = time.strftime("%m-%d %H:%M:%S", time.localtime(time.time() + 2))
        props = pathlib.Path(a.proposals).read_text(errors="replace") if a.proposals and pathlib.Path(a.proposals).is_file() else None
        verdict, why, facts = serve_check(stdout_text, logs, a.want, prov, props, a.min_windows)
        for w in why:
            print(f"dflash2_repr_check: {w}")
        gate = gate_result(verdict, facts)
        print(f"dflash2_repr_check: serve want={a.want} verdict={verdict} gate={gate}")
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps({"want": a.want, "verdict": verdict, "gate": gate, "reasons": why, "facts": facts}, indent=1, sort_keys=True) + "\n")
        return EXIT_OK if verdict == "pass" else EXIT_MISMATCH
    if a.cmd == "drafted":
        never, facts = never_drafted(pathlib.Path(a.stdout).read_text(errors="replace"), a.spec)
        print(f"dflash2_repr_check: {facts}")
        print("dflash2_repr_check: drafted", "NEVER (the drafter was not called)" if never else "no never-drafted signature")
        return EXIT_MISMATCH if never else EXIT_OK
    if a.cmd == "argv":
        findings = check_cells(json.loads(pathlib.Path(a.cells).read_text()), want=a.want)
        for f in findings:
            print(f"dflash2_repr_check: {f['cell']}: {f['finding']}")
        print(f"dflash2_repr_check: argv {'OK' if not findings else 'FAILED'} ({len(findings)} cells without an explicit precision)")
        return EXIT_OK if not findings else EXIT_MISMATCH
    if a.want not in WANT:
        print(f"dflash2_repr_check: --want must be bf16, nvfp4 or stored, not {a.want!r}", file=sys.stderr)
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
