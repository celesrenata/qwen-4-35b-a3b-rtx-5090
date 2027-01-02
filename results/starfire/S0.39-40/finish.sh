set -eu
while kill -0 1619970 2>/dev/null;do sleep 4;done
grep -q 'Linking .*executable .*engine/bin/basalt' build.log || { tail build.log; exit 1; }
F=engine/src/models/qwen4exp
for mode in clock recent freq trace;do
 python3 variants.py "$mode"
 for f in kernels/kv_stream.cu serve/qfn_slots.cpp;do
   diff -u --label a/src/models/qwen4exp/$f --label b/src/models/qwen4exp/$f "$(basename $f).orig" "$F/$f" || test $? -eq 1
 done > "$mode.patch"
 bash build.sh > "$mode.build" 2>&1 || { tail "$mode.build"; exit 2; }
 cp engine/bin/basalt "$mode"
 cp obj/kv_stream_parity "$mode.test"
 obj/qwen4exp_kv_stream_refusal_test > "$mode.cpu"
done
sha256sum clock recent freq trace *.test > binaries.txt
echo READY
