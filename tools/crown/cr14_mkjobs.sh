#!/usr/bin/env bash
# CR-14 job wrapper generator: cr14_mkjobs.sh OUTDIR NAME KIND ENGSEL TAGN SPEC "EXTRA" RUN  -> OUTDIR/job_cr14_NAME.sh (sourced by job_cr14_run.sh)
set -euo pipefail
printf '# CR-14 wrapper %s\nexport KIND=%s ENGSEL=%s TAGN=%s SPEC=%s EXTRA="%s" RUN=%s PREFILL="%s" LONG="%s"\n. /var/lib/foxfire/crown/cr14/jobs/job_cr14_run.sh\n' "$2" "$3" "$4" "$5" "$6" "$7" "$8" "${9:-}" "${10:-}" > "$1/job_cr14_$2.sh"
