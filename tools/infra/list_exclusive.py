#!/usr/bin/env python3
"""Print the exclusive (fixed-port) test modules, one repo-relative path per line. usage: list_exclusive.py [REPO]"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import exclusive_plugin as e
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
hit, files = e._exclusive_modules(root / "tests")
for n in sorted(hit):
    if n.startswith("test_"):
        print(files[n].relative_to(root))
