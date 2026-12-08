#!/run/current-system/sw/bin/bash
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
S=/var/lib/foxfire/afterburner-s3; cd $S; . /var/lib/foxfire/afterburner-s2/env.sh
OUT=$S/bench; mkdir -p $OUT out
log(){ echo "$1 $(date -Is)" >> $S/timeline.log; }
log window-start
nvidia-smi --query-gpu=power.limit --format=csv,noheader,nounits | cut -d. -f1 > $S/orig-pl
ORIG=$(cat $S/orig-pl)
systemctl stop inkling2-rtx; sleep 8
nvidia-smi --query-gpu=memory.used --format=csv,noheader >> $S/vram-after-stop.txt
nvidia-smi -pl 400
log stopped
python3 run_eval.py R0 $R0 int8 > out/R0.log 2>&1; log eval-R0-$?
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $S/vram-after.txt
python3 run_eval.py KV $PKV int8 > out/KV.log 2>&1; log eval-KV-$?
python3 compare.py R0 KV > out/compare.log 2>&1; log compare-$?
# prefill, int8, matched settings (same as session 2 run_cfg.sh)
DP=16384,32768,65536; A=int8
export OUT
cat > $S/rc.sh <<'EOS'
#!/run/current-system/sw/bin/bash
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
. /var/lib/foxfire/afterburner-s2/env.sh
N=$1; KV=$2; E=$3; P=$4; R=$5; DP=$6
OUT=/var/lib/foxfire/afterburner-s3/bench; mkdir -p $OUT/$N
timeout 1200 $UP/bin/basalt-bench --model $P --engine $E/bin/basalt -p $DP --seed 1 -r $R -o json --logs $OUT/$N/logs -- --kv $KV --max-context 262144 --max-running 1 --gpu 0 --ple-io ram --expert-profile $PROF --prefill 16384 > $OUT/$N/bench.json 2> $OUT/$N/bench.err
echo "$N rc=$?" >> $OUT/done
nvidia-smi --query-gpu=memory.used,memory.total,power.limit --format=csv,noheader >> $OUT/$N/vram-after.txt
EOS
chmod +x $S/rc.sh
$S/rc.sh BD $A $UP $PU 2 $DP; log BD
$S/rc.sh BE $A $FX $PKV 2 $DP; log BE
$S/rc.sh BF $A $UP $PKV 2 $DP; log BF
$S/rc.sh BA $A $FX $R0 2 $DP; log BA
$S/rc.sh BEN nvfp4 $FX $PKV 2 $DP; log BEN
$S/rc.sh BDN nvfp4 $UP $PU 2 $DP; log BDN
bash /var/lib/foxfire/afterburner-s3/restore.sh
log window-done
