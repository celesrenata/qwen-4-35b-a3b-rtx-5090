"""Freeze the prior mixed-code jobs and reject disagreement across mirrored controls."""
import json
from pathlib import Path
src = Path('../adaptive120')
run, = src.glob('20*-starfire-adaptneural')
assert Path('inputs.json').read_bytes() == (src/'v2/inputs.json').read_bytes()
gold = {}
for arm in ['6-16-base','7-16-base','5-16-adaptive','8-16-adaptive']:
    rows = [json.loads(l) for l in (run/arm/'results.jsonl').read_text().splitlines()]
    for c in (4,16):
        subset = [r for r in rows if len(r['keys'])==c and r['trial']>=0]
        assert len(subset)==4
        for i,r in enumerate(subset):
            assert r['trial']==i
            for key,tokens in zip(r['keys'],r['tokens'],strict=True):
                assert len(tokens)==256 and gold.setdefault(key,tokens)==tokens
        (Path(f'queue{c}.json')).write_text(json.dumps([k for r in subset for k in r['keys']]*2))
assert len(gold)==48
Path('gold.json').write_text(json.dumps(gold,sort_keys=True))
