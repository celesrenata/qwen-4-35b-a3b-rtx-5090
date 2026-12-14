"""Tiny INI parser: sections, key = value, comments starting with # or ;."""


def parse_ini(text):
    """Return {section: {key: value}}. Keys before any section go to 'DEFAULT'.

    Only the first '=' separates key from value, so values may contain '='.
    """
    result = {"DEFAULT": {}}
    section = "DEFAULT"
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            result.setdefault(section, {})
            continue
        if "=" not in line:
            raise ValueError("malformed line: %r" % raw)
        key, value = line.split("=", 1)
        result[section][key.strip()] = value.strip()
    return result
