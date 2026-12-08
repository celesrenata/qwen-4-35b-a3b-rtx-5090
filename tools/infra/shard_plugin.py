"""pytest plugin: run only the node ids listed (one per line, exact text of `pytest --collect-only -q`) in --shard-file.
Used instead of @argsfile because parameter ids contain quotes and spaces that argsfile parsing splits."""
def pytest_addoption(parser):
    parser.addoption("--shard-file", default=None)
def pytest_collection_modifyitems(config, items):
    f = config.getoption("--shard-file")
    if not f:
        return
    want = {l.rstrip("\n") for l in open(f) if "::" in l}
    keep = [i for i in items if i.nodeid in want]
    config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in want])
    items[:] = keep
