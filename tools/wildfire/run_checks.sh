#!/usr/bin/env bash
# Evidence-integrity runner: the full suite plus the deploy shell tests. Each exit code is kept (no pipe, no tail);
# the script exits with the first nonzero one, else 0. The two commands can be replaced for the runner's own test:
#   RUN_CHECKS_PYTEST_CMD='...'  RUN_CHECKS_DEPLOY_CMD='...'   (run through bash -c with pipefail, from the repo root)
# RUN_CHECKS_PYTHON overrides the interpreter; by default <repo>/.venv/bin/python, else the main checkout's (worktrees).
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT" || exit 2
PY=${RUN_CHECKS_PYTHON:-}
if [ -z "$PY" ]; then
  PY=$ROOT/.venv/bin/python
  if [ ! -x "$PY" ]; then
    COMMON=$(git rev-parse --git-common-dir 2>/dev/null) && PY=$(cd "$COMMON/.." && pwd)/.venv/bin/python
  fi
fi
PYTEST_CMD=${RUN_CHECKS_PYTEST_CMD:-"\"$PY\" -m pytest -q -p no:cacheprovider"}
DEPLOY_CMD=${RUN_CHECKS_DEPLOY_CMD:-"bash tests/deploy/test_campaign.sh"}
first=0
bash -c "set -o pipefail; $PYTEST_CMD"; rc=$?
echo "run_checks: pytest exit=$rc"
[ "$first" -eq 0 ] && first=$rc
bash -c "set -o pipefail; $DEPLOY_CMD"; rc=$?
echo "run_checks: deploy exit=$rc"
[ "$first" -eq 0 ] && first=$rc
echo "run_checks: exit=$first"
exit "$first"
