"""Score complete mirrored STARFIRE prefill runs, preserving both halves."""
import json
import math
from pathlib import Path
from statistics import mean
import sys

ARMS = ['nvfp4', 'opt', 'prior', 'tuned']
DEPTHS = [128, 512, 2048, 8192, 16384, 65536]


def score(root):
    values = {a: {d: [] for d in DEPTHS} for a in ARMS}
    lengths = {}
    hardware = None
    for i, arm in enumerate(ARMS + ARMS[::-1], 1):
        path = root / f'{i}-{arm}' / 'result.json'
        doc = json.loads(path.read_text())
        info = doc['engine_info']
        gpu, = doc['gpus']
        current = (gpu['name'], gpu['power_limit_w'], doc['driver'], info.get('kv_resident'))
        if hardware is None:
            hardware = current
        if (current != hardware or gpu['power_limit_w'] <= 0 or info['kv'] != 'nvfp4'
                or int(info['expert_slots']) != 10240 or str(doc['seed']) != '4468'):
            raise ValueError(f'unmatched configuration in {path}')
        rows = doc['results']
        expected = [(rep, d) for rep in range(1, 5) for d in DEPTHS]
        if [(r['repetition'], r['depth_tokens']) for r in rows] != expected:
            raise ValueError(f'incomplete or unordered rows in {path}')
        for row in rows:
            d = row['depth_tokens']
            n = row['prompt_tokens']
            tps = row['engine_tok_s']
            if (n <= 0 or lengths.setdefault(d, n) != n or row['reused_tokens'] != 0
                    or not math.isfinite(tps) or tps <= 0):
                raise ValueError(f'invalid measurement in {path}: {row}')
            if row['repetition'] > 1:
                values[arm][d].append(tps)
    summary = []
    for d in DEPTHS:
        runs = {a: [mean(v[d][:3]), mean(v[d][3:])] for a, v in values.items()}
        rate = {a: mean(v) for a, v in runs.items()}
        changes = {f'{a}_vs_{b}': 100 * (rate[a] / rate[b] - 1)
                   for a, b in [
                                ('prior','nvfp4'), ('tuned','prior'), ('opt', 'nvfp4'), ('tuned','opt'), ('tuned','nvfp4')]}
        summary.append(dict(depth=d, prompt_tokens=lengths[d], halves=runs,
                            engine_tps=rate, percent=changes))
    return dict(hardware=hardware, summary=summary)


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1])), indent=2, allow_nan=False))
