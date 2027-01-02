"""Leave one Firebreak stream out at a time. Descriptive, no IID assumption."""
import csv,math,statistics
rows=[r for r in csv.DictReader(open('rows.csv')) if r['fixture']!='prefill' and r['reference']=='fp1']
sources=sorted({r['fixture'] for r in rows})
assert len(sources)==7
for arm in ('byte1','byte2'):
    for start in ('2016','4096','16384','all'):
        rs=[r for r in rows if r['candidate']==arm and start in (r['start'],'all')]
        assert len(rs)==(1344 if start=='all' else 448)
        def ratio(exclude):
            return math.exp(statistics.mean(float(r['delta_nll']) for r in rs if r['fixture']!=exclude))
        ratios=[ratio(s) for s in sources]
        print(arm,start,'ratio',round(ratio(None),5),'leave-one-out',round(min(ratios),5),round(max(ratios),5))
