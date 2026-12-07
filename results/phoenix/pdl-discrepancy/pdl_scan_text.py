#!/usr/bin/env python3
"""Replays tools/check_pdl_order.py's per-function scan over saved cuobjdump -sass text (stdin) and writes json."""
import sys, json, importlib.util
from concurrent.futures import ProcessPoolExecutor
spec = importlib.util.spec_from_file_location('cpo', sys.argv[1]); cpo = importlib.util.module_from_spec(spec); spec.loader.exec_module(cpo)
out = sys.argv[2]
def work(item):
    name, lines = item
    if not any('ACQBULK' in l for l in lines):
        return name, False, None
    r = cpo.scan_function(name, lines)
    return name, True, [(a, sorted(x)) for a, x in (r or [])]
def blocks():
    name, lines = None, []
    for line in sys.stdin:
        if 'Function : ' in line:
            if name is not None and any('ACQBULK' in l for l in lines): yield name, lines
            elif name is not None: yield name, ['']   # no ACQBULK: keep the name only
            name, lines = line.split('Function : ')[1].strip(), []
        elif name is not None:
            lines.append(line)
    if name is not None: yield name, lines
def main():
    acq, pre, nfun = set(), {}, 0
    with ProcessPoolExecutor(max_workers=int(sys.argv[3])) as ex:
        for name, has, r in ex.map(work, blocks(), chunksize=16):
            nfun += 1
            if has:
                acq.add(name)
                if r: pre[name] = r
    json.dump({'functions_seen': nfun, 'acqbulk_names': sorted(acq), 'prewait': pre}, open(out, 'w'))
    print(out, 'functions', nfun, 'acqbulk names', len(acq), 'pre-wait-load names', len(pre))

if __name__ == '__main__':
    main()
