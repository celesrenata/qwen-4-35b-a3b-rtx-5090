#!/bin/sh
# submit each job to gpuq on esnixi: scp this directory, then run it there
G=/var/lib/foxfire/gpuq/bin/gpuq
$G submit cr02b-t1-f0 "$(dirname "$0")/job_f0.sh" --cap 3600
$G submit cr02b-t1-f1 "$(dirname "$0")/job_f1.sh" --cap 3600
$G submit cr02b-t1-f2 "$(dirname "$0")/job_f2.sh" --cap 3600
$G submit cr02b-t1-f3 "$(dirname "$0")/job_f3.sh" --cap 3600
$G submit cr02b-t1-int8 "$(dirname "$0")/job_int8.sh" --cap 3600
