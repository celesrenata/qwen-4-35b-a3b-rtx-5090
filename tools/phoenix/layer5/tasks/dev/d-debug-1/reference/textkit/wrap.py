"""Greedy word wrapping."""


def wrap_text(text, width):
    """Wrap text into lines of at most `width` characters.

    A word longer than width gets a line of its own.
    """
    lines = []
    current = ""
    for word in text.split():
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines
