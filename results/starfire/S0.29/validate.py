import sys
from compare import ref,read
name=sys.argv[1]
rows=read(name)
assert len(rows)==28 and all(x['ids']==ref[x['j']] for x in rows)
widths=[int(l.split()[1]) for l in open(name+'.windows') if l.startswith('W ')]
print(name,len(widths),min(widths),max(widths))
assert max(widths)==int(sys.argv[2])
