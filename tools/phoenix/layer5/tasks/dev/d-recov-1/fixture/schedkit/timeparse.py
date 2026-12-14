"""HH:MM parsing."""


def parse_hhmm(text):
    """Return minutes since midnight. Raises ValueError on malformed input."""
    parts = text.split(":")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise ValueError("bad time: %r" % text)
    hours, minutes = int(parts[0]), int(parts[1])
    if hours > 23 or minutes > 59:
        raise ValueError("time out of range: %r" % text)
    return hours * 60 + minutes


def format_hhmm(minutes):
    return "%02d:%02d" % divmod(minutes, 60)
