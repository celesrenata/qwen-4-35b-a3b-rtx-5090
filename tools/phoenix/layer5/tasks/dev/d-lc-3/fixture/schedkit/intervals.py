"""Interval helpers. An interval is a (start, end) tuple of minutes, start < end."""


def merge_intervals(intervals):
    """Merge overlapping or touching intervals; returns a sorted list."""
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]
