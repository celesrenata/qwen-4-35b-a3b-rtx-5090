"""Make the hyphenated FOXFIRE tool directories importable and expose tools/recon helpers.

Packages are registered under aliases (foxfire_inspect, foxfire_quantize, foxfire_eval) so that
tools/checkpoint-inspect/inspect.py never shadows the stdlib `inspect` module. tools/recon is put on
sys.path so `import inventory, fetch_headers, vram_budget, pack_inventory` reuse the existing helpers.
"""
import importlib.util, pathlib, sys

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
PACKAGES = {
    "foxfire_inspect": "checkpoint-inspect",
    "foxfire_quantize": "quantize",
    "foxfire_eval": "quantization-eval",
}

def install():
    recon = str(TOOLS / "recon")
    if recon not in sys.path:
        sys.path.append(recon)
    for alias, d in PACKAGES.items():
        if alias in sys.modules:
            continue
        init = TOOLS / d / "__init__.py"
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(init.parent)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[alias] = mod
        spec.loader.exec_module(mod)

install()
