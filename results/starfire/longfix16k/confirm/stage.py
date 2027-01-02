"""Stage frozen probe with a separate generation-only mode and packed arm."""
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1])
text=Path('probe.py').read_text().replace("if nv and mode=='e4':","if nv and mode in ('e4','packed'):").replace('    prompts=json.loads', '    clean=len(sys.argv)>3\n    prompts=json.loads').replace("root/'prompts.json'", "root/('clean.json' if clean else 'prompts.json')").replace('        proc=sp.Popen',"""        if clean:
            env.pop('BASALT_QSA_DUMP')
        proc=sp.Popen""").replace('                blocks=read_ids(dump)', '                blocks={} if clean else read_ids(dump)').replace('if len(blocks)<180:', 'if not clean and len(blocks)<180:').replace('                dump.unlink()', '                if not clean:dump.unlink()').replace("assert (out/'scores.bin')", "assert clean or (out/'scores.bin')")
Path('confirm/probe2.py').write_text(text)
(d/'probe2.py').write_text(text)
shutil.copy('confirm/prompts.json',d/'clean.json')
run=Path('run.sh').read_text().split('for arm in')[0].replace('$p/lock','$p/lock2')+'''mkdir "$out/clean"
for arm in shared-base shared-e4 shared-protected shared-bf16 nv-base nv-e4 nv-protected nv-packed; do
    echo "$arm $(date -Is)"
    timeout -k 5 115 python3 -B "$p/probe2.py" "$out/clean/$arm" "$arm" clean
done
timeout -k 5 115 python3 -B "$p/probe2.py" "$out/nv-packed" nv-packed
echo pass > "$GPUQ_JOB_DIR/verdict"
'''
Path('confirm/run2.sh').write_text(run)
(d/'run2.sh').write_text(run)
