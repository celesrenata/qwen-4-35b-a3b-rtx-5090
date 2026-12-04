"""Property 7: documentation generation is idempotent.
Feature: foxfire-qwen4-quantization-pipeline, Property 7: Documentation generation is idempotent
**Validates: Requirements 16.5**
"""
import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("regen_docs", ROOT / "tools" / "regen_docs.py")
regen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(regen)


def snapshot() -> dict[str, bytes]:
    return {d: (ROOT / d).read_bytes() for d in regen.DOCS}


def test_regeneration_is_idempotent():
    originals = snapshot()
    try:
        regen.regenerate()
        first = snapshot()
        regen.regenerate()
        second = snapshot()
        assert first == second
    finally:
        for d, b in originals.items():
            (ROOT / d).write_bytes(b)


def test_generated_blocks_have_no_timestamps():
    ts = re.compile(rb"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
    for d, b in snapshot().items():
        for m in re.finditer(rb"<!-- BEGIN GENERATED: ([\w-]+) -->(.*?)<!-- END GENERATED: \1 -->", b, re.S):
            assert not ts.search(m.group(2)), f"timestamp in {d} block {m.group(1).decode()}"
