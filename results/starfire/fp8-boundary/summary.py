import csv,sys,math,statistics
from collections import defaultdict
def show(filename):
    sets=defaultdict(list)
    for row in csv.DictReader(open(filename)):
        group='original' if row['fixture']=='prefill' else 'expanded'
        pair=row['reference']+'->'+row['candidate']
        sets[group,pair].append(row)
        if group=='expanded' and pair in ['fp1->byte1','fp1->byte2']:
            sets['start '+row['start'],pair].append(row)
            sets[row['fixture'],pair].append(row)
    print(filename)
    print('group pair rows exact same_pick ref_hits cand_hits mean_kl median_kl ppl_ratio')
    for (group,pair),r in sets.items():
        kl=[float(x['kl']) for x in r]
        same=lambda a,b:sum(x[a]==x[b] for x in r)
        print(group,pair,len(r),sum(int(x['exact']) for x in r),same('ref_pick','cand_pick'),
              same('ref_pick','target'),same('cand_pick','target'),
              round(statistics.mean(kl),7),round(statistics.median(kl),7),
              round(math.exp(statistics.mean(float(x['delta_nll']) for x in r)),7))
for filename in sys.argv[1:]:show(filename)
