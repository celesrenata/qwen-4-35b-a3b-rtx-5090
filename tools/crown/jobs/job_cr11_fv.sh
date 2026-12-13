. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR11 FEAT-004 full-vocabulary scoring (adapted from job_cr06_fv.sh: engine basalt-crown-rc-k8v5, candidate pack crown-final/R0-dense-q8-dflash2.basalt scored at --kv k8v5 (family B) and --kv nvfp4 (family C), R0 vs R0 first). Original header follows. CROWN CR-06 full-vocabulary scoring repair (protocol section 6; tools/crown/cr06_fv.py has the diagnosis). Order: (1) reproduce the Gate v2 failure with the unchanged probe
# (`run_v2_tf.py probe-fv`: expected `ERR score: the scored position is not inside the stream`), (2) unit-level check of the repaired call on a 40-token stream against independent routes
# (unit.json; the first check of the job: nothing else runs when it fails), (3) full-vocabulary rows for the stored Gate v2 sample (g1/gate/fv-sample.json, ids from g1/gate/ids.json) for
# R0 (R0-rebuild, its KV nvfp4) twice: KLD must be 0 and flips 0 or the repair is invalid and the finalist is not run, (4) the finalist (R0-dense-q8, --kv int8, FP32 indexer) against R0.
# Gate v2 scripts are copied unchanged from /var/lib/foxfire/revised/scripts (only v2_engine.py's two pack paths change, as in job_t3_gate2.sh.in); the repaired call lives in tools/crown/cr06_fv.py.
# Results are labelled full-vocabulary and never merged with top-256 E2/E3. Verdict `pass`: failure reproduced, unit checks hold, R0-vs-R0 KLD 0 / flips 0 / 0 missing rows, finalist 0 missing rows.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
. /var/lib/foxfire/crown/cr11/jobs/cr11.env
ENG=$CR11_ENGINE
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = $CR11_ENGINE_SHA256 ] || { echo "engine hash" >&2; exit 2; }
R0=/var/lib/foxfire/packs-candidates/crown-acc/R0-rebuild.basalt
DQ=$CR11_PACK
R0S=$(sha256sum $R0 | cut -d" " -f1)
case $R0S in ae9c41c0*) ;; *) echo "R0 pack hash $R0S" >&2; exit 2;; esac
[ "$(sha256sum $DQ | cut -d" " -f1)" = $CR11_PACK_SHA256 ] || { echo "candidate pack hash" >&2; exit 2; }
FVPY=/var/lib/foxfire/crown/cr06/jobs/cr06_fv.py
[ "$(sha256sum $FVPY | cut -d" " -f1)" = 46788c058b2ef205d93ff9c8a24ffe3955088ea060ac289f1d032dc7937a1c43 ] || { echo "cr06_fv.py differs from the committed one" >&2; exit 2; }
S=/var/lib/foxfire/revised; G1=/var/lib/foxfire/crown/gate2/g1/gate
D=/var/lib/foxfire/crown/cr11/fv/$(basename $GPUQ_JOB_DIR); rm -rf $D; mkdir -p $D; cd $D
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"
t = open(p).read()
t = re.sub(r'^R0_PACK = .*$', 'R0_PACK = "$R0"', t, flags=re.M)
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$DQ"', t, flags=re.M)
open(p, "w").write(t)
PY
diff $S/scripts/v2_engine.py scripts/v2_engine.py > $D/v2_engine.diff
sha256sum $R0 $DQ $ENG/bin/basalt $G1/ids.json $G1/fv-sample.json $FVPY > $D/hashes.sha256
python3 - <<PY | tee $D/sample_counts.txt
import json
s = json.load(open("$G1/fv-sample.json")); m = json.load(open("$G1/fv-sample-summary.json"))
note = "the stored sample has 1,433 positions with 37 outliers; the protocol text says 1,446 and 56 and the stored probe never scored a row. The run uses the stored sample; every figure carries its scored and missing counts"
print(json.dumps(dict(sample_file_positions=s["n"], sample_file_outliers=s["n_outliers"], summary_n=m["n"], summary_n_outliers=m["n_outliers"], protocol_wording_positions=1446, protocol_wording_outliers=56, note=note)))
PY
rc=0
# (1) the unchanged Gate v2 probe, expected to fail with the engine's message
python3 scripts/run_v2_tf.py probe-fv --pack R0 --ids $G1/ids.json --out $D/repro --engine $ENG --kv nvfp4 > $D/repro.txt 2>&1; echo "probe rc=$?" >> $D/repro.txt
# (2) unit level
python3 $FVPY unit --scripts scripts --pack R0 --kv nvfp4 --ids $G1/ids.json --out $D/unit --engine $ENG > $D/unit.txt 2>&1; UNIT=$?
if [ $UNIT -eq 0 ]; then
  # (3) R0 against itself
  for T in R0 R0b; do python3 $FVPY fv --scripts scripts --tag $T --pack R0 --kv nvfp4 --ids $G1/ids.json --sample $G1/fv-sample.json --out $D/rows --engine $ENG >> $D/fv.log 2>&1 || rc=1; done
  python3 $FVPY report --scripts scripts --ref $D/rows/R0/fv --cand $D/rows/R0b/fv --sample $G1/fv-sample.json --label "R0 (nvfp4) vs R0 rerun, full vocabulary" --out $D/fv_R0_vs_R0.json > $D/report_R0.txt 2>&1 || rc=1
  SELF=$(python3 -c "import json;r=json.load(open('$D/fv_R0_vs_R0.json'));print('ok' if r['missing_rows']==0 and r['scored']>0 and r['kld_full_max']==0.0 and r['flips']==0 else 'bad')" 2>/dev/null)
  # (4) finalist against R0 (only when the repair is valid)
  if [ "$SELF" = ok ]; then
    for F in B:k8v5 C:nvfp4; do
      N=${F%%:*}; K=${F##*:}
      python3 $FVPY fv --scripts scripts --tag KV$N --pack KV --kv $K --ids $G1/ids.json --sample $G1/fv-sample.json --out $D/rows --engine $ENG >> $D/fv.log 2>&1 || rc=1
      python3 $FVPY report --scripts scripts --ref $D/rows/R0/fv --cand $D/rows/KV$N/fv --sample $G1/fv-sample.json --label "family $N R0-dense-q8-dflash2 $K vs R0 nvfp4, full vocabulary" --out $D/fv_${N}_vs_R0.json > $D/report_$N.txt 2>&1 || rc=1
    done
  fi
fi
python3 - "$D" $rc $UNIT > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, sys
d, rc, unit = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); ok = rc == 0 and unit == 0
rep = (d / "repro.txt").read_text() if (d / "repro.txt").exists() else ""
ok = ok and "not inside the stream" in rep
def J(n): return json.loads((d / n).read_text()) if (d / n).exists() else None
a, b = J("fv_R0_vs_R0.json"), J("fv_B_vs_R0.json")
c = J("fv_C_vs_R0.json")
ok = ok and a is not None and a["missing_rows"] == 0 and a["scored"] > 0 and a["kld_full_max"] == 0.0 and a["flips"] == 0
ok = ok and b is not None and b["missing_rows"] == 0 and b["scored"] == a["scored"]
ok = ok and c is not None and c["missing_rows"] == 0 and c["scored"] == a["scored"]
print("pass" if ok else "fail")
PY
mkdir -p $GPUQ_JOB_DIR/fv
cp $D/hashes.sha256 $D/v2_engine.diff $D/sample_counts.txt $D/repro.txt $D/unit.txt $D/report_*.txt $GPUQ_JOB_DIR/ 2>/dev/null
cp $D/unit/unit.json $D/fv_*.json $GPUQ_JOB_DIR/fv/ 2>/dev/null
cp $D/rows/*/fv/errors.txt $GPUQ_JOB_DIR/fv/ 2>/dev/null
exit 0
