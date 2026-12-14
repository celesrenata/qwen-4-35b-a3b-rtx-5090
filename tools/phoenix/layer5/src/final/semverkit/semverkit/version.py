"""Semantic versions: MAJOR.MINOR.PATCH[-prerelease]."""
import re

_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")


class Version:
    def __init__(self, major, minor, patch, pre=()):
        self.major, self.minor, self.patch = major, minor, patch
        self.pre = tuple(pre)

    def _key(self):
        # A release sorts after any of its prereleases.
        pre_key = (1,) if not self.pre else (0, tuple(_ident_key(p) for p in self.pre))
        return (self.major, self.minor, self.patch, pre_key)

    def __eq__(self, other):
        return self._key() == other._key()

    def __lt__(self, other):
        return self._key() < other._key()

    def __le__(self, other):
        return self._key() <= other._key()

    def __str__(self):
        base = "%d.%d.%d" % (self.major, self.minor, self.patch)
        return base + ("-" + ".".join(self.pre) if self.pre else "")

    def __repr__(self):
        return "Version(%s)" % self


def _ident_key(part):
    # Numeric identifiers compare numerically and sort before alphanumeric ones.
    if part.isdigit():
        return (0, int(part), "")
    return (1, 0, part)


def parse(text):
    match = _RE.match(text.strip())
    if not match:
        raise ValueError("invalid version: %r" % text)
    major, minor, patch, pre = match.groups()
    return Version(int(major), int(minor), int(patch), pre.split(".") if pre else ())
