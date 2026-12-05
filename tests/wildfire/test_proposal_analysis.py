"""proposal_analysis and the source-distinct counters on canned proposal logs: one log per classification, and forced-token exclusion."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import proposal_analysis as pa  # noqa: E402
import spec_counters as sc  # noqa: E402


def mk(window, source, proposals, target, sampled=None, corrupted=False):
    """One window record as patch 0013 writes it: the verifier's rows are `target` (argmax) and `sampled` (default greedy = argmax)."""
    T = len(proposals) + 1
    assert len(target) == T
    sampled = list(target if sampled is None else sampled)
    a = 0
    while a < len(proposals) and proposals[a] == sampled[a]:
        a += 1
    return {"window": window, "session": 0, "pos": 100 + window * 8, "T": T, "source": source, "corrupted": corrupted, "anchor": 7,
            "proposals": list(proposals), "target_rows": list(target), "sampled": sampled, "accepted": a,
            "reject_row": a if a < len(proposals) else None, "committed": list(proposals[:a]) + [sampled[a]], "verify_rows": list(range(T))}


def target_row(w, T=8):
    return [1000 * w + j for j in range(T)]


def test_record_consistency_checker_accepts_good_and_names_bad():
    r = mk(1, "dflash2", [5, 6, 9], [5, 6, 7, 8])
    assert sc.check_proposal_record(r) == [] and r["accepted"] == 2 and r["reject_row"] == 2 and r["committed"] == [5, 6, 7]
    bad = dict(r, accepted=3)
    assert any("accepted 3" in v for v in sc.check_proposal_record(bad))
    bad = dict(r, committed=[5, 6, 9])
    assert any("committed" in v for v in sc.check_proposal_record(bad))
    assert any("unknown source" in v for v in sc.check_proposal_record(dict(r, source="eagle")))
    assert any("proposals" in v for v in sc.check_proposal_record(dict(r, T=5)))


def test_sources_are_counted_apart_and_forced_never_natural():
    recs = [mk(1, "mtp", [1, 2], [1, 2, 3]), mk(2, "dflash2", [1, 9, 9], [1, 2, 3, 4]), mk(3, "lookup", [4, 5, 6], [4, 5, 6, 7]),
            mk(4, "forced_oracle", [1, 2, 3], [1, 2, 3, 4]), mk(5, "dflash2", [1, 2, 3], [1, 2, 3, 4], corrupted=True)]
    c = sc.source_counters(recs)
    assert c["per_source"]["mtp"] == {"windows": 1, "offered": 2, "accepted": 2}
    assert c["per_source"]["dflash2"] == {"windows": 2, "offered": 6, "accepted": 4}
    assert c["per_source"]["lookup"]["accepted"] == 3 and c["per_source"]["forced_oracle"]["accepted"] == 3
    assert c["corrupted"] == {"windows": 1, "offered": 3, "accepted": 3}
    nat = c["natural"]
    assert (nat["windows"], nat["offered"], nat["accepted"]) == (3, 8, 6)        # window 4 (forced) and 5 (corrupted) excluded
    assert nat["accept_rate"] == 6 / 8 and c["violations"] == []


def test_position_and_rejection_histograms():
    recs = [mk(1, "dflash2", [1, 9, 9], [1, 2, 3, 4]), mk(2, "dflash2", [5, 6, 7], [5, 6, 7, 8]), mk(3, "dflash2", [0, 0, 0], [1, 2, 3, 4])]
    n = sc.source_counters(recs)["natural"]
    assert n["reject_row_hist"] == {1: 1, 0: 1}
    assert n["accepted_by_position"] == {0: 2, 1: 1, 2: 1} and n["offered_by_position"] == {0: 3, 1: 3, 2: 3}
    assert n["first_proposal_windows"] == 3 and n["first_proposal_accepted"] == 2 and n["committed_tokens"] == 2 + 4 + 1


def test_parse_proposal_log_roundtrip_and_errors():
    recs = [mk(1, "mtp", [1], [1, 2]), mk(2, "dflash2", [3], [4, 5])]
    text = "\n".join(json.dumps(r) for r in recs) + "\n\n"
    assert sc.parse_proposal_log(text) == recs
    with pytest.raises(ValueError):
        sc.parse_proposal_log("[1, 2]\n")
    with pytest.raises(json.JSONDecodeError):
        sc.parse_proposal_log("{not json}\n")


def test_existing_counter_outputs_are_unchanged():
    # the draft-log parser and the DONE parser keep their keys (the proposal log is additive)
    d = sc.parse_draft_log("W 4 2 0 0.1 3.0 0.2\nW 2 1 1 0.1 2.0 0.2\n")
    assert d["windows"] == 2 and set(d) >= {"lookup", "drafter", "mean_ms", "width_hist"}


# ---- classification -----------------------------------------------------------------------------------------------------------
def many(source, f, n=30):
    return [mk(w, source, *f(w)) for w in range(n)]


def test_sound_when_proposals_match_the_target():
    recs = many("dflash2", lambda w: (target_row(w)[:7], target_row(w)))
    cls, ev = pa.classify(pa.natural(recs, "dflash2"))
    assert cls == "sound" and ev["aligned_agreement"] == 1.0


def test_alignment_defect_when_proposals_are_the_next_rows():
    recs = many("dflash2", lambda w: (target_row(w)[1:], target_row(w)))        # proposal i equals row i + 1
    cls, ev = pa.classify(pa.natural(recs, "dflash2"))
    assert cls == "alignment_defect" and ev["best_shift"] == 1 and ev["aligned_agreement"] == 0.0


def test_proposal_defect_when_aligned_agreement_is_low_without_a_shift():
    recs = many("dflash2", lambda w: ([-1 - j for j in range(7)], target_row(w)))
    cls, _ = pa.classify(pa.natural(recs, "dflash2"))
    assert cls == "proposal_defect"
    oracle = {str(w): -999 for w in range(30)}                                    # the oracle is wrong too
    assert pa.classify(pa.natural(recs, "dflash2"), oracle)[0] == "proposal_defect"


def test_implementation_defect_when_the_oracle_is_right_and_the_engine_is_not():
    recs = many("dflash2", lambda w: ([-1 - j for j in range(7)], target_row(w)))
    oracle = {str(w): target_row(w)[0] for w in range(30)}
    cls, ev = pa.classify(pa.natural(recs, "dflash2"), oracle)
    assert cls == "implementation_defect" and ev["oracle_first_matches_target"] == 30 and ev["engine_first_matches_target"] == 0


def test_verification_defect_when_a_correct_proposal_is_rejected():
    # the proposal equals the verifier's argmax but the sampled id differs: the verifier discarded a correct token
    recs = many("dflash2", lambda w: (target_row(w)[:7], target_row(w)), n=5)
    recs.append(mk(99, "dflash2", target_row(99)[:7], target_row(99), sampled=[-5] + target_row(99)[1:]))
    cls, ev = pa.classify(pa.natural(recs, "dflash2"))
    assert cls == "verification_defect" and ev["false_rejections"] == 1


def test_forced_and_corrupted_windows_never_enter_the_analysis():
    good = many("dflash2", lambda w: ([-1 - j for j in range(7)], target_row(w)), n=10)
    forced = [mk(100 + w, "forced_oracle", target_row(w)[:7], target_row(w)) for w in range(50)]
    corrupt = [mk(200 + w, "dflash2", target_row(w)[:7], target_row(w), corrupted=True) for w in range(50)]
    rep = pa.analyse(good + forced + corrupt, "dflash2")
    assert rep["classification"] == "proposal_defect"
    assert rep["excluded"] == {"forced_oracle_windows": 50, "corrupted_windows": 50}
    assert rep["counters"]["natural"]["accepted"] == 0


def test_no_windows_and_cli(tmp_path):
    assert pa.classify([])[0] == "no_windows"
    log = tmp_path / "p.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in many("dflash2", lambda w: (target_row(w)[:7], target_row(w)), n=3)) + "\n")
    out = tmp_path / "o.json"
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "wildfire" / "proposal_analysis.py"), str(log), "--json", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and "class=sound" in r.stdout and json.loads(out.read_text())["classification"] == "sound"
    bad = tmp_path / "bad.jsonl"
    rec = mk(1, "dflash2", [1, 2], [1, 2, 3])
    rec["accepted"] = 0
    bad.write_text(json.dumps(rec) + "\n")
    assert subprocess.run([sys.executable, str(ROOT / "tools" / "wildfire" / "proposal_analysis.py"), str(bad)], capture_output=True).returncode == 1


def test_the_engine_golden_line_of_patch_0013_parses_and_is_consistent():
    # the same text tests/models/qwen4exp/dflash2_report_test.cpp (patch 0012/0013) asserts the engine writes
    line = ('{"window":7,"session":0,"pos":4096,"T":4,"source":"dflash2","corrupted":false,"anchor":11,"proposals":[5,6,9],'
            '"target_rows":[5,6,7,8],"sampled":[5,6,7,8],"accepted":2,"reject_row":2,"committed":[5,6,7],"verify_rows":[0,1,2,3]}')
    (rec,) = sc.parse_proposal_log(line + "\n")
    assert sc.check_proposal_record(rec) == []
    assert rec["reject_row"] == 2 and rec["source"] == "dflash2"
    placeholder = dict(rec, source="placeholder")
    n = sc.source_counters([rec, placeholder])
    assert n["natural"]["windows"] == 1 and n["per_source"]["placeholder"]["offered"] == 3


def test_placeholder_windows_are_never_natural_and_the_generate_loop_signature_is_visible():
    # what a generate-mode DFlash2 run records: every non-lookup window full width, proposals all token 0, source placeholder
    recs = [mk(w, "placeholder", [0] * 7, target_row(w)) for w in range(20)] + [mk(100, "lookup", [4, 5], [4, 5, 6])]
    c = sc.source_counters(recs)
    assert c["natural"]["windows"] == 1 and c["per_source"]["placeholder"]["windows"] == 20 and c["natural"]["accepted"] == 2
    assert pa.classify(pa.natural(recs, "dflash2"))[0] == "no_windows"
