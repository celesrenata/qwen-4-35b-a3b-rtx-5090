"""Pin verification and pins/PINS.md maintenance (Requirements 1.5, 1.6).

pins/PINS.md is the single pin file; new pins are appended to its table, never written elsewhere.
"""
import pathlib
import re

PINS_PATH = pathlib.Path(__file__).resolve().parents[2] / "pins" / "PINS.md"
_SHA_RE = re.compile(r"`([0-9a-fA-F]{7,64})`")


class PinMismatchError(Exception):
    """Raised when a pinned input's actual SHA differs from the expected SHA."""

    def __init__(self, name, expected, actual):
        self.name, self.expected, self.actual = name, expected, actual
        super().__init__(f"pin mismatch for {name!r}: expected SHA {expected}, actual SHA {actual}")


def read_pinned_sha(name, pins_path=None):
    """Return the first SHA in the PINS.md row whose Input column contains `name`, or None."""
    path = pathlib.Path(pins_path) if pins_path else PINS_PATH
    for line in path.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 2 and name in cells[0]:
            m = _SHA_RE.search(cells[1])
            if m:
                return m.group(1)
    return None


def verify_pin(name, expected_sha, actual_sha=None, pins_path=None):
    """Raise PinMismatchError unless the actual SHA equals expected_sha.

    actual_sha is the observed revision; if omitted it is looked up in pins/PINS.md by `name`
    (a missing entry counts as a mismatch with actual "<not pinned>"). Prefix matches
    (short vs full SHA, min 7 chars) are accepted.
    """
    if actual_sha is None:
        actual_sha = read_pinned_sha(name, pins_path)
    exp = (expected_sha or "").strip().lower()
    act = (actual_sha or "").strip().lower()
    ok = len(exp) >= 7 and len(act) >= 7 and (exp.startswith(act) or act.startswith(exp))
    if not ok:
        raise PinMismatchError(name, expected_sha, actual_sha if actual_sha else "<not pinned>")


def append_pin(name, identifier, status, pins_path=None):
    """Append a row to the PINS.md table; skip (return False) if an identical name+identifier exists."""
    path = pathlib.Path(pins_path) if pins_path else PINS_PATH
    text = path.read_text()
    row = f"| {name} | `{identifier}` | {status} |"
    if active_pin_names(path).count(name):
        return False  # one active row per input; a different identifier is an observation, not a new pin
    if not text.endswith("\n"):
        text += "\n"
    lines = text.rstrip("\n").split("\n")
    last = _first_table_end(lines)  # the Active baseline table (the first table in the file)
    if last is None:
        lines.append(row)
    else:
        lines.insert(last + 1, row)
    path.write_text("\n".join(lines) + "\n")
    return True


def _first_table_end(lines):
    start = next((i for i, l in enumerate(lines) if l.startswith("|")), None)
    if start is None:
        return None
    end = start
    while end + 1 < len(lines) and lines[end + 1].startswith("|"):
        end += 1
    return end


def active_pin_names(pins_path=None):
    """Input names in the Active baseline table (the first table), one entry per row, header and rule excluded."""
    path = pathlib.Path(pins_path) if pins_path else PINS_PATH
    lines = path.read_text().splitlines()
    end = _first_table_end(lines)
    if end is None:
        return []
    start = next(i for i, l in enumerate(lines) if l.startswith("|"))
    return [[c.strip() for c in l.strip().strip("|").split("|")][0] for l in lines[start + 2:end + 1]]


def duplicate_active_pins(pins_path=None):
    """Names that appear more than once among the active pins (must be empty)."""
    names = active_pin_names(pins_path)
    return sorted({n for n in names if names.count(n) > 1})
