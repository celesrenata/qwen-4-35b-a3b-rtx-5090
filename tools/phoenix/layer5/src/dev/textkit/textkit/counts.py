"""Word counting helpers."""
from collections import Counter


def word_count(text):
    """Return a Counter of lowercase words (letters and apostrophes only)."""
    cleaned = "".join(c.lower() if c.isalpha() or c == "'" else " " for c in text)
    return Counter(cleaned.split())


def truncate_words(text, limit, suffix="..."):
    """Keep at most `limit` words; append suffix only when something was cut."""
    words = text.split()
    if len(words) <= limit:
        return text
    return " ".join(words[:limit]) + suffix
