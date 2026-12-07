#!/usr/bin/env python3
"""PHOENIX Stage 1 REFORGE host scripts: ph-authorize.sh and ph-window.sh rendered from the certified FLIGHTCHECK templates (results/wildfire/wildfire2/flightcheck/stage/fc-*.sh).
  render_ph_scripts.py [--check]
Only these lines change (SUBSTITUTED): the group table (one group `s1`, three windows), the host manifest, repository tree, arm record and campaign environment paths, the engine
list (U7 only), the @..._SHA@ tokens (from results/phoenix/reforge/host/host-staging.json), the identity line, the usage text, and the authoritative ledger: the PHOENIX tree is not
/var/lib/foxfire/repo, so LEDGER names /var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md explicitly (the launcher's own LEDGER variable; record_authorization's ledger_path).
Every other line, including every identity check, the verifier arm gate and the launcher call, is the template's. Writes results/phoenix/reforge/stage/ph-{authorize,window}.sh."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "results" / "wildfire" / "wildfire2" / "flightcheck" / "stage"
OUT = ROOT / "results" / "phoenix" / "reforge" / "stage"
STAGING = ROOT / "results" / "phoenix" / "reforge" / "host" / "host-staging.json"
LEDGER = "/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md"
TREE = "/var/lib/foxfire/phoenix/reforge-v4/tree"   # v3 package (v2 tree /var/lib/foxfire/phoenix/reforge/tree kept, superseded)
U7 = "/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0"
U7_SHA = "8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297"
GROUP_LINES = ("  a3) ", "  c) ", "  ea) ", "  b1) ", "  d1a) ")
ENGINE_PREFIXES = ("ENG_A=", "ENG_UP=", "ENG_UP135=", "ENG_UPGL=", "ENG_UPW2=")


def tokens(st: dict) -> dict[str, str]:
    c = st["certified_components"]
    return {"@MANIFEST_SHA_S1@": st["freeze"]["sha256"], "@ARCHIVE_SHA@": st["archive"]["sha256"], "@TREE_SHA@": st["tree"]["tree_sha256"],
            "@VERIFIER_SHA@": c["tools/deploy/foxfire-restoration-verify.sh"], "@EVIDENCE_SHA@": c["tools/wildfire/window_evidence.py"],
            "@WRAPPER_V2_SHA@": c["tools/deploy/qwen4-campaign-v2.sh"], "@GATES_SHA@": c["tools/wildfire/wildfire2_gates.py"], "@PROCS_SHA@": c["tools/deploy/foxfire_experimental_procs.py"]}


def render(template: str, kind: str, tok: dict[str, str] | None) -> str:
    out, groups_done, eng_done = [], False, False
    for line in template.splitlines():
        if line.startswith(GROUP_LINES):
            if not groups_done:
                out.append("  s1) MANIFEST_SHA=@MANIFEST_SHA_S1@; NW=3;;")
                groups_done = True
            continue
        if line.startswith(ENGINE_PREFIXES):
            if not eng_done:
                out.append(f"ENG_U7={U7}; ENG_U7_SHA={U7_SHA}   # UP07-R0D (upstream a8c99e07 + series.up07-r0d), B6 rebuild")
                eng_done = True
            continue
        if line.startswith("G=${1:?usage: fc-"):
            line = line.replace("fc-authorize.sh <group>", "ph-authorize.sh <group s1>").replace("fc-window.sh <group a3|c|ea|b1|d1a>", "ph-window.sh <group s1>")
        elif line.startswith("fail() {"):
            line = line.replace('echo "fc: ', 'echo "ph: ')
        elif line.startswith("M=/var/lib/foxfire/stage/fc-$G-host-frozen-plans.json"):
            line = "M=/var/lib/foxfire/stage/ph-host-frozen-plans.json"
        elif line == "R=/var/lib/foxfire/repo":
            line = f"R={TREE}\nLEDGER={LEDGER}   # authoritative ledger (vllm:vllm 0640); the PHOENIX tree's own copy is never used"
        elif line.startswith("ARM_RECORD=/var/lib/foxfire/stage/fc-$G-arm-record-w${W}.json"):
            line = line.replace("fc-$G-arm-record", "ph-$G-arm-record")
        elif line.startswith("for e in A UP UP135 UPGL UPW2; do"):
            line = line.replace("for e in A UP UP135 UPGL UPW2; do", "for e in U7; do")
        elif line.startswith('ID="group=$G window=$W'):
            line = 'ID="group=$G window=$W manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA packs=6dd4272a/7782d445 engines=8ca94396"'
        elif line.startswith("for v in FOXFIRE_ENGINE_BIN_UP "):
            line = ('for v in FOXFIRE_ENGINE_BIN_U7 FOXFIRE_ENGINE_ROOT_U7 FOXFIRE_CLOSURE_MANIFEST_U7 FOXFIRE_PACK FOXFIRE_PACK_DFLASH2 FOXFIRE_REPO_ROOT; do grep -q "^$v=" '
                    '/var/lib/foxfire/stage/ph-campaign.env || fail "ph-campaign.env lacks $v"; done')
        elif line.startswith("export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R"):
            line = "export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/ph-campaign.env REPO_ROOT=$R LEDGER"
        elif kind == "authorize" and line.startswith("    e = ledger.record_authorization("):
            line = line.replace('plan_sha256=p["plan_sha256"])', 'plan_sha256=p["plan_sha256"], ledger_path=sys.argv[5])')
        elif kind == "authorize" and line.startswith("    print(\"recorded\"") and line.endswith('"$name" "$note; $ID" "$W" "$M"'):
            line = line[: -len('"$name" "$note; $ID" "$W" "$M"')] + '"$name" "$note; $ID" "$W" "$M" "$LEDGER"'
        out.append(line)
    text = "\n".join(out) + "\n"
    for k, v in (tok or {}).items():
        text = text.replace(k, v)
    return text


def outputs(tok: dict[str, str] | None) -> dict[pathlib.Path, str]:
    return {OUT / f"ph-{k}.sh": render((TEMPLATES / f"fc-{k}.sh").read_text(), k, tok) for k in ("authorize", "window")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    outs = outputs(tokens(json.loads(STAGING.read_text())))
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.is_file() or p.read_text() != t]
        print("differs:", bad) if bad else print("ph scripts are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
        print(p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
