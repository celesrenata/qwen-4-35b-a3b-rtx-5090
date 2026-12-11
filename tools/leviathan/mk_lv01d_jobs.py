#!/usr/bin/env python3
"""Writes one gpuq wrapper per LV-01D configuration: jobs/job_lv01d_<name>.sh sets NAME SESS CTX SPEC IDX RES RSV GEN ATTEMPTS then sources job_lv01d.sh.
usage: mk_lv01d_jobs.py NAME SESS CTX SPEC IDX RES [GEN [RSV [EXTRA_ARGS]]]  (EXTRA_ARGS e.g. "--stats 0")"""
import sys, pathlib
n, s, c, spec, idx, res = sys.argv[1:7]; gen = sys.argv[7] if len(sys.argv) > 7 else "12000"; rsv = sys.argv[8] if len(sys.argv) > 8 else "128"; extra = sys.argv[9] if len(sys.argv) > 9 else ""
p = pathlib.Path(__file__).parent / "jobs" / f"job_lv01d_{n}.sh"
p.write_text(f"NAME={n} SESS={s} CTX={c} SPEC={spec} IDX={idx} RES={res} RSV={rsv} GEN={gen} ATTEMPTS=3{(" EXTRA_ARGS=" + repr(extra)) if extra else ""}\n. /var/lib/foxfire/leviathan/lv01/jobs/job_lv01d.sh\n"); print(p)
