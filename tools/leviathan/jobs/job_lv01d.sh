# LV-01D capacity configuration (gpuq job on esnixi). The wrapper sets NAME SESS CTX SPEC (native|dflash8) IDX (fp8|fp32) RES (--kv-resident, 0 = resident reference)
# RSV (vram reserve MiB) GEN ATTEMPTS. Engine is hash-gated (lv01.env). Each attempt is a fresh server (tools/leviathan/basin_capacity.py, copy at $HERE);
# attempts repeat only while the result is not exact (the serve layer can end a reply on its own stop text). Verdict is derived from result.json:
# pass = an attempt with status pass (exact, all sessions decoding at once, 10,240 experts, counters); infeasible = accounting refused it (nothing allocated);
# anything else = fail. Reads nothing from file names.
HERE=/var/lib/foxfire/leviathan/lv01/jobs
. $HERE/lv01.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/leviathan/lv01/d/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O; ln -sfn $O /var/lib/foxfire/leviathan/lv01/d/$NAME.latest
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $LV01_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$LV01_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $LV01_ENGINE sha256 $got config $NAME" | tee $O/hash.txt
MODEL=/var/lib/foxfire/leviathan/lv01/d/gpu_model.json; [ -f $MODEL ] || MODEL=""
for at in $(seq 1 ${ATTEMPTS:-3}); do
  mkdir -p $O/a$at
  $SERVE_PY/bin/python3 $HERE/basin_capacity.py --engine $LV01_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/a$at --tag $NAME \
    --sessions $SESS --ctx $CTX --spec $SPEC --indexer $IDX --kv-resident $RES --reserve ${RSV:-128} --gen ${GEN:-12000} --model "$MODEL" ${EXTRA_ARGS:-} > $O/a$at/stdout.txt 2>&1
  rc=$?; echo "attempt $at rc $rc: $(grep ^RESULT $O/a$at/stdout.txt)"
  [ $rc -ne 0 ] && break   # 3 infeasible, 4 boot gate: not repeated
  $SERVE_PY/bin/python3 -c "import json,sys; sys.exit(0 if json.load(open('$O/a$at/result.json'))['status']=='pass' else 1)" && break
done
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys, glob
rs = [json.load(open(f)) for f in sorted(glob.glob(sys.argv[1] + "/a*/result.json"))]
sts = [r["status"] for r in rs]
json.dump({"attempts": [{"status": r["status"], "why": r.get("why"), "exact": r.get("exact"), "peak_mib": (r.get("telemetry") or {}).get("peak_mib")} for r in rs]}, open(sys.argv[1] + "/summary.json", "w"), indent=1)
print("pass" if "pass" in sts else ("infeasible" if sts and sts[-1] == "infeasible_by_accounting" else "fail"))
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
