set -eu
while kill -0 3820484 2>/dev/null;do sleep 4;done
grep -q 'Linking CXX executable.*basalt\|Linking CUDA executable.*basalt' build.log || { tail build.log; exit 1; }
sed -i 's/-j 10 basalt$/-j 10 basalt kv_stream_parity qwen4exp_kv_stream_refusal_test/' compile.sh
bash build.sh > baseline.log 2>&1
cp engine/bin/basalt plain
obj/qwen4exp_kv_stream_refusal_test > cpu.log 2>&1
python3 profile.py
bash build.sh > profile.log 2>&1
cp engine/bin/basalt instrumented
sha256sum plain instrumented obj/kv_stream_parity > binaries.txt
echo READY
