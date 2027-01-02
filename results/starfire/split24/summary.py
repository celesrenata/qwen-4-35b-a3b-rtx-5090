"""Offline arithmetic replay of per-position score evidence."""
import csv,math,statistics,json
from pathlib import Path
for suite in ['original','continuation']:
    path=Path(suite+'.csv')
    if not path.exists():continue
    rows=list(csv.DictReader(path.open()))
    if len(rows)!=448:continue
    print(suite)
    for k in ['stock','protected','p28','candidate']:
        def mean(z):return statistics.mean(float(r[z]) for r in rows)
        print(k,'PPL',round(math.exp(mean(k+'_nll')),7),'target hits',sum(r[k+'_top']==r['target'] for r in rows))
        if k=='candidate':continue
        print(' vs split24: exact',sum(int(r[k+'_exact']) for r in rows),'top1',sum(r[k+'_top']==r['candidate_top'] for r in rows),'mean KL',mean(k+'_kl'),'ratio',math.exp(mean('candidate_nll')-mean(k+'_nll')))
    for case in dict.fromkeys(r['case'] for r in rows):
        group=[r for r in rows if r['case']==case]
        assert len(group)==64
        diff=[int(r['step']) for r in group if not int(r['protected_exact'])]
        picks=[int(r['step']) for r in group if r['protected_top']!=r['candidate_top']]
        print(case,'changed rows',len(diff),'first',diff[:1],'changed top picks',picks)
