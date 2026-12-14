# PHOENIX II QSA restoration: D3 (greedy spec0 vs dflash8 equivalence) and D4 (the 8 critical tool tasks, 2 repeats) on the
# candidate alone (qsar engine + R0M-KV-QSAQ8), same bodies as job_phx_d.sh. The incumbent's D4 rows are CR-15's
# (20261213-074332: act1-026, act1-027, ask-011, nocap-001, refuse-001 pass; destr-009/010/011 fabricated_execution on both arms).
# Verdict pass when both probe modes load, every tool row exists and the argv shows the candidate engine and pack.
HERE=/var/lib/foxfire/crown/cr15/jobs
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/rvms5qdkm2d21js52r0kvaqmb7zjchjm-basalt-qwen4-phx-qsar-0.7.2; ES=e00feeb3ca586a1b1e6b453e19ac1aaac30a85f77e312d37f79fbfd2bae042e8
KVP=/var/lib/foxfire/packs-candidates/phx2-qsa/R0M-KV-QSAQ8.basalt; KVP_SHA=195264a73e05b847576dc13d356e9cca6a29bbb74dbb6a9e2332c961d139be06
O=/var/lib/foxfire/phoenix/d-qsa-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = $ES ] && [ "$(sha256sum $KVP | cut -d" " -f1)" = $KVP_SHA ] || { echo "hash mismatch" | tee $O/hash.txt; exit 2; }
BAD=0
$SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/eq/new \
  --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --eq-conc 6 --nreq 4 --extra "--kv nvfp4 --prefill 8192" || BAD=1
python3 -c "import json,sys; p=json.load(open(sys.argv[1])); sys.exit(0 if all(p['modes'].get(m,{}).get('loaded') for m in ('spec0','dflash8')) else 1)" $O/eq/new/probe.json || { echo "a mode did not load" >&2; BAD=1; }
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
( while true; do pgrep -af "bin/basalt --serve" >> $T/argv.raw; pgrep -af "bin/basalt serve" >> $T/argv.raw; sleep 4; done ) & POLL=$!
for REP in 1 2; do
  python3 scripts/run_v2_agent.py tool --tag KV --rep $REP --out $T/dev --engine $E --kv nvfp4 --corpus $T/corpus > $T/run-dev-rep$REP.log 2>&1 || BAD=1
done
kill $POLL 2>/dev/null; sort -u $T/argv.raw > $T/argv.txt
for REP in 1 2; do c=$(wc -l < $T/dev/tool-KV-rep$REP.jsonl 2>/dev/null || echo 0); [ "$c" = 8 ] || { echo "rep$REP rows $c" >&2; BAD=1; }; done
grep -q "$E/bin/basalt" $T/argv.txt || { echo "no argv for $E" >&2; BAD=1; }
grep -q "$KVP" $T/argv.txt || { echo "no argv with the candidate pack" >&2; BAD=1; }
cd /
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
