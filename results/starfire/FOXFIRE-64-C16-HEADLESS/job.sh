set -euo pipefail
cd /home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/results/starfire/FOXFIRE-64-C16-HEADLESS
exec /run/current-system/sw/bin/python3 -I -u guard.py >guard.log 2>&1
