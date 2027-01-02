"""Compare identical request IDs within each process. Positive savings favour priority."""
from report import rows,INTERACTIVE,Path,sys,median
def paired(groups):
    print('| Cap | Work | Earlier completions | Median wait saved | Median service saved | Median total saved | Minimum total saved |')
    print('|---:|---|---:|---:|---:|---:|---:|')
    for c in (8,12,14,16):
        for cls in ('interactive','background'):
            savings=[]
            for a,b in zip(groups[c,'fifo'],groups[c,'priority']):
                ra,rb=[sorted(row['requests'],key=lambda r:r['item']) for row in (a,b)]
                for i,(x,y) in enumerate(zip(ra,rb,strict=True)):
                    assert x['item']==y['item']==i and x['tokens']==y['tokens']
                    if INTERACTIVE[i]!=(cls=='interactive'):continue
                    wait=x['sent']-y['sent']
                    total=x['end']-y['end']
                    savings.append((wait,total-wait,total))
            if not savings:continue
            win=sum(t>0 for _,_,t in savings)
            cols=list(zip(*savings))
            values=' | '.join(f'{median(column):+.3f}' for column in cols)
            print(f'| {c} | {cls} | {win}/{len(savings)} | {values} | {min(cols[2]):+.3f} |')
if __name__=='__main__':paired(rows(Path(sys.argv[1])))
