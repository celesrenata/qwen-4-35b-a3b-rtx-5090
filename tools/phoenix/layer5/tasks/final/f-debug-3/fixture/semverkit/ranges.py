"""Range checks: comma separated comparators that must all hold (e.g. '>=1.2.0,<2.0.0')."""
from .version import parse

_OPS = [">=", "<=", "==", ">", "<"]


def satisfies(version_text, spec):
    version = parse(version_text)
    for clause in spec.split(","):
        clause = clause.strip()
        for op in _OPS:
            if clause.startswith(op):
                bound = parse(clause[len(op):])
                break
        else:
            raise ValueError("bad clause: %r" % clause)
        if not _check(version, op, bound):
            return False
    return True


def _check(version, op, bound):
    if op == ">=":
        return not version < bound
    if op == "<=":
        return version <= bound
    if op == "==":
        return version == bound
    if op == ">":
        return not version < bound
    return version < bound
