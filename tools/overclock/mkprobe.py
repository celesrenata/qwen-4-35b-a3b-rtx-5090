#!/usr/bin/env python3
"""OVERCLOCK: write a gpuq job running spec_probe2.py. mkprobe.py --tag T --engine E --binsha H --pack P --modes a,b [--kinds ..] [--conc ..] [--nreq N] [--extra "..."]"""
import argparse, pathlib
ap = argparse.ArgumentParser()
for k in ("tag", "engine", "binsha", "pack", "modes"): ap.add_argument("--" + k, required=True)
ap.add_argument("--kinds", default="text,code,reasoning,json,tool"); ap.add_argument("--conc", default="1,2,4,6"); ap.add_argument("--nreq", default="12"); ap.add_argument("--extra", default="")
a = ap.parse_args()
body = f'''. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG={a.engine}
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = {a.binsha} ] || {{ echo "engine hash differs" >&2; exit 2; }}
OUT=/var/lib/foxfire/overclock/probe/{a.tag}; rm -rf $OUT; mkdir -p $OUT
sha256sum {a.pack} > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack {a.pack} --prof $PROF --out $OUT --modes {a.modes} --kinds {a.kinds} --conc {a.conc} --nreq {a.nreq} {('--extra "' + a.extra + '"') if a.extra else ''}
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
'''
d = pathlib.Path(__file__).resolve().parent / "jobs"; d.mkdir(exist_ok=True); p = d / f"job_probe_{a.tag}.sh"; p.write_text(body); print(p)
