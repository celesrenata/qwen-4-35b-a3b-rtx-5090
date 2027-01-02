"""Determine whether historical C16 traffic resembles high-acceptance series."""
from pathlib import Path
import json,re
from statistics import median
for build in ['raw','new']:
    root=Path('../../../FOXFIRE-64-C16-HEADLESS/runs')/(build+'-spec')
    doc=json.loads((root/'result.json').read_text())
    log,=(root/'home/.cache/basalt').glob('*/engine.log')
    pairs=[(int(a),int(b)) for a,b in re.findall(r'\b256 generated in [^\n]*?drafts accepted (\d+) of (\d+)',log.read_text())]
    for concurrency, row in doc['levels'].items():
        n=row['requests']
        block,pairs=pairs[:n],pairs[n:]
        assert len(block)==n and not row['errors'] and row['counts_agree']
        assert list(map(sum,zip(*block)))==[row['drafts_accepted'],row['drafts_proposed']]
        ratios=[a/b for a,b in block]
        print(build, concurrency,n, round(min(ratios),3),round(median(ratios),3),round(max(ratios),3),sum(x>=.9 for x in ratios))
