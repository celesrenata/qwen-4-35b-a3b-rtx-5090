export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
# LV-04 PLE overlap on the lv03 engine (arm F + the opt-in PLE probe). This pack's PLE table is IQ4_NL in RAM with no device gather, so --exp ple_dev=1 is
# the same code path as the control (AS-02 found the same); the probe is --exp ple_skip=1 (the host does no PLE work: native tok/s upper bound for a perfect
# prefetch, outputs are not valid) and --exp ple_trace=1 (per-window host PLE time, launch-to-gather lead). Host DRAM bandwidth sharing: the same cells under
# a 4-thread STREAM triad (s). Order ABBA for ctl/skip. Verdict "pass" when every cell ran; analysis: tools/leviathan/lv04_ple_analyze.py.
L=/var/lib/foxfire/leviathan; B=$L/lv04/ple; mkdir -p $B $L/bin
read ENGINE_LV ENGINE_LV_SHA < $L/engine_lv03
[ "$(sha256sum $ENGINE_LV/bin/basalt | cut -d' ' -f1)" = "$ENGINE_LV_SHA" ] || { echo "hash lv03" >&2; exit 2; }
gcc -O3 -march=native -pthread -o $L/bin/stream_load $L/src/stream_load.c || echo "no stream" >&2
$L/bin/stream_load 4 5 > $B/stream_4t_5s.txt; cat $B/stream_4t_5s.txt
V="$(arm_env Fbal)"; bad=0
cell() { # tag modes extra [s]
  mkdir -p $B/$1; SP=""
  if [ "$4" = s ]; then $L/bin/stream_load 4 7200 > $B/$1/stream.txt & SP=$!; fi
  ( export $V; $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENGINE_LV --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $B/$1 \
      --modes $2 --kinds text,code --conc 1,6 --nreq 8 --extra "$3" ) || bad=1
  [ -n "$SP" ] && { kill $SP 2>/dev/null; wait $SP 2>/dev/null; }
}
cell ctl1 spec0,dflash8 ""
cell skip1 spec0 "--exp ple_skip=1"
cell skip2 spec0 "--exp ple_skip=1"
cell ctl2 spec0,dflash8 ""
cell trace1 spec0,dflash8 "--exp ple_trace=1"
cell trace-ram spec0,dflash8 "--exp ple_trace=1 --ple-io ram"
cell ctl-s spec0,dflash8 "" s
cell skip-s spec0 "--exp ple_skip=1" s
cell trace-s spec0,dflash8 "--exp ple_trace=1" s
[ $bad = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
exit 0
