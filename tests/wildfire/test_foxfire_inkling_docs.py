"""The matched Inkling benchmark documents stay prepared-only: NOT AUTHORIZED, no plan identity, no traffic claim, and they carry the corrected accounting definitions and the level 1/2/4 cells."""
import pathlib
import re
ROOT = pathlib.Path(__file__).resolve().parents[2]
REQ = (ROOT / "docs/FOXFIRE_INKLING_BENCHMARK_AUTHORIZATION_REQUEST.md").read_text()
DESIGN = (ROOT / "docs/FOXFIRE_INKLING_MATCHED_DESIGN.md").read_text()
def test_the_request_is_not_authorized_and_has_no_plan_identity():
    assert "NOT AUTHORIZED" in REQ.splitlines()[0] and "**Status remains NOT AUTHORIZED.**" in REQ
    assert "| Plan id / plan SHA-256 | not assigned |" in REQ
    assert not re.search(r"plan_sha256\s*[:=]\s*[0-9a-f]{64}", REQ)
def test_the_design_says_nothing_is_executed_or_authorized():
    assert "No new benchmark against production is executed or authorized" in DESIGN
def test_the_corrected_accounting_is_stated_on_both_sides():
    for s in ("Decode-active interval of a request", "same interval", "Thinking tokens are counted on both sides or neither", "The cold request is excluded", "context length invariance".replace("context length invariance", "context-length invariance")):
        assert s in DESIGN, s
    assert "fp16 KV" in DESIGN and "nvfp4 KV" in DESIGN
def test_levels_1_2_4_with_6_as_confirmation_and_the_inkling_repository_was_only_cited():
    assert "Level 1, 2 and 4 matched cells" in DESIGN and "level 6 as confirmation" in DESIGN
    assert "serve/service.py:2064" in DESIGN and "serve/service.py:2035" in DESIGN
