. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-02: rebuild the attribution variants V1..V4 one at a time (R0 and R0M-KV are only read), check every section against the kept hashes,
# measure native decode (plain us/token and an Nsight Systems kernel capture) on each, then delete the pack (the sections.json record stays).
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
R0P=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt
VD=/var/lib/foxfire/packs-candidates/r0mkv-variants
NSYS=/nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
A=/var/lib/foxfire/ascend
OUT=$A/a02/variants; mkdir -p $OUT
bad=0
for V in V1:r0+dense_i8.v2 V2:r0+hc_fp8.v3 V3:r0+head_i8.v2 V4:r0+ple_iq4nl.v2; do
  k=${V%%:*}; n=${V#*:}
  cp $VD/$n.basalt.sections.json $OUT/$n.sections.kept.json
  $SERVE_PY/bin/python3 $A/build_variants.py --r0 $R0P --kv $KVP --out-dir $VD --only $k || { echo "build $k failed" >&2; bad=1; continue; }
  cp $VD/$n.basalt.sections.json $OUT/$n.sections.rebuilt.json
  $SERVE_PY/bin/python3 - <<PYE > $OUT/$k.sections.cmp.json
import json
a=json.load(open("$OUT/$n.sections.kept.json")); b=json.load(open("$OUT/$n.sections.rebuilt.json"))
diff=[x for x in sorted(set(a)|set(b)) if a.get(x)!=b.get(x)]
print(json.dumps({"variant":"$k","sections":len(b),"identical_to_kept":not diff,"differs":diff}))
PYE
  cat $OUT/$k.sections.cmp.json
  sha256sum $VD/$n.basalt > $OUT/$k.pack.sha256
  $SERVE_PY/bin/python3 $A/decode_profile.py --engine $ENGINE --serve-py $SERVE_PY --pack $VD/$n.basalt --prof $PROF --out $OUT --tag $k --no-profile || bad=1
  $SERVE_PY/bin/python3 $A/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $VD/$n.basalt --prof $PROF --out $OUT/nsys --tag $k --nsys $NSYS || bad=1
  rm -f $VD/$n.basalt
done
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
