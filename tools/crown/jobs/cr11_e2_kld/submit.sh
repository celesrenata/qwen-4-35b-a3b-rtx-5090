#!/bin/sh
# submit each job to gpuq on esnixi: scp this directory, then run it there
G=/var/lib/foxfire/gpuq/bin/gpuq
$G submit cr11-e2-kld-a-ctl-int8 "$(dirname "$0")/job_a-ctl-int8.sh" --cap 5400
$G submit cr11-e2-kld-e2-int8 "$(dirname "$0")/job_e2-int8.sh" --cap 5400
