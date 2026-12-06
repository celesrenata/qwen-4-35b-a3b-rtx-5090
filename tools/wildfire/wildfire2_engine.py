#!/usr/bin/env python3
"""The WILDFIRE II engine identity UPW2 (series.upstream-wildfire2: UPGL + patch 0019, the proposal identities), registered additively beside the existing engines (no existing key or value changes).
It is a NEW engine identity: the UPGL binary 19c488ac, the packs R0 and R0D and every earlier plan are untouched. Built compile-only on gremlin-1 (never run on a GPU by this repository's work);
the record is results/wildfire/wildfire2/engine-upw2-identity.json."""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gcf  # noqa: E402
import gen_server_cells as gsc  # noqa: E402
IDENTITY = ROOT / "results" / "wildfire" / "wildfire2" / "engine-upw2-identity.json"
KEY, SUFFIX = "UPW2", "_UPW2"
LABEL = "UPGL + patch 0019 (proposal identities: request, sequence, pass, scheduler iteration; kept/emitted/ends/entry/fallback; pass_begin/pass_end). BASALT_QWEN4_PROPOSAL_IDS unset = UPGL's log, byte for byte"
def register() -> dict:
    ident = json.loads(IDENTITY.read_text())
    gcf.SUFFIX.setdefault(KEY, SUFFIX)
    gsc.SUFFIX.setdefault(KEY, SUFFIX)
    gcf.CLOSURE.setdefault(KEY, ident["closure_manifest"])
    gcf.LABEL.setdefault(KEY, LABEL)
    gcf.IDENT["engines"].setdefault(KEY, {"store_path": ident["store_path"], "bin_sha256": ident["bin_sha256"], "closure_manifest": ident["closure_manifest"],
                                          "closure_manifest_sha256": ident["closure_manifest_sha256"], "series": ident["series"]})
    return ident
IDENT = register()
def host_vars() -> dict[str, str]:
    s, o = SUFFIX, IDENT["store_path"]
    return {f"FOXFIRE_ENGINE_BIN{s}": o + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{s}": o, f"FOXFIRE_CLOSURE_MANIFEST{s}": f"{gcf.gcs.HOST_REPO}/{IDENT['closure_manifest']}"}
def to_upw2(cells: list[dict], from_key: str = "UPGL") -> list[dict]:
    """Cells built for `from_key` (UPGL), rewritten for UPW2: the binary variables, the engine key and the frozen binary hash of the provenance steps; descriptive text is left alone."""
    old = gcf.IDENT["engines"][from_key]["bin_sha256"]
    text = json.dumps(cells)
    text = text.replace(f"_{from_key}}}", SUFFIX + "}").replace(f'"engine_key": "{from_key}"', f'"engine_key": "{KEY}"').replace(old, IDENT["bin_sha256"])
    return json.loads(text)
