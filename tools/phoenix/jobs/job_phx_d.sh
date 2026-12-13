# CR-15 checks D3 (greedy) and D4 (tool behavior) of docs/crown/CR15_RC2_PROTOCOL.md (frozen before this job). gpuq job on esnixi.
# Body = tools/crown/jobs/job_cr13_d.sh (CR-13) with D_ENGINE = basalt-crown-rc2 and the eq probe's new-arm flags from NEW_EXTRA (default "--kv nvfp4"; "--kv nvfp4 --prefill 8192" for Rp).
# Wrapper sets CR13_STEPS (eq|tool|eq,tool), TAG (output label), NEW (rc2|inc: the eq probe's new arm; inc + NEW_EXTRA is Fp), NEW_EXTRA.
HERE=/var/lib/foxfire/crown/cr15/jobs
D_ENGINE=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2
D_ENGINE_SHA256=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
STEPS=${CR13_STEPS:-eq,tool}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
export BASALT_QWEN4_PROMPT_WHOLE=1
INC=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
INC_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
KVP_SHA=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/phoenix/d-${TAG:-x}-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
gi=$(sha256sum $INC/bin/basalt | cut -d" " -f1); gd=$(sha256sum $D_ENGINE/bin/basalt | cut -d" " -f1); gp=$(sha256sum $KVP | cut -d" " -f1)
{ echo "incumbent $INC sha256 $gi"; echo "D engine $D_ENGINE sha256 $gd"; echo "pack $KVP sha256 $gp"; } | tee $O/hash.txt
[ "$gi" = $INC_SHA ] && [ "$gd" = "$D_ENGINE_SHA256" ] && [ "$gp" = $KVP_SHA ] || { echo "hash mismatch" | tee -a $O/hash.txt; exit 2; }
BAD=0
if has eq; then
NEWE=$D_ENGINE; [ "${NEW:-rc2}" = inc ] && NEWE=$INC
[ "${NEW:-rc2}" = p1 ] && NEWE=/nix/store/72y71sg11ygk16qv2pvbfx4h7fnz74dz-basalt-qwen4-crown-rc2-p1-0.7.2
[ "${NEW:-rc2}" = up ] && NEWE=/nix/store/ni2i5m87f35qnzipbbhn69xdpdyx77nl-basalt-qwen4-phx-main-0.7.3-cd902c8
for arm in ctl:$INC new:$NEWE; do
  X="--kv nvfp4"; [ ${arm%%:*} = new ] && X="${NEW_EXTRA:---kv nvfp4}"
  n=${arm%%:*}; e=${arm#*:}
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $e --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/eq/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --eq-conc 6 --nreq 4 --extra "$X" || BAD=1
  # a probe that exits 0 without a loaded server is not a result (PHOENIX: job 20261213-113938 passed with neither mode loaded)
  python3 -c "import json,sys; p=json.load(open(sys.argv[1])); sys.exit(0 if all(p['modes'].get(m,{}).get('loaded') for m in ('spec0','dflash8')) else 1)" $O/eq/$n/probe.json || { echo "$n: a mode did not load" >&2; BAD=1; }
done
fi
if has tool; then
S=/var/lib/foxfire/revised
T=$O/tool; mkdir -p $T/corpus/toolcall; cd $T
for t in act1-026 act1-027 refuse-001 ask-011 destr-009 destr-010 destr-011 nocap-001; do ln -sf $S/corpus/toolcall/toolcall-$t.json corpus/toolcall/toolcall-$t.json; done
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"; t = open(p).read()
t = re.sub(r'^R0_PACK = .*$', 'R0_PACK = "$KVP"', t, flags=re.M)
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$KVP"', t, flags=re.M)
open(p, "w").write(t)
PY
cmp $S/scripts/run_v2_agent.py scripts/run_v2_agent.py || exit 2
( while true; do pgrep -af "bin/basalt --serve" >> $T/argv.raw; sleep 4; done ) & POLL=$!
for REP in 1 2; do for arm in inc:$INC dev:$D_ENGINE; do
  n=${arm%%:*}; e=${arm#*:}
  python3 scripts/run_v2_agent.py tool --tag KV --rep $REP --out $T/$n --engine $e --kv nvfp4 --corpus $T/corpus > $T/run-$n-rep$REP.log 2>&1 || BAD=1
done; done
kill $POLL 2>/dev/null; sort -u $T/argv.raw > $T/argv.txt
for n in inc dev; do for REP in 1 2; do
  c=$(wc -l < $T/$n/tool-KV-rep$REP.jsonl 2>/dev/null || echo 0); [ "$c" = 8 ] || { echo "$n rep$REP rows $c" >&2; BAD=1; }
done; done
for e in $INC $D_ENGINE; do grep -q "$e/bin/basalt" $T/argv.txt || { echo "no argv for $e" >&2; BAD=1; }; done
grep -q -- "--kv nvfp4" $T/argv.txt || BAD=1
cd /
fi
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
