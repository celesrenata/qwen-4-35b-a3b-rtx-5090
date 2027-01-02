from pathlib import Path
import json,sys
assert __debug__
order='1-base 1-adaptive 1-wide 16-wide 16-adaptive 16-base 16-base 16-adaptive 16-wide 1-wide 1-adaptive 1-base'.split()
def validate(root):
    refs={}
    failed=[]
    for i,entry in enumerate(order,1):
        path=root/f'{i}-{entry}'
        slots,arm=entry.split('-')
        rows=[json.loads(l) for l in (path/'results.jsonl').read_text().splitlines()]
        assert len(rows)==(14 if slots=='1' else 12)
        log=(path/'draft.log').read_text().splitlines()
        widths=[int(l.split()[1]) for l in log if l.startswith('W ')]
        assert max(widths)==(8 if arm=='base' else 16),(path,max(widths))
        if arm=='adaptive' and slots=='16':assert any(l.startswith('A ') for l in log)
        for r in rows:
            n=len(r['keys'])
            assert len(r['tokens'])==len(r['done'])==len(r['ttft'])==n
            for j,(k,ids) in enumerate(zip(r['keys'],r['tokens'])):
                key=(n,r['trial'],k)
                assert len(ids)=={-1:64,-2:96}.get(r['trial'],256)
                if refs.setdefault(key,ids)!=ids:failed.append((i,key))
        print(path.name,max(widths),'rows')
    if failed:raise ValueError(f'{len(failed)} mismatches: {failed[:10]}')
    print('All outputs exact')
if __name__=='__main__':validate(Path(sys.argv[1]))
