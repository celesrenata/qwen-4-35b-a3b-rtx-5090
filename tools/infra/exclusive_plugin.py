"""pytest plugin: pin tests that need an exclusive host resource to one xdist worker (use with -n N --dist loadgroup).

Detection is static and transitive: a test module is 'exclusive' when its source (a) names a fixed port in 18000-18999
(the stub engines/servers bind 18190-18192, 18419 ...), or (b) imports a module that does. Every exclusive module joins the
single xdist group 'fixed-ports', so two of them never run concurrently on one host. Tests are never reordered across hosts here;
shard.py keeps the same property per node. Enable with: -p exclusive_plugin (PYTHONPATH must include tools/infra).
"""
import pathlib, re

PORT = re.compile(r"(?<![\w.])18[0-9]{3}(?![\w.])")
IMPORT = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", re.M)


def _exclusive_modules(root):
    files = {p.stem: p for p in pathlib.Path(root).rglob("*.py") if "__pycache__" not in p.parts}
    hit = {n for n, p in files.items() if PORT.search(p.read_text(errors="replace"))}
    deps = {n: set(IMPORT.findall(p.read_text(errors="replace"))) & set(files) for n, p in files.items()}
    changed = True
    while changed:
        changed = False
        for n, d in deps.items():
            if n not in hit and d & hit:
                hit.add(n); changed = True
    return hit, files


def pytest_collection_modifyitems(config, items):
    import pytest
    hit, files = _exclusive_modules(config.rootpath / "tests")
    for it in items:
        if pathlib.Path(str(it.fspath)).stem in hit:
            it.add_marker(pytest.mark.xdist_group("fixed-ports"))
