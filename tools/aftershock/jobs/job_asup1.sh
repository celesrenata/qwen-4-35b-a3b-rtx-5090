. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Upstream delta for AS-02: as-up1 = as-hk + #2123 (5caa025c, commit settled before a checkpoint restore) + #2118 (27988641, gqa_warmup
# before the drafter's graph capture). (1) Which decode_mma_kernel instantiations the DFlash2 graphs actually run, as-hk vs as-up1
# (nsys, node-level graph trace: kernel names only, no timing claims). (2) spec_probe2 greedy equivalence and throughput vs c072w,
# spec0 and dflash8, concurrency 1 and 6. (3) state_probe on as-up1 dflash8 (isolation, parking reuse, cancel, retrieval).
# Verdict: pass when as-up1's response hashes equal c072w's in both modes and the state probe's isolation, cancel and retrieval hold
# with cached tokens > 0 on reuse.
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
HK=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
UP=/nix/store/1nga9c5nk3f0bm9qiyl9q83nrl9jc6jb-basalt-qwen4-as-up1-0.7.2
[ "$(sha256sum $CW/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $HK/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum $UP/bin/basalt | cut -d" " -f1)" = f6667d8f00efd5c26689eab011a7d48af58dd2b66c7aadaaa1ba6063c73e6049 ] || { echo hash >&2; exit 2; }
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
NSYS=/nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
B=/var/lib/foxfire/aftershock/asup1; rm -rf $B; mkdir -p $B
for t in hk:$HK up1:$UP; do
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine ${t#*:} --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/nsys-${t%%:*} --tag D8 \
    --graph-trace node --nsys $NSYS --reqs 3 --max-tokens 256 --spec 8 --drafter dflash2 || true
  grep -h "decode_mma_kernel" $B/nsys-${t%%:*}/*kernels*.csv > $B/mma-${t%%:*}.txt 2>/dev/null || true
done
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $CW --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/eq-cw --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || true
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $UP --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/eq-up1 --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || true
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine $UP --serve-py $SERVE_PY --pack $KVP --out $B/state-up1-df8 --spec 8 --drafter dflash2 || true
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json
B = "/var/lib/foxfire/aftershock/asup1"
try:
    a = json.load(open(f"{B}/eq-cw/probe.json"))["modes"]; b = json.load(open(f"{B}/eq-up1/probe.json"))["modes"]
    eq = all(a[m]["equivalence"][k]["sha"] == b[m]["equivalence"][k]["sha"] for m in ("spec0", "dflash8") for k in a[m]["equivalence"])
    c = json.load(open(f"{B}/state-up1-df8/state.json"))["checks"]
    st = c["isolation"]["ok"] and c["cancel"]["ok"] and c["retrieval"]["ok"] and c["reuse"]["cached_tokens"] > 0
    print("pass" if eq and st else "fail")
except Exception as e:
    print("fail")
PY
exit 0
