. /var/lib/foxfire/nw01/scripts/env_nw01.sh
bad=0
ENGINE=/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = 430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/graph-int; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --graph-trace graph --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/idle_attrib.py $OUT/KV/decode.sqlite 768 --out $OUT/KV/idle.json || bad=1
ENGINE=/nix/store/ic62v6njcj4gfm3xmqf23zrm2vdaqny7-basalt-qwen4-oc-u072-0.7.2
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = 7df4999dcdfa78864f7ec91a1e0597e0910ccde148e54357596c4983867fc252 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/graph-u072; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --graph-trace graph --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/idle_attrib.py $OUT/KV/decode.sqlite 768 --out $OUT/KV/idle.json || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
