#!/usr/bin/env python3
"""OVERCLOCK: write a gpuq job that runs the ASCEND-01 corpus pass (inkbench_d.py, `6:full`, six workers) for one engine/arm.
  mkjob.py --tag oc-u072-D8 --engine /nix/store/...-basalt-... --binsha HEX --pack KVP|R0P|MTP --spec 8 --drafter dflash2 [--extra "--exp gdn_fold"] [--run r1]
Writes tools/overclock/jobs/job_<tag>_<run>.sh. The job refuses to run when the engine binary's sha256 differs, records the pack sha256, VRAM after and the
engine's own banner, and sets the gpuq verdict from the presence of responses. Same flags as the ASCEND-01 record (--max-context 149504 --max-running 6
--kv nvfp4 --greedy, FP32 indexer default, --vram-reserve-mib 1024) because the harness builds the server command itself (qlib.server_cmd)."""
import argparse, pathlib
ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True); ap.add_argument("--engine", required=True); ap.add_argument("--binsha", required=True)
ap.add_argument("--pack", default="$KVP"); ap.add_argument("--spec", default="0"); ap.add_argument("--drafter", default="dflash2"); ap.add_argument("--extra", default="")
ap.add_argument("--run", default="r1"); ap.add_argument("--env", default="", help="space-separated K=V exported before the run"); ap.add_argument("--out", default="/var/lib/foxfire/overclock/a01")
a = ap.parse_args()
body = f'''. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG={a.engine}
{('export ' + a.env) if a.env else ''}
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = {a.binsha} ] || {{ echo "engine hash differs" >&2; exit 2; }}
OUT={a.out}/{a.run}/{a.tag}; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm {a.tag} --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack {a.pack} --spec {a.spec} --drafter {a.drafter} {('--server-extra "' + a.extra + '"') if a.extra else ''}
rc=$?
sha256sum {a.pack} > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
'''
d = pathlib.Path(__file__).resolve().parent / "jobs"; d.mkdir(exist_ok=True)
p = d / f"job_{a.tag}_{a.run}.sh"; p.write_text(body); print(p)
