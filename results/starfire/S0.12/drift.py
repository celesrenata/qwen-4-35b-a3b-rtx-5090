import pathlib,statistics as st,json,csv,datetime
data=pathlib.Path('.')
def rows(f):return [json.loads(l) for l in f.read_text().splitlines()]
for c in (1,4):
    pair=[rows(data/f'c{c}_incumbent_{l}.jsonl') for l in 'ab']
    for length in (4096,32100,None):
        med=[st.median(t['rate'] for t in z if not length or t['length']==length) for z in pair]
        print('C',c,'length',length,*map(lambda x:round(x,2),med),'delta',round(med[1]-med[0],2),'valid',abs(med[1]-med[0])<=1.5)
if pathlib.Path('telemetry.csv').exists():
    gpu=list(csv.reader(open('telemetry.csv'),skipinitialspace=True))
    print('samples',len(gpu),'thermal',sum('Active' in r[6:8] for r in gpu))
    timeline=[(datetime.datetime.strptime(r[0],'%Y/%m/%d %H:%M:%S.%f'),r) for r in gpu]
    lines=open('timing').read().splitlines()
    for i in range(0,len(lines),2):
        a,b=[datetime.datetime.fromisoformat(l.split()[-1]).replace(tzinfo=None) for l in lines[i:i+2]]
        samples=[r for dt,r in timeline if a<=dt<=b]
        print(lines[i].split()[0],len(samples),'sm,mem,temp,W,util',*[round(st.median(float(r[k]) for r in samples),1) for k in [1,2,3,4,8]])
