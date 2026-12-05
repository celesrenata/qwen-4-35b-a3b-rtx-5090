"""agreement_parse: output formats of the vendored PR 1292 tools (fixtures built from the formats in their source), vendored file hashes."""
import hashlib
import json
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import agreement_parse as ap  # noqa: E402

TSV_REF = "1\t10\t0.50\t3.0\t10:-0.5\t11:-1.5\n2\t20\t0.10\t2.0\t20:-0.1\t21:-3.0\nheader\n"
TSV_NEW = "1\t10\t0.52\t3.0\t10:-0.52\t11:-1.4\n2\t20\t0.11\t2.0\t20:-0.11\t21:-3.1\n"


def test_parse_score_tsv_skips_short_lines():
    rows = ap.parse_score_tsv(TSV_REF)
    assert sorted(rows) == [1, 2]
    assert rows[1] == {"target": 10, "nll": 0.5, "lse": 3.0, "alts": {10: -0.5, 11: -1.5}}


def test_forced_score_noise_and_corruption_and_flip():
    r = ap.parse_score_tsv(TSV_REF)
    c = ap.forced_score_compare(r, ap.parse_score_tsv(TSV_NEW))
    assert c["positions"] == 2 and c["flips"] == 0 and c["verdict"] == "OK (numeric noise)"
    assert c["max_dnll"] == pytest.approx(0.02) and c["at_position"] == 1
    bad = ap.parse_score_tsv("1\t10\t1.8\t3.0\t10:-1.8\n2\t21\t0.1\t2.0\t21:-0.1\n")
    c = ap.forced_score_compare(r, bad)
    assert c["verdict"] == "CORRUPTION" and c["flips"] == 1 and c["flip_positions"] == [2]
    assert ap.verdict(0.3) == "SUSPECT"
    with pytest.raises(ValueError):
        ap.forced_score_compare(r, {})


SERVE = ["READY", "P 5 -0.1 5:-0.1 6:-2.5", "T 5 ok", "P 7 -0.2 7:-0.2 8:-1.8", "T 7 ok", "DONE 2"]


def test_parse_serve_lines():
    rows = ap.parse_serve_lines(SERVE)
    assert [r["token"] for r in rows] == [5, 7]
    assert rows[0]["logprob"] == -0.1 and rows[0]["alts"] == {5: -0.1, 6: -2.5}
    with pytest.raises(ValueError):
        ap.parse_serve_lines(["ERR bad"])


def test_kld_is_nonzero_for_logprobs_and_zero_for_equal_rows():
    p = {1: math.log(0.7), 2: math.log(0.3)}
    q = {1: math.log(0.5), 2: math.log(0.5)}
    assert ap.kld(p, p) == pytest.approx(0.0)
    assert ap.kld(p, q) == pytest.approx(0.7 * math.log(0.7 / 0.5) + 0.3 * math.log(0.3 / 0.5))
    assert math.isnan(ap.kld({1: -1.0}, {2: -1.0}))


def test_distribution_compare_first_difference_and_gaps():
    a = ap.parse_serve_lines(SERVE)
    b = ap.parse_serve_lines(["P 6 -0.3 5:-1.0 6:-0.3", "T 6 ok", "P 7 -0.2 7:-0.2 8:-1.8", "T 7 ok", "DONE 2"])
    d = ap.distribution_compare(a, b)
    assert d["same_argmax"] == 1 and d["first_difference"]["step"] == 0
    assert d["first_difference"]["ref_gap"] == pytest.approx(2.4) and d["kld_max"] > 0
    with pytest.raises(ValueError):
        ap.distribution_compare(a, a[:1])


def test_vendored_tools_match_identities_and_pinned_source():
    ident = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "identities.json").read_text())["harness"]["vendored_tools"]
    for name in ("distribution_agreement.py", "forced_score_agreement.py"):
        h = hashlib.sha256((ROOT / "tools" / "wildfire" / "upstream_tools" / name).read_bytes()).hexdigest()
        assert h == ident[name]
    assert (ROOT / "tools" / "wildfire" / "upstream_tools" / "LICENSE").read_text().startswith("MIT License")
