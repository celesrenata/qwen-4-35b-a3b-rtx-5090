set -euo pipefail
: "${GPUQ_JOB_DIR:?}" "${GPUQ_JOB:?}"
cd /home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/results/starfire/menagerie-e821-01/n64
ulimit -c 0
export HOME=/home/celes USER=celes LOGNAME=celes PATH=/etc/profiles/per-user/celes/bin:/run/current-system/sw/bin:/run/wrappers/bin
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY BASALT_QSA_FP8_BUDGET_MULT=1
/run/current-system/sw/bin/setpriv --reuid=celes --regid=users --init-groups bash -c 'set -e; sha256sum --quiet -c engines.lock inputs.lock; exec python3 -B campaign.py'
echo pass > "$GPUQ_JOB_DIR/verdict"
