"""Free-slot search."""
from .intervals import merge_intervals


def free_slots(busy, day_start=480, day_end=1020):
    """Return free (start, end) intervals within the working day."""
    free = []
    cursor = day_start
    for start, end in merge_intervals(busy):
        if start >= cursor:
            free.append((cursor, min(start, day_end)))
        cursor = max(cursor, end)
        if cursor >= day_end:
            break
    if cursor < day_end:
        free.append((cursor, day_end))
    return free
