#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# qwen4-campaign: the WILDFIRE campaign window. A versioned wrapper around qwen4-window.sh (which is not edited: FIRST LIGHT depends on it).
# Runs ON the host. It adds nothing of its own to the stop/restore machinery: the window script takes T0 before anything is stopped, arms the deadman and the
# watcher, stops production within its budget, runs the controller as the sandboxed transient unit foxfire-fl.service under the 5090 lease with SIGINT first,
# and restores and verifies production (health, ExecStart identity, GPU ownership, /v1/models) when the controller ends for any reason.
#
#   validate MANIFEST WINDOW            read-only: plan hash, spec hash, authorization present and unconsumed, binaries and inputs, for every plan of the window
#   run MANIFEST WINDOW [SECONDS]       PRODUCTION-IMPACTING (owner approval for this window): validates first (before T0, nothing changed on failure),
#                                       then `qwen4-window.sh run <SECONDS|window total> --precheck validate -- -- controller`
#   status                              window state
# MANIFEST is the host manifest written by `campaign.py freeze` (plan_sha256 filled in). SECONDS defaults to the window's `total_s` in the manifest and may not be
# shorter. The window's FOXFIRE_RUN_ROOT is exported from the manifest. This script never records an authorization and never edits a ledger.
# Environment: WINDOW_SH, FOXFIRE_PY, CAMPAIGN_PY, REPO_ROOT, LEDGER; CAMPAIGN_ENV_FILE (KEY=value lines, FOXFIRE_ names only) supplies the engine variables.
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
WINDOW_SH=${WINDOW_SH:-$HERE/qwen4-window.sh}
CAMPAIGN_PY=${CAMPAIGN_PY:-$HERE/../wildfire/campaign.py}
REPO_ROOT=${REPO_ROOT:-/var/lib/foxfire/repo}
LEDGER=${LEDGER:-$REPO_ROOT/docs/QUANTIZATION_EXECUTION_LEDGER.md}
PY=${FOXFIRE_PY:-python3}
die() { echo "qwen4-campaign: $*" >&2; exit 1; }

load_env_file() { # only FOXFIRE_* assignments; nothing else of the file is evaluated
  [ -n "${CAMPAIGN_ENV_FILE:-}" ] || return 0
  [ -r "$CAMPAIGN_ENV_FILE" ] || die "cannot read CAMPAIGN_ENV_FILE $CAMPAIGN_ENV_FILE"
  local line k v
  while IFS= read -r line || [ -n "$line" ]; do
    case $line in ''|'#'*) continue;; esac
    k=${line%%=*}; v=${line#*=}
    case $k in FOXFIRE_[A-Z0-9_]*) ;; *) die "CAMPAIGN_ENV_FILE: only FOXFIRE_* names are accepted, got '$k'";; esac
    case $k in *[!A-Z0-9_]*) die "CAMPAIGN_ENV_FILE: bad name '$k'";; esac
    export "$k=$v"
  done < "$CAMPAIGN_ENV_FILE"
}
manifest_field() { # manifest_field MANIFEST WINDOW KEY -> value (python's json; no jq dependency)
  "$PY" - "$1" "$2" "$3" <<'PY'
import json, sys
m = json.load(open(sys.argv[1])); w = int(sys.argv[2]); k = sys.argv[3]
if k == "host_frozen":
    print("yes" if m.get("host_frozen") and all(p.get("plan_sha256") for p in m["plans"]) else "no")
else:
    win = next((x for x in m["windows"] if x["index"] == w), None)
    print("" if win is None else win[k])
PY
}
usage() { sed -n '2,15p' "$0"; exit 2; }

cmd=${1:-}; shift || true
case $cmd in
  validate)
    M=${1:?manifest}; W=${2:?window}
    load_env_file
    [ -r "$M" ] || die "cannot read $M"
    exec "$PY" "$CAMPAIGN_PY" validate --manifest "$M" --window "$W" --root "$REPO_ROOT" --ledger "$LEDGER";;
  run)
    M=${1:?manifest}; W=${2:?window}; SECS=${3:-}
    load_env_file
    [ -r "$M" ] || die "cannot read $M"
    [ "$(manifest_field "$M" "$W" host_frozen)" = yes ] || die "$M is not a host manifest (no host plan_sha256): run 'campaign.py freeze' on the host first; nothing was changed"
    TOTAL=$(manifest_field "$M" "$W" total_s); RR=$(manifest_field "$M" "$W" run_root)
    [ -n "$TOTAL" ] && [ -n "$RR" ] || die "window $W is not in $M; nothing was changed"
    case ${SECS:-$TOTAL} in ''|*[!0-9]*) die "SECONDS must be an integer";; esac
    SECS=${SECS:-$TOTAL}
    [ "$SECS" -ge "$TOTAL" ] || die "window ${SECS}s is shorter than the plans and budgets of window $W (${TOTAL}s); nothing was changed"
    export FOXFIRE_RUN_ROOT=$RR
    export FL_RW_PATHS=${FL_RW_PATHS:-"$RR $LEDGER"}
    [ -x "$WINDOW_SH" ] || [ -r "$WINDOW_SH" ] || die "no window script at $WINDOW_SH"
    exec "$WINDOW_SH" run "$SECS" --precheck "$PY" "$CAMPAIGN_PY" validate --manifest "$M" --window "$W" --root "$REPO_ROOT" --ledger "$LEDGER" -- \
      -- "$PY" "$CAMPAIGN_PY" run --manifest "$M" --window "$W" --root "$REPO_ROOT" --ledger "$LEDGER";;
  status) exec "$WINDOW_SH" status;;
  *) usage;;
esac
