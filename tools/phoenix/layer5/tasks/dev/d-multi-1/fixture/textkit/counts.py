"""Word counting helpers."""
from collections import Counter


def word_count(text):
    """Return a Counter of lowercase words (letters and apostrophes only)."""
    cleaned = "".join(c.lower() if c.isalpha() or c == "'" else " " for c in text)
    return Counter(cleaned.split())
