"""Typed accessors over a parsed config."""

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}


def get_int(cfg, section, key, default=None):
    try:
        return int(cfg[section][key])
    except KeyError:
        return default


def get_bool(cfg, section, key, default=None):
    try:
        value = cfg[section][key].lower()
    except KeyError:
        return default
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ValueError("not a boolean: %r" % value)
