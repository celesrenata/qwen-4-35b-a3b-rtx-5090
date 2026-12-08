#!/run/current-system/sw/bin/bash
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
S=/var/lib/foxfire/afterburner-s3; cd $S; . /var/lib/foxfire/afterburner-s2/env.sh
log(){ echo "$1 $(date -Is)" >> $S/timeline.log; }
log window2-start
nvidia-smi --query-gpu=power.limit --format=csv,noheader,nounits | cut -d. -f1 > $S/orig-pl
systemctl stop inkling2-rtx; sleep 8
nvidia-smi -pl 400
rm -rf out/R0 out/KV out/R0b out/U
python3 run_eval.py R0 $R0 int8 > out/R0.log 2>&1; log eval-R0-$?
python3 run_eval.py KV $PKV int8 > out/KV.log 2>&1; log eval-KV-$?
python3 run_eval.py R0b $R0 int8 > out/R0b.log 2>&1; log eval-R0b-$?
python3 run_eval.py U $PU int8 > out/U.log 2>&1; log eval-U-$?
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $S/vram-after.txt
bash $S/restore.sh
log window2-done
for t in KV R0b U; do python3 compare.py R0 $t > out/compare_$t.log 2>&1; done
