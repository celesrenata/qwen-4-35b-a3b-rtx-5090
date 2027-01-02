set -euo pipefail
source stage-lib.sh
drv=$(nix-store -qd /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2)
f=engine/src/models/qwen4exp/decode/dflash2.cpp
cp widened.cpp "$f"
nice -n 12 nix-shell "$drv" --pure --run 'CUDA_VISIBLE_DEVICES="" ninja -C obj -j 3 basalt' > widen.log 2>&1
stage_engine wide
python3 - <<'PY'
from pathlib import Path as P
s=P('trace.cpp').read_text().replace('hits%256','hits%5')
for a,b in zip(P('plain.cpp').read_text().splitlines(),P('widened.cpp').read_text().splitlines()):
 if a!=b:
  assert s.count(a)==1
  s=s.replace(a,b)
P('widecount.cpp').write_text(s)
PY
cp widecount.cpp "$f"
nice -n 12 nix-shell "$drv" --pure --run 'CUDA_VISIBLE_DEVICES="" ninja -C obj -j 3 basalt' > widecount.log 2>&1
stage_engine widecount
