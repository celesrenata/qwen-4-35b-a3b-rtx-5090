from longreport import read,stats
import sys
from pathlib import Path
ref={x['j']:x['ids'] for x in read('target')}
def check(k):
 r=read(k)
 assert len(r)==21
 assert [x['j'] for x in r]==list(range(21))[::(-1 if k.endswith('1') else 1)]
 text=Path(k+'.log').read_text()
 if k.startswith('tuned'):assert 'S029 captured' in text and 'solo graph replays' in text and 'S029 paired router' in text
 if k.startswith('dm'):assert 'dmtp drafter: MTP first token' in text and 'draft graphs:' in text
 miss=[x['j'] for x in r if x['ids']!=ref[x['j']]]
 print(k,stats(r),miss,flush=True)
 return r
if __name__=='__main__':check(sys.argv[1])
