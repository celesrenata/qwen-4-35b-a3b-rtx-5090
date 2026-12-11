#!/bin/sh
# usage: mk_gate2_job.sh TAG RUN "PARTS" CAP_S ENGINE ENGSHA R0PACK R0SHA CANDPACK CANDSHA > job.sh
# Fills tools/crown/jobs/job_t3_gate2.sh.in (the Gate v2 payload parts for the R0 control and the candidate on one engine).
T=$(dirname "$0")/jobs/job_t3_gate2.sh.in
sed -e "s|@TAG@|$1|g" -e "s|@RUN@|$2|g" -e "s|@PARTS@|$3|g" -e "s|@CAP@|$4|g" -e "s|@ENGINE@|$5|g" -e "s|@ENGSHA@|$6|g" \
    -e "s|@R0PACK@|$7|g" -e "s|@R0SHA@|$8|g" -e "s|@CANDPACK@|$9|g" -e "s|@CANDSHA@|${10}|g" "$T"
