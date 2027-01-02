from pathlib import Path
import shutil,sys
root=Path(sys.argv[1])
for name in ['accuracy','bench','wave','extended','test','reference']:
    src=root/Path(name+'.id').read_text().strip()
    if not (src/'progress.log').exists() or 'exit 0' not in (src/'progress.log').read_text():continue
    dst=Path('raw')/name
    dst.mkdir(parents=True,exist_ok=True)
    for pattern in ['progress.log','*.csv','*/results.jsonl','wave/waves.jsonl','bench/*.log','wave/*.log']:
        for p in src.glob(pattern):shutil.copyfile(p,dst/p.name)
