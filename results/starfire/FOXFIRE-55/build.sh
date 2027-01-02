set -eo pipefail
export CUDA_VISIBLE_DEVICES=""
D=$(mktemp -d /tmp/ff55-XXXXXXXX)
echo "$D" >build.path
cd /tmp/ff49-build
sha256sum -c ready.sha256
cp -a obj "$D/"
cp -a engine/src/models/qwen4exp/decode "$D/"
cd "$D"
sed -i 's/qsa_indexer_fp8() ? 2 \* pack_top_k : pack_top_k/qsa_indexer_fp8() \&\& (!std::getenv("FF55_HALF") || std::string(std::getenv("FF55_HALF")) != "1") ? 2 * pack_top_k : pack_top_k/' decode/layer.cpp
grep FF55_HALF decode/layer.cpp
cd obj
ninja -t commands basalt |grep -E ' -c .*/qwen4exp/decode/layer.cpp$|ar .*libmodel_qwen4exp_engine.a | -o /tmp/ff49-build/engine/bin/basalt ' |sed "s|/tmp/ff49-build/engine/src/models/qwen4exp/decode/layer.cpp|$D/decode/layer.cpp|g;s|/tmp/ff49-build/engine/bin/basalt|$D/basalt|g" >relink.sh
test $(wc -l <relink.sh) = 3
nix develop --offline /nix/store/by8v2gxljd5dm2h43q35glhgq3glv3z1-basalt-qwen4-phx-fp8h-0.7.2.drv -c bash -e relink.sh
sha256sum "$D/basalt"
