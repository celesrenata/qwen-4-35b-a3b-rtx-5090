"""Skeleton check: packages import and tools/recon helpers are reused, not copied."""
import pathlib
import foxfire_inspect, foxfire_quantize, foxfire_eval  # noqa: F401
import inventory

ROOT = pathlib.Path(__file__).resolve().parent.parent

def test_recon_helper_is_reused():
    assert pathlib.Path(inventory.__file__).resolve() == ROOT / "tools/recon/inventory.py"
    assert inventory.cat("lm_head.weight") == "output_head"

def test_no_recon_copies():
    for d in ("checkpoint-inspect", "quantize", "quantization-eval"):
        for name in ("inventory.py", "fetch_headers.py", "vram_budget.py", "pack_inventory.py"):
            assert not (ROOT / "tools" / d / name).exists()

def test_layout_exists():
    for p in ("recipes/foxfire", "tests/checkpoint-inspect", "tests/quantize", "tests/quantization-eval"):
        assert (ROOT / p).is_dir()
