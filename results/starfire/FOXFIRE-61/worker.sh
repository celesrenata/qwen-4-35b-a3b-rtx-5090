set -eu
umask 077
ulimit -c 0
source path.sh
source env.sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
exec "$py" -Bu controller.py >progress.log 2>&1
