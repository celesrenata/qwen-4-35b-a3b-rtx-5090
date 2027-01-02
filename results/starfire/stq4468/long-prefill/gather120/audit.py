"""Recompute throughput, confirm parity, and summarize raw kernel traces."""
import json
from pathlib import Path
from statistics import mean
from merged import summary
from score2 import score

def audit(root):
    phase = (root / 'phase').read_text().strip()
    arms = Path('arms' + phase).read_text().split()
    winner = (root / 'winner').read_text().strip()
    prior = 'tile4Limit'
    assert (root / 'prior').read_text().strip() == prior
    assert (root / 'progress.log').read_text().splitlines()[-1].startswith('exit 0 ')
    assert (root / 'eligible').read_text().split() == arms
    digest = (root / 'reference.digest').read_bytes()
    assert len(digest.split()[0]) == 64 and not digest.startswith(b'e3b0c442')
    for arm in ['reference', *arms]:
        assert (root / f'{arm}.digest').read_bytes() == digest
        log = (root / f'{arm}.parity').read_text()
        assert 'FAIL' not in log and 'FP16 gather exact PASS' in log and 'Two-expert boundary exact PASS' in log
        assert log.count('52 / 52 PASS') == 2
    ref = root / 'match-pairsmall'
    assert sum(len(t) for _, t in json.loads((ref / 'tokens.json').read_text())) == 160
    assert len((ref / 'rows.txt').read_text().splitlines()) == 30
    for arm in [prior, winner]:
        for name in ['tokens.json', 'rows.txt']:
            assert (ref / name).read_bytes() == (root / f'match-{arm}' / name).read_bytes()
    report = score(root)
    assert json.loads(json.dumps(report)) == json.loads((root / 'report.json').read_text())
    profiles = {p.name[8:]: summary(p) for p in sorted(root.glob('profile-*'))}
    keys = ('Input', 'Gate', 'Mid', 'Down')
    assert winner == min((a for a in arms if a != prior),
                         key=lambda a: (sum(profiles[a][k] for k in keys), profiles[a]['prompt']))
    print(root.name, winner)
    for row in report['summary']:
        print(row['prompt_tokens'], *(round(row['engine_tps'][k], 1) for k in ('nvfp4','opt','prior','tuned')),
              '%+.3f%%' % row['percent']['tuned_vs_prior'])
    for name, check in [('nvfp4','checknvfp4'), ('opt','checkopt'), (prior,'checkprior'), (winner,'checktuned')]:
        print(name, *(round(mean([profiles[name][k], profiles[check][k]]), 2) for k in keys))
    return profiles

if __name__ == '__main__':
    assert __debug__, 'Run with assertions enabled'
    runs = sorted(Path('.').glob('20*-starfire-gather*'))
    assert len(runs) == 2
    data = {p.name: audit(p) for p in runs}
    Path('profiles.json').write_text(json.dumps(data, indent=2) + '\n')
