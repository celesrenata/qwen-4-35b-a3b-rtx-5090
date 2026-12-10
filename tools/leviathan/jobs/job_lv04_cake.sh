export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
# LV-04: CAKE NVFP4 sparse GQA decode on the RTX 5090 (SM120), standalone synthetic inputs at the Qwen4 geometry. Verdict "pass" = the harness ran to the end.
# cakeenv.sh (tools/leviathan/cakeenv.sh) points the JIT at the CUDA 13.5 headers and libs (the modules were built once outside the queue).
L=/var/lib/foxfire/leviathan; O=$L/lv04/cake; mkdir -p $O; bad=0
. $L/cakeenv.sh; export LD_LIBRARY_PATH=/nix/store/ib7f7gn386bc6d5vncl3fhbzx3l420aj-cuda13.5-cuda_cudart-13.5.37/lib:/run/opengl-driver/lib
for ctx in 32768 262144; do
  $L/venv/bin/python3 -W ignore $L/lv04_cake_probe.py --out $O/cake_$ctx.json --ctx $ctx > $O/cake_$ctx.log 2>&1 || bad=1
done
[ $bad = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
exit 0
