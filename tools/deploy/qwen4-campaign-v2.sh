#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# qwen4-campaign-v2: documented successor launcher to qwen4-campaign.sh (df6313e7..., frozen and not edited), docs/WILDFIRE2_RESTORATION_VERIFIER_AND_WINDOW.md.
# Campaign H's frozen ch-window.sh never exported MAX_WINDOW, so qwen4-window.sh refused an 11,200 s window AFTER the arm, and the relaunch needed an undocumented
# `MAX_WINDOW=11200` environment override. This launcher makes the authorized ceiling an explicit, validated argument, checked BEFORE the frozen wrapper (and so before
# anything is stopped). It then exports MAX_WINDOW itself and execs the frozen wrapper, which still validates the manifest, runs the precheck and arms the watcher,
# deadman and verifier path exactly as before.
#   qwen4-campaign-v2.sh validate MANIFEST WINDOW
#   qwen4-campaign-v2.sh run MANIFEST WINDOW SECONDS --max-window N      (PRODUCTION-IMPACTING; SECONDS and --max-window are both required)
#   qwen4-campaign-v2.sh status
# Rules for N (all checked before the frozen wrapper runs): an integer; 300 <= SECONDS <= N <= HARD_MAX_WINDOW (14,400, the largest window ever authorized);
# when the manifest window carries `cap_s`, N must equal it (the authorized cap); an ambient MAX_WINDOW in the environment must be unset or equal N (no override).
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
FROZEN_WRAPPER=${FROZEN_WRAPPER:-$HERE/qwen4-campaign.sh}
PY=${FOXFIRE_PY:-python3}
HARD_MAX_WINDOW=14400
die() { echo "qwen4-campaign-v2: $*; nothing was changed" >&2; exit 1; }
isint() { case ${1:-} in ''|*[!0-9]*) return 1;; *) return 0;; esac; }
cmd=${1:-}; shift || true
case $cmd in
  validate|status) exec bash "$FROZEN_WRAPPER" "$cmd" "$@";;
  run)
    M=${1:?manifest}; W=${2:?window}; SECS=${3:-}; shift 3 2>/dev/null || true
    MAXW=
    while [ $# -gt 0 ]; do
      case $1 in
        --max-window) MAXW=${2:-}; shift 2 2>/dev/null || shift;;
        *) die "unknown argument '$1'";;
      esac
    done
    isint "$SECS" || die "SECONDS is required and must be an integer"
    [ -n "$MAXW" ] || die "--max-window N is required: the authorized MAX_WINDOW must be explicit"
    isint "$MAXW" || die "--max-window must be an integer, got '$MAXW'"
    [ "$MAXW" -le "$HARD_MAX_WINDOW" ] || die "--max-window $MAXW exceeds the hard ceiling $HARD_MAX_WINDOW"
    [ "$SECS" -ge 300 ] && [ "$SECS" -le "$MAXW" ] || die "window ${SECS}s is outside 300..$MAXW"
    if [ -n "${MAX_WINDOW+x}" ] && [ "$MAX_WINDOW" != "$MAXW" ]; then die "ambient MAX_WINDOW=$MAX_WINDOW disagrees with --max-window $MAXW; the environment is not an override"; fi
    [ -r "$M" ] || die "cannot read $M"
    CAP=$("$PY" - "$M" "$W" <<'PY'
import json, sys
m = json.load(open(sys.argv[1])); w = next((x for x in m["windows"] if x["index"] == int(sys.argv[2])), None)
print("" if w is None else w.get("cap_s", ""))
PY
) || die "cannot parse $M"
    if [ -n "$CAP" ] && [ "$CAP" != "$MAXW" ]; then die "--max-window $MAXW is not the manifest's authorized cap_s $CAP for window $W"; fi
    export MAX_WINDOW=$MAXW
    exec bash "$FROZEN_WRAPPER" run "$M" "$W" "$SECS";;
  *) sed -n '2,13p' "$0"; exit 2;;
esac
