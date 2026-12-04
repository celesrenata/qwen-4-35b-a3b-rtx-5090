#!/usr/bin/env python3
"""Regenerate the generated sections of every FOXFIRE document, offline, from cached inputs.

Runs each document generator in a fixed order as a subprocess. It never runs the source registry
or the checkpoint inspector (the only network-facing tools) and refuses to proceed if a generator
tries to import them. Output is deterministic and contains no timestamps.

Usage: python tools/regen_docs.py [--list]
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# (document, generator script relative to ROOT, extra args). Order is fixed; blocks that share a
# document are each rewritten by their own tool.
GENERATORS: list[tuple[str, str, list[str]]] = [
    ("docs/QUANTIZATION_RESEARCH.md", "tools/checkpoint-inspect/gen_research_md.py", []),
    ("docs/CHECKPOINT_COMPARISON.md", "tools/checkpoint-inspect/gen_comparison_md.py", []),
    ("docs/TENSOR_INVENTORY.md", "tools/recon/gen_inventory_md.py", ["--update-doc"]),
    ("docs/PRECISION_POLICY.md", "tools/recon/layer_streaming.py", []),
    ("docs/PRECISION_POLICY.md", "tools/recon/precision_policy.py", []),
    ("docs/QUANTIZER_COMPATIBILITY.md", "tools/quantize/quantizer_compat.py", []),
    ("docs/FOXFIRE_PACK_MATRIX.md", "tools/quantize/gen_pack_matrix.py", []),
    ("docs/FOXFIRE_PACK_MATRIX.md", "tools/quantize/gen_experiment_ranking.py", []),
]

DOCS = sorted({d for d, _, _ in GENERATORS})


def regenerate(root: pathlib.Path = ROOT) -> None:
    for doc, script, args in GENERATORS:
        proc = subprocess.run([sys.executable, str(root / script), *args], cwd=root,
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"{script} (for {doc}) failed with exit {proc.returncode}:\n{proc.stderr}")


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for doc, script, _ in GENERATORS:
            print(f"{doc}\t{script}")
        return 0
    regenerate()
    for d in DOCS:
        print(f"regenerated {d}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
