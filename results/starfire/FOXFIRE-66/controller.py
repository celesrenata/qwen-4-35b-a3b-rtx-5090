"""Isolated FOXFIRE-64/66 crossover screen. Never stop or restart production."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import tempfile

import common
import measure

ORDER = ('engine', 'candidate', 'candidate', 'engine')
PLAN = [('mixed', 1, 128), ('mixed', 8, 128)] + [
    (kind, 16, 256) for kind in [*measure.K, 'mixed']
]


def provenance():
    hashes = {}
    for arm in set(ORDER):
        binary = common.D / arm / 'bin/basalt'
        with binary.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != Path(arm + '.sha256').read_text().split()[0]:
            raise ValueError(f'{arm} checksum mismatch')
        hashes[arm] = digest
    for name in ('fixtures.json', 'controller.py', 'common.py', 'measure.py', 'env.sh'):
        hashes[name] = hashlib.sha256(Path(name).read_bytes()).hexdigest()
    return dict(hashes=hashes, order=ORDER, plan=PLAN, pack=common.pack,
                flags=common.flags(), python=str(common.SP))


def preflight():
    free = int(subprocess.check_output([
        'nvidia-smi', '-i', '0', '--query-gpu=memory.free',
        '--format=csv,noheader,nounits'], text=True))
    # The incumbent alone occupied 28,022 MiB on the 5090.
    if free < 28022:
        raise RuntimeError(f'GPU 0 has only {free} MiB free')
    for path in (common.pack, common.prof):
        with open(path, 'rb'):
            pass
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', common.port))


def compare(left, right):
    key = ('kind', 'c', 'limit')
    if any(left[k] != right[k] for k in key):
        raise ValueError('unmatched cells')
    result = {k: left[k] for k in key}
    if not left['valid'] or not right['valid']:
        return dict(result, valid=False)
    mismatches = []
    for i, (a, b) in enumerate(zip(left['rows'], right['rows'], strict=True)):
        if a['kind'] != b['kind']:
            raise ValueError('unmatched requests')
        if any(a[k] != b[k] for k in ('sha', 'reason_sha', 'n', 'finish')):
            mismatches.append(i)
    slots = left['slots'] + right['slots']
    result.update(valid=True, output_mismatches=mismatches,
                  slots_matched=all(s == slots[0] and s for s in slots),
                  cache_matched=all(a['cached'] is not None and a['cached'] == b['cached']
                                    for a, b in zip(left['rows'], right['rows'])))
    for k in ('wall_tps', 'window_tps', 'acceptance', 'ttft_median', 'ttft_p95'):
        result[k] = [left[k], right[k]]
    result['wall_change_pct'] = 100 * (right['wall_tps'] / left['wall_tps'] - 1)
    return result


def run(root):
    batches = []
    for index, arm in enumerate(ORDER):
        preflight()
        out = root / f'{index}-{arm}'
        out.mkdir()
        cells = []
        with common.server(out, common.D / arm):
            model = common.req('/v1/models')['data'][0]['id']
            warm = measure.cell(model, 'mixed', 16, 64)
            common.write(out / 'warm.json', warm)
            if not warm['valid']:
                raise RuntimeError(f'invalid warmup in {out}')
            for kind, count, limit in PLAN:
                cell = measure.cell(model, kind, count, limit)
                common.write(out / f'{kind}-{count}.json', cell)
                if not cell['valid']:
                    raise RuntimeError(f'invalid cell {kind}-{count} in {out}')
                cells.append(cell)
        batches.append(cells)
        if index % 2:
            a, b = batches[-2:]
            if arm == 'engine':
                a, b = b, a
            pairs = [compare(x, y) for x, y in zip(a, b, strict=True)]
            common.write(root / f'pair-{index // 2}.json', pairs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', action='store_true', help='use an already idle GPU')
    args = parser.parse_args()
    manifest = provenance()
    if args.run:
        os.umask(0o077)
        preflight()
        root = Path(tempfile.mkdtemp(dir=common.D / 'runs', prefix='paired-'))
        print(root, flush=True)
        common.write(root / 'manifest.json', manifest)
        run(root)
    else:
        print('Checksums OK. Offline plan:', manifest['order'], manifest['plan'])
