set -euo pipefail
source stage-lib.sh
for p in bounded ports diagnostic;do
 if [ "$p" = bounded ]; then cp plain.cpp engine/src/models/qwen4exp/decode/dflash2.cpp;fi
 patch -R --batch --fuzz=0 -p1 -d engine < patches/$p.diff
done
patch --batch --fuzz=0 -p1 -d engine < patches/dflash-only.patch
cmp widened.cpp engine/src/models/qwen4exp/decode/dflash2.cpp
nice -n 15 nix-shell "$drv" --pure --run 'CUDA_VISIBLE_DEVICES="" ninja -C obj -j 4 basalt sf_segments' > isolated.log 2>&1
stage_engine isolated
