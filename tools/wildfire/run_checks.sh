#!/usr/bin/env bash
# Evidence-integrity runner: the full suite plus the deploy shell tests. Each exit code is kept (no pipe, no tail);
# the script exits with the first nonzero one, else 0. The two commands can be replaced for the runner's own test:
#   RUN_CHECKS_PYTEST_CMD='...'  RUN_CHECKS_DEPLOY_CMD='...'   (run through bash -c with pipefail, from the repo root)
# RUN_CHECKS_PYTHON overrides the interpreter; by default <repo>/.venv/bin/python, else the main checkout's (worktrees).
# Default entry point: the suite runs on ONE idle gremlin as 8 namespace-isolated shards (tools/infra/sched.py test; about 2.5 to 4 min), in the foreground
# (test_firstlight needs SIGINT). The full suite is never run on stabulous/macOS (1,117 s serial and it starves ds4-server); RUN_CHECKS_LOCAL=1 forces a local serial run on a Linux host only.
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
if [ -n "${RUN_CHECKS_LOCAL:-}" ] && [ "$(uname -s)" != Linux ]; then
  echo "run_checks: refusing a local full suite on $(uname -s) (stabulous): use the default (one gremlin, 8 shards)" >&2; exit 2
fi
if [ -n "${RUN_CHECKS_LOCAL:-}" ]; then DEFAULT_PYTEST="\"$PY\" -m pytest -q -p no:cacheprovider"
else DEFAULT_PYTEST="\"$PY\" tools/infra/sched.py test --nodes 1 --workers 8 --ref HEAD"; fi
PYTEST_CMD=${RUN_CHECKS_PYTEST_CMD:-$DEFAULT_PYTEST}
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
