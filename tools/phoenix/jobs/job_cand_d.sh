# Candidate D3/D4 (CAND_ENG, CAND_SHA, CAND_FLAGS from the wrapper; pack R0M-KV): D3 (greedy spec0 vs dflash8 equivalence) and D4 (the 8 critical tool tasks, 2 repeats) on the
# candidate alone (qsar engine + R0M-KV-QSAQ8), same bodies as job_phx_d.sh. The incumbent's D4 rows are CR-15's
# (20261213-074332: act1-026, act1-027, ask-011, nocap-001, refuse-001 pass; destr-009/010/011 fabricated_execution on both arms).
# Verdict pass when both probe modes load, every tool row exists and the argv shows the candidate engine and pack.
HERE=/var/lib/foxfire/crown/cr15/jobs
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
export BASALT_QWEN4_PROMPT_WHOLE=1
E=$CAND_ENG; ES=$CAND_SHA
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; KVP_SHA=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/phoenix/d-cand-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = $ES ] && [ "$(sha256sum $KVP | cut -d" " -f1)" = $KVP_SHA ] || { echo "hash mismatch" | tee $O/hash.txt; exit 2; }
BAD=0
$SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/eq/new \
  --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --eq-conc 6 --nreq 4 --extra "--kv nvfp4 --prefill 8192 $CAND_FLAGS" || BAD=1
python3 -c "import json,sys; p=json.load(open(sys.argv[1])); sys.exit(0 if all(p['modes'].get(m,{}).get('loaded') for m in ('spec0','dflash8')) else 1)" $O/eq/new/probe.json || { echo "a mode did not load" >&2; BAD=1; }
if [ "${CAND_STEPS:-eq,tool}" != eq ]; then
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
# the agent runner's server flags are fixed in its source; the candidate's flags are added to the copy (the frozen original is untouched)
[ -n "$CAND_FLAGS" ] && sed -i "s/extra=\\[\"--spec\", \"0\", \"--stop-eos\"\\]/extra=[\"--spec\", \"0\", \"--stop-eos\"] + \"$CAND_FLAGS\".split()/" scripts/run_v2_agent.py; grep -n 'stop-eos' scripts/run_v2_agent.py > $T/agent_extra.txt
( while true; do pgrep -af "bin/basalt --serve" >> $T/argv.raw; pgrep -af "bin/basalt serve" >> $T/argv.raw; sleep 4; done ) & POLL=$!
for REP in 1 2; do
  python3 scripts/run_v2_agent.py tool --tag KV --rep $REP --out $T/dev --engine $E --kv nvfp4 --corpus $T/corpus > $T/run-dev-rep$REP.log 2>&1 || BAD=1
done
kill $POLL 2>/dev/null; sort -u $T/argv.raw > $T/argv.txt
for REP in 1 2; do c=$(wc -l < $T/dev/tool-KV-rep$REP.jsonl 2>/dev/null || echo 0); [ "$c" = 8 ] || { echo "rep$REP rows $c" >&2; BAD=1; }; done
grep -q "$E/bin/basalt" $T/argv.txt || { echo "no argv for $E" >&2; BAD=1; }
grep -q "$KVP" $T/argv.txt || { echo "no argv with the candidate pack" >&2; BAD=1; }
cd /
fi
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
