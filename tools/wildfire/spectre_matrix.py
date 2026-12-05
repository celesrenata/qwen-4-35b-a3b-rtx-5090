#!/usr/bin/env python3
"""SPECTRE control matrix: the speculation arms of Campaign O's speculation plan as data (CPU only; the file is a plan and runs nothing).
Generate-mode cells reuse gen_baseline_specs.engine_args (FIRST LIGHT's flags, 8K coding prompt, greedy, fixed length: no --eos-ids, so every
run generates exactly --max-new tokens; 256 as in Campaign R's cr-03 so the committed-token identity is comparable). Serve-mode cells follow
gen_campaign_specs wf-02 (`mtp_off` = --spec 0, `mtp_on` = --spec 2).

What each arm is (docs/SPECTRE_ROUND_BOUNDARY.md, source-derived):
  generate --spec N        MTP drafts plus prompt lookup (--suffix-draft 3 is the default). The verifier is min(N + 2, 8) wide with lookup ON, N with it OFF.
                           generate mode refuses --spec < 2 (load/model.cpp:67), so it has no true no-speculation arm.
  --suffix-draft 0         MTP only (prompt lookup off).
  --mtp-max-t 1            caps MTP windows at width 1. The drafter is still loaded and still runs every round (decode.cpp `mtp.draft`), so this is
                           the cheapest generate-mode arm but NOT a true no-speculation reference.
  serve --spec 0           the true no-speculation reference: the drafter is not loaded (cli/options.cpp normalize_speculation_options).
Counters: stock report lines everywhere; the per-source EOS and --max-new cut counters need patch 0004 (spectre candidate or the upstream-assimilation engine).
    python3 tools/wildfire/spectre_matrix.py [--write]     (without --write: print; with it: results/wildfire/overdrive/spectre-control-matrix.json)
"""
from __future__ import annotations
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_baseline_specs as gb  # noqa: E402

OUT = ROOT / "results" / "wildfire" / "overdrive" / "spectre-control-matrix.json"
MAX_NEW = 256
PROMPT = f"{gb.IDS}/coding_8K.txt"


def _gen(cid: str, arm: str, label: str, spec: int, suffix_draft: int | None, extra: list[str] | None = None, true_no_spec: bool = False) -> dict:
    args = gb.engine_args("8K", natural=False, spec=spec, suffix_draft=suffix_draft, max_new=MAX_NEW) + (extra or [])
    sd = 3 if suffix_draft is None else suffix_draft
    width = min(spec + 2, 8) if sd > 0 else spec
    return {"id": cid, "mode": "generate", "arm": arm, "label": label, "prompt_ids": PROMPT, "args": args, "max_new": MAX_NEW,
            "true_no_spec": true_no_spec, "verifier_width_cap": width, "prompt_lookup": sd > 0, "drafter_runs": True}


def cells() -> list[dict]:
    out = [_gen("sp-g-default", "mtp+lookup", "control: --spec 2, prompt lookup on (Campaign R's configuration; width cap 4)", 2, None),
           _gen("sp-g-lookup-off", "mtp", "MTP only, --suffix-draft 0", 2, 0),
           _gen("sp-g-mtp-t1", "t1-windows", "NOT a true no-spec: MTP window capped at 1, the drafter still runs every round", 2, 0, ["--mtp-max-t", "1"])]
    for s in (3, 4, 6, 8):
        out.append(_gen(f"sp-g-spec{s}", "mtp+lookup", f"--spec {s}, lookup on (width cap {min(s + 2, 8)})", s, None))
    for s in (3, 4, 6, 8):
        out.append(_gen(f"sp-g-spec{s}-nolookup", "mtp", f"--spec {s}, --suffix-draft 0 (width cap {s})", s, 0))
    for cid, spec, label, true_ns in (("sp-s-off", 0, "true no-speculation reference: server --spec 0, drafter not loaded", True),
                                      ("sp-s-on", 2, "server --spec 2 with --draft-log counters", False)):
        out.append({"id": cid, "mode": "serve", "arm": "none" if spec == 0 else "mtp+lookup", "label": label, "spec": spec,
                    "builder": f"gen_campaign_specs._server_step(label, {spec}, port, 'tokenize,completion', 8192, 64, run, draft_log=True)",
                    "true_no_spec": true_ns, "drafter_runs": spec != 0, "counters": "server /metrics and --draft-log (tools/wildfire/spec_counters.py)"})
    return out


def matrix() -> dict:
    return {"max_new": MAX_NEW, "objective": "committed tokens per GPU millisecond (spectre_reconcile.py), not acceptance in isolation",
            "reconcile": "python3 tools/wildfire/spectre_reconcile.py STDOUT --max-new 256",
            "note": "campaign O picks a subset by budget; every cell is independently runnable", "cells": cells()}


def main(argv=None) -> int:
    text = json.dumps(matrix(), indent=1, sort_keys=True) + "\n"
    if "--write" in (argv if argv is not None else sys.argv[1:]):
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
