"""Overlap by QSA ordinal and sampled position across the seven score streams."""
from pathlib import Path
from statistics import mean
import csv
print('engine arm position then QSA ordinals 0 through 9, percent retained')
for family in ['shared','nv']:
    for arm in ['e4','protected','half','bf16']:
        with open(f'{family}-{arm}.csv') as f:
            rows=[(int(r['position']),int(r['layer']),int(r['common'])) for r in csv.DictReader(f) if r['case'].startswith('score-')]
        for pos in [4095,8191,12287,16368]:
            def column(layer):
                counts=[k for p,l,k in rows if l==layer and (p==pos or p>=pos==16368)]
                assert len(counts)==(112 if pos==16368 else 7)
                return f'{mean(counts)*100/512:.2f}'
            print(family,arm,('16368-16383' if pos==16368 else pos),*map(column,range(10)))
