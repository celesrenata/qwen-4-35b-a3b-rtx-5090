#!/usr/bin/env bash
# Build (no GPU needed) the #1963 microbenchmark with CUDA 13.5 for sm_120a, dump SASS, and build the CPU identity test.
# Needs nvcc 13.5 and a host compiler on PATH (the repo's flake `cuda135` package set provides both); CUDA_INC adds -I/-L flags.
# Usage: build.sh [outdir]      (default: ./out)
set -euo pipefail
cd "$(dirname "$0")"
out=${1:-out}; mkdir -p "$out"
nvcc --version | grep -q "release 13.5" || { echo "nvcc is not CUDA 13.5" >&2; exit 1; }
nvcc -O3 -std=c++17 -lineinfo ${CUDA_INC:-} -gencode arch=compute_120a,code=sm_120a -o "$out/mma_unity_bench" mma_unity_bench.cu
cuobjdump -sass "$out/mma_unity_bench" > "$out/sass.txt"
grep -E "Function :|QMMA|HMMA|IMMA" "$out/sass.txt" | sed -E 's/^ *\/\*[0-9a-f]+\*\/ *//; s/ *;.*//; s/R[0-9]+/R#/g' | sort | uniq -c > "$out/sass_mma_summary.txt"
${CXX:-c++} -O2 -std=c++17 -o "$out/identity_cpu" identity_cpu.cpp
echo "built: $out/mma_unity_bench $out/identity_cpu"
