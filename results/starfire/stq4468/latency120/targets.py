"""Fractions meeting the earlier 2 s completion goal, with both latency origins."""
from report import rows, ARRIVAL, INTERACTIVE, Path, sys
print('| Cap | Policy | Output t/s | All after dispatch | Interactive after dispatch | Interactive from arrival | Interactive first token from arrival |')
print('|---:|---|---:|---:|---:|---:|---:|')
for (c,mode),runs in sorted(rows(Path(sys.argv[1])).items()):
    req=[t for r in runs for t in r['requests']]
    code=[t for t in req if INTERACTIVE[t['item']]]
    def under_two(xs,end='end',start='sent'):
        n=sum(t[end]-(t[start] if start else ARRIVAL[t['item']])<2 for t in xs)
        return f'{n}/{len(xs)}'
    rate=256*len(req)/sum(r['elapsed'] for r in runs)
    print(f"| {c} | {mode} | {rate:.1f} | {under_two(req)} | {under_two(code)} | {under_two(code,start=None)} | {under_two(code,'first',None)} |")
