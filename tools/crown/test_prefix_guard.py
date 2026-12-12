"""The CR-08 divergence guard: a near-tie or a pre-CR-08 match passes, anything else fails (the guard can fail)."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prefix_guard as g  # noqa: E402


def ent(tok, lp, alts):
    return {"token": tok, "logprob": lp, "bytes": list(tok.encode()),
            "top_logprobs": [{"token": t, "logprob": v, "bytes": list(t.encode())} for t, v in alts]}


COLD = [ent("The", -0.01, [("The", -0.01), ("A", -5.0)]), ent(" cat", -0.30, [(" cat", -0.30), (" dog", -0.55)]),
        ent(" sat", -0.02, [(" sat", -0.02), (" ran", -6.0)])]


def test_equal_replies_do_not_diverge():
    r = g.judge("The cat sat", "The cat sat", COLD)
    assert r["ok"] and not r["diverges"]


def test_near_tie_passes_and_names_the_position():
    r = g.judge("The cat sat", "The dog ran", COLD)
    assert r["diverges"] and r["ok"] and r["near_tie"] and not r["matches_pre_cr08"]
    assert r["at"]["byte"] == 4 and r["at"]["token"] == 1 and r["at"]["gap_nats"] == 0.25
    assert r["at"]["runner_up"] == " dog" and r["at"]["warm_takes_runner_up"]


def test_a_confident_divergence_fails():
    r = g.judge("The cat sat", "A cat sat", COLD)
    assert r["diverges"] and not r["near_tie"] and not r["ok"]
    assert r["at"]["token"] == 0 and r["at"]["gap_nats"] == 4.99


def test_a_confident_divergence_matching_the_pre_cr08_warm_text_passes():
    r = g.judge("The cat sat", "A cat sat", COLD, ref_warm_text="A cat sat")
    assert r["ok"] and r["matches_pre_cr08"] and not r["near_tie"]
    assert not g.judge("The cat sat", "A cat sat", COLD, ref_warm_text="A cat ran")["ok"]


def test_divergence_without_cold_logprobs_needs_the_pre_cr08_match():
    assert not g.judge("The cat sat", "The cat ran", None)["ok"]
    assert g.judge("The cat sat", "The cat ran", None, ref_warm_text="The cat ran")["ok"]


def test_warm_runs_on_past_the_cold_end():
    r = g.judge("The cat sat", "The cat sat down", COLD)
    assert r["diverges"] and r["at"]["byte"] == 11
    assert not r["ok"]   # the cold stop has no logprob entry: only a pre-CR-08 match can accept it


def test_multibyte_tokens():
    cold = [ent("é", -0.1, [("é", -0.1), ("e", -0.3)]), ent("x", -0.1, [("x", -0.1)])]
    r = g.judge("éx", "ex", cold)
    assert r["at"]["byte"] == 0 and r["at"]["token"] == 0 and r["near_tie"]
