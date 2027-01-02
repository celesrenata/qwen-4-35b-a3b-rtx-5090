"""CPU-only checks of BF16 rounding and saved Qwen4 16K score trajectories.

Run with plain Python 3. The optional argument is the longfix16k results directory.
Uses raw FP32 bit patterns. No GPU, checkpoint, NumPy or benchmark runner needed.
"""
import argparse
import csv
from pathlib import Path
from statistics import mean


def bf16(u):
    """Round a finite FP32 word to BF16, nearest with ties to even."""
    return (u + 0x7fff + ((u >> 16) & 1)) >> 16


def p28_roundtrip(u):
    """Scalar equivalent of the three fraction widths in pool28.cuh (finite inputs)."""
    exp = (u >> 23) & 255
    shift = 0 if 119 <= exp <= 133 else 4 if 104 <= exp <= 118 else 12
    return ((u >> shift) | int(bool(u & ((1 << shift) - 1)))) << shift


def split24(u):
    """Proposed high BF16 word and one signed byte, for finite normalized model keys."""
    high = bf16(u)
    delta = u - (high << 16)
    # Integer bit distance, not FP addition. Round magnitude ties away from zero.
    q = (abs(delta) + 129) // 258
    return high, -q if delta < 0 else q


def check():
    # The midpoint test depends only on the retained LSB and the low 16 bits.
    # Sweep both parities, both signs and each P28 exponent branch. Also exercise
    # a carry into the next exponent and finite input at BF16 overflow.
    count = worst = half_changes = 0
    for sign in (0, 1):
        for exp in (0, 103, 104, 118, 119, 127, 133, 134, 254):
            for frac in (0, 1, 127):
                prefix = (sign << 31) | (exp << 23) | (frac << 16)
                for tail in range(65536):
                    u = prefix | tail
                    h, q = split24(u)
                    decoded = (h << 16) + 258 * q
                    if not (-127 <= q <= 127 and bf16(decoded) == h
                            and bf16(p28_roundtrip(u)) == h and abs(decoded-u) <= 129):
                        raise ValueError(hex(u))
                    worst = max(worst, abs(decoded-u))
                    count += 1
                    if sign == 0 and exp == 127 and frac == 0:
                        # In [1,1+1/128), FP16 rounds off 13 FP32 fraction bits.
                        halfway = ((u + 4095 + ((u >> 13) & 1)) >> 13) << 13
                        half_changes += bf16(halfway) != h
    print(f'{count:,} finite patterns checked. P28 and split24 BF16 differences: 0.')
    print(f'Max split24 bit-pattern distance: {worst}. FP16 then BF16 changes '
          f'{half_changes}/65536 in the uniform [1, 1+1/128) grid.')


def trajectories(root):
    for engine in ('shared', 'nv'):
        for variant in ('e4', 'half', 'bf16', 'protected'):
            arm = f'{engine}-{variant}'
            with (root / (arm + '.csv')).open() as f:
                blocks = [int(r['common']) for r in csv.DictReader(f)
                          if r['case'].startswith('score-') and 16368 <= int(r['position']) < 16384]
            with (root / 'rows' / (arm + '.csv')).open() as f:
                rows = list(csv.DictReader(f))
            cases = {}
            for row in rows:
                cases.setdefault(row['fixture'], []).append(row)
            if (len(blocks) != 1120 or len(cases) != 7 or
                    any([int(r['pos']) for r in seq] != list(range(16384, 16448))
                        for seq in cases.values())):
                raise ValueError(f'{arm}: unexpected coverage')
            first = [next((i for i, r in enumerate(seq) if r['exact'] == '0'), '-')
                     for seq in cases.values()]
            print(f"{arm:17} overlap={100*mean(blocks)/512:.3f}% "
                  f"top1={sum(r['ref_top']==r['candidate_top'] for r in rows)}/448 "
                  f"first score difference by case (0-based, dash = none): {first}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path,
                        default=Path(__file__).resolve().parents[2] / 'results/starfire/longfix16k')
    args = parser.parse_args()
    trajectories(args.root)
    check()
