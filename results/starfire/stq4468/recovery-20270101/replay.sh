#!/usr/bin/env bash
# CPU-only build of the shared N64 translation unit. No engine launch.
set -euo pipefail
export CUDA_VISIBLE_DEVICES=''
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
cd "$out"
for f in exl3_pair_w4.cu exl3_pair_launch.cuh exl3_band_pair.cuh; do
  cp "$root/long/shared120/wide/$f" .
done
sha256sum -c "$here/headers.sha256"
nvcc -std=c++20 -O3 -DNDEBUG -DBASALT_CUDA_CC=120 -D_CG_LIMIT_INCLUDED_DEPENDENCIES \
  -I"$root/port/include" -I"$root/port/src/kernels/cuda" -arch=sm_120 -ptx exl3_pair_w4.cu -o w4.ptx
for arm in default sample; do
  opts=()
  if [[ "$arm" == sample ]]; then opts+=("--apply-controls=$here/test.acf"); fi
  ptxas -arch=sm_120 -v "${opts[@]}" w4.ptx -o "$arm.cubin" 2>"$arm.log"
  grep -A2 'properties.*bands_v8_dev_kernel' "$arm.log"
done
sha256sum w4.ptx *.cubin
