"""The frozen R0M-KV fidelity gate file must carry every directive threshold and protocol keyword."""
import pathlib
import pytest

GATE = pathlib.Path(__file__).resolve().parents[2] / "docs" / "phoenix" / "R0MKV_FIDELITY_GATE.md"

THRESHOLDS = [
    "Mean shared-top-256 KLD: <= 0.04, preferred <= 0.02.",
    "Mean delta NLL: <= 0.01 nats, preferred <= 0.005.",
    "Mean KLD per workload category: <= 0.06.",
    "Top-1 disagreement: <= 10%, with margin analysis.",
    "No critical tool-call regressions.",
    "No retrieval regressions on the qualification suite.",
    "No isolation or rollback failures.",
    "Coding-task noninferiority within 5 percentage points.",
]

PROTOCOL = [
    "00ed812", "708865c8e66d61aaa42414053a148e91628881a77bf6fb96cb0b47d4e3720c08", "S1-20A", "S1-20B",
    "183 of 185", "repo-text", "PROVISIONAL", "10,000 resamples", "fixed seed", "95%", "clustered",
    "Newcombe", "McNemar", "margin >= 1 nat", "top 20", "3 nats", "covered mass", "5th percentile",
    "full-vocab", "64K", "128K", "256K", "10%, 50% and 90%", "Isolation", "Rollback", "BF16", "R0 is the primary reference",
    "not required to be bitwise identical", "immutable",
]


@pytest.fixture(scope="module")
def text():
    return GATE.read_text()


@pytest.mark.parametrize("s", THRESHOLDS)
def test_threshold_present(text, s):
    assert s in text


@pytest.mark.parametrize("s", PROTOCOL)
def test_protocol_keyword_present(text, s):
    assert s in text
