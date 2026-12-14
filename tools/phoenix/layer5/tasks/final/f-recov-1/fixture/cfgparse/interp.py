"""${name} interpolation within a section, falling back to DEFAULT."""
import re

_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def interpolate(cfg, section, key, _depth=0):
    if _depth > 10:
        raise ValueError("interpolation too deep for %s.%s" % (section, key))
    value = cfg[section][key]

    def replace(match):
        name = match.group(1)
        if name in cfg[section]:
            return interpolate(cfg, section, name, _depth + 1)
        if name in cfg["DEFAULT"]:
            return interpolate(cfg, "DEFAULT", name, _depth + 1)
        raise KeyError(name)

    return _PATTERN.sub(replace, value)
