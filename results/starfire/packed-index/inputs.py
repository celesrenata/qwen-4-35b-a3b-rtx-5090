import sys,json
from pathlib import Path
from tok import load
t=load(sys.argv[1])
base=json.loads(Path('../longfix16k/continuation/prompts.json').read_text())
def make(n,i):
    rows=list(base.values())[i][512:15512]
    head=[248045,846,198]+t.encode('Read the file. The request follows.\n')
    tail=t.encode('\nWrite out the numbers 1 through 1000, one per line. Do not abbreviate. Start with 1.')[::]+[248046,198,248045,74455,198,248068,271,248069,271]+t.encode('1\n2\n3\n')
    ids=head+(rows*6)[:n-len(head)-len(tail)]+tail
    assert len(ids)==n
    return ids
Path('bench.json').write_text(json.dumps([make(n,i) for n,i in [(4096,0),(16384,1),(16384,2),(65536,4)]],separators=(',',':')))
