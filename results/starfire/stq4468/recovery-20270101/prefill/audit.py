"""Independent configuration and output checks for a completed four-arm run."""
import json
import shlex
import sys
from pathlib import Path
from statistics import mean

root = Path(sys.argv[1])
packs = json.loads(Path('packs.json').read_text())
arms = dict(nvfp4='stock', stock='stock', pr4468='generic', sm120='port')
rates = {arm: [] for arm in arms}
expected = None
for i, arm in enumerate(list(arms) + list(reversed(arms)), 1):
    d = root / f'{i}-{arm}'
    doc = json.loads((d / 'result.json').read_text())
    cmd = shlex.split((d / 'command').read_text())
    name = packs['nvfp4' if arm == 'nvfp4' else 'stq']['file']
    assert Path(doc['model']).name == name
    assert Path(cmd[cmd.index('--engine')+1]).parts[-3:] == (arms[arm], 'bin', 'basalt')
    args = shlex.split(doc['engine_args'])
    assert args[:2] == ['--model', doc['model']] and args[-2] == '--draft-log'
    assert doc['engine_info']['batch_slots'] == '1'
    assert doc['engine_info']['context'] == '73728'
    assert doc['engine_info']['spec'] in ('0', '1')
    assert doc['engine_info']['expert_slots'] == '10240'
    assert not doc['lossy']
    config = (args[2:-2], doc['engine_version'], doc['cuda_toolkit'], cmd[0], cmd[5:cmd.index('--logs')])
    if expected is None:
        expected = config
    assert expected == config
    for row in doc['results']:
        assert abs(row['prompt_tokens'] * 1000 / row['prompt_ms'] / row['engine_tok_s'] - 1) < .001
    rates[arm].extend(doc['results'][6:])
    print(d.name, doc['engine_info'].get('expert_cache_mib'), 'MiB', ' '.join(
        str(round(mean(r['engine_tok_s'] for r in doc['results'][6+j::6]))) for j in range(6)))
for i in range(6):
    print('Wall t/s',rates['nvfp4'][i]['prompt_tokens'], {k: round(mean(r['wall_tok_s'] for r in v[i::6])) for k,v in rates.items()})
