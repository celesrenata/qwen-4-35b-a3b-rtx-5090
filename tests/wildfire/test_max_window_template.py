"""MAX_WINDOW validation for the Campaign H successor window template: the authorized ceiling is explicit, equals the manifest cap and the frozen controller, wrapper
and window script stay byte-identical (behavior tests: tests/deploy/test_campaign.sh)."""
import hashlib
import pathlib
import re
ROOT = pathlib.Path(__file__).resolve().parents[2]
STAGE = ROOT / "results/wildfire/campaign-h/stage"
def test_successor_template_passes_an_explicit_max_window_equal_to_the_owner_cap():
    t = (STAGE / "ch-window-v2.sh").read_text()
    assert 'exec bash tools/deploy/qwen4-campaign-v2.sh run "$M" "$W" 11200 --max-window 11200' in t
    assert re.search(r"^unset MAX_WINDOW", t, re.M) and not re.search(r"^\s*(export\s+)?MAX_WINDOW=", t, re.M)
    assert "$WRAPPER_V2_SHA$PROCS_SHA" in t and "arm gate end" in t
def test_original_template_is_preserved_and_the_frozen_files_are_unchanged():
    assert "MAX_WINDOW" not in (STAGE / "ch-window.sh").read_text()
    for path, want in (("tools/wildfire/campaign.py", "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5"),
                       ("tools/deploy/qwen4-campaign.sh", "df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791"),
                       ("tools/deploy/qwen4-window.sh", "9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d")):
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == want
