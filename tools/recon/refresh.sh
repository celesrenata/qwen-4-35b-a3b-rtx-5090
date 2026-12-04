#!/usr/bin/env bash
# Regenerate recon/raw header captures and derived tables from the pinned HF revisions. Read-only network use; no GPU.
set -euo pipefail
cd "$(dirname "$0")/../../recon/raw"
python3 ../../tools/recon/fetch_headers.py Qwen/Qwen4-35B-A3B c06f0c19d9411aba77f8d5948f69ae825c7161cb hdr_base.json
python3 ../../tools/recon/fetch_headers.py RadixArk/Qwen4-35B-A3B-NVFP4 7d83fac3c8f038eebf69d6373e332853fb5001a7 hdr_radix.json
python3 ../../tools/recon/fetch_headers.py local-inference-lab/Qwen4-35B-A3B-NVFP4 42496ec4a707b56858943534cf3cd5b5aab93f15 hdr_lil.json
python3 ../../tools/recon/gen_inventory_md.py > ../inventory_generated.md
python3 ../../tools/recon/gen_inventory_md.py --update-doc
python3 ../../tools/checkpoint-inspect/gen_comparison_md.py
python3 ../../tools/recon/vram_budget.py > ../vram_budget.out.md
