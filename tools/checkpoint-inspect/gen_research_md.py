#!/usr/bin/env python3
"""Render docs/QUANTIZATION_RESEARCH.md from recon/foxfire/source_registry.json.

Deterministic: no timestamps, stable ordering (registry order). Generated blocks sit between
BEGIN/END markers; text outside the markers is preserved on regeneration.

Claim labels: verified (observed via API in the registry), computed (derived from registry
fields by this script), unverified (stated by the source description or by us, not checked).
Usage: gen_research_md.py [registry.json] [output.md]
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "recon" / "foxfire" / "source_registry.json"
OUT = ROOT / "docs" / "QUANTIZATION_RESEARCH.md"
BEGIN, END = "<!-- BEGIN GENERATED: source-registry -->", "<!-- END GENERATED: source-registry -->"

# Editorial relevance notes keyed by registry name. These are our own assessment, labelled
# "unverified" in the output because the registry does not check them.
RELEVANCE = {
    "NVIDIA/Model-Optimizer": "Candidate quantizer for NVFP4 PTQ/QAD recipes (ModelOpt).",
    "ModelCloud/GPTQModel": "Candidate GPTQ-style quantizer for sensitivity-driven recipes.",
    "vllm-project/llm-compressor": "Candidate compressor producing compressed-tensors checkpoints.",
    "jesdga95/basalt": "Target inference engine; defines the pack layout the pipeline must preserve.",
    "jesdga95/basalt PR #1242": "Upstream Basalt change tracked for pack/kernel compatibility.",
    "jesdga95/basalt PR #1257": "Upstream Basalt change (F32 PLE scale) relevant to scale handling.",
    "jesdga95/basalt PR #1258": "Upstream Basalt change (qwen4exp GGUF) relevant to GGUF input handling.",
    "li-yifei/gguf-to-nvfp4": "Reference for GGUF to NVFP4 conversion; the pipeline prefers BF16 sources.",
    "IteraCompute/qwen4-27b-nvfp4": "Third-party NVFP4 reference for a different Qwen4 size (27B).",
    "Qwen/Qwen4-35B-A3B": "BF16 base checkpoint; the source for all quantization recipes.",
    "Qwen/Qwen4-35B-A3B-FP8": "Official FP8 variant; comparison point for precision policy.",
    "RadixArk/Qwen4-35B-A3B-NVFP4": "Existing NVFP4 checkpoint (ModelOpt); baseline for comparison.",
    "local-inference-lab/Qwen4-35B-A3B-NVFP4": "Existing NVFP4 checkpoint; baseline for comparison.",
    "nvidia/Qwen3.8-Flash-Next-NVFP4": "NVIDIA NVFP4 reference for a related model family.",
    "nvidia/Qwen3.8-Flash-Next-NVFP4-QAD": "Would be the QAD reference for the same family; not available.",
    "NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments": "Intended QAD (W4A4) reference; see discrepancy.",
}

PIN_DRIFT = re.compile(r"live revision (\w+) differs from pinned (\w+)")


def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def claims(rec: dict) -> list[tuple[str, str]]:
    name, status, rev = rec["name"], rec["status"], rec.get("revision")
    out: list[tuple[str, str]] = []
    out.append(("verified", f"Registry status is `{status}` (API query of {rec['canonical_url']})."))
    if rev:
        out.append(("verified", f"API reported revision `{rev}` at query time."))
    else:
        out.append(("verified", "API returned no revision; no revision can be pinned."))
    m = PIN_DRIFT.search(rec.get("discrepancy") or "")
    if m:
        live, pinned = m.groups()
        out.append(("computed", f"Pin drift: live `{live}` != pinned `{pinned}` (string comparison); upstream moved after the pin."))
    elif rec.get("discrepancy"):
        out.append(("verified", f"Discrepancy recorded: {rec['discrepancy']}"))
    if name in RELEVANCE:
        out.append(("unverified", "Relevance to this pipeline is an editorial judgement, not checked against source content."))
    if status == "missing":
        out.append(("unverified", "The HTTP 401 response may indicate a gated/private repo rather than absence; not distinguished."))
    if "QAD" in name or "QAD" in (rec.get("discrepancy") or "") or "qad" in (rec.get("discrepancy") or ""):
        out.append(("unverified", "Any QAD (quantization-aware distillation) claim for this source is not confirmed by repository metadata."))
    return out


def render(records: list[dict]) -> str:
    L: list[str] = [BEGIN, ""]
    counts = {s: sum(1 for r in records if r["status"] == s) for s in ("exists", "differs", "missing")}
    L += ["## Summary", "",
          f"- Sources checked: {len(records)} (computed from registry)",
          f"- exists: {counts['exists']}, differs: {counts['differs']}, missing: {counts['missing']} (computed)", ""]
    L += ["| source | status | revision |", "|---|---|---|"]
    for r in records:
        L.append(f"| {esc(r['name'])} | {r['status']} | {('`' + r['revision'][:12] + '`') if r.get('revision') else 'none'} |")
    L.append("")
    missing = [r for r in records if r["status"] == "missing"]
    drift = [r for r in records if PIN_DRIFT.search(r.get("discrepancy") or "")]
    other = [r for r in records if r["status"] == "differs" and r not in drift]
    L += ["## Discrepancies", ""]
    L += ["### Missing sources", ""]
    L += [f"- **{r['name']}**: {esc(r['discrepancy'] or '')}" for r in missing] or ["- none"]
    L += ["", "### Upstream pin drift", ""]
    for r in drift:
        live, pinned = PIN_DRIFT.search(r["discrepancy"]).groups()
        L.append(f"- **{r['name']}**: pinned `{pinned}`, live `{live}`. Pins in `pins/PINS.md` are not updated by this document.")
    if not drift:
        L.append("- none")
    L += ["", "### Content differs from description", ""]
    L += [f"- **{r['name']}**: {esc(r['discrepancy'] or '')}" for r in other] or ["- none"]
    L += ["", "## Sources", ""]
    for r in records:
        L += [f"### {r['name']}", "",
              f"- Status: `{r['status']}`",
              f"- URL: {r['canonical_url']}",
              f"- Revision: {('`' + r['revision'] + '`') if r.get('revision') else 'none'}",
              f"- Relevance: {RELEVANCE.get(r['name'], 'not assessed')} (unverified)"]
        if r.get("discrepancy"):
            L.append(f"- Discrepancy: {esc(r['discrepancy'])}")
        L += ["- Claims:"]
        L += [f"  - [{lab}] {txt}" for lab, txt in claims(r)]
        L.append("")
    L.append(END)
    return "\n".join(L) + "\n"


HEADER = """# Quantization Research: Source Verification

Generated by `tools/checkpoint-inspect/gen_research_md.py` from `recon/foxfire/source_registry.json`.
Do not edit between the markers; rerun the script. Claim labels: verified (observed via API),
computed (derived from registry fields), unverified (not checked).

"""


def main(argv: list[str]) -> int:
    reg = pathlib.Path(argv[0]) if argv else REGISTRY
    out = pathlib.Path(argv[1]) if len(argv) > 1 else OUT
    block = render(json.loads(reg.read_text()))
    if out.exists() and BEGIN in out.read_text():
        t = out.read_text()
        pre, rest = t.split(BEGIN, 1)
        post = rest.split(END, 1)[1].lstrip("\n") if END in rest else ""
        text = pre + block + (("\n" + post) if post else "")
    else:
        text = HEADER + block
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
