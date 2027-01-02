"""Read-only check of mirrored pairsmall/prior/tuned STQ sweeps after match.py.

Run with one or more run directories. Exit nonzero on any missing or invalid
evidence. Only the five greedy prompts and 30 scored rows are tested here.
"""
import argparse
import json
import math
from pathlib import Path
import shlex
from statistics import mean, median


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(root):
    prior, tuned, cap = ((root / name).read_text().strip()
                         for name in ('prior', 'winner', 'cap'))
    builds = ['pairsmall', prior, tuned]
    require(len(set(builds)) == 3 and all(x and Path(x).name == x for x in builds),
            'expected three distinct build names')
    records = (root / 'correctness').read_text().splitlines()
    require(sorted(records) == sorted(f'{name} exact' for name in builds),
            f'unexpected correctness records {records}')
    reference = None
    for name in builds:
        folder = root / f'match-{name}'
        cmd = json.loads((folder / 'command.json').read_text())
        require(Path(cmd[0]).parts[-3:] == (name, 'bin', 'basalt')
                and cmd[cmd.index('--prefill') + 1] == cap, f'{name} command')
        tokens = (folder / 'tokens.json').read_bytes()
        rows = (folder / 'rows.txt').read_bytes()
        data = json.loads(tokens)
        require([n for n, ids in data] == [2110, 8353, 16676, 33537, 66617]
                and all(len(ids) == 32 for n, ids in data), f'{name} token coverage')
        require([int(line.split()[0]) for line in rows.splitlines()]
                == [*range(8337, 8352), *range(66601, 66616)], f'{name} score coverage')
        evidence = (tokens, rows, cmd[1:-1])
        if reference is None:
            reference = evidence
        require(evidence == reference, f'{name} differs from pairsmall')

    rates = []
    for pos, arm, name in [(3, 'prior', prior), (4, 'tuned', tuned),
                           (5, 'tuned', tuned), (6, 'prior', prior)]:
        folder = root / f'{pos}-{arm}'
        cmd = shlex.split((folder / 'command').read_text())
        require(Path(cmd[cmd.index('--engine') + 1]).parts[-3:] == (name, 'bin', 'basalt')
                and cmd[cmd.index('--prefill') + 1] == cap, f'{pos} timed command')
        rows = [r for r in json.loads((folder / 'result.json').read_text())['results']
                if r['depth_tokens'] == 65536]
        require([r['repetition'] for r in rows] == [1, 2, 3, 4]
                and all(r['prompt_tokens'] == 66617 and not r['reused_tokens']
                        and math.isfinite(r['engine_tok_s']) and r['engine_tok_s'] > 0
                        for r in rows), f'{pos} invalid timing rows')
        rates.append(mean(r['engine_tok_s'] for r in rows[1:]))
    a, b, c, d = rates
    return cap, tuned, 100*(b/a-1), 100*(c/d-1), 100*((b+c)/(a+d)-1), 100*(d/a-1), 100*(c/b-1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+', type=Path)
    results = {}
    failures = 0
    for root in dict.fromkeys(parser.parse_args().runs):
        try:
            cap, name, fwd, rev, gain, prior_drift, tuned_drift = audit(root)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            print(root.name, 'FAIL', exc)
            failures += 1
            continue
        results.setdefault(cap, []).append((fwd, rev, gain, prior_drift, tuned_drift))
        print(f'{root.name} exact {name} cap={cap} forward={fwd:+.3f}% '
              f'reverse={rev:+.3f}% pooled={gain:+.3f}%')
    for cap, values in results.items():
        report(cap, values)
    if len(results) > 1:
        report("all", [v for values in results.values() for v in values])
    return int(failures > 0)


def report(cap, values):
    forward, reverse, pooled, prior, tuned = zip(*values)
    print(f'cap={cap} n={len(values)} forward_positive={sum(a>0 for a in forward)} '
          f'reverse_positive={sum(b>0 for b in reverse)} '
          f'both_positive={sum(min(a,b)>0 for a,b in zip(forward, reverse))} '
          f'pooled_positive={sum(c>0 for c in pooled)} '
          f'median_absolute_order_gap={median(abs(a-b) for a,b in zip(forward, reverse)):.3f}pp '
          f'median_second_vs_first_prior={median(prior):+.3f}% '
          f'median_second_vs_first_tuned={median(tuned):+.3f}%')


if __name__ == '__main__':
    raise SystemExit(main())
